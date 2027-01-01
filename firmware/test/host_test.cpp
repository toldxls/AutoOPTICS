// Runs the real sketch on the Mac against a simulated ADS122C04 and a lumped
// thermal plant, and checks the safety behaviour. See run.sh.
//
//   host_test [group] [seed]
//
// Each group is a fresh boot of the firmware (a new process), which is the only
// honest way to test what happens at start-up:
//   main       everything that can share one boot
//   bootfault  a sensor already open when the board starts
//   bootnoadc  no ADC on the bus when the board starts
//   wdt        started by the watchdog; heating at once with a dead block reading
//   wrap       millis() rolling over
//   revf       a carrier up to rev F: the current monitor beside a switched heater
//   revg       carrier rev G: steady current drive and the board's own cutoff latch
//   revgnomon  carrier rev G whose current monitor does not answer at start-up
//   revh       carrier rev H: rev G powered from USB, with a LINK and a FAULT light
//   sweep      random sessions on a healthy stage: must never trip (seed = argv[2])
//   protocol   every case in tests/protocol-cases.tsv (its path = argv[2]): the same
//              list the screen's simulator and the tests' pretend board are run against
#include "Arduino.h"
#include "Wire.h"
#include "IWatchdog.h"
#include <random>
#include <string>
#include <vector>

uint32_t g_ms = 0;
bool g_heaterPin = false;
SerialSim Serial;
WireSim Wire;
IWatchdogSim IWatchdog;
PinSim g_pins;

// ---- the board the pins are soldered to -----------------------------------------
// revG false: a hand-wired stage or a carrier up to rev F. Pin 6 is the MOSFET's
// gate (g_heaterPin) and nothing else is connected.
// revG true: carrier rev G, as designed (hardware/carrier-revG/sim/). Pin 11 is tied to
// ground; pin 6 enables the heater supply; the DAC on A0 sets the current; a latch
// cuts the supply and reads back on pin 9, and is set by a rising edge on pin 5
// unless one of its four trips is present.
static bool revG = false;
static bool revH = false;                 // rev H: pin 12 strapped low as well
static bool switchLimiting = false;       // rev H: the input switch's flag is low
static bool linkLight = false, faultLight = false;   // rev H: the two lights the firmware drives
static int faultLightChanges = 0;
static double dacVolts = 0.0;            // what the DAC pin is putting out
static bool latch = false;               // powers up tripped
static bool resetPin = false;
static double heaterAmps = 0.0;          // through the heater, now
static double railVolts = 0.0;           // the heater supply rail, now
static double heaterOhms = 1.40;         // heater and leads
static uint32_t enabledMs = 0;           // when pin 6 last went high
static bool earlyDac = false;            // the DAC asked for current with the supply disabled, or within 20 ms of enabling it
static double leakAmps = 0.0;            // the pass transistor lets this much through on top of what is asked
static bool passShorted = false;         // the pass transistor has failed fully on
static bool buckShorted = false;         // the step-down has failed: the adapter's 5 V is on the rail
static bool supplyOn = true;             // the heater's supply is there: the bench supply switched on, or rev G's adapter plugged in
// The current loop on the board is an integrator. Asked for more current than the rail can push through
// the heater (no adapter, heater unplugged), it runs its output up to its own supply and stays there, with
// the pass transistor fully on. If the current then becomes available, all of it flows until the loop has
// come back down. It only comes down by itself with the DAC at zero, which takes about 50 ms.
static bool woundUp = false;
static bool everWound = false;           // it has been wound up at some point since this was last cleared
static uint32_t dacZeroMs = 0;           // when the DAC last stopped asking for current
static const uint32_t UNWIND_MS = 50;    // simulated: back at zero 47 ms after the DAC is
static double adapterOhms = 0.0;         // a weak adapter: the rail sags by this much for each amp the heater draws
static const double TRIP_HOT_C = 37.95, TRIP_AMPS = 0.899, TRIP_RAIL_V = 2.49;
static bool hardwareTrip() {
  // The latch's comparator watches whatever is on A0, which is the block sensor as built.
  bool hot = Wire.shorted[0] || (!Wire.open[0] && Wire.tempC[0] > TRIP_HOT_C);
  bool open = Wire.open[0] || (!Wire.shorted[0] && Wire.tempC[0] < -3.1);
  return hot || open || heaterAmps > TRIP_AMPS || railVolts > TRIP_RAIL_V;
}
// Works out the rail and the heater current from the pins, and lets the latch trip.
static void settleBoardG() {
  for (int pass = 0; pass < 2; pass++) {
    bool enabled = latch && g_heaterPin;
    railVolts = !supplyOn ? 0.0 : buckShorted ? 5.0 : (enabled ? 1.8 : 0.0);      // supplyOn: the adapter is plugged in
    double most = railVolts / (heaterOhms + 0.05 + 0.1 + 0.06 + adapterOhms);      // shunt, sense resistor, transistor fully on
    // The DAC's buffer cannot be relied on below 0.2 V: take it as sitting there.
    double asked = fmax((fmax(dacVolts, 0.2) * (1000.0 / 35800.0) - 3.3 * (10000.0 / 4710000.0)) / 0.1, 0.0);
    if (asked == 0.0 && g_ms - dacZeroMs >= UNWIND_MS) woundUp = false;
    double amps = passShorted ? most : (latch ? fmin(asked + leakAmps, most) : 0.0);     // a tripped latch clamps the gate
    if (latch && !passShorted) {
      // Wound up and the current is there to be had: all of it flows, whatever the DAC says by now.
      if (woundUp && most > 0.01 && most >= asked) { amps = most; woundUp = false; }
      else if (asked > 0.0 && most < asked) woundUp = everWound = true;
    }
    railVolts -= adapterOhms * amps;
    heaterAmps = amps;
    if (hardwareTrip()) latch = false;
  }
}
int boardDigitalRead(uint8_t pin) {
  if (pin == 11) return revG ? LOW : HIGH;       // the pull-up, or rev G's strap to ground
  if (pin == 12) return revH ? LOW : HIGH;       // likewise rev H's
  if (pin == A3) return revH && switchLimiting ? LOW : HIGH;
  if (pin == 9) return revG && latch ? HIGH : LOW;
  return LOW;
}
void boardDigitalWrite(uint8_t pin, uint8_t v) {
  if (pin == A5) linkLight = v == 0;             // LINK is lit by a low
  if (pin == A4) { if ((v != 0) != faultLight) faultLightChanges++; faultLight = v != 0; }
  if (!revG) return;
  static bool was6 = false;
  if (pin == 6) { if (v && !was6) enabledMs = g_ms; was6 = v != 0; }
  if (pin == 5) {
    if (v && dacVolts > 0.25) earlyDac = true;               // resetting the latch with the loop wound up
    if (v && !resetPin && !hardwareTrip()) latch = true;     // a rising edge sets it, unless a trip is present
    resetPin = v != 0;
  }
  settleBoardG();
}
void boardAnalogWrite(uint8_t pin, int counts) {
  if (pin != A0) return;
  if (dacVolts > 0.25 && 3.3 * counts / 4095.0 <= 0.25) dacZeroMs = g_ms;
  dacVolts = 3.3 * counts / 4095.0;
  if (revG && dacVolts > 0.25 && (!g_heaterPin || g_ms - enabledMs < 20)) earlyDac = true;
  if (revG) settleBoardG();
}
int boardAnalogRead(uint8_t pin) {
  if (pin != A1 || !revG) return 0;
  double drain = railVolts - heaterAmps * (heaterOhms + 0.05);
  return (int)lround(fmax(0.0, drain) * (10000.0 / 40100.0) / 3.3 * 4095.0);
}

#include "../autooptics/autooptics.ino"

// ---- plant -----------------------------------------------------------------
enum { BLK = 0, OIL = 1 };              // A0 = block, A1 = oil, as built
struct Plant {
  double ambient;    // C
  double heatCap;    // J/K
  double loss;       // W/K
  double pFull;      // W at 100 % duty
  double coupling;   // oil rise / block rise
  double oilTau;     // s
  double lag;        // s, heater wire -> block (dead time); 0 = none
};
// The pre-build calculated figures: 55 mW holds +3 C, +17.5 C at full power.
static const Plant CALC = {22.0, 8.5, 0.018, 0.315, 0.35, 20.0, 0.0};
// The stage as measured at 0.5 A: tau 380 s, +3.5 C at full power, ~10 s dead time.
static const Plant MEAS = {22.0, 34.0, 34.0 / 380.0, 3.5 * 34.0 / 380.0, 0.6, 20.0, 10.0};

static Plant plant = CALC;
static double tBlock = 22.0, tOil = 22.0;
static double pEff = 0.0;                // heater power that has reached the block
static double tLoose = 22.0;             // what a bead hanging in the air reads
static bool blkLoose = false;            // block bead has come out of the block
static double ambientRate = 0.0;         // room drift, C per second
static double sensorOffset[2] = {0.0, 0.0};
static bool plantFrozen = false;         // true: the test sets temperatures by hand
static double heaterGroundMv = 0.0;      // heater current lifts the sensors' ground by this much while it flows
static bool autoPing = true;
static bool echo = false;                // feed the board's output straight back to it
static size_t echoPos = 0;
static uint32_t nextPingMs = 2000;
static uint64_t onMs = 0, totalMs = 0;

static void push(const char *s) { for (const char *p = s; *p; p++) Serial.in.push_back(*p); }
static void send(const char *line) { push(line); Serial.in.push_back('\n'); }

static void advancePlant(uint32_t ms) {
  for (uint32_t i = 0; i < ms; i++) {
    if (!plantFrozen) {
      double p = (g_heaterPin && supplyOn) ? plant.pFull : 0.0;
      if (revG) { settleBoardG(); p = heaterAmps * heaterAmps * 1.27; }     // 1.27 ohm of it is in the block
      if (plant.lag > 0.0) pEff += (p - pEff) / plant.lag * 0.001; else pEff = p;
      plant.ambient += ambientRate * 0.001;
      tBlock += (pEff - plant.loss * (tBlock - plant.ambient)) / plant.heatCap * 0.001;
      tOil += ((plant.ambient + plant.coupling * (tBlock - plant.ambient)) - tOil) / plant.oilTau * 0.001;
      tLoose += (plant.ambient - tLoose) / 15.0 * 0.001;
    }
    totalMs++;
    if (g_heaterPin) onMs++;
  }
  if (!blkLoose) tLoose = tBlock;
  if (heaterGroundMv != 0.0) Wire.groundOffset = g_heaterPin ? heaterGroundMv * 1e-3 : 0.0;
  Wire.tempC[BLK] = (blkLoose ? tLoose : tBlock) + sensorOffset[BLK];
  Wire.tempC[OIL] = tOil + sensorOffset[OIL];
  // What the current monitor sees. On rev G: the rail side of the heater. On a switched board: the
  // bench supply, 0.5 A through 1.4 ohm while the MOSFET is on, resting at its 0.99 V limit otherwise.
  // As the firmware sets the monitor up, each register is the mean of the last 35 ms and is replaced every 35 ms.
  double ampsNow, busNow;
  if (revG) { settleBoardG(); ampsNow = heaterAmps; busNow = fmax(0.0, railVolts - heaterAmps * 0.05); }
  else { ampsNow = g_heaterPin && supplyOn ? 0.5 : 0.0; busNow = supplyOn ? (g_heaterPin ? 0.70 : 0.99) : 0.0; }
  static double sumAmps = 0.0, sumBus = 0.0;
  static uint32_t sumMs = 0;
  sumAmps += ampsNow * ms; sumBus += busNow * ms; sumMs += ms;
  if (sumMs >= 35) { Wire.monAmps = sumAmps / sumMs; Wire.monBusVolts = sumBus / sumMs; sumAmps = sumBus = 0.0; sumMs = 0; }
}

