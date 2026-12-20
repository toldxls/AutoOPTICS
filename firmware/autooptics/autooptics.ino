// AutoOPTICS stage controller -- Adafruit Feather STM32F405, STM32duino core.
//
// Thin, stable firmware: it reads both NTCs through the ADS122C04, runs the
// block-temperature PI loop, switches the heater, and enforces every safety
// cutoff locally. Setpoint, mode and gains arrive over USB serial from the
// screen in app/index.html, so tuning never needs a reflash.
//
// Wiring assumed (see docs/building.md):
//   3.3V --[100 ohm]--+-- Ref+  (10uF to GND)
//                     +--[100k 0.1%]-- A0 --[NTC block]-- GND
//                     +--[100k 0.1%]-- A1 --[NTC oil]  -- GND
//   Ref- -> GND,  heater MOSFET gate on pin 6 through 330 ohm.
//
// Serial protocol, one line each way (written down in docs/protocol.json; docs/protocol.md is the reference):
//   board -> host : JSON objects, one per line. Telemetry once per second.
//   host -> board : "<command> [value]\n"

#include <Arduino.h>
#include <Wire.h>
#include <IWatchdog.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include "bootloader.h"

#define FW_VERSION "0.3.2"

// ---- hardware ---------------------------------------------------------------
const uint8_t HEATER_PIN = 6;
const uint8_t ADC_ADDR = 0x40;

// ---- sensor constants -------------------------------------------------------
const double R_SERIES = 100000.0;  // divider top leg; put the measured value here
const double R25 = 10000.0;        // B57541G1103F000 nominal at 25 C
const double BETA = 3435.0;        // B25/85
const double FULL_SCALE = 8388608.0;  // 2^23
const double GAIN_NUM = 4.0;          // must match the gain bits in REG0_GND and REG0_SENSE below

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
// The main loop normally comes round in well under a millisecond. A gap longer
// than this means it was held up (USB, an I2C timeout), and a conversion burst
// that then fails to finish in its cycle says nothing about the ADC.
const uint32_t STALL_MS = 50;
const uint8_t MAX_MISSED_CYCLES = 2;   // but never go longer than this without a reading
const uint8_t I2C_REINIT_AFTER = 3;    // failed cycles in a row before the I2C peripheral is restarted
const uint8_t SERIAL_MAX_PER_PASS = 128;  // bytes taken from USB per loop pass
const uint32_t LINK_MIN_S = 3;         // host-link timeout range; it cannot be switched off
const uint32_t LINK_MAX_S = 3600;

// ---- ADS122C04 --------------------------------------------------------------
const uint8_t CMD_RESET = 0x06;
const uint8_t CMD_START = 0x08;
const uint8_t CMD_RDATA = 0x10;
const uint8_t CMD_RREG = 0x20;
const uint8_t CMD_WREG = 0x40;
// REG0: MUX[7:4] | GAIN[3:1] | PGA_BYPASS[0], always gain 4 with the PGA
// bypassed. The PGA cannot be used with an input at ground, which also caps the
// gain at 4.
//
// There are two ways to read each sensor. Against the chip's own ground (mux
// 1000 and 1001: AIN0 and AIN1 vs AVSS) is what a hand-wired stage needs. On a
// board that brings the point where the two NTC returns meet to A3, reading
// against that instead (mux 0010 and 0101: AIN0 - AIN3 and AIN1 - AIN3) leaves
// out any voltage between the sensors' ground and the chip's, which heater
// current in a shared return would otherwise add to the reading: 1 mV there
// looks like 0.1 C. The `sense` command chooses; see senseWire below.
const uint8_t REG0_GND[2] = {0x85, 0x95};    // A0, A1 against AVSS
const uint8_t REG0_SENSE[2] = {0x25, 0x55};  // A0 - A3, A1 - A3
// REG1: 20 SPS, normal mode, single-shot, external reference (Ref+/Ref-).
const uint8_t REG1_CFG = 0x02;

// ---- faults -----------------------------------------------------------------
const uint8_t FAULT_OIL = 1;       // oil NTC open / shorted / out of range
const uint8_t FAULT_BLOCK = 2;     // block NTC open / shorted / out of range
const uint8_t FAULT_OVERTEMP = 4;  // either sensor above the cutoff
const uint8_t FAULT_ADC = 8;       // ADC not answering on I2C
const uint8_t FAULT_LINK = 16;     // screen stopped talking while the heater was enabled
const uint8_t FAULT_NO_RESPONSE = 32;  // block reading is not following the heater (see below)

