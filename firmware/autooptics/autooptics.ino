// AutoOPTICS stage controller -- Adafruit Feather STM32F405, STM32duino core.
//
// Thin, stable firmware: it reads both NTCs through the ADS122C04, runs the
// block-temperature PI loop, switches the heater, and enforces every safety
// cutoff locally. Setpoint, mode and gains arrive over USB serial from the
// screen in app/index.html, so tuning never needs a reflash.
//
// Wiring assumed (see CLAUDE.md):
//   3.3V --[100 ohm]--+-- Ref+  (10uF to GND)
//                     +--[100k 0.1%]-- A0 --[NTC block]-- GND
//                     +--[100k 0.1%]-- A1 --[NTC oil]  -- GND
//   Ref- -> GND,  heater MOSFET gate on pin 6 through 330 ohm.
//
// Serial protocol, one line each way (see CLAUDE.md, "Serial protocol"):
//   board -> host : JSON objects, one per line. Telemetry once per second.
//   host -> board : "<command> [value]\n"

#include <Arduino.h>
#include <Wire.h>
#include <IWatchdog.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>

#define FW_VERSION "0.2.4"

// ---- hardware ---------------------------------------------------------------
const uint8_t HEATER_PIN = 6;
const uint8_t ADC_ADDR = 0x40;

// ---- sensor constants -------------------------------------------------------
const double R_SERIES = 100000.0;  // divider top leg; put the measured value here
const double R25 = 10000.0;        // B57541G1103F000 nominal at 25 C
const double BETA = 3435.0;        // B25/85
const double FULL_SCALE = 8388608.0;  // 2^23
const double GAIN_NUM = 4.0;          // must match the gain bits in REG0_CH below

// With gain 4 the ADC saturates at Vin = Vref/4, i.e. a divider ratio of 0.25
// (33.3 kohm, about -3 C). An OPEN NTC therefore reads as positive full scale,
// not as ratio -> 1. Anything within 3 % of full scale is treated as open.
const int32_t CODE_OPEN = 8136949;  // 0.97 * (2^23 - 1)
const double T_VALID_MIN = 5.0;     // below this the reading is a fault, not a temperature
const double T_VALID_MAX = 90.0;

// ---- limits that cannot be changed over serial -------------------------------
const double TMAX_HARD = 60.0;  // ceiling for the adjustable over-temperature cutoff
const double TMAX_FLOOR = 20.0;
const double SP_MARGIN = 1.0;   // setpoint must sit this far below the cutoff

// ---- timing -----------------------------------------------------------------
const uint32_t CYCLE_MS = 1000;        // control period = heater time-proportioning window
const uint8_t SAMPLES_PER_CH = 8;      // 16 conversions at 20 SPS = ~0.83 s of each cycle
const uint32_t CONV_MIN_MS = 50;       // don't poll DRDY before a 20 SPS conversion can finish
const uint32_t CONV_TIMEOUT_MS = 250;
const uint32_t WATCHDOG_US = 4000000;

// ---- ADS122C04 --------------------------------------------------------------
const uint8_t CMD_RESET = 0x06;
const uint8_t CMD_START = 0x08;
const uint8_t CMD_RDATA = 0x10;
const uint8_t CMD_RREG = 0x20;
const uint8_t CMD_WREG = 0x40;
// REG0: MUX[7:4] | GAIN[3:1] | PGA_BYPASS[0].  AINx vs AVSS, gain 4, PGA bypassed.
// The PGA cannot be used single-ended, which also caps the gain at 4.
const uint8_t REG0_CH[2] = {0x85, 0x95};  // A0, A1
// REG1: 20 SPS, normal mode, single-shot, external reference (Ref+/Ref-).
const uint8_t REG1_CFG = 0x02;