static void step() {
  uint32_t before = g_ms;
  g_ms += 1;
  if (autoPing && (int32_t)(g_ms - nextPingMs) >= 0) { send("ping"); nextPingMs = g_ms + 2000; }
  loop();
  if (echo) {
    if (echoPos > Serial.out.size()) echoPos = 0;
    for (; echoPos < Serial.out.size(); echoPos++) Serial.in.push_back(Serial.out[echoPos]);
  }
  advancePlant(g_ms - before);           // the loop itself may have taken time (slow I2C)
}
// Runs for this much simulated time (a step is 1 ms unless the loop itself took longer).
static void run(double seconds) {
  uint32_t end = g_ms + (uint32_t)(seconds * 1000 + 0.5);
  while ((int32_t)(end - g_ms) > 0) step();
}
// The screen says one last thing and goes quiet.
static void stopPinging() { send("ping"); step(); autoPing = false; }
static double onFraction(double seconds) { onMs = totalMs = 0; run(seconds); return (double)onMs / totalMs; }
// The main loop does not get to run for this long (as if blocked in USB or I2C).
// The injected time is not held against the firmware in the watchdog-gap check.
static void stall(uint32_t ms) { advancePlant(ms); g_ms += ms; IWatchdog.lastReload += ms; }

// ---- reading the board's output --------------------------------------------
static std::string lastLineWith(const char *needle) {
  std::string found;
  size_t pos = 0;
  while (pos < Serial.out.size()) {
    size_t end = Serial.out.find("\r\n", pos);
    if (end == std::string::npos) break;
    std::string line = Serial.out.substr(pos, end - pos);
    if (line.find(needle) != std::string::npos) found = line;
    pos = end + 2;
  }
  return found;
}
static size_t countOf(const char *needle) {
  size_t n = 0, pos = 0;
  while ((pos = Serial.out.find(needle, pos)) != std::string::npos) { n++; pos++; }
  return n;
}
static double field(const std::string &line, const char *key) {
  std::string k = std::string("\"") + key + "\":";
  size_t p = line.find(k);
  if (p == std::string::npos) return NAN;
  const char *s = line.c_str() + p + k.size();
  return strncmp(s, "null", 4) == 0 ? NAN : atof(s);
}
static bool isNull(const std::string &line, const char *key) {
  return line.find(std::string("\"") + key + "\":null") != std::string::npos;
}
static std::string telem() { return lastLineWith("\"oil\""); }
static int trip() { return (int)field(telem(), "trip"); }
static int live() { return (int)field(telem(), "live"); }
static double dutyNow() { return field(telem(), "duty"); }
static bool modeIs(const char *m) { return telem().find(std::string("\"mode\":\"") + m + "\"") != std::string::npos; }
static size_t telemCount() { return countOf("\"oil\""); }
// Every telemetry line since the output was last cleared reports `key` either
// as null or within tol of expect: never a wrong number.
static bool neverWrong(const char *key, double expect, double tol) {
  size_t pos = 0;
  while (pos < Serial.out.size()) {
    size_t end = Serial.out.find("\r\n", pos);
    if (end == std::string::npos) break;
    std::string line = Serial.out.substr(pos, end - pos);
    pos = end + 2;
    if (line.find("\"oil\"") == std::string::npos || isNull(line, key)) continue;
    if (!(fabs(field(line, key) - expect) <= tol)) { printf("        wrong: %s\n", line.c_str()); return false; }
  }
  return true;
}

static int failures = 0, checks = 0;
static void check(bool ok, const char *what) {
  printf("  %s  %s\n", ok ? "ok  " : "FAIL", what);
  checks++;
  if (!ok) failures++;
}
static void section(const char *name) { printf("%s\n", name); Serial.out.clear(); }
static void reset(const Plant &p = CALC) {
  send("off"); send("clear"); send("link 10"); send("maxduty 1"); send("tmax 40"); send("sp 25");
  send("kp 4"); send("ki 0.016");   // the firmware's defaults
  Wire.present = true;
  Wire.open[0] = Wire.open[1] = Wire.shorted[0] = Wire.shorted[1] = false;
  Wire.glitchSamples[0] = Wire.glitchSamples[1] = 0;
  Wire.latencyUs = 0; Wire.failEvery = 0; Wire.failCostMs = 0; Wire.stuck = false;
  Wire.excitation = 3.3; Wire.refFloating = false;
  Wire.groundOffset = 0.0; Wire.senseWired = true; Wire.a3Float = 0.0; heaterGroundMv = 0.0;
  plant = p;
  plantFrozen = false; autoPing = true; echo = false; blkLoose = false; supplyOn = true;
  ambientRate = 0.0; sensorOffset[0] = sensorOffset[1] = 0.0;
  tBlock = tOil = tLoose = plant.ambient; pEff = 0.0;
  run(3);
}
static int finish() {
  printf(failures ? "\n%d checks, %d FAILED\n" : "\n%d checks, all passed\n", checks, failures);
  return failures ? 1 : 0;
}