// ---- "is the block sensor really reading a heated block?" ---------------------
// Every other cutoff trusts the block sensor. If the bead has come out of the
// block it reads room temperature, the loop asks for full power for ever, and
// nothing else notices. Two checks catch that, both latching FAULT_NO_RESPONSE.
//
// 1. No response. The heater has been at its clamp (and at 50 % or more) for
//    NORESP_SEC without a break, and the block reads less than NORESP_RISE_C
//    above its unheated reference.
//
//    Numbers, from the measured stage (0.5 A supply): full power lifts the
//    block +3.5 C with a time constant of about 380 s (350..450) after about
//    10 s of dead time, i.e. 0.55 C/min at the start. After 300 s that is
//      3.5 * (1 - exp(-290/380)) = 1.9 C   at 100 % duty   (1.7 C if tau = 450 s)
//      0.9 C                               at  50 % duty, the least that arms this
//    against a 0.3 C threshold: six times the margin at full power and three
//    times at the minimum. At full duty it still passes with the supply turned
//    down to a quarter of the measured power (0.47 C), and at a 50 % clamp
//    with half. 0.3 C is also far above sensor noise (< 1 mK) and above what a
//    room drifts in five minutes.
//
//    The comparison is against the unheated reference, NOT against where the
//    block was 300 s ago, so a block that has reached the most its heater can
//    do and is only creeping upward still passes: it is degrees above the
//    reference. The reference (coldRef) is the block reading taken whenever
//    the heater is off and the reading has moved less than COLD_STEADY_C in
//    COLD_STEADY_SEC (a block still cooling from +0.4 C or more moves faster
//    than that, so a warm block is not mistaken for a cold one); it is only
//    ever lowered otherwise; and if heating starts before one exists, the
//    reading at that moment is used.
//
//    Short runs cannot trip it at all: nothing is judged before 300 s at the
//    clamp, and any cycle below the clamp starts the count again.
//
//    What it costs: a flat reading is caught after 5 minutes at the clamp, in
//    which time the real block has gained about 2 C at 0.5 A. It also trips,
//    correctly, when the heater supply is off or the heater is unplugged.
//
//    Known limits, both on the side of not tripping: if the room has warmed
//    0.3 C or more since the reference was taken, a bead that then falls out
//    reads that much above the reference and passes (check 2 is the backstop,
//    and at 0.5 A the heater cannot do harm anyway); and a board restarted with
//    the block already at its ceiling, then driven at the clamp within the
//    first minute, has only that hot reading to compare with and can trip.
//
// 2. Oil hotter than block. Heat flows block -> cover slip -> oil, so the oil
//    cannot be hotter than the block while the heater is what is warming it;
//    measured, the oil rises about 0.6 of what the block does. Oil reading more
//    than OIL_OVER_BLOCK_C above the block for OIL_OVER_BLOCK_SEC while heating
//    means the block sensor is not on the block. 2 C is four times the worst
//    mismatch between two 1 % sensors (0.5 C) and cannot be reached by sensor
//    tolerance; needing 60 s in a row lets a brief touch of the oil bead pass.
//    At 0.5 A a loose sensor barely gets this far apart (0.6 * 3.5 = 2.1 C at
//    most) and check 1 is what catches it; this check is for a supply turned
//    up, where the gap opens within a minute or two and the block would be
//    much hotter by the time check 1 had waited its 5 minutes.
const double NORESP_MIN_DUTY = 0.5;
const double NORESP_CLAMP_FRAC = 0.95;
const uint16_t NORESP_SEC = 300;
const double NORESP_RISE_C = 0.3;
const uint16_t COLD_STEADY_SEC = 60;
const double COLD_STEADY_C = 0.05;
const double OIL_OVER_BLOCK_C = 2.0;
const uint16_t OIL_OVER_BLOCK_SEC = 60;

enum Mode : uint8_t { MODE_OFF, MODE_PI, MODE_MAN };
const char *const MODE_NAME[] = {"off", "pi", "man"};