// ---- faults -----------------------------------------------------------------
const uint8_t FAULT_OIL = 1;       // oil NTC open / shorted / out of range
const uint8_t FAULT_BLOCK = 2;     // block NTC open / shorted / out of range
const uint8_t FAULT_OVERTEMP = 4;  // either sensor above the cutoff
const uint8_t FAULT_ADC = 8;       // ADC not answering on I2C
const uint8_t FAULT_LINK = 16;     // screen stopped talking while the heater was enabled

enum Mode : uint8_t { MODE_OFF, MODE_PI, MODE_MAN };
const char *const MODE_NAME[] = {"off", "pi", "man"};

// ---- state ------------------------------------------------------------------
Mode mode = MODE_OFF;
double setpoint = 25.0;    // block setpoint, C
double kp = 0.5;           // duty per C     -- placeholder until Stage 2 gives a plant model
double ki = 0.004;         // duty per C per s
double maxDuty = 1.0;      // duty clamp, 0..1
double tmax = 40.0;        // over-temperature cutoff, C
bool swapChannels = false; // false: A0 = block, A1 = oil (as built)
uint32_t linkTimeoutMs = 10000;  // 0 disables the host-link watchdog

double manualDuty = 0.0;
double integ = 0.0;        // PI integrator, in duty units
double duty = 0.0;         // output of the latest control step
double windowDuty = 0.0;   // duty latched for the heater window now running

uint8_t liveFault = 0;     // conditions present in the latest cycle
uint8_t tripFault = 0;     // conditions that shut the heater off; cleared by "clear"

uint32_t tickMs = 0;
uint32_t lastHostMs = 0;
bool heaterOn = false;

enum AdcState : uint8_t { ADC_IDLE, ADC_WAIT, ADC_DONE, ADC_FAILED };
AdcState adcState = ADC_IDLE;
bool adcOk = false;
uint32_t convStartMs = 0;
uint32_t lastPollMs = 0;
uint8_t burstIdx = 0;
int64_t codeSum[2];
int32_t codeMin[2];
int32_t codeMax[2];
// Raw codes from the latest finished burst, kept for "diag".
int32_t lastAvg[2] = {0, 0};
int32_t lastMin[2] = {0, 0};
int32_t lastMax[2] = {0, 0};
bool diagRequested = false;
const uint8_t PROBE_MAX = 16;
uint8_t probeQueue[PROBE_MAX][4];
uint8_t probeCount = 0;

char lineBuf[64];
uint8_t lineLen = 0;
bool lineOverflow = false;

// ---- software entry to the USB bootloader -----------------------------------
// The Feather has no auto-reset into DFU. "dfu" leaves a flag in the CCM RAM
// (which the core never uses and a reset does not clear) and resets; this
// constructor runs before the core starts clocks or USB and jumps to the ROM
// bootloader. With the MCU in the bootloader the heater pin floats and the
// driver's pulldown holds the heater off.
#ifdef ARDUINO_ARCH_STM32
#define BOOT_FLAG (*(volatile uint32_t *)0x1000FFF0)
#define BOOT_MAGIC 0xB00710ADu
#define SYSTEM_MEMORY 0x1FFF0000u
__attribute__((constructor(100))) static void enterBootloaderIfAsked() {
  if (BOOT_FLAG != BOOT_MAGIC) return;
  BOOT_FLAG = 0;
  __HAL_RCC_SYSCFG_CLK_ENABLE();
  __HAL_SYSCFG_REMAPMEMORY_SYSTEMFLASH();
  const uint32_t *vectors = (const uint32_t *)SYSTEM_MEMORY;
  __set_MSP(vectors[0]);
  ((void (*)(void))vectors[1])();
  for (;;) {}
}
static void rebootToBootloader() {
  BOOT_FLAG = BOOT_MAGIC;
  NVIC_SystemReset();
}
#else
static void rebootToBootloader() {}
#endif

// ---- small helpers ----------------------------------------------------------
static double clampd(double v, double lo, double hi) {
  return v < lo ? lo : (v > hi ? hi : v);
}