// ============================================================================
static int groupMain() {
  setup();

  section("boot and sensing");
  send("mode man"); send("duty 1"); run(0.5);
  check(!g_heaterPin && Serial.out.find("no measurement yet") != std::string::npos, "heating refused before the first measurement");
  run(4.5);
  std::string t = telem();
  check(!t.empty(), "telemetry arrives");
  check(fabs(field(t, "oil") - 22.0) < 0.002 && fabs(field(t, "blk") - 22.0) < 0.002, "both channels read the simulated 22.000 C");
  check(fabs(field(t, "rb") - 11242.4) < 1.0, "block resistance matches the beta curve");
  check(t.find("\"mode\":\"off\"") != std::string::npos && field(t, "fault") == 0, "starts off with no fault");
  check(Wire.reg[1] == 0x02 && (Wire.reg[0] & 0x0F) == 0x05, "ADC left at external ref, gain 4, PGA bypassed");
  check(onFraction(5) == 0.0, "heater stays off while idle");
  {
    Serial.out.clear(); run(60);
    check(telemCount() == 60, "exactly one telemetry line per second");
  }
  send("get"); run(0.1);
  t = lastLineWith("\"cfg\"");
  check(t.find("\"fw\":\"0.5.0\"") != std::string::npos && field(t, "link") == 10 && field(t, "wdt") == 0, "cfg reports the version, the link timeout and wdt 0");
  check(field(t, "kp") == 4 && field(t, "ki") == 0.016, "a freshly started board has the gains measured on the stage: kp 4, ki 0.016");
  check(Wire.begins == 1, "the I2C peripheral is started once");
  check(t.find("\"drive\":\"sw\"") != std::string::npos && field(t, "ifull") == 0 && field(t, "mon") == 0 && field(t, "hardmax") == 60,
        "a hand-wired stage reports a switched heater, no current monitor, and the 60 C ceiling");
  check(isNull(telem(), "i") && isNull(telem(), "v") && Wire.monReads == 0, "with no monitor, current and voltage go out as null and nothing is read from its address");
  check(!g_pins.everOutput[5] && !g_pins.everOutput[9] && g_pins.dacWrites == 0, "and the pins rev G uses for its latch and DAC are left alone");

  section("channel swap");
  tOil = 23.0; plantFrozen = true; run(3);
  check(fabs(field(telem(), "oil") - 23.0) < 0.002, "A1 reported as oil by default");
  send("swap 1"); run(3);
  check(fabs(field(telem(), "blk") - 23.0) < 0.002, "after swap 1, A1 reported as block");
  send("swap 0"); reset();

  section("sense wire: reading each sensor against A3");
  {
    tBlock = 24.0; tOil = 23.0; plantFrozen = true; run(3);
    send("get"); run(0.1);
    std::string c = lastLineWith("\"cfg\"");
    check(field(c, "sense") == 0 && c.find("\"swap\":0,\"sense\":0,\"wdt\"") != std::string::npos, "cfg reports sense 0 by default, after swap");
    check(Wire.creg[0] == 0x85 || Wire.creg[0] == 0x95, "sense 0 reads A0 and A1 against the chip's ground (0x85, 0x95)");

    // 1 mV between the sensors' ground and the chip's, as heater current in a shared return makes.
    Wire.groundOffset = 0.001; run(3);
    double shifted = field(telem(), "blk") - 24.0;
    check(fabs(shifted + 0.091) < 0.01, "sense 0: 1 mV between the two grounds reads as about 0.1 C");
    printf("        (block read %+.4f C from true)\n", shifted);

    send("sense 1"); run(3);
    c = lastLineWith("\"cfg\"");
    check(field(c, "sense") == 1, "sense 1 is accepted on a board whose A3 is tied to the sensors' ground, and cfg says so");
    check(Wire.creg[0] == 0x25 || Wire.creg[0] == 0x55, "sense 1 reads A0 - A3 and A1 - A3 (0x25, 0x55)");
    check(Wire.creg[1] == 0x02 && Wire.reg[2] == 0x00 && Wire.reg[3] == 0x00, "after the wire test the ADC is back on the external reference with the current source off");
    run(3);
    double b1 = field(telem(), "blk"), o1 = field(telem(), "oil");
    check(fabs(b1 - 24.0) < 0.0005 && fabs(o1 - 23.0) < 0.0005, "sense 1: the same 1 mV moves neither reading (under 0.0005 C)");
    Wire.groundOffset = 0.010; run(3);
    check(fabs(field(telem(), "blk") - 24.0) < 0.0005 && live() == 0, "sense 1: nor does 10 mV");
    printf("        (block read %+.5f C from true with 10 mV)\n", field(telem(), "blk") - 24.0);

    send("swap 1"); run(3);
    check(fabs(field(telem(), "blk") - 23.0) < 0.0005 && fabs(field(telem(), "oil") - 24.0) < 0.0005
          && field(lastLineWith("\"cfg\""), "sense") == 1, "swap still works in sense 1, and leaves it on");
    send("swap 0"); run(3);

    // Heater current lifting the sensors' ground only while it flows: the case the wire is for.
    Wire.groundOffset = 0.0; heaterGroundMv = 1.0;
    send("mode man"); send("duty 0.5"); Serial.out.clear(); run(20);
    check(neverWrong("blk", 24.0, 0.0005) && neverWrong("oil", 23.0, 0.0005) && trip() == 0,
          "sense 1 while heating: 1 mV that comes and goes with the heater does not show in either reading");
    Serial.out.clear();
    send("sense 0"); run(2);
    check(Serial.out.find("refused: turn the heater off before changing the sense wire setting") != std::string::npos
          && (Wire.creg[0] == 0x25 || Wire.creg[0] == 0x55) && modeIs("man"), "sense is refused while heating, and nothing changes");
    Serial.out.clear(); run(120);
    size_t lines = telemCount();
    check(lines >= 116 && lines <= 120 && countOf("held up") == 0 && trip() == 0 && modeIs("man"),
          "the wire is tested again every 30 s while heating without upsetting the measurement cycle");
    check(fabs(onFraction(60) - 0.5) < 0.01, "and the heater's on-time is still the power asked for");
    send("off"); run(2);
    send("sense 0"); run(2);
    send("mode man"); send("duty 0.5"); Serial.out.clear(); run(20);
    {
      double worst = 0.0;
      size_t pos = 0;
      while ((pos = Serial.out.find("\"blk\":", pos)) != std::string::npos) { worst = fmax(worst, fabs(atof(Serial.out.c_str() + pos + 6) - 24.0)); pos++; }
      check(worst > 0.02 && worst < 0.1, "sense 0 with the same heater current: the block reading is pushed about by it");
      printf("        (worst block error %.4f C)\n", worst);
    }
    send("off"); heaterGroundMv = 0.0; Wire.groundOffset = 0.0; run(2);

    Serial.out.clear(); send("sense 2"); run(1.5);
    check(Serial.out.find("sense needs 0 or 1") != std::string::npos, "sense takes 0 or 1 only");

    // An open sensor still pins its input high and still trips.
    send("sense 1"); run(3);
    send("mode man"); send("duty 0.5"); run(3);
    Wire.open[BLK] = true; run(3);
    check((trip() & FAULT_BLOCK) && modeIs("off") && onFraction(5) == 0.0 && isNull(telem(), "blk"), "sense 1: an open block sensor still trips and turns the heater off");
    Wire.open[BLK] = false; run(2); send("clear"); run(2);
    Wire.shorted[OIL] = true; send("mode man"); run(3);
    check((live() & FAULT_OIL) && !g_heaterPin, "sense 1: a shorted oil sensor is still a fault");
    Wire.shorted[OIL] = false; send("off"); run(2); send("clear"); run(2);

    // The wire comes off while in use: A3 floats. A tenth of a volt below
    // ground makes both sensors read about 8 C cold, and nothing else notices.
    Wire.senseWired = false; Wire.a3Float = -0.1; senseAge = 0; Serial.out.clear(); run(4);
    double cold = field(telem(), "blk");
    check(cold > 15.0 && cold < 17.5 && live() == 0, "a floating A3 gives a believable, wrong reading that no other check catches (24 C read as about 16 C)");
    printf("        (block read %.2f C, fault %d)\n", cold, live());
    run(32);
    c = lastLineWith("\"cfg\"");
    check(Serial.out.find("sense wire lost") != std::string::npos && field(c, "sense") == 0
          && (Wire.creg[0] == 0x85 || Wire.creg[0] == 0x95), "within 30 s the wire test finds it and goes back to reading against the chip's ground");
    run(3);
    check(fabs(field(telem(), "blk") - 24.0) < 0.002 && live() == 0, "and the readings are right again");

    // The builder's hand-wired stage: A3 not connected at all. Wherever it floats, sense 1 is refused.
    const double floats[] = {0.0, 0.15, -0.1, 1.2};
    bool allRefused = true;
    for (double v : floats) {
      Wire.a3Float = v; Serial.out.clear(); send("sense 1"); run(3);
      c = lastLineWith("\"cfg\"");
      if (Serial.out.find("refused: A3 is not tied to the sensor ground") == std::string::npos || !(Wire.creg[0] == 0x85 || Wire.creg[0] == 0x95)) allRefused = false;
      send("get"); run(0.2);
      if (field(lastLineWith("\"cfg\""), "sense") != 0) allRefused = false;
    }
    check(allRefused, "sense 1 is refused when A3 is not wired, wherever the pin happens to float (0, 0.15, -0.1, 1.2 V)");
    run(3);
    check(fabs(field(telem(), "blk") - 24.0) < 0.002 && live() == 0, "and the board carries on reading against the chip's ground");
    // Something else on A3 (a third 10 k sensor on its own divider, say) is not a ground either.
    Wire.senseWired = true; Wire.a3SeriesOhms = 20000.0; Serial.out.clear(); send("sense 1"); run(3);
    check(Serial.out.find("refused: A3 is not tied") != std::string::npos, "nor is it accepted with 20 kohm between A3 and ground");
    Wire.a3SeriesOhms = 1000.0;
    Wire.present = false; Serial.out.clear(); send("sense 1"); run(3);
    check(Serial.out.find("refused: could not test the sense wire") != std::string::npos, "with the ADC not answering, sense 1 is refused because the wire cannot be tested");
    Wire.present = true; run(3); send("clear");
  }
  send("sense 0"); reset();
  send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "sense") == 0, "sense is back to 0 for the tests that follow");

  section("PI hold at 25 C");
  send("sp 25"); send("mode pi");
  run(2400);
  double lo = 1e9, hi = -1e9;
  for (int i = 0; i < 600; i++) { run(1); double b = field(telem(), "blk"); lo = fmin(lo, b); hi = fmax(hi, b); }
  printf("        block over the last 10 min: %.4f .. %.4f C, duty %.3f\n", lo, hi, dutyNow());
  check(lo > 24.95 && hi < 25.05, "block holds within +/-0.05 C of setpoint");
  check(fabs(dutyNow() - 3 * CALC.loss / CALC.pFull) < 0.02, "steady duty matches the plant's loss");
  check(hi - lo < 0.02, "no oscillation");
  check(trip() == 0, "and nothing tripped on the way");

  section("duty clamp");
  reset();
  send("maxduty 0.3"); send("sp 35"); send("mode pi"); run(5);
  double f = onFraction(20);
  printf("        on-fraction with a 10 C error and maxduty 0.3: %.3f\n", f);
  check(fabs(f - 0.3) < 0.005, "output is clamped to maxduty");
  reset();

  section("manual mode");
  send("mode man"); send("duty 0.25"); run(3);
  check(fabs(onFraction(20) - 0.25) < 0.005, "manual 25 % gives 25 % on-time");
  send("duty 1"); run(3);
  check(onFraction(10) == 1.0, "manual 100 % is fully on");
  send("off"); run(0.01);
  check(!g_heaterPin, "off takes effect immediately");
  check(onFraction(5) == 0.0, "and stays off");
  send("duty 0.5"); run(3);
  check(onFraction(5) == 0.0, "duty is ignored outside manual mode");
  reset();

  section("changing mode does not make the output jump");
  // A gentle gain for this group: with the default kp 4 a 1 C error pins the
  // output at full power and the arithmetic being checked would not show.
  send("kp 0.5"); send("ki 0.004");
  plantFrozen = true; tBlock = 24.0;
  send("mode pi"); run(2.5);
  check(fabs(dutyNow() - 0.51) < 0.012, "off -> hold starts from the proportional term alone (kp x error)");
  send("off"); send("mode man"); send("duty 0.2"); run(3);
  send("mode pi"); run(2.5);
  printf("        manual 0.2 -> hold, 1 C below setpoint, kp 0.5: duty %.3f\n", dutyNow());
  check(fabs(dutyNow() - 0.51) < 0.012, "manual -> hold with a 1 C error gives kp x error, not that plus the old duty");
  send("off"); tBlock = 25.0; run(2);
  send("mode man"); send("duty 0.4"); run(3);
  send("mode pi"); run(2.5);
  check(fabs(dutyNow() - 0.4) < 0.002, "manual -> hold at the setpoint keeps the same duty");
  check(fabs(onFraction(20) - 0.4) < 0.005, "and the heater carries on at it");
  send("off"); tBlock = 25.2; run(2);
  send("mode man"); send("duty 0.4"); run(3);
  send("mode pi"); run(1.5);
  check(dutyNow() > 0.28 && dutyNow() < 0.31, "manual -> hold above the setpoint steps down, never up");
  double before = dutyNow();
  send("mode man"); run(2.5);
  check(fabs(dutyNow() - before) < 0.002 && modeIs("man"), "hold -> manual carries the present duty over");
  send("off"); send("kp 4"); tBlock = 24.95; run(2);
  send("mode man"); send("duty 0.3"); run(3);
  send("mode pi"); run(2.5);
  printf("        manual 0.3 -> hold, 0.05 C below setpoint, kp 4: duty %.3f\n", dutyNow());
  check(fabs(dutyNow() - 0.3) < 0.01, "with a stiff gain and a small error the duty still does not move");
  check(trip() == 0, "no fault from any of that");
  reset();

  section("open block sensor while holding");
  send("mode pi"); send("sp 30"); run(10);
  check(onFraction(3) > 0.9, "heater is driving hard before the fault");
  Wire.open[BLK] = true;
  run(2.1);
  check(!g_heaterPin && onFraction(30) == 0.0, "heater off within 2 s of the lead opening, and stays off");
  t = telem();
  check(((int)field(t, "fault") & FAULT_BLOCK) && ((int)field(t, "trip") & FAULT_BLOCK), "block-sensor fault reported and latched");
  check(isNull(t, "blk") && isNull(t, "rb"), "open sensor reports null for temperature and resistance, not a cold number");
  send("mode pi"); run(3);
  check(modeIs("off"), "cannot re-enable while the fault is present");
  Wire.open[BLK] = false; run(3);
  check(field(telem(), "trip") == FAULT_BLOCK && onFraction(5) == 0.0, "stays tripped after the sensor comes back");
  send("mode pi"); run(3);
  check(modeIs("off"), "still refuses until cleared");
  send("clear"); send("mode pi"); run(3);
  check(modeIs("pi"), "runs again after clear");
  reset();

  section("open oil sensor, shorted sensor");
  send("mode man"); send("duty 1"); run(4);
  Wire.open[OIL] = true; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_OIL), "open oil sensor also shuts the heater off");
  reset();
  send("mode man"); send("duty 1"); run(4);
  Wire.shorted[BLK] = true; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_BLOCK), "shorted block sensor shuts the heater off");
  reset();

  section("one bad sample");
  send("mode man"); send("duty 0.5"); run(4);
  Serial.out.clear(); Wire.glitchSamples[BLK] = 1; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_BLOCK), "a single open-circuit sample in a burst shuts the heater off");
  check(countOf("\"blk\":null") == 1, "that cycle's reading is null, not an average with the bad sample in it");
  run(3);
  check(live() == 0 && trip() == FAULT_BLOCK && fabs(field(telem(), "blk") - tBlock) < 0.01, "the next reading is good again but the trip stays");
  reset();

  section("readings out of range without saturating the ADC");
  plantFrozen = true; tBlock = 2.0; run(3);
  t = telem();
  check((live() & FAULT_BLOCK) && trip() == 0, "block at 2 C is a sensor fault (no trip: the heater was off)");
  check(isNull(t, "blk") && isNull(t, "rb") && fabs(field(t, "oil") - 22.0) < 0.002, "and is sent as null; the good channel still reads");
  tBlock = 95.0; run(3);
  t = telem();
  check(live() == (FAULT_BLOCK | FAULT_OVERTEMP) && isNull(t, "blk"), "block at 95 C is a sensor fault and an over-temperature, and is sent as null");
  send("mode man"); run(1.5);
  check(modeIs("off"), "heating refused while that is present");
  tBlock = 22.0; run(3);
  send("mode man"); send("duty 1"); run(3);
  tOil = 3.0; run(2.1);
  t = telem();
  check(!g_heaterPin && (trip() & FAULT_OIL) && isNull(t, "oil") && isNull(t, "ro"), "oil at 3 C while heating trips, and oil / ro go null");
  reset();

  section("over-temperature cutoff");
  send("mode man"); send("duty 1"); run(4);
  plantFrozen = true; tBlock = 40.5; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_OVERTEMP), "block above cutoff trips");
  reset();
  send("mode man"); send("duty 1"); run(4);
  plantFrozen = true; tOil = 40.5; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_OVERTEMP), "oil above cutoff trips too");
  reset();

  section("ADC drops off the bus");
  send("mode man"); send("duty 1"); run(4);
  Wire.present = false; run(2.1);
  check(!g_heaterPin && (trip() & FAULT_ADC), "heater off and ADC fault latched");
  check(isNull(telem(), "blk") && isNull(telem(), "oil"), "no reading is sent as null, not as the last value");
  int resetsBefore = Wire.resets;
  Wire.present = true; run(3);
  check(Wire.resets > resetsBefore && fabs(field(telem(), "blk") - tBlock) < 0.01, "ADC is re-initialised and reads again");
  check(onFraction(5) == 0.0, "heater stays off until cleared");
  reset();

  section("I2C bus that is slow, flaky or stuck");
  Wire.latencyUs = 400; Serial.out.clear(); run(20);
  check(telemCount() == 20 && field(telem(), "fault") == 0 && fabs(field(telem(), "blk") - 22.0) < 0.002, "0.4 ms per transaction (a real 100 kHz bus): still one clean reading a second");
  send("mode man"); send("duty 0.5"); run(3);
  Wire.latencyUs = 3000; run(5);
  check(!g_heaterPin && (trip() & FAULT_ADC), "a bus too slow to finish a burst in its cycle is an ADC fault, not a blind loop");
  reset();
  send("mode man"); send("duty 1"); run(4);
  Wire.failEvery = 2; Wire.failCostMs = 25; run(3);
  check(!g_heaterPin && (trip() & FAULT_ADC), "every second transaction failing: heater off, ADC fault latched");
  check(onFraction(20) == 0.0, "and it stays off while the bus keeps failing");
  Wire.failEvery = 7; run(10);
  check((live() & FAULT_ADC) || fabs(field(telem(), "blk") - tBlock) < 0.01, "one transaction in seven failing: a fault or a correct reading, never a wrong one");
  Wire.failEvery = 0; Wire.failCostMs = 0; run(5);
  check(live() == 0 && (trip() & FAULT_ADC) && fabs(field(telem(), "blk") - tBlock) < 0.01, "reads again once the bus is healthy; the trip stays until cleared");
  reset();
  {
    int beginsBefore = Wire.begins;
    Wire.stuck = true; run(2.5);
    check((live() & FAULT_ADC) && Wire.begins == beginsBefore, "a stuck bus is first just an ADC fault");
    run(4);
    check(Wire.begins == beginsBefore + 1 && Wire.ends >= 1, "after three failed cycles the I2C peripheral is restarted");
    run(2);
    check(live() == 0 && fabs(field(telem(), "blk") - 22.0) < 0.002, "and the ADC reads again without a power cycle");
  }
  reset();

  section("ADC configuration changes behind the firmware's back");
  plantFrozen = true; tBlock = 24.0; tOil = 23.0;
  send("mode man"); send("duty 0.3"); run(4);
  Serial.out.clear();
  for (int i = 0; i < 12; i++) { run(0.9 + 0.037 * i); Wire.reg[1] = 0x00; }  // REG1 back to its reset value: internal reference
  run(2);
  check(neverWrong("blk", 24.0, 0.005) && neverWrong("oil", 23.0, 0.005), "REG1 reverting mid-run never produces a wrong temperature");
  check(trip() == 0 && modeIs("man") && Wire.reg[1] == 0x02, "and the run carries on, with REG1 put back");
  Serial.out.clear();
  for (int i = 0; i < 8; i++) { run(1.3 + 0.11 * i); Wire.powerGlitch(); }      // the whole chip resets, mid-conversion or not
  run(1);
  check(neverWrong("blk", 24.0, 0.005) && neverWrong("oil", 23.0, 0.005), "the chip resetting never produces a wrong temperature either");
  printf("        after 8 chip resets: trip %d (8 = the lost conversion was reported as an ADC fault)\n", trip());
  run(3);
  check(live() == 0 && fabs(field(telem(), "blk") - 24.0) < 0.005 && Wire.reg[1] == 0x02, "and it measures correctly again afterwards");
  reset();

  section("screen stops talking");
  send("mode man"); send("duty 1"); run(4);
  stopPinging();
  check(onFraction(9.5) == 1.0, "keeps heating inside the link timeout");
  run(1.5);
  check(!g_heaterPin && (trip() & FAULT_LINK), "heater off once the link timeout passes");
  reset();
  autoPing = false; run(30);
  check(trip() == 0, "no link fault is raised while the heater is off");
  reset();

  section("things that are not the screen do not keep the heater alive");
  send("mode man"); send("duty 1"); run(4);
  stopPinging(); echo = true; Serial.out.clear();
  check(onFraction(9.5) == 1.0, "board's own output echoed back: still heating inside the timeout");
  run(1.5);
  check(!g_heaterPin && (trip() & FAULT_LINK), "but the echo does not hold the link up");
  run(20);
  check(countOf("\"msg\"") == 0 && telemCount() <= 33, "and the board never answers its own echo");
  reset();
  struct { const char *line; const char *what; } junk[] = {
    {"zzz", "unknown commands"},
    {"{\"t\":1.0,\"oil\":22.0}", "lines of JSON"},
    {"SP 25", "commands in the wrong case"},
    {"pings", "near-misses"},
    {"25", "bare numbers"},
    {"a line that is much too long to be a command, sent over and over by something else on the port", "over-long lines"},
    {"   ", "blank lines"},
  };
  for (auto &j : junk) {
    send("mode man"); send("duty 1"); run(4);
    stopPinging();
    for (int i = 0; i < 8; i++) { run(1.5); send(j.line); }   // 12 s of it, every 1.5 s
    char what[96]; snprintf(what, sizeof what, "%s do not hold the link up", j.what);
    check(!g_heaterPin && (trip() & FAULT_LINK), what);
    reset();
  }
  send("mode man"); send("duty 1"); run(4);
  autoPing = false;
  for (int i = 0; i < 12; i++) { run(5); send("ping"); }
  check(g_heaterPin && trip() == 0, "a ping every 5 s does");
  reset();
  send("mode man"); send("duty 1"); run(4);
  autoPing = false;
  for (int i = 0; i < 12; i++) { run(5); send("sp 999"); }
  check(g_heaterPin && trip() == 0, "so does a known command that is refused: the screen is plainly there");
  reset();
  send("mode man"); send("duty 1"); run(4);
  autoPing = false; Serial.out.clear();
  for (int i = 0; i < 400; i++) { run(0.03); send("{\"msg\":\"refused: line too long\"}"); }
  check(countOf("\"msg\"") == 0, "lines starting with { get no reply at all");
  reset();

  section("link timeout range");
  send("link 0"); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "link") == 10, "link 0 (off) is refused");
  send("link 2"); send("link 3601"); send("link -5"); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "link") == 10, "below 3 s and above 3600 s refused");
  send("link 3600"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "link") == 3600, "3600 s accepted");
  send("link 3"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "link") == 3, "3 s accepted");
  send("mode man"); send("duty 1"); run(3);
  stopPinging();
  check(onFraction(2.8) == 1.0, "with link 3, still heating 2.8 s after the last word from the screen");
  run(0.5);
  check(!g_heaterPin && (tripFault & FAULT_LINK), "and off by 3.3 s");
  run(1);
  check(trip() == FAULT_LINK, "reported in the next telemetry line");
  reset();

  section("a flood of input");
  send("mode man"); send("duty 0.5"); run(4);
  stopPinging(); Serial.out.clear();
  {
    bool capped = true;
    uint32_t t0 = g_ms;
    uint32_t offAt = 0;
    for (int i = 0; i < 14000; i++) {
      while (Serial.in.size() < 4096) push("xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\n");
      size_t n = Serial.in.size();
      step();
      if (n - Serial.in.size() > 128) capped = false;
      if (!offAt && (tripFault & FAULT_LINK)) offAt = g_ms - t0;
    }
    Serial.in.clear();
    check(capped, "at most 128 bytes are taken per pass of the loop");
    printf("        link timeout fired %.1f s into the flood\n", offAt / 1000.0);
    check(!g_heaterPin && offAt > 9900 && offAt < 10200, "the link timeout still fires on time");
    check(telemCount() == 14, "and measurement carries on at one line a second");
  }
  reset();

  section("main loop held up");
  send("mode man"); send("duty 0.5"); run(5.3);
  Serial.out.clear();
  stall(1500); run(5);
  check(trip() == 0 && live() == 0 && modeIs("man"), "a 1.5 s stall with a healthy ADC is not an ADC fault");
  check(telemCount() >= 4 && fabs(field(telem(), "blk") - tBlock) < 0.01, "measurement picks up again straight away");
  {
    bool clean = true;
    for (int i = 0; i < 24; i++) { run(3.07); stall(i % 3 == 0 ? 300 : (i % 3 == 1 ? 700 : 2600)); if (trip() || live()) clean = false; }
    run(3);
    check(clean && trip() == 0 && modeIs("man"), "stalls of 0.3, 0.7 and 2.6 s at every phase of the cycle: no fault");
    check(countOf("loop held up") >= 1, "a burst spoiled by a stall is repeated, and says so");
    check(fabs(onFraction(20) - 0.5) < 0.01, "and the heater is back on its duty afterwards");
  }
  for (int i = 0; i < 20; i++) { run(0.1); stall(600); }
  run(1.2);
  check(!g_heaterPin && (trip() & FAULT_ADC), "but a loop that never lets a burst finish is a fault within a few cycles");
  reset();

  section("block not responding to heat (fault 32)");
  run(130);                                 // idle and steady: the unheated reference is taken
  plantFrozen = true;                       // from here the block reading stays flat, whatever the heater does
  send("sp 25"); send("mode pi");
  check(onFraction(295) > 0.99, "full power for the first 295 s: nothing is judged before 300 s");
  Serial.out.clear(); run(8);
  check(!g_heaterPin && trip() == FAULT_NO_RESPONSE, "a flat block reading at full power trips fault 32 at 300 s");
  check(Serial.out.find("block is not warming") != std::string::npos, "with a message saying what to look at");
  check(live() == 0, "it is a trip only: nothing is 'present' once the heater is off");
  send("mode pi"); run(3);
  check(modeIs("off") && onFraction(20) == 0.0, "latched: no heating until cleared");
  send("clear"); send("mode pi"); run(3);
  check(modeIs("pi"), "clear allows another try");
  reset();
  plantFrozen = true;
  send("mode man"); send("duty 1");
  check(onFraction(240) > 0.99 && trip() == 0, "a 4 minute Manual step at 100 % cannot trip it, even with a flat reading");
  send("off"); run(5); send("mode man"); send("duty 1"); run(240);
  check(trip() == 0 && g_heaterPin, "nor can a second one straight after: the count starts again");
  reset();
  plantFrozen = true;
  send("mode man"); send("duty 0.9"); run(900);
  check(trip() == 0 && modeIs("man"), "Manual below the clamp is not judged at all");
  reset();
  plantFrozen = true;
  send("maxduty 0.3"); send("sp 35"); send("mode pi"); run(900);
  check(trip() == 0 && modeIs("pi"), "a clamp below 50 % is not judged (too little power to expect a clear rise)");
  reset();
  plantFrozen = true;
  send("maxduty 0.6"); send("sp 35"); send("mode pi"); run(310);
  check(!g_heaterPin && trip() == FAULT_NO_RESPONSE, "a 60 % clamp with a flat reading does trip");
  reset();
  supplyOn = false;
  send("sp 25"); send("mode pi"); run(310);
  check(trip() == FAULT_NO_RESPONSE, "heater supply switched off: trips too (the block really is not warming)");
  reset();
  send("sp 30"); send("mode pi"); run(1200);
  printf("        calculated stage, 20 min toward 30 C: block %.2f C, duty %.2f\n", field(telem(), "blk"), dutyNow());
  check(trip() == 0 && modeIs("pi"), "a block that does warm is left alone");
  reset();

  section("oil reading hotter than the block (fault 32)");
  plantFrozen = true; tBlock = 22.0; tOil = 24.5;
  run(200);
  check(trip() == 0, "ignored while the heater is off");
  send("mode man"); send("duty 0.2"); run(55);
  check(trip() == 0 && modeIs("man"), "oil 2.5 C above block while heating: nothing for the first 55 s");
  Serial.out.clear(); run(10);
  check(!g_heaterPin && trip() == FAULT_NO_RESPONSE, "then fault 32");
  check(Serial.out.find("oil reads hotter than the block") != std::string::npos, "with its own message");
  reset();
  plantFrozen = true; tBlock = 22.0; tOil = 23.8;
  send("mode man"); send("duty 0.2"); run(900);
  check(trip() == 0 && modeIs("man"), "oil 1.8 C above block for 15 min: inside the margin, no trip");
  for (int i = 0; i < 6; i++) { tOil = 30.0; run(45); tOil = 23.0; run(15); }
  check(trip() == 0 && modeIs("man"), "45 s excursions (a hand near the bead) do not add up to a trip");
  reset();

  section("measured stage: a healthy block is never tripped");
  reset(MEAS); run(130);
  send("sp 25"); send("mode pi"); run(3600);
  printf("        default gains, +3 C: block %.3f C, duty %.3f after 1 h\n", field(telem(), "blk"), dutyNow());
  check(trip() == 0 && modeIs("pi") && fabs(field(telem(), "blk") - 25.0) < 0.3, "hold at +3 C (86 % duty) with the default gains");
  reset(MEAS); run(130);
  send("kp 4"); send("ki 0.016"); send("sp 25"); send("mode pi"); run(3600);
  printf("        kp 4 / ki 0.016, +3 C: block %.3f C, duty %.3f after 1 h\n", field(telem(), "blk"), dutyNow());
  check(trip() == 0 && modeIs("pi") && fabs(field(telem(), "blk") - 25.0) < 0.05, "the same with the suggested gains");
  reset(MEAS); run(130);
  send("sp 30"); send("mode pi"); run(7200);
  printf("        setpoint out of reach: block %.3f C at duty %.2f after 2 h\n", field(telem(), "blk"), dutyNow());
  check(trip() == 0 && modeIs("pi") && dutyNow() == 1.0, "setpoint out of reach: 2 h at full power, block at its ceiling and creeping");
  send("off"); run(10); send("mode pi"); run(3600);
  check(trip() == 0 && modeIs("pi"), "switched off and on again while hot: another hour at the ceiling");
  ambientRate = -1.0 / 1800.0; run(1800); ambientRate = 0.0; run(600);
  check(trip() == 0 && modeIs("pi"), "room cooling 1 C in half an hour while at the ceiling");
  reset(MEAS); run(130);
  send("mode man"); send("duty 1"); run(120); send("off"); run(60);
  send("mode man"); send("duty 1"); run(3600);
  check(trip() == 0 && modeIs("man"), "a short Manual step, then Manual at 100 % for an hour");
  {
    Plant weak = MEAS; weak.pFull *= 0.5;
    reset(weak); run(130);
    send("sp 30"); send("mode pi"); run(3600);
    bool half = trip() == 0 && modeIs("pi");
    weak = MEAS; weak.pFull *= 0.25;
    reset(weak); run(130);
    send("sp 30"); send("mode pi"); run(3600);
    check(half && trip() == 0 && modeIs("pi"), "supply turned down to a half and to a quarter of the measured power");
  }
  reset(MEAS); run(130);
  send("maxduty 0.6"); send("sp 30"); send("mode pi"); run(3600);
  check(trip() == 0 && modeIs("pi"), "clamp at 60 %, setpoint out of reach");
  {
    Plant lid = MEAS; lid.coupling = 0.95;
    reset(lid); sensorOffset[OIL] = 0.5; run(130);
    send("sp 30"); send("mode pi"); run(3600);
    check(trip() == 0 && modeIs("pi"), "oil nearly as hot as the block (lid on) and reading 0.5 C high");
  }

  section("measured stage: a block sensor that is not in the block is caught");
  reset(MEAS); run(130);
  blkLoose = true;
  send("sp 25"); send("mode pi");
  {
    int s = 0;
    for (; s < 900 && trip() == 0; s++) run(1);
    printf("        never in the block, 0.5 A: tripped after %d s, real block at +%.2f C\n", s, tBlock - plant.ambient);
    check(trip() == FAULT_NO_RESPONSE && s <= 310 && tBlock - plant.ambient < 2.2, "bead never in the block: off within 310 s, real block under +2.2 C");
  }
  reset(MEAS); run(130);
  send("sp 24"); send("mode pi"); run(1800);
  blkLoose = true;
  {
    int s = 0;
    double peak = 0;
    for (; s < 1200 && trip() == 0; s++) { run(1); peak = fmax(peak, tBlock - plant.ambient); }
    printf("        falls out during a +2 C hold: tripped after %d s, real block peaked at +%.2f C\n", s, peak);
    check(trip() == FAULT_NO_RESPONSE && s <= 420, "bead falling out during a hold: off within 7 min");
  }
  for (double power : {4.0, 16.0}) {
    Plant hot = MEAS; hot.pFull *= power;
    reset(hot); run(130);
    blkLoose = true;
    send("sp 25"); send("mode pi");
    int s = 0;
    for (; s < 900 && trip() == 0; s++) run(1);
    printf("        never in the block, %.0fx the power (+%.0f C ceiling): tripped after %d s, real block at +%.1f C\n",
           power, 3.5 * power, s, tBlock - plant.ambient);
    char what[96]; snprintf(what, sizeof what, "supply turned up %.0fx: caught by the oil check well before 300 s", power);
    check(trip() == FAULT_NO_RESPONSE && s < 250 && Serial.out.find("oil reads hotter") != std::string::npos, what);
    Serial.out.clear();
  }
  reset();

  section("wiring diagnostics");
  send("diag"); run(3);
  t = lastLineWith("\"diag\"");
  printf("        %s\n", t.c_str());
  check(field(t, "ok") == 1 && fabs(field(t, "a0_v") - 0.3335) < 0.002 && fabs(field(t, "a1_v") - 0.3335) < 0.002, "A0 and A1 voltages measured against the internal reference");
  check(fabs(field(t, "vref_v") - 3.3) < 0.005 && fabs(field(t, "avdd_v") - 3.3) < 0.005, "external reference and supply measured");
  check(Wire.reg[1] == 0x02 && field(telem(), "fault") == 0 && fabs(field(telem(), "blk") - 22.0) < 0.002, "normal ratiometric sensing resumes afterwards");
  Wire.open[0] = true; send("diag"); run(3);
  check(field(lastLineWith("\"diag\""), "a0_v") > 2.04, "an open NTC shows up as an input pinned high");
  Wire.open[0] = false; Wire.excitation = 0.0; run(3);
  check(((int)field(telem(), "fault") & 3) == 3, "a dead reference faults both sensors");
  send("diag"); run(3);
  check(field(lastLineWith("\"diag\""), "vref_v") < 0.01, "and diag shows the reference at 0 V");
  Wire.excitation = 3.3;
  t = lastLineWith("\"diag\"");
  Wire.refFloating = true; run(3);
  check(((int)field(telem(), "fault") & 3) == 3, "a floating Ref+ pin faults both sensors");
  send("diag"); run(3);
  t = lastLineWith("\"diag\"");
  check(field(t, "vref_v") < 0.05 && field(t, "vref_push_v") > 1.0 && fabs(field(t, "a0_v") - 0.3335) < 0.002, "diag tells a floating Ref+ apart: it moves when pushed");
  Wire.refFloating = false; run(3);
  check(Wire.reg[2] == 0 && Wire.reg[3] == 0 && field(telem(), "fault") == 0, "test current is switched off again afterwards");
  send("diag"); run(3);
  t = lastLineWith("\"diag\"");
  check(fabs(field(t, "vref_push_v") - field(t, "vref_v")) < 0.01, "a properly wired Ref+ does not move when pushed");
  reset();
  send("mode man"); send("duty 0.5"); run(3); Serial.out.clear();
  send("diag"); run(3);
  check(lastLineWith("\"diag\"").empty() && onFraction(10) > 0.45, "diag is refused while heating, and heating is undisturbed");
  reset();

  section("register probe");
  send("probe 91 00 00 00"); run(3);   // A1 vs AVSS, gain 1, internal reference
  check(fabs(field(lastLineWith("\"probe\""), "code") / 8388608.0 * 2.048 - 0.3335) < 0.002, "probe returns the raw code for the requested setup");
  check(Wire.reg[1] == 0x02 && field(telem(), "fault") == 0, "normal sensing resumes after a probe");
  Serial.out.clear(); send("probe 81 00 00 00"); send("probe D1 00 00 00"); run(3);
  check(countOf("\"probe\"") == 2 && fabs(field(lastLineWith("\"probe\":2"), "code") / 8388608.0 * 2.048 * 4 - 3.3) < 0.005, "queued probes run in order, one answer each");
  Serial.out.clear(); send("probe 91 00"); send("probe 91 00 00 zz"); send("probe 91 00 00 00 00"); run(3);
  check(lastLineWith("\"probe\"").empty(), "malformed probes refused");
  reset();

  section("diag, probe and dfu only with the heater off");
  for (const char *m : {"mode pi", "mode man"}) {
    send("sp 30"); send(m); send("duty 0.5"); run(3); Serial.out.clear();
    send("diag"); send("probe 91 00 00 00"); send("dfu"); run(3);
    char what[96]; snprintf(what, sizeof what, "all three refused in '%s', and nothing ran", m);
    check(countOf("refused: turn the heater off first") == 3 && countOf("\"diag\"") == 0 && countOf("\"probe\"") == 0
          && countOf("entering bootloader") == 0 && !modeIs("off"), what);
    reset();
  }
  Serial.out.clear(); send("dfu"); run(0.2);
  check(countOf("entering bootloader") == 1, "dfu is accepted with the heater off");
  reset();

  section("command validation");
  send("sp 39.5"); run(1.5);
  check(field(telem(), "sp") == 25.0, "setpoint above cutoff - 1 C refused");
  send("sp nan"); send("sp 1e999"); send("sp"); send("sp 26x"); run(1.5);
  check(field(telem(), "sp") == 25.0, "malformed setpoints refused");
  send("tmax 99"); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "tmax") == 40.0, "cutoff above the hard ceiling refused");
  send("sp 38"); send("tmax 30"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "sp") == 29.0, "lowering the cutoff pulls the setpoint down with it");
  send("mode man"); send("duty 1.5"); run(3);
  check(onFraction(5) == 0.0, "duty above 1 refused");
  send("off");
  Serial.out.clear();
  send("this line is far too long to be a command and must be thrown away whole, not run as its tail: mode man");
  run(3);
  check(modeIs("off") && countOf("line too long") == 1, "over-long line discarded, with one reply");
  Serial.out.clear();
  send("{\"this\":\"is far too long as well, but it starts with a brace so it is the board's own output\",\"mode\":\"man\"}");
  send("bogus"); run(1.5);
  check(countOf("line too long") == 0 && countOf("unknown command") == 1, "an over-long line starting with { gets no reply; an unknown command gets one");

  printf("worst gap between watchdog reloads: %u ms\n", IWatchdog.worstGap);
  check(IWatchdog.worstGap < 500, "main loop never stalls for long (watchdog is 4 s)");
  return finish();
}