// ---- state ------------------------------------------------------------------
Mode mode = MODE_OFF;
double setpoint = 25.0;    // block setpoint, C
// Gains from the plant measured on the stage, and the ones it was then run with
// for most of three hours (data/autooptics_20261219_123648.csv): a move of
// 1 to 2 C arrives within 0.05 C in three to five minutes, at most 0.02 C over.
double kp = 4.0;           // duty per C
double ki = 0.016;         // duty per C per s
// Duty clamp, 0..1. The default has to be 1.0: at the 0.5 A the stage is run at,
// full power is only +3.5 C, so any lower clamp would put ordinary setpoints
// out of reach. The backstop against the loop sitting at full power for the
// wrong reason is FAULT_NO_RESPONSE, not this number.
double maxDuty = 1.0;
double tmax = 40.0;        // over-temperature cutoff, C
bool swapChannels = false; // false: A0 = block, A1 = oil (as built)
bool senseWire = false;    // true: read each sensor against A3 (see REG0_SENSE)
uint32_t linkTimeoutMs = 10000;  // host-link watchdog; always on, LINK_MIN_S..LINK_MAX_S

double manualDuty = 0.0;
double integ = 0.0;        // PI integrator, in duty units
double duty = 0.0;         // output of the latest control step
double windowDuty = 0.0;   // duty latched for the heater window now running

uint8_t liveFault = 0;     // conditions present in the latest cycle
uint8_t tripFault = 0;     // conditions that shut the heater off; cleared by "clear"
bool wdtReset = false;     // the last restart was the watchdog's doing; cleared by "clear"
bool measured = false;     // at least one measurement cycle has finished since boot
double lastBlock = NAN;    // latest valid block temperature, for mode transfers

// State for the FAULT_NO_RESPONSE checks.
double coldRef = NAN;      // block reading with the heater off and settled
double idleAnchor = 0.0;
uint16_t idleCount = 0;
uint16_t clampCount = 0;   // cycles in a row at the duty clamp
uint16_t oilHotCount = 0;  // cycles in a row with oil well above block

uint32_t tickMs = 0;
uint32_t lastHostMs = 0;
uint32_t lastLoopMs = 0;
bool loopStalled = false;  // the loop was held up at some point in this cycle
uint8_t missedCycles = 0;  // cycles in a row dropped because of that
uint8_t adcFailStreak = 0; // cycles in a row the ADC failed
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
bool senseRequested = false;  // a `sense` command is waiting for the gap between measurements
bool senseWanted = false;
uint8_t senseAge = 0;         // cycles since the sense wire was last proved
const uint8_t PROBE_MAX = 16;
uint8_t probeQueue[PROBE_MAX][4];
uint8_t probeCount = 0;

char lineBuf[64];
uint8_t lineLen = 0;
bool lineOverflow = false;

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
    clampCount = 0;
    oilHotCount = 0;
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
  Serial.print(",\"sense\":");
  Serial.print(senseWire ? 1 : 0);
  Serial.print(",\"wdt\":");
  Serial.print(wdtReset ? 1 : 0);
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

static uint8_t reg0For(uint8_t ch) { return senseWire ? REG0_SENSE[ch] : REG0_GND[ch]; }

static bool adcInit() {
  if (!adcCommand(CMD_RESET)) return false;
  delay(2);
  if (!adcWriteReg(0, reg0For(0))) return false;
  if (!adcWriteReg(1, REG1_CFG)) return false;
  if (!adcWriteReg(2, 0x00)) return false;
  if (!adcWriteReg(3, 0x00)) return false;
  // Read back, so a board that ACKs but did not take the config is caught.
  uint8_t r0 = 0, r1 = 0;
  if (!adcReadReg(0, r0) || !adcReadReg(1, r1)) return false;
  return r0 == reg0For(0) && r1 == REG1_CFG;
}