static void setHeater(bool on) {
  if (on != heaterOn) {
    heaterOn = on;
    digitalWrite(HEATER_PIN, on ? HIGH : LOW);
    digitalWrite(LED_BUILTIN, on ? HIGH : LOW);
  }
}

// Every path that turns the heater off goes through here.
static void setMode(Mode m) {
  mode = m;
  if (m == MODE_OFF) {
    duty = 0.0;
    windowDuty = 0.0;
    manualDuty = 0.0;
    integ = 0.0;
    setHeater(false);
  }
}

// ---- JSON output ------------------------------------------------------------
static void jsonNum(const char *key, double v, int digits) {
  Serial.print('"');
  Serial.print(key);
  Serial.print("\":");
  if (isfinite(v)) {
    Serial.print(v, digits);
  } else {
    Serial.print("null");
  }
}

static void sendMsg(const char *text) {
  Serial.print("{\"msg\":\"");
  Serial.print(text);
  Serial.println("\"}");
}

static void sendConfig() {
  Serial.print("{\"cfg\":1,\"fw\":\"" FW_VERSION "\",");
  jsonNum("sp", setpoint, 3);   Serial.print(',');
  jsonNum("kp", kp, 5);         Serial.print(',');
  jsonNum("ki", ki, 6);         Serial.print(',');
  jsonNum("maxduty", maxDuty, 3); Serial.print(',');
  jsonNum("tmax", tmax, 2);     Serial.print(',');
  jsonNum("hardmax", TMAX_HARD, 1); Serial.print(',');
  jsonNum("link", linkTimeoutMs / 1000.0, 0); Serial.print(',');
  Serial.print("\"swap\":");
  Serial.print(swapChannels ? 1 : 0);
  Serial.println('}');
}

static void sendTelemetry(uint32_t now, double tOil, double tBlk, double rOil, double rBlk) {
  Serial.print('{');
  jsonNum("t", now / 1000.0, 3);  Serial.print(',');
  jsonNum("oil", tOil, 4);        Serial.print(',');
  jsonNum("blk", tBlk, 4);        Serial.print(',');
  jsonNum("ro", rOil, 1);         Serial.print(',');
  jsonNum("rb", rBlk, 1);         Serial.print(',');
  jsonNum("sp", setpoint, 3);     Serial.print(',');
  jsonNum("duty", duty, 4);       Serial.print(',');
  Serial.print("\"mode\":\"");
  Serial.print(MODE_NAME[mode]);
  Serial.print("\",\"fault\":");
  Serial.print(liveFault | tripFault);
  Serial.print(",\"live\":");
  Serial.print(liveFault);
  Serial.print(",\"trip\":");
  Serial.print(tripFault);
  Serial.println('}');
}

// ---- ADS122C04 driver -------------------------------------------------------
static bool adcCommand(uint8_t cmd) {
  Wire.beginTransmission(ADC_ADDR);
  Wire.write(cmd);
  return Wire.endTransmission() == 0;
}

static bool adcWriteReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(ADC_ADDR);
  Wire.write(CMD_WREG | (reg << 2));
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool adcReadReg(uint8_t reg, uint8_t &val) {
  Wire.beginTransmission(ADC_ADDR);
  Wire.write(CMD_RREG | (reg << 2));
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADC_ADDR, (uint8_t)1) != 1) return false;
  val = Wire.read();
  return true;
}

static bool adcReadData(int32_t &code) {
  Wire.beginTransmission(ADC_ADDR);
  Wire.write(CMD_RDATA);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADC_ADDR, (uint8_t)3) != 3) return false;
  uint32_t raw = (uint32_t)Wire.read() << 16;
  raw |= (uint32_t)Wire.read() << 8;
  raw |= (uint32_t)Wire.read();
  if (raw & 0x800000) raw |= 0xFF000000;  // sign-extend 24 -> 32 bits
  code = (int32_t)raw;
  return true;
}