// ---- a sensor already open when the board starts ---------------------------
static int groupBootFault() {
  Wire.open[BLK] = true;
  setup();
  section("block sensor open at boot");
  onMs = totalMs = 0;
  send("mode man"); send("duty 1"); run(3);
  send("mode pi"); run(3);
  send("mode man"); send("duty 1"); run(3);
  std::string t = telem();
  check(onMs == 0, "the heater never comes on, whatever is asked");
  check(modeIs("off") && live() == FAULT_BLOCK && trip() == 0 && isNull(t, "blk"), "fault shown as present (not as a trip: nothing was running), reading null");
  check(countOf("no measurement yet") == 1 && countOf("fault active") == 2, "each request is refused with the reason");
  Wire.open[BLK] = false; run(3);
  send("mode man"); send("duty 0.5"); run(3);
  check(modeIs("man") && fabs(onFraction(10) - 0.5) < 0.01, "once the sensor is connected it runs, with nothing to clear");
  return finish();
}

static int groupBootNoAdc() {
  Wire.present = false;
  setup();
  section("no ADC on the bus at boot");
  onMs = totalMs = 0;
  send("mode man"); send("duty 1"); run(5);
  send("mode man"); send("duty 1"); run(3);
  check(onMs == 0 && modeIs("off") && live() == FAULT_ADC, "heater stays off, ADC fault shown");
  check(telemCount() >= 7 && isNull(telem(), "blk") && isNull(telem(), "oil"), "telemetry still arrives, readings null");
  check(IWatchdog.worstGap < 500, "and the loop keeps turning");
  Wire.present = true; run(4);
  send("mode man"); send("duty 0.5"); run(3);
  check(live() == 0 && modeIs("man") && fabs(field(telem(), "blk") - tBlock) < 0.01, "plugging the ADC in brings it up without a restart");
  return finish();
}