// REG1 is written again before every conversion. If the chip is ever reset
// behind our back (a supply dip) it comes up on its internal 2.048 V reference,
// where the same code means a temperature about 13 C too cold and the loop
// would answer with full power. Rewriting it costs 0.3 ms per conversion.
static bool convStart(uint8_t ch, uint32_t now) {
  if (!adcWriteReg(0, reg0For(ch))) return false;
  if (!adcWriteReg(1, REG1_CFG)) return false;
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
  if (!adcOk) {
    if (adcFailStreak >= I2C_REINIT_AFTER) {
      // The ADC has not answered for several cycles: restart our end of the bus
      // too, in case it is the I2C peripheral that is stuck.
      Wire.end();
      Wire.begin();
      Wire.setClock(100000);
      adcFailStreak = 0;
    }
    adcOk = adcInit();
  }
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

// ---- sense wire -------------------------------------------------------------
// Reading against A3 is only right if A3 really is tied to the sensors' ground.
// Left unconnected it floats, and every temperature is then off by whatever
// voltage it floats at, both sensors together, with nothing else to notice: a
// tenth of a volt below ground reads about 8 C too cold, and the loop would
// heat to make up for it. So the wire is proved before it is used, and proved
// again every SENSE_RECHECK_CYCLES while it is in use.
//
// The proof is the same trick the wiring check plays on Ref+: source 50 uA into
// the pin and look at it. Tied to ground, even through a few kilohms, it stays
// within a fraction of a volt. Floating, it is carried to the top of the range.
const uint8_t SENSE_RECHECK_CYCLES = 30;
const double SENSE_TIED_BELOW_V = 0.5;
// Plain numbers, not an enum: the Arduino build writes this function's
// prototype above the place an enum would be declared.
const uint8_t SENSE_TIED = 0, SENSE_FLOATING = 1, SENSE_NO_ANSWER = 2;

static uint8_t checkSenseWire() {
  double scratch = NAN, a3 = NAN;
  bool ok = adcWriteReg(1, 0x00)             // internal reference, so the result is in volts
            && adcWriteReg(3, 0x80)          // route IDAC1 to A3
            && adcWriteReg(2, 0x02)          // IDAC = 50 uA
            && diagConvert(0xB1, 1.0, scratch)   // A3 vs AVSS; the first after a change is unsettled
            && diagConvert(0xB1, 1.0, a3);
  adcWriteReg(2, 0x00);
  adcWriteReg(3, 0x00);
  IWatchdog.reload();
  adcOk = false;  // forces a reset and full re-configuration before the next burst
  if (!ok) return SENSE_NO_ANSWER;
  return a3 < SENSE_TIED_BELOW_V ? SENSE_TIED : SENSE_FLOATING;
}

// ---- control ----------------------------------------------------------------
// PI on the block temperature. The integrator is held whenever the output is
// saturated in the direction the error is pushing, so a long ramp at the duty
// clamp does not wind it up. It is seeded in handleLine ("mode pi").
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

// The two FAULT_NO_RESPONSE checks; the reasoning and the numbers are with the
// constants at the top. Called once per cycle, after the control step.
static void plausibilityStep(double tBlk, double tOil) {
  if (!isfinite(tBlk)) {  // a sensor fault: handled already, and the heater is off
    idleCount = 0;
    clampCount = 0;
    oilHotCount = 0;
    return;
  }
  if (mode == MODE_OFF) {
    clampCount = 0;
    oilHotCount = 0;
    if (idleCount == 0) idleAnchor = tBlk;
    if (++idleCount >= COLD_STEADY_SEC) {
      if (fabs(tBlk - idleAnchor) < COLD_STEADY_C) coldRef = tBlk;
      idleCount = 0;
    }
  } else {
    idleCount = 0;
    if (!isfinite(coldRef)) coldRef = tBlk;
  }
  // A reading below the reference can only mean the reference was too high.
  if (isfinite(coldRef) && tBlk < coldRef) coldRef = tBlk;
  if (mode == MODE_OFF) return;

  bool atClamp = duty >= NORESP_MIN_DUTY && duty >= NORESP_CLAMP_FRAC * maxDuty;
  clampCount = atClamp ? (uint16_t)(clampCount < UINT16_MAX ? clampCount + 1 : clampCount) : 0;
  bool oilHot = duty > 0.0 && isfinite(tOil) && tOil - tBlk > OIL_OVER_BLOCK_C;
  oilHotCount = oilHot ? (uint16_t)(oilHotCount < UINT16_MAX ? oilHotCount + 1 : oilHotCount) : 0;

  const char *why = NULL;
  if (clampCount >= NORESP_SEC && tBlk < coldRef + NORESP_RISE_C) {
    why = "heater at full power but the block is not warming: check the block sensor and the heater supply";
  } else if (oilHotCount >= OIL_OVER_BLOCK_SEC) {
    why = "oil reads hotter than the block: check the block sensor";
  }
  if (why != NULL) {
    tripFault |= FAULT_NO_RESPONSE;
    setMode(MODE_OFF);
    sendMsg(why);
  }
}

// Runs once per cycle, when the conversion burst has finished or failed.
static void processCycle(uint32_t now) {
  // A reading that is a sensor fault stays NAN here, and goes out as null.
  double temp[2] = {NAN, NAN};
  double ohms[2] = {NAN, NAN};
  uint8_t live = 0;
  uint8_t oilCh = swapChannels ? 0 : 1;
  uint8_t blkCh = 1 - oilCh;

  if (adcState == ADC_FAILED) {
    live |= FAULT_ADC;
    adcOk = false;  // re-initialised at the start of the next cycle
    if (adcFailStreak < 255) adcFailStreak++;
  } else {
    adcFailStreak = 0;
    missedCycles = 0;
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
      double r = R_SERIES * ratio / (1.0 - ratio);
      double t = 1.0 / (1.0 / 298.15 + log(r / R25) / BETA) - 273.15;
      // Over-temperature is checked on both sensors, so it still protects the
      // stage if the two channels turn out to be the other way round, and
      // before the range check, so a reading above the valid range still
      // counts as too hot.
      if (t > tmax) live |= FAULT_OVERTEMP;
      if (t >= T_VALID_MIN && t <= T_VALID_MAX) {
        temp[ch] = t;
        ohms[ch] = r;
      }
    }
    if (!isfinite(temp[oilCh])) live |= FAULT_OIL;
    if (!isfinite(temp[blkCh])) live |= FAULT_BLOCK;
  }
  adcState = ADC_IDLE;
  measured = true;

  liveFault = live;
  if (live && mode != MODE_OFF) {
    tripFault |= live;
    setMode(MODE_OFF);
  }

  lastBlock = temp[blkCh];
  if (mode == MODE_PI) {
    duty = piStep(temp[blkCh]);
  } else if (mode == MODE_MAN) {
    duty = clampd(manualDuty, 0.0, maxDuty);
  } else {
    duty = 0.0;
  }
  plausibilityStep(temp[blkCh], temp[oilCh]);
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

// Returns true if the line was a command this firmware knows, whether or not it
// could be carried out: either way something that speaks the protocol is on the
// other end. Anything else returns false and does not count as the screen being
// alive (see serviceSerial).
static bool handleLine(char *line) {
  char *cmd = strtok(line, " \t");
  char *arg = strtok(NULL, " \t");
  if (cmd == NULL) return false;
  double v = 0.0;

  if (!strcmp(cmd, "ping")) {
    return true;
  }
  if (!strcmp(cmd, "off")) {
    setMode(MODE_OFF);
    sendMsg("heater off");
    return true;
  }
  if (!strcmp(cmd, "get")) {
    sendConfig();
    return true;
  }
  if (!strcmp(cmd, "clear")) {
    tripFault = 0;
    wdtReset = false;
    sendMsg(liveFault ? "trip cleared; a fault is still present" : "fault cleared");
    return true;
  }
  // diag, probe and dfu take over the ADC or the whole MCU: heater off first.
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
    return true;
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
    return true;
  }
  if (!strcmp(cmd, "mode")) {
    if (arg == NULL) {
      sendMsg("mode needs off, pi or man");
    } else if (!strcmp(arg, "off")) {
      setMode(MODE_OFF);
    } else if (!strcmp(arg, "pi") || !strcmp(arg, "man")) {
      if (liveFault || tripFault) {
        sendMsg("refused: fault active, clear it first");
      } else if (!measured) {
        sendMsg("refused: no measurement yet");
      } else if (!strcmp(arg, "pi")) {
        if (mode != MODE_PI) {
          // Bumpless transfer: pick the integrator so that the first PI output,
          // kp * error + integ, equals the present output. It is kept within
          // 0 .. present output, so when the error is too large for that the
          // result is the plain proportional response and nothing stored up on
          // top of it. From off (output 0) this starts the integrator at 0.
          double err = setpoint - lastBlock;
          integ = isfinite(err) ? clampd(duty - kp * err, 0.0, duty) : 0.0;
        }
        mode = MODE_PI;
      } else {
        if (mode != MODE_MAN) manualDuty = duty;  // carry the present output over
        mode = MODE_MAN;
      }
    } else {
      sendMsg("mode needs off, pi or man");
    }
    return true;
  }
  if (!strcmp(cmd, "swap")) {
    if (mode != MODE_OFF) {
      sendMsg("refused: turn the heater off before swapping channels");
    } else if (arg != NULL && (!strcmp(arg, "0") || !strcmp(arg, "1"))) {
      swapChannels = (arg[0] == '1');
      coldRef = NAN;  // the block reference belonged to the other sensor
      idleCount = 0;
      sendConfig();
    } else {
      sendMsg("swap needs 0 or 1");
    }
    return true;
  }

  if (!strcmp(cmd, "sense")) {
    if (mode != MODE_OFF) {
      sendMsg("refused: turn the heater off before changing the sense wire setting");
    } else if (arg != NULL && (!strcmp(arg, "0") || !strcmp(arg, "1"))) {
      // Acted on between measurements (see loop), because turning it on means
      // testing the wire with the ADC first. The config line follows then.
      senseRequested = true;
      senseWanted = (arg[0] == '1');
    } else {
      sendMsg("sense needs 0 or 1");
    }
    return true;
  }

  // Everything below takes one number.
  static const char *const NUMERIC[] = {"sp", "duty", "kp", "ki", "maxduty", "tmax", "link"};
  bool known = false;
  for (uint8_t i = 0; i < sizeof(NUMERIC) / sizeof(NUMERIC[0]); i++) {
    if (!strcmp(cmd, NUMERIC[i])) known = true;
  }
  if (!known) {
    sendMsg("refused: unknown command");
    return false;
  }
  if (!parseNum(arg, v)) {
    sendMsg("refused: that command needs a number");
    return true;
  }
  if (!strcmp(cmd, "sp")) {
    if (v < 0.0 || v > tmax - SP_MARGIN) {
      sendMsg("refused: setpoint must be 0 .. cutoff - 1 C");
      return true;
    }
    setpoint = v;
  } else if (!strcmp(cmd, "duty")) {
    if (v < 0.0 || v > 1.0) {
      sendMsg("refused: duty must be 0 .. 1");
      return true;
    }
    manualDuty = (mode == MODE_MAN) ? v : 0.0;
    if (mode != MODE_MAN) {
      sendMsg("duty ignored: not in manual mode");
      return true;
    }
  } else if (!strcmp(cmd, "kp")) {
    if (v < 0.0 || v > 100.0) {
      sendMsg("refused: kp must be 0 .. 100");
      return true;
    }
    kp = v;
  } else if (!strcmp(cmd, "ki")) {
    if (v < 0.0 || v > 10.0) {
      sendMsg("refused: ki must be 0 .. 10");
      return true;
    }
    ki = v;
  } else if (!strcmp(cmd, "maxduty")) {
    if (v < 0.0 || v > 1.0) {
      sendMsg("refused: maxduty must be 0 .. 1");
      return true;
    }
    maxDuty = v;
  } else if (!strcmp(cmd, "tmax")) {
    if (v < TMAX_FLOOR || v > TMAX_HARD) {
      sendMsg("refused: cutoff outside the allowed range");
      return true;
    }
    tmax = v;
    if (setpoint > tmax - SP_MARGIN) setpoint = tmax - SP_MARGIN;
  } else if (!strcmp(cmd, "link")) {
    // There is no "off": a heater that keeps running after its screen has gone
    // is the one thing this timeout exists to prevent.
    if (v < (double)LINK_MIN_S || v > (double)LINK_MAX_S) {
      sendMsg("refused: link timeout must be 3 .. 3600 s");
      return true;
    }
    linkTimeoutMs = (uint32_t)(v * 1000.0);
  }
  sendConfig();
  return true;
}