static bool adcInit() {
  if (!adcCommand(CMD_RESET)) return false;
  delay(2);
  if (!adcWriteReg(0, REG0_CH[0])) return false;
  if (!adcWriteReg(1, REG1_CFG)) return false;
  if (!adcWriteReg(2, 0x00)) return false;
  if (!adcWriteReg(3, 0x00)) return false;
  // Read back, so a board that ACKs but did not take the config is caught.
  uint8_t r0 = 0, r1 = 0;
  if (!adcReadReg(0, r0) || !adcReadReg(1, r1)) return false;
  return r0 == REG0_CH[0] && r1 == REG1_CFG;
}

static bool convStart(uint8_t ch, uint32_t now) {
  if (!adcWriteReg(0, REG0_CH[ch])) return false;
  if (!adcCommand(CMD_START)) return false;
  convStartMs = now;
  lastPollMs = now;
  adcState = ADC_WAIT;
  return true;
}

// Start one cycle's worth of conversions, alternating A0 / A1 so both channels
// see the same mix of heater-on and heater-off time.
static void burstBegin(uint32_t now) {
  for (uint8_t ch = 0; ch < 2; ch++) {
    codeSum[ch] = 0;
    codeMin[ch] = INT32_MAX;
    codeMax[ch] = INT32_MIN;
  }
  burstIdx = 0;
  if (!adcOk) adcOk = adcInit();
  if (!adcOk || !convStart(0, now)) {
    adcOk = false;
    adcState = ADC_FAILED;
  }
}

static void serviceAdc(uint32_t now) {
  if (adcState != ADC_WAIT) return;
  uint32_t elapsed = now - convStartMs;
  if (elapsed < CONV_MIN_MS || now - lastPollMs < 2) return;
  lastPollMs = now;

  uint8_t reg2 = 0;
  if (!adcReadReg(2, reg2)) {
    adcState = ADC_FAILED;
    return;
  }
  if (!(reg2 & 0x80)) {  // DRDY not set yet
    if (elapsed > CONV_TIMEOUT_MS) adcState = ADC_FAILED;
    return;
  }
  int32_t code = 0;
  if (!adcReadData(code)) {
    adcState = ADC_FAILED;
    return;
  }
  uint8_t ch = burstIdx & 1;
  codeSum[ch] += code;
  if (code < codeMin[ch]) codeMin[ch] = code;
  if (code > codeMax[ch]) codeMax[ch] = code;
  burstIdx++;
  if (burstIdx >= 2 * SAMPLES_PER_CH) {
    adcState = ADC_DONE;
  } else if (!convStart(burstIdx & 1, now)) {
    adcState = ADC_FAILED;
  }
}

// ---- wiring diagnostics -----------------------------------------------------
// One blocking conversion against the chip's internal 2.048 V reference, so the
// result is a real voltage and does not depend on the external reference.
static bool diagConvert(uint8_t reg0, double scale, double &volts) {
  if (!adcWriteReg(0, reg0) || !adcCommand(CMD_START)) return false;
  uint32_t start = millis();
  uint8_t reg2 = 0;
  do {
    delay(5);
    if (!adcReadReg(2, reg2)) return false;
    if (millis() - start > CONV_TIMEOUT_MS) return false;
  } while (!(reg2 & 0x80));
  int32_t code = 0;
  if (!adcReadData(code)) return false;
  volts = code / FULL_SCALE * 2.048 * scale;
  return true;
}