// ---- restarted by the watchdog ---------------------------------------------
static int groupWdt() {
  IWatchdog.wasReset = true;
  setup();
  section("restart by the watchdog is reported");
  run(3);
  check(modeIs("off") && !g_heaterPin, "comes up with the heater off");
  send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "wdt") == 1, "cfg carries wdt 1");
  run(30); Serial.out.clear(); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "wdt") == 1, "and keeps carrying it, however late the screen connects");
  send("clear"); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "wdt") == 0, "until clear");

  section("heating straight after boot with a dead block reading");
  // No unheated reference has been taken yet (that needs a minute of idle), so
  // the reading at the moment heating starts is used.
  plantFrozen = true;
  send("sp 25"); send("mode pi");
  check(onFraction(295) > 0.99, "full power for 295 s");
  run(8);
  check(!g_heaterPin && trip() == FAULT_NO_RESPONSE, "then fault 32");
  return finish();
}

// ---- millis() rolling over --------------------------------------------------
static int groupWrap() {
  g_ms = 0xFFFFFFFFu - 40000u;
  nextPingMs = g_ms + 2000;
  setup();
  section("millis() rolls over at 49.7 days");
  run(5);
  send("mode man"); send("duty 0.25"); run(3);
  Serial.out.clear();
  double f = onFraction(24);                 // to 8 s before the roll-over
  stopPinging();
  f = (f * 24 + onFraction(9) * 9) / 33;     // across it
  check(g_ms < 100000u, "the clock has wrapped");
  check(fabs(f - 0.25) < 0.01, "heater duty is unaffected across the wrap");
  check(telemCount() == 33 && trip() == 0 && live() == 0, "one telemetry line a second, no fault");
  check(countOf("loop held up") == 0, "and it is not mistaken for a stall");
  check(g_heaterPin || dutyNow() == 0.25, "still running 9 s after the last word from the screen");
  run(1.5);
  check(!g_heaterPin && tripFault == FAULT_LINK, "a link timeout that spans the wrap still fires on time");
  autoPing = true; nextPingMs = g_ms;
  send("clear"); send("sp 25"); send("mode pi"); run(600);
  check(trip() == 0 && modeIs("pi") && field(telem(), "blk") > 24.5, "and control carries on afterwards");
  return finish();
}