// Only a command the firmware knows resets the host-link timeout. Anything else
// arriving on the port (noise, another program, or this board's own output
// echoed back) must not keep the heater alive. Lines that start with '{' are
// our own JSON coming back: they are dropped without a reply, so an echo cannot
// go round in circles. At most SERIAL_MAX_PER_PASS bytes are taken per call, so
// a flood of input cannot keep the loop from measuring and switching.
static void serviceSerial(uint32_t now) {
  for (uint8_t n = 0; n < SERIAL_MAX_PER_PASS && Serial.available() > 0; n++) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (lineLen > 0 && lineBuf[0] == '{') {
        // echoed output: ignore
      } else if (lineOverflow) {
        sendMsg("refused: line too long");
      } else if (lineLen > 0) {
        lineBuf[lineLen] = '\0';
        if (handleLine(lineBuf)) lastHostMs = now;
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

  // Kept and reported in "cfg" until "clear". (A message sent from here would
  // be lost: USB is not connected yet.)
  wdtReset = IWatchdog.isReset(true);
  // If the firmware ever hangs with the heater on, the watchdog resets the MCU,
  // the pin floats, and the pulldown turns the heater off.
  IWatchdog.begin(WATCHDOG_US);

  adcOk = adcInit();
  tickMs = millis();
  lastHostMs = tickMs;
  lastLoopMs = tickMs;
  burstBegin(tickMs);
}

// Runs in the gap between two measurement bursts. Acts on a waiting `sense`
// command, and while the sense wire is in use proves it again every so often.
// Returns true if it used the ADC, which takes about a tenth of a second.
static bool serviceSenseWire() {
  if (senseRequested) {
    senseRequested = false;
    if (mode != MODE_OFF) {  // the heater was started in the moment since the command
      sendMsg("refused: turn the heater off before changing the sense wire setting");
      return false;
    }
    if (!senseWanted) {
      senseWire = false;
      sendConfig();
      return false;
    }
    uint8_t found = checkSenseWire();
    if (found == SENSE_TIED) {
      senseWire = true;
      senseAge = 0;
      sendConfig();
    } else if (found == SENSE_FLOATING) {
      sendMsg("refused: A3 is not tied to the sensor ground, so the sense wire cannot be used");
    } else {
      sendMsg("refused: could not test the sense wire");
    }
    return true;
  }
  if (!senseWire || ++senseAge < SENSE_RECHECK_CYCLES) return false;
  senseAge = 0;
  // Whatever the heater is doing, it holds that for the tenth of a second this
  // takes. Reading against the board's ground is a sound measurement on any
  // board, so losing the wire means going back to that, not shutting down.
  if (checkSenseWire() == SENSE_FLOATING) {
    senseWire = false;
    sendMsg("sense wire lost: A3 is no longer tied to the sensor ground, so the sensors are read against the board ground again");
    sendConfig();
  }
  return true;
}

void loop() {
  IWatchdog.reload();
  uint32_t now = millis();
  if (now - lastLoopMs > STALL_MS) loopStalled = true;
  lastLoopMs = now;

  serviceSerial(now);

  if (mode != MODE_OFF && now - lastHostMs > linkTimeoutMs) {
    tripFault |= FAULT_LINK;
    setMode(MODE_OFF);
  }

  if (now - tickMs >= CYCLE_MS) {
    if (now - tickMs - CYCLE_MS > STALL_MS) {
      // Late for this tick: the loop was held up. Start the cycle from now
      // rather than hurrying through short ones to catch up.
      tickMs = now;
      loopStalled = true;
    } else {
      tickMs += CYCLE_MS;
    }
    if (adcState == ADC_WAIT) {
      // The burst did not finish in its cycle. If the loop itself was held up
      // that is not the ADC's doing: drop the partial burst and measure again.
      // Otherwise, or if this keeps happening, it is an ADC fault, because
      // either way there is no reading to control on.
      if (loopStalled && missedCycles < MAX_MISSED_CYCLES) {
        missedCycles++;
        adcState = ADC_IDLE;
        sendMsg("loop held up; measurement repeated");
      } else {
        adcState = ADC_FAILED;
      }
    }
    loopStalled = false;
    if (adcState == ADC_FAILED) processCycle(now);
    windowDuty = duty;
    if (diagRequested || probeCount > 0) {
      if (mode == MODE_OFF) {
        if (diagRequested) runDiag();
        if (probeCount > 0) runProbes();
        now = millis();
        tickMs = now;  // the diagnostic used part of this cycle; start it again
        lastLoopMs = now;
      }
      diagRequested = false;
      probeCount = 0;
    }
    if (serviceSenseWire()) {
      now = millis();
      tickMs = now;  // the test used part of this cycle; start it again
      lastLoopMs = now;
    }
    burstBegin(now);
  }

  serviceAdc(now);
  if (adcState == ADC_DONE || adcState == ADC_FAILED) processCycle(now);

  serviceHeater(now);
}