// Reports the voltages actually present on A0..A3, the external reference and
// the supply, plus the raw ratiometric codes from the last cycle. An input that
// reads 2.048 V is at or above that (the internal reference is the ceiling).
//
// "vref_push_v" is the reference measured again while the chip sources 50 uA
// into Ref+. A Ref+ pin that is really wired to the excitation node does not
// move (5 mV across the 100 ohm); a floating one is dragged up by volts. That
// separates "Ref+ not connected" from "Ref- not grounded" when vref reads ~0.
static void runDiag() {
  double a0 = NAN, a1 = NAN, a2 = NAN, a3 = NAN, vref = NAN, vrefPush = NAN, avdd = NAN, scratch = NAN;
  bool ok = adcWriteReg(1, 0x00)             // internal reference, 20 SPS, single-shot
            && diagConvert(0x81, 1.0, a0)    // A0 vs AVSS, gain 1, PGA bypassed
            && diagConvert(0x91, 1.0, a1)    // A1 vs AVSS
            && diagConvert(0xA1, 1.0, a2)    // A2 vs AVSS (unused input)
            && diagConvert(0xB1, 1.0, a3)    // A3 vs AVSS (unused input)
            && diagConvert(0xD1, 4.0, avdd)  // (AVDD - AVSS) / 4 monitor
            // The reference monitor reports whichever reference REG1 selects,
            // so the external one must be selected to see Ref+/Ref-. (With the
            // internal one selected it returns meaningless values.) The chip
            // still measures against its internal 2.048 V, so the scaling holds.
            && adcWriteReg(1, 0x02)
            && diagConvert(0xC1, 4.0, scratch)  // first one after a mux change is unsettled
            && diagConvert(0xC1, 4.0, vref)     // (Ref+ - Ref-) / 4 monitor
            && adcWriteReg(3, 0xA0)          // route IDAC1 to Ref+
            && adcWriteReg(2, 0x02)          // IDAC = 50 uA
            && diagConvert(0xC1, 4.0, scratch)   // let it settle
            && diagConvert(0xC1, 4.0, vrefPush);
  adcWriteReg(2, 0x00);
  adcWriteReg(3, 0x00);
  IWatchdog.reload();
  Serial.print("{\"diag\":1,\"ok\":");
  Serial.print(ok ? 1 : 0);
  Serial.print(',');
  jsonNum("a0_v", a0, 4);     Serial.print(',');
  jsonNum("a1_v", a1, 4);     Serial.print(',');
  jsonNum("a2_v", a2, 4);     Serial.print(',');
  jsonNum("a3_v", a3, 4);     Serial.print(',');
  jsonNum("vref_v", vref, 4); Serial.print(',');
  jsonNum("vref_push_v", vrefPush, 4); Serial.print(',');
  jsonNum("avdd_v", avdd, 4);
  for (uint8_t ch = 0; ch < 2; ch++) {
    Serial.print(ch == 0 ? ",\"c0\":[" : ",\"c1\":[");
    Serial.print(lastMin[ch]); Serial.print(',');
    Serial.print(lastAvg[ch]); Serial.print(',');
    Serial.print(lastMax[ch]); Serial.print(']');
  }
  Serial.println('}');
  adcOk = false;  // forces a reset and full re-configuration before the next burst
}

// Bring-up tool: conversions with all four config registers set by the host,
// raw codes back. Lets wiring questions be answered without a reflash. Probes
// sent together are queued and run back to back, in order, with nothing else
// touching the ADC in between.
static void runProbes() {
  for (uint8_t i = 0; i < probeCount; i++) {
    const uint8_t *r = probeQueue[i];
    bool ok = adcWriteReg(1, r[1]) && adcWriteReg(2, r[2]) && adcWriteReg(3, r[3])
              && adcWriteReg(0, r[0]) && adcCommand(CMD_START);
    uint32_t start = millis();
    uint8_t reg2 = 0;
    int32_t code = 0;
    while (ok && !(reg2 & 0x80)) {
      delay(5);
      ok = adcReadReg(2, reg2) && millis() - start <= CONV_TIMEOUT_MS;
    }
    ok = ok && adcReadData(code);
    IWatchdog.reload();
    Serial.print("{\"probe\":");
    Serial.print(i + 1);
    Serial.print(",\"ok\":");
    Serial.print(ok ? 1 : 0);
    Serial.print(",\"code\":");
    Serial.print(code);
    Serial.println('}');
  }
  probeCount = 0;
  adcWriteReg(2, 0x00);
  adcWriteReg(3, 0x00);
  adcOk = false;
}