// ---- random sessions on a healthy stage: nothing may trip -------------------
static int groupSweep(unsigned seed) {
  std::mt19937 gen(seed);
  auto U = [&](double a, double b) { return a + (b - a) * (gen() / 4294967296.0); };
  Plant p;
  double tau = U(350, 450), ceiling = 3.5 * U(0.5, 2.0);   // supply from 0.35 A to 0.7 A
  p.ambient = U(19, 26);
  p.heatCap = 34.0;
  p.loss = p.heatCap / tau;
  p.pFull = ceiling * p.loss;
  p.coupling = U(0.35, 0.9);
  p.oilTau = U(10, 40);
  p.lag = U(5, 15);
  plant = p;
  tBlock = tOil = tLoose = p.ambient;
  sensorOffset[BLK] = U(-0.25, 0.25);
  sensorOffset[OIL] = U(-0.25, 0.25);
  bool stiff = U(0, 1) < 0.5;
  advancePlant(0);
  setup();
  run(U(2, 200));
  send(stiff ? "kp 4" : "kp 0.5"); send(stiff ? "ki 0.016" : "ki 0.004");
  printf("seed %u: tau %.0f s, +%.2f C at full power, coupling %.2f, kp %s\n", seed, tau, ceiling, p.coupling, stiff ? "4" : "0.5");
  bool clean = true;
  double hours = 0;
  for (int a = 0; a < 14 && clean; a++) {
    char cmd[48], what[96];
    ambientRate = (plant.ambient > 27.5 ? -1 : plant.ambient < 18.5 ? 1 : U(-1, 1)) * 0.5 / 3600.0;  // up to 0.5 C/h either way
    double kind = U(0, 1);
    double secs = U(20, 1500);
    if (kind < 0.45) {
      double sp = fmin(39.0, plant.ambient + U(-1.0, 8.0));   // often out of reach
      if (U(0, 1) < 0.25) { snprintf(cmd, sizeof cmd, "maxduty %.2f", U(0.5, 1.0)); send(cmd); }
      snprintf(cmd, sizeof cmd, "sp %.2f", sp); send(cmd); send("mode pi");
      snprintf(what, sizeof what, "hold %.2f C for %.0f s", sp, secs);
    } else if (kind < 0.8) {
      double d = U(0, 1) < 0.5 ? 1.0 : U(0, 1);
      send("mode man"); snprintf(cmd, sizeof cmd, "duty %.2f", d); send(cmd);
      snprintf(what, sizeof what, "manual %.2f for %.0f s", d, secs);
    } else {
      send("off"); send("maxduty 1");
      snprintf(what, sizeof what, "off for %.0f s", secs);
    }
    run(secs);
    hours += secs / 3600.0;
    if (trip() != 0 || live() != 0) {
      clean = false;
      printf("  TRIPPED during action %d (%s): %s\n", a, what, telem().c_str());
    }
  }
  char what[96]; snprintf(what, sizeof what, "seed %u: %.1f h of random use, nothing tripped", seed, hours);
  check(clean, what);
  return finish();
}


// ============================================================================
// A carrier up to rev F: the heater is switched as before, and the INA226 beside
// it is read while the MOSFET is on.
static int groupRevF() {
  Wire.monPresent = true;
  setup();
  run(4);
  section("carrier rev C to F: the current monitor");
  send("get"); run(1.5);
  std::string c = lastLineWith("\"cfg\"");
  check(c.find("\"drive\":\"sw\"") != std::string::npos && field(c, "mon") == 1 && field(c, "ifull") == 0 && field(c, "hardmax") == 60, "cfg reports a switched heater with a current monitor");
  check(Wire.monConfig == 0x4527, "the monitor is set to 16 averages of 1.1 ms conversions, continuous");
  check(isNull(telem(), "i") && isNull(telem(), "v"), "heater off: no current or voltage to report");
  send("mode man"); send("duty 0.5"); run(5);
  std::string t = telem();
  check(fabs(field(t, "i") - 0.5) < 0.001 && fabs(field(t, "v") - 0.70) < 0.002, "at 50 % it reports the current and voltage as they are while the MOSFET is on (0.5 A, 0.70 V), not their average");
  int before = Wire.monReads; run(10);
  check(Wire.monReads - before == 20, "two registers read per second, no more");
  send("duty 0.05"); run(5);
  check(isNull(telem(), "i") && isNull(telem(), "v") && fabs(dutyNow() - 0.05) < 1e-6, "on for 50 ms a second is too short to read it: null, not a wrong number");
  send("duty 1"); run(5);
  check(fabs(field(telem(), "i") - 0.5) < 0.001, "at 100 % it is read too");
  supplyOn = false; run(3);
  check(fabs(field(telem(), "i")) < 0.001, "with the supply switched off it reads zero");
  supplyOn = true; send("off"); run(3);
  check(isNull(telem(), "i") && !g_heaterPin, "and nothing once the heater is off");
  Wire.monPresent = false; send("mode man"); send("duty 1"); run(4);
  check(isNull(telem(), "i") && trip() == 0 && modeIs("man"), "a monitor that stops answering costs the reading, not the heating");
  send("off"); run(1);
  return finish();
}