// ---- control ----------------------------------------------------------------
// PI on the block temperature. The integrator is held whenever the output is
// saturated in the direction the error is pushing, so a long ramp at the duty
// clamp does not wind it up.
static double piStep(double tBlock) {
  const double dt = CYCLE_MS / 1000.0;
  double err = setpoint - tBlock;
  double step = ki * err * dt;
  double unsat = kp * err + integ + step;
  bool windingUp = (unsat > maxDuty && err > 0.0) || (unsat < 0.0 && err < 0.0);
  if (!windingUp) integ += step;
  integ = clampd(integ, 0.0, maxDuty);
  return clampd(kp * err + integ, 0.0, maxDuty);
}

// Runs once per cycle, when the conversion burst has finished or failed.
static void processCycle(uint32_t now) {
  double temp[2] = {NAN, NAN};
  double ohms[2] = {NAN, NAN};
  bool bad[2] = {true, true};
  uint8_t live = 0;

  if (adcState == ADC_FAILED) {
    live |= FAULT_ADC;
    adcOk = false;  // re-initialised at the start of the next cycle
  } else {
    for (uint8_t ch = 0; ch < 2; ch++) {
      lastAvg[ch] = (int32_t)(codeSum[ch] / SAMPLES_PER_CH);
      lastMin[ch] = codeMin[ch];
      lastMax[ch] = codeMax[ch];
    }
    for (uint8_t ch = 0; ch < 2; ch++) {
      // Judge on the extremes, not the mean: one saturated sample in the burst
      // means an intermittent lead, and that is a fault too.
      if (codeMin[ch] <= 0 || codeMax[ch] >= CODE_OPEN) continue;
      double ratio = ((double)codeSum[ch] / SAMPLES_PER_CH) / (FULL_SCALE * GAIN_NUM);
      ohms[ch] = R_SERIES * ratio / (1.0 - ratio);
      temp[ch] = 1.0 / (1.0 / 298.15 + log(ohms[ch] / R25) / BETA) - 273.15;
      bad[ch] = !(temp[ch] >= T_VALID_MIN && temp[ch] <= T_VALID_MAX);
    }
    uint8_t oilCh = swapChannels ? 0 : 1;
    uint8_t blkCh = 1 - oilCh;
    if (bad[oilCh]) live |= FAULT_OIL;
    if (bad[blkCh]) live |= FAULT_BLOCK;
    // Over-temperature is checked on both sensors, so it still protects the
    // stage if the two channels turn out to be the other way round.
    for (uint8_t ch = 0; ch < 2; ch++) {
      if (isfinite(temp[ch]) && temp[ch] > tmax) live |= FAULT_OVERTEMP;
    }
  }
  adcState = ADC_IDLE;

  liveFault = live;
  if (live && mode != MODE_OFF) {
    tripFault |= live;
    setMode(MODE_OFF);
  }

  uint8_t oilCh = swapChannels ? 0 : 1;
  uint8_t blkCh = 1 - oilCh;
  if (mode == MODE_PI) {
    duty = piStep(temp[blkCh]);
  } else if (mode == MODE_MAN) {
    duty = clampd(manualDuty, 0.0, maxDuty);
  } else {
    duty = 0.0;
  }
  sendTelemetry(now, temp[oilCh], temp[blkCh], ohms[oilCh], ohms[blkCh]);
}

// Time-proportioned output: on for duty * CYCLE_MS at the start of each window.
static void serviceHeater(uint32_t now) {
  bool on = false;
  if (mode != MODE_OFF && tripFault == 0 && liveFault == 0) {
    uint32_t onMs = (uint32_t)(windowDuty * CYCLE_MS + 0.5);
    on = (now - tickMs) < onMs;
  }
  setHeater(on);
}

// ---- commands ---------------------------------------------------------------
static bool parseNum(const char *arg, double &out) {
  if (arg == NULL || *arg == '\0') return false;
  char *end = NULL;
  double v = strtod(arg, &end);
  if (end == arg || *end != '\0' || !isfinite(v)) return false;
  out = v;
  return true;
}

static void handleLine(char *line) {
  char *cmd = strtok(line, " \t");
  char *arg = strtok(NULL, " \t");
  if (cmd == NULL) return;
  double v = 0.0;

  if (!strcmp(cmd, "ping")) {
    return;
  }
  if (!strcmp(cmd, "off")) {
    setMode(MODE_OFF);
    sendMsg("heater off");
    return;
  }
  if (!strcmp(cmd, "get")) {
    sendConfig();
    return;
  }
  if (!strcmp(cmd, "clear")) {
    tripFault = 0;
    sendMsg(liveFault ? "trip cleared; a fault is still present" : "fault cleared");
    return;
  }
  if (!strcmp(cmd, "diag") || !strcmp(cmd, "dfu")) {
    if (mode != MODE_OFF) {
      sendMsg("refused: turn the heater off first");
    } else if (cmd[1] == 'i') {
      diagRequested = true;  // runs between measurement bursts
    } else {
      sendMsg("entering bootloader");
      Serial.flush();
      delay(100);
      rebootToBootloader();
    }
    return;
  }
  if (!strcmp(cmd, "probe")) {  // probe <reg0> <reg1> <reg2> <reg3>, hex
    const char *tok = arg;
    uint8_t vals[4];
    uint8_t n = 0;
    for (; n < 4 && tok != NULL; n++, tok = strtok(NULL, " \t")) {
      char *end = NULL;
      unsigned long x = strtoul(tok, &end, 16);
      if (end == tok || *end != '\0' || x > 0xFF) break;
      vals[n] = (uint8_t)x;
    }
    if (mode != MODE_OFF) {
      sendMsg("refused: turn the heater off first");
    } else if (n != 4 || tok != NULL) {
      sendMsg("refused: probe needs four hex register bytes");
    } else if (probeCount >= PROBE_MAX) {
      sendMsg("refused: probe queue full");
    } else {
      memcpy(probeQueue[probeCount++], vals, 4);
    }
    return;
  }
  if (!strcmp(cmd, "mode")) {
    if (arg == NULL) {
      sendMsg("mode needs off, pi or man");
    } else if (!strcmp(arg, "off")) {
      setMode(MODE_OFF);
    } else if (!strcmp(arg, "pi") || !strcmp(arg, "man")) {
      if (liveFault || tripFault) {
        sendMsg("refused: fault active, clear it first");
      } else if (!strcmp(arg, "pi")) {
        if (mode != MODE_PI) integ = clampd(duty, 0.0, maxDuty);  // bumpless from manual
        mode = MODE_PI;
      } else {
        if (mode != MODE_MAN) manualDuty = duty;  // carry the present output over
        mode = MODE_MAN;
      }
    } else {
      sendMsg("mode needs off, pi or man");
    }
    return;
  }
  if (!strcmp(cmd, "swap")) {
    if (mode != MODE_OFF) {
      sendMsg("refused: turn the heater off before swapping channels");
    } else if (arg != NULL && (!strcmp(arg, "0") || !strcmp(arg, "1"))) {
      swapChannels = (arg[0] == '1');
      sendConfig();
    } else {
      sendMsg("swap needs 0 or 1");
    }
    return;
  }

  // Everything below takes one number.
  if (!parseNum(arg, v)) {
    sendMsg("refused: unknown command or missing number");
    return;
  }
  if (!strcmp(cmd, "sp")) {
    if (v < 0.0 || v > tmax - SP_MARGIN) {
      sendMsg("refused: setpoint must be 0 .. cutoff - 1 C");
      return;
    }
    setpoint = v;
  } else if (!strcmp(cmd, "duty")) {
    if (v < 0.0 || v > 1.0) {
      sendMsg("refused: duty must be 0 .. 1");
      return;
    }
    manualDuty = (mode == MODE_MAN) ? v : 0.0;
    if (mode != MODE_MAN) {
      sendMsg("duty ignored: not in manual mode");
      return;
    }
  } else if (!strcmp(cmd, "kp")) {
    if (v < 0.0 || v > 100.0) {
      sendMsg("refused: kp must be 0 .. 100");
      return;
    }
    kp = v;
  } else if (!strcmp(cmd, "ki")) {
    if (v < 0.0 || v > 10.0) {
      sendMsg("refused: ki must be 0 .. 10");
      return;
    }
    ki = v;
  } else if (!strcmp(cmd, "maxduty")) {
    if (v < 0.0 || v > 1.0) {
      sendMsg("refused: maxduty must be 0 .. 1");
      return;
    }
    maxDuty = v;
  } else if (!strcmp(cmd, "tmax")) {
    if (v < TMAX_FLOOR || v > TMAX_HARD) {
      sendMsg("refused: cutoff outside the allowed range");
      return;
    }
    tmax = v;
    if (setpoint > tmax - SP_MARGIN) setpoint = tmax - SP_MARGIN;
  } else if (!strcmp(cmd, "link")) {
    if (v != 0.0 && (v < 3.0 || v > 3600.0)) {
      sendMsg("refused: link timeout must be 0 (off) or 3 .. 3600 s");
      return;
    }
    linkTimeoutMs = (uint32_t)(v * 1000.0);
  } else {
    sendMsg("refused: unknown command");
    return;
  }
  sendConfig();
}