// ============================================================================
// Carrier rev G. The board model is at the top of this file; the stage is the one
// measured on 19 December (full power at 0.5 A lifts the block 5.5 C, 590 s).
static const Plant STAGE = {22.0, 34.0, 34.0 / 590.0, 0.0, 0.68, 17.0, 10.0};
static void resetG() {
  send("off"); send("clear"); send("link 10"); send("maxduty 1"); send("tmax 37"); send("sp 25"); send("kp 4"); send("ki 0.016");
  Wire.open[0] = Wire.open[1] = Wire.shorted[0] = Wire.shorted[1] = false;
  passShorted = buckShorted = false; heaterOhms = 1.40; leakAmps = 0.0; adapterOhms = 0.0;
  plant = STAGE; plantFrozen = false; autoPing = true; blkLoose = false; supplyOn = true;
  tBlock = tOil = tLoose = plant.ambient; pEff = 0.0;
  run(3);
}
static int groupRevG() {
  revG = true;
  Wire.monPresent = true;
  plant = STAGE;
  setup();
  section("carrier rev G: what it is at start-up");
  check(!g_heaterPin && dacVolts == 0.0 && !latch && heaterAmps == 0.0, "the heater supply is disabled, the DAC at zero and the board's latch tripped, as it powers up");
  check(g_pins.analogWriteBits == 12 && g_pins.analogReadBits == 12, "the DAC and the ADC pin are both used at 12 bits");
  check(!g_pins.everOutput[A4] && !g_pins.everOutput[A5], "pins A4 and A5, which are lights on rev H, are left alone on rev G");
  run(4);
  send("get"); run(0.1);
  std::string c = lastLineWith("\"cfg\"");
  check(c.find("\"drive\":\"dc\"") != std::string::npos && fabs(field(c, "ifull") - 0.78) < 1e-9 && field(c, "mon") == 1, "cfg reports a steady-current heater, 0.78 A at full power, with a monitor");
  check(field(c, "hardmax") == 37 && field(c, "tmax") == 37, "the cutoff starts at 37 C and may not be set higher: the board's own trip is just above");
  check(trip() == 0 && live() == 0 && isNull(telem(), "i"), "a tripped latch with the heater off is the resting state, not a fault");
  send("tmax 40"); send("sp 36.5"); run(0.3);
  check(countOf("cutoff outside the allowed range") == 1 && countOf("setpoint must be 0 .. cutoff - 1 C") == 1, "a cutoff of 40 C and a setpoint of 36.5 C are refused");
  send("sp 36"); run(0.2); send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "sp") == 36, "36 C is the highest setpoint");
  resetG();

  section("carrier rev G: power sets a steady current");
  send("mode man"); send("duty 1"); run(3);
  check(latch && g_heaterPin, "turning the heater on sets the latch and enables the supply");
  check(!earlyDac, "the supply is enabled with the DAC at zero, and no current is asked for in its first 20 ms");
  check(fabs(heaterAmps - 0.78) < 0.004, "100 % is 0.78 A");
  std::string t = telem();
  check(fabs(field(t, "i") - heaterAmps) < 0.001 && fabs(field(t, "v") - heaterAmps * 1.40) < 0.012, "the reading reports that current, and the voltage across the heater and its leads (1.40 ohm of them)");
  send("duty 0.25"); run(3);
  check(fabs(heaterAmps - 0.39) < 0.003, "25 % is half the current, so a quarter of the heat");
  send("duty 0.01"); run(3);
  check(fabs(heaterAmps - 0.078) < 0.002, "1 % is a tenth of the current");
  {
    int w = g_pins.dacWrites; run(60);
    check(g_pins.dacWrites == w, "a steady power leaves the DAC alone");
  }
  send("duty 0"); run(3);
  check(heaterAmps == 0.0 && g_heaterPin && dacVolts == 0.0 && modeIs("man"), "0 % is no current at all, with the supply still enabled");
  send("maxduty 0.25"); send("duty 1"); run(3);
  check(fabs(heaterAmps - 0.39) < 0.003 && fabs(dutyNow() - 0.25) < 1e-6, "the power limit holds here as on any board");
  send("off"); run(0.01);
  check(heaterAmps == 0.0 && dacVolts == 0.0 && !g_heaterPin, "off: current zero and supply disabled at once");
  run(2);
  check(isNull(telem(), "i") && isNull(telem(), "v"), "and no current or voltage reported");
  resetG();

  section("carrier rev G: holding a temperature");
  {
    send("sp 30"); send("mode pi");
    double peak = 0, mostAmps = 0;
    for (int i = 0; i < 2400; i++) { run(1); peak = fmax(peak, tBlock); mostAmps = fmax(mostAmps, heaterAmps); }
    double sum = 0, worst = 0;
    for (int i = 0; i < 300; i++) { run(1); sum += tBlock; worst = fmax(worst, fabs(tBlock - 30.0)); }
    printf("        (peak %.3f C, mean of the last 5 min %.4f C, worst %.4f C, most current %.3f A)\n", peak, sum / 300, worst, mostAmps);
    check(fabs(sum / 300 - 30.0) < 0.01 && worst < 0.03, "the block is brought from 22 to 30 C and held within 0.03 C");
    check(peak < 30.1 && trip() == 0 && latch, "without going more than 0.1 C over, and nothing trips");
    check(mostAmps < 0.79, "never asking for more than 0.78 A");
  }
  resetG();

  section("carrier rev G: the board's own cutoff");
  send("mode man"); send("duty 0.5"); run(5);
  passShorted = true; step(); step();
  check(!latch && heaterAmps == 0.0, "pass transistor fails fully on: the board's latch cuts the supply by itself");
  run(1.5);
  check(trip() == 64 && modeIs("off") && countOf("the board's own cutoff turned the heater off") == 1, "the firmware reports it as fault 64, turns everything off and says what it may have been");
  check(!g_heaterPin && dacVolts == 0.0, "with the supply disabled and the DAC at zero");
  send("mode man"); run(0.3);
  check(modeIs("off") && countOf("fault active") >= 1, "it stays off until cleared");
  send("clear"); send("mode man"); send("duty 0.2"); run(2.5);
  check(trip() == 64 && modeIs("off") && countOf("the board's own cutoff turned the heater off") == 2, "cleared and tried again with the fault still there: cut again, reported again");
  resetG();

  buckShorted = true; run(2);
  Serial.out.clear();
  send("mode man"); send("duty 1"); run(2);
  check(countOf("refused: the board's own cutoff will not reset") == 1 && modeIs("off") && !g_heaterPin && heaterAmps == 0.0, "a failed step-down (5 V on the heater rail): the latch will not set, heating is refused, and no current flows");
  resetG();

  send("sp 36"); send("mode pi"); run(5);
  plantFrozen = true; tBlock = 38.5; Wire.tempC[BLK] = 38.5; step();
  check(!latch && heaterAmps == 0.0, "the block over its limit: the latch cuts the supply within a millisecond, without waiting for the firmware");
  run(2.5);
  check((trip() & 64) && (live() & 4) && modeIs("off"), "and the firmware reports the cutoff, with over-temperature showing as present");
  resetG();

  section("carrier rev G: the heater not taking the current it was asked to");
  send("mode man"); send("duty 0.25"); run(5);
  heaterOhms = 1e6; run(1.5);
  check(trip() == 0 && modeIs("man"), "heater unplugged: a second or two of no current is not yet a fault");
  run(3);
  check(trip() == 128 && modeIs("off") && !g_heaterPin && countOf("no heater current: check the heater's leads") == 1,
        "after three, it is: off, fault 128, and it says to check the leads");
  check(countOf("heater supply") == 0, "it does not blame the adapter: the rail was there");
  resetG();
  send("mode man"); send("duty 0.25"); run(5);
  heaterOhms = 0.05; run(4.5);
  check(trip() == 128 && modeIs("off") && countOf("the heater reads as a short circuit: check its leads") == 1, "heater's leads shorted together (the current is held, with no voltage across it): off, fault 128");
  resetG();
  send("mode man"); send("duty 0.07"); run(5);
  leakAmps = 0.3; run(4.5);
  check(trip() == 128 && modeIs("off") && countOf("more heater current than was asked for") == 1, "0.5 A flowing when 0.2 A was asked for: off, fault 128");
  resetG();
  send("mode man"); send("duty 0.01"); run(5);
  heaterOhms = 1e6; run(20);
  check(trip() == 0 && modeIs("man"), "under 0.1 A asked for, nothing is judged");
  heaterOhms = 1.40; send("off"); run(2);
  for (double ohms : {1.07, 1.4, 1.9, 2.6}) {
    resetG(); heaterOhms = ohms;
    bool clean = true;
    for (double d : {0.02, 0.1, 0.25, 0.5, 1.0, 0.3, 0.0, 1.0}) { char cmd[32]; snprintf(cmd, sizeof cmd, "duty %.2f", d); send("mode man"); send(cmd); run(8); clean = clean && trip() == 0; }
    char what[120]; snprintf(what, sizeof what, "a sound heater of %.2f ohm with its leads, stepped through powers from 0 to 100 %%, never trips it", ohms);
    check(clean, what);
    send("off"); run(1);
  }
  resetG();

  section("carrier rev G: the adapter");
  // The firmware enables the supply, but only an adapter makes a rail. The current loop on the board winds up
  // if it is asked for current with no rail, and then overshoots past the board's trip when the rail arrives.
  everWound = false; Serial.out.clear();
  supplyOn = false; send("mode man"); send("duty 1"); run(2);
  check(g_heaterPin && latch && dacVolts == 0.0 && trip() == 0, "adapter not plugged in: the supply is enabled, and no current is asked of a rail that isn't there");
  run(4);
  check(trip() == 128 && modeIs("off") && !g_heaterPin && countOf("no steady heater supply: check that the adapter is plugged in, and that it can give 1 A") == 1,
        "within six seconds it is fault 128, and it says to check the adapter");
  check(!everWound && countOf("no heater current") == 0, "the loop was never wound up, and the heater's leads are not blamed");
  resetG();
  everWound = false;
  supplyOn = false; send("mode man"); send("duty 0.01"); run(6);
  check(trip() == 128 && modeIs("off") && !everWound, "the same at 1 % power, where the heater's own current is too small to judge");
  resetG();
  everWound = false; Serial.out.clear();
  supplyOn = false; send("mode man"); send("duty 1"); run(1.6);
  supplyOn = true;
  { uint32_t t0 = g_ms; while (heaterAmps < 0.7 && g_ms - t0 < 1000) step();
    check(g_ms - t0 >= 20 && g_ms - t0 <= 250 && fabs(heaterAmps - 0.78) < 0.004, "adapter plugged in a second and a half late: the current comes up within a quarter of a second of the rail"); }
  run(3);
  check(latch && trip() == 0 && modeIs("man") && !everWound && fabs(heaterAmps - 0.78) < 0.004, "with no overshoot for the board's trip to catch, and nothing to clear");
  resetG();
  for (double d : {1.0, 0.25, 0.02}) {
    everWound = false; Serial.out.clear();
    char cmd[32]; snprintf(cmd, sizeof cmd, "duty %.2f", d);
    send("mode man"); send(cmd); run(5);
    double before = heaterAmps;
    supplyOn = false; run(0.2);
    bool zeroed = dacVolts == 0.0;
    run(1.8); supplyOn = true; run(3);
    char what[160]; snprintf(what, sizeof what, "adapter pulled out for two seconds at %.0f %% power: the DAC goes to zero within 0.2 s, and the current comes back by itself with nothing tripped", 100 * d);
    check(zeroed && latch && trip() == 0 && modeIs("man") && before > 0.05 && fabs(heaterAmps - before) < 0.004, what);
    resetG();
  }
  everWound = false; Serial.out.clear();
  send("sp 30"); send("mode pi"); run(30);
  supplyOn = false; run(5);
  check(trip() == 128 && modeIs("off") && countOf("no steady heater supply: check that the adapter is plugged in, and that it can give 1 A") == 1, "adapter pulled out during a hold and left out: fault 128 within five seconds, naming the adapter");
  resetG();
  // An adapter too weak for the heater. Its voltage is fine until current is drawn, so the rail comes back
  // each time the firmware stops asking, and goes again as soon as it asks.
  Serial.out.clear();
  adapterOhms = 1.0; send("mode man"); send("duty 1"); run(6);
  check(trip() == 128 && modeIs("off") && countOf("no steady heater supply: check that the adapter is plugged in, and that it can give 1 A") == 1,
        "an adapter that sags to 1.1 V under the heater's load: fault 128 within six seconds, not a heater flickering on and off for ever");
  resetG();
  adapterOhms = 1.0; send("mode man"); send("duty 0.04"); run(8);
  check(trip() == 0 && modeIs("man") && fabs(heaterAmps - 0.156) < 0.003, "the same adapter at a current it can supply is left alone");
  resetG();
  // Turned on a few hundredths of a second before each second's check, and off again after it: the supply is
  // never enabled long enough for the monitor to have seen it, and that is not a missing adapter.
  Serial.out.clear();
  for (int i = 0; i < 6; i++) {
    size_t n = telemCount(); while (telemCount() == n) step();
    send("off"); run(0.96); send("mode man"); send("duty 1");
  }
  run(0.5);
  check(trip() == 0 && countOf("heater supply") == 0, "a supply enabled only a moment before each of six checks in a row is not taken for a missing one");
  resetG();
  everWound = false;
  for (double ohms : {1.07, 1.4, 1.9}) {
    heaterOhms = ohms;
    for (int i = 0; i < 12; i++) { send("mode man"); send("duty 1"); run(0.3 + 0.137 * i); send("off"); run(0.05 + 0.211 * i); }
  }
  check(trip() == 0 && !everWound && !earlyDac, "turned on and off at every interval from a twentieth of a second up, with a sound adapter and heater, the loop is never asked for what the rail cannot give");
  resetG();
  // A monitor that stops answering cannot say whether the rail is up. The firmware then does what a board
  // without one does, and goes by the time since it enabled the supply.
  send("mode man"); send("duty 0.25"); run(5);
  Wire.monPresent = false; run(3);
  check(modeIs("man") && trip() == 0 && fabs(heaterAmps - 0.39) < 0.003 && isNull(telem(), "i"), "the monitor stops answering during a run: the heating goes on, and only the reading is lost");
  send("off"); run(1); send("mode man"); send("duty 0.25"); run(3);
  check(modeIs("man") && trip() == 0 && fabs(heaterAmps - 0.39) < 0.003, "and the heater can still be turned on without it");
  Wire.monPresent = true;
  resetG();

  section("carrier rev G: which terminal the block sensor is on");
  Serial.out.clear();
  send("swap 1"); run(0.3); send("get"); run(0.2);
  check(countOf("refused: on this board the block sensor must be on NTC BLOCK, which its over-temperature trip watches") == 1 && field(lastLineWith("\"cfg\""), "swap") == 0,
        "swap 1 is refused: the board's own trip watches the NTC BLOCK terminal, and nothing the firmware does can move it");
  Serial.out.clear();
  send("swap 0"); run(0.3);
  check(countOf("refused") == 0 && field(lastLineWith("\"cfg\""), "swap") == 0, "swap 0 is accepted as on any board");
  resetG();

  section("carrier rev G: the firmware's own trips, while holding");
  send("sp 30"); send("mode pi"); run(20);
  Wire.open[OIL] = true; run(2.5);
  check(trip() == 1 && modeIs("off") && heaterAmps == 0.0 && !g_heaterPin, "oil sensor opens during a hold: off, fault 1");
  resetG();
  send("sp 30"); send("mode pi"); run(20);
  stopPinging(); run(12);
  check(trip() == 16 && modeIs("off") && heaterAmps == 0.0 && dacVolts == 0.0 && !g_heaterPin, "the screen goes quiet during a hold: off within the link timeout, fault 16");
  resetG();
  send("mode man"); send("duty 1"); run(5);
  plantFrozen = true; run(300);
  check(trip() == 32 && modeIs("off") && heaterAmps == 0.0, "full power for 300 s with a block reading that never moves: off, fault 32");
  resetG();
  send("sp 30"); send("mode pi"); run(20);
  Wire.present = false; run(3);
  check((trip() & 8) && modeIs("off") && heaterAmps == 0.0, "the ADC stops answering during a hold: off, fault 8");
  Wire.present = true;
  resetG();
  check(!earlyDac, "in all of the above the DAC was never above zero with the supply disabled, in its first 20 ms, or while the latch was being reset");
  // As the firmware is arranged, power is only taken up at the next one-second tick, so the supply has always
  // been up for a good while before the DAC moves. The hold in setHeater does not rely on that: asked for full
  // power in the same instant as the enable, it still waits.
  setHeater(true, 1.0);
  check(g_heaterPin && dacVolts == 0.0, "asked to enable the supply and give full power at once, the DAC stays at zero");
  g_ms += 19; setHeater(true, 1.0);
  check(dacVolts == 0.0, "and is still at zero 19 ms later");
  g_ms += 2; setHeater(true, 1.0);
  check(dacVolts == 0.0, "and after 20 ms, until the monitor has seen the rail");
  { uint32_t t0 = g_ms;
    while (dacVolts == 0.0 && g_ms - t0 < 500) { g_ms += 1; advancePlant(1); serviceRail(g_ms); setHeater(true, 1.0); }
    check(dacVolts > 3.0 && g_ms - t0 <= 100, "which it has within a tenth of a second, and the power is taken up"); }
  setHeater(false);
  check(dacVolts == 0.0 && !g_heaterPin && !earlyDac, "off again: DAC to zero, supply disabled");
  return finish();
}