static void serviceSerial(uint32_t now) {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineOverflow) {
        sendMsg("refused: line too long");
      } else if (lineLen > 0) {
        lineBuf[lineLen] = '\0';
        lastHostMs = now;
        handleLine(lineBuf);
      }
      lineLen = 0;
      lineOverflow = false;
    } else if (lineLen < sizeof(lineBuf) - 1) {
      lineBuf[lineLen++] = c;
    } else {
      lineOverflow = true;
    }
  }
}

// ---- Arduino entry points ---------------------------------------------------
void setup() {
  // Drive the gate low before the pin becomes an output. Until this runs, and
  // during any reset, the driver board's 10k pulldown holds the MOSFET off.
  digitalWrite(HEATER_PIN, LOW);
  pinMode(HEATER_PIN, OUTPUT);
  digitalWrite(HEATER_PIN, LOW);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);

  Serial.begin(115200);  // USB CDC; the baud rate is ignored
  Wire.begin();
  Wire.setClock(100000);

  bool wdReset = IWatchdog.isReset(true);
  // If the firmware ever hangs with the heater on, the watchdog resets the MCU,
  // the pin floats, and the pulldown turns the heater off.
  IWatchdog.begin(WATCHDOG_US);

  adcOk = adcInit();
  tickMs = millis();
  lastHostMs = tickMs;
  burstBegin(tickMs);
  if (wdReset) sendMsg("restarted by watchdog");
}

void loop() {
  IWatchdog.reload();
  uint32_t now = millis();

  serviceSerial(now);

  if (mode != MODE_OFF && linkTimeoutMs != 0 && now - lastHostMs > linkTimeoutMs) {
    tripFault |= FAULT_LINK;
    setMode(MODE_OFF);
  }

  if (now - tickMs >= CYCLE_MS) {
    tickMs += CYCLE_MS;
    if (adcState == ADC_WAIT) adcState = ADC_FAILED;  // burst overran its cycle
    if (adcState == ADC_FAILED) processCycle(now);
    windowDuty = duty;
    if (diagRequested || probeCount > 0) {
      if (mode == MODE_OFF) {
        if (diagRequested) runDiag();
        if (probeCount > 0) runProbes();
        now = millis();
        tickMs = now;  // the diagnostic used part of this cycle; start it again
      }
      diagRequested = false;
      probeCount = 0;
    }
    burstBegin(now);
  }

  serviceAdc(now);
  if (adcState == ADC_DONE || adcState == ADC_FAILED) processCycle(now);

  serviceHeater(now);
}