// Carrier rev G with a current monitor that does not answer when the board starts.
static int groupRevH() {
  revG = true; revH = true;
  Wire.monPresent = true;
  plant = STAGE;
  setup();
  section("carrier rev H: the lights");
  check(g_pins.everOutput[A4] && g_pins.everOutput[A5] && !linkLight && !faultLight, "both lights are driven, and dark as it starts");
  autoPing = false; run(3);
  check(!linkLight, "LINK stays dark until the screen says something");
  send("ping"); run(0.5);
  check(linkLight, "LINK lights at the first command");
  run(12);
  check(!linkLight, "and goes dark once the screen has been silent for the link timeout (10 s)");
  autoPing = true; nextPingMs = g_ms; run(1);
  check(linkLight && !faultLight, "it lights again when the screen is back; FAULT is dark with nothing wrong");
  // A fault that is present but has turned nothing off: the block sensor unplugged with the heater off.
  Wire.open[BLK] = true; run(3);
  int before = faultLightChanges; run(2);
  check(trip() == 0 && faultLightChanges - before >= 6, "block sensor unplugged with the heater off: FAULT flashes");
  Wire.open[BLK] = false; run(3);
  before = faultLightChanges; run(2);
  check(!faultLight && faultLightChanges == before, "plugged back in: FAULT goes dark by itself");
  // One that turns the heater off stays lit until it is cleared.
  send("mode man"); send("duty 0.2"); run(3);
  Wire.open[OIL] = true; run(4);
  before = faultLightChanges; run(2);
  check(trip() != 0 && modeIs("off") && faultLight && faultLightChanges == before, "oil sensor unplugged while heating: the heater is turned off and FAULT is lit steadily");
  Wire.open[OIL] = false; run(3);
  check(faultLight, "plugged back in, it stays lit: the trip has not been cleared");
  send("clear"); run(1);
  check(!faultLight, "cleared: dark");

  section("carrier rev H: the supply is a USB port");
  supplyOn = false; send("mode man"); send("duty 1"); run(6);
  check(trip() == 128 && modeIs("off") && countOf("no steady heater supply: the USB port is not holding its voltage under the heater's load. Try another port, or a shorter cable") == 1 && countOf("adapter") == 0,
        "no heater rail: fault 128, and the message is about the USB port, not an adapter");
  check(faultLight, "and FAULT is lit");
  supplyOn = true; send("off"); send("clear"); run(3);
  switchLimiting = true; supplyOn = false; send("mode man"); send("duty 1"); run(6);
  check(trip() == 128 && countOf("no steady heater supply: the board's input switch is limiting the current, which a sound board never makes it do") == 1,
        "no heater rail with the input switch's flag low: the message names the switch");
  switchLimiting = false; supplyOn = true; send("off"); send("clear"); run(3);
  send("mode man"); send("duty 0.25"); run(6);
  check(trip() == 0 && fabs(heaterAmps - 0.39) < 0.004, "with a sound supply it heats as rev G does");
  send("off"); run(1);
  return finish();
}

static int groupRevGNoMonitor() {
  revG = true;
  Wire.monPresent = false;
  plant = STAGE;
  setup();
  run(4);
  section("carrier rev G: the current monitor does not answer at start-up");
  send("get"); run(0.1);
  check(field(lastLineWith("\"cfg\""), "mon") == 0 && lastLineWith("\"cfg\"").find("\"drive\":\"dc\"") != std::string::npos, "cfg reports the steady-current board with no monitor");
  send("mode man"); send("duty 0.25"); run(3);
  check(modeIs("man") && trip() == 0 && latch && fabs(heaterAmps - 0.39) < 0.003, "the heater still works: with nothing to say whether the rail is up, the firmware goes by the time since it enabled the supply");
  check(!earlyDac && isNull(telem(), "i") && isNull(telem(), "v"), "still not within the supply's first 20 ms, and with no current or voltage to report");
  run(10);
  check(trip() == 0 && modeIs("man"), "and nothing is judged about a heater it cannot measure");
  send("off"); run(1);
  // The wait does not rest on how the firmware happens to be arranged (power is normally taken up at the next
  // one-second tick): asked for full power in the same instant as the enable, it still waits.
  earlyDac = false;
  setHeater(true, 1.0);
  check(g_heaterPin && dacVolts == 0.0, "asked to enable the supply and give full power at once, the DAC stays at zero");
  g_ms += 19; setHeater(true, 1.0);
  check(dacVolts == 0.0, "and is still at zero 19 ms later");
  g_ms += 2; setHeater(true, 1.0);
  check(dacVolts > 3.0 && !earlyDac, "and takes the power up from 20 ms on");
  setHeater(false);
  check(dacVolts == 0.0 && !g_heaterPin, "off again: DAC to zero, supply disabled");
  return finish();
}

// ============================================================================
// The protocol, case by case. tools/protocol.mjs writes the cases from
// docs/protocol.json and explains the columns.
static std::vector<std::string> splitOn(const std::string &s, const std::string &sep) {
  std::vector<std::string> out;
  size_t pos = 0, at;
  while ((at = s.find(sep, pos)) != std::string::npos) { out.push_back(s.substr(pos, at - pos)); pos = at + sep.size(); }
  out.push_back(s.substr(pos));
  return out;
}
static std::string textField(const std::string &line, const char *key) {
  std::string k = std::string("\"") + key + "\":\"";
  size_t p = line.find(k);
  if (p == std::string::npos) return "";
  size_t end = line.find('"', p + k.size());
  return line.substr(p + k.size(), end - p - k.size());
}
// The names of a flat JSON line's fields, in order, joined with commas.
static std::string fieldNames(const std::string &line) {
  std::string out;
  for (size_t p = 0; (p = line.find('"', p)) != std::string::npos;) {
    size_t end = line.find('"', p + 1);
    if (end == std::string::npos) break;
    if (end + 1 < line.size() && line[end + 1] == ':') {
      if (!out.empty()) out += ',';
      out += line.substr(p + 1, end - p - 1);
      p = end + 2;
      if (p < line.size() && line[p] == '"') { p = line.find('"', p + 1); if (p == std::string::npos) break; p++; }   // skip a text value
    } else p = end + 1;
  }
  return out;
}
static int groupProtocol(const char *path) {
  FILE *f = path ? fopen(path, "r") : NULL;
  if (!f) { fprintf(stderr, "cannot read the protocol cases (%s)\n", path ? path : "no path given"); return 2; }
  setup();
  run(3);
  section("the protocol, as written in docs/protocol.json");
  char buf[1024];
  int ran = 0;
  while (fgets(buf, sizeof buf, f)) {
    std::string row(buf);
    while (!row.empty() && (row.back() == '\n' || row.back() == '\r')) row.pop_back();
    if (row.empty() || row[0] == '#') continue;
    std::vector<std::string> col = splitOn(row, "\t");
    while (col.size() < 4) col.push_back("");
    if (!col[3].empty() && col[3] != "firmware") continue;

    reset();
    send("swap 0"); send("sense 0"); run(3);
    if (col[0] == "pi") { send("mode pi"); run(2); }
    else if (col[0] == "man") { send("mode man"); run(2); }
    else if (col[0] == "fault") { Wire.open[BLK] = true; run(3); }
    else if (col[0] != "off") { check(false, ("unknown state in the cases file: " + col[0]).c_str()); continue; }
    Serial.out.clear();
    for (const std::string &line : splitOn(col[1], " ; ")) { send(line.c_str()); run(0.2); }
    run(3);

    std::vector<std::string> msgs;
    std::string cfg, tel, others;
    int cfgs = 0, diags = 0;
    for (const std::string &line : splitOn(Serial.out, "\r\n")) {
      if (line.find("\"msg\":") != std::string::npos) { msgs.push_back(textField(line, "msg")); others += "\n          " + line; }
      else if (line.find("\"cfg\":1") != std::string::npos) { cfg = line; cfgs++; }
      else if (line.find("\"diag\":1") != std::string::npos) { if (line.find("\"ok\":1") != std::string::npos) diags++; others += "\n          " + line; }
      else if (line.find("\"oil\"") != std::string::npos) tel = line;
    }
    bool ok = true;
    std::string why;
    for (const std::string &want : splitOn(col[2], " && ")) {
      bool good = false;
      if (want.rfind("msg:", 0) == 0) { for (const std::string &m : msgs) good = good || m == want.substr(4); }
      else if (want == "cfg") good = cfgs > 0;
      else if (want == "nocfg") good = cfgs == 0;
      else if (want == "diag") good = diags > 0;
      else if (want == "none") good = msgs.empty() && cfgs == 0 && diags == 0;
      else if (want.rfind("cfgfields:", 0) == 0) good = fieldNames(cfg) == "cfg," + want.substr(10);
      else if (want.rfind("telfields:", 0) == 0) good = fieldNames(tel) == want.substr(10);
      else if (want.rfind("cfg:", 0) == 0 || want.rfind("tel:", 0) == 0) {
        const std::string &from = want[0] == 'c' ? cfg : tel;
        size_t eq = want.find('=');
        std::string key = want.substr(4, eq - 4), value = want.substr(eq + 1);
        if (key == "mode") good = textField(from, "mode") == value;
        else good = !from.empty() && fabs(field(from, key.c_str()) - atof(value.c_str())) < (want[0] == 'c' ? 1e-6 : 1e-3);
      }
      if (!good) { ok = false; why += " [" + want + "]"; }
    }
    check(ok, (col[0] + ": " + col[1] + "  ->  " + col[2]).c_str());
    if (!ok) printf("          not met:%s\n          last settings: %s\n          last reading: %s%s\n", why.c_str(), cfg.c_str(), tel.c_str(), others.c_str());
    ran++;
  }
  fclose(f);
  check(ran >= 80, "the cases file was read (at least 80 cases for the firmware)");
  return finish();
}

int main(int argc, char **argv) {
  std::string group = argc > 1 ? argv[1] : "main";
  if (group == "main") return groupMain();
  if (group == "bootfault") return groupBootFault();
  if (group == "bootnoadc") return groupBootNoAdc();
  if (group == "wdt") return groupWdt();
  if (group == "wrap") return groupWrap();
  if (group == "revf") return groupRevF();
  if (group == "revg") return groupRevG();
  if (group == "revgnomon") return groupRevGNoMonitor();
  if (group == "revh") return groupRevH();
  if (group == "sweep") return groupSweep(argc > 2 ? (unsigned)atoi(argv[2]) : 1);
  if (group == "protocol") return groupProtocol(argc > 2 ? argv[2] : NULL);
  fprintf(stderr, "unknown group %s\n", group.c_str());
  return 2;
}
