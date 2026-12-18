// Runs the real sketch on the Mac against a simulated ADS122C04 and a lumped
// thermal plant, and checks the safety behaviour. See run.sh.
#include "Arduino.h"
#include "Wire.h"
#include "IWatchdog.h"

uint32_t g_ms = 0;
bool g_heaterPin = false;
SerialSim Serial;
WireSim Wire;
IWatchdogSim IWatchdog;

#include "../autooptics/autooptics.ino"

// ---- plant: the pre-build calculated figures, not the measured ones ----------
enum { BLK = 0, OIL = 1 };              // A0 = block, A1 = oil, as built
static const double AMBIENT = 22.0;
static const double HEAT_CAP = 8.5;      // J/K
static const double LOSS = 0.018;        // W/K  (55 mW holds +3 C)
static const double P_FULL = 0.315;      // W    (0.5 A through 1.26 ohm)
static const double COUPLING = 0.35;     // oil rise / block rise
static double tBlock = AMBIENT, tOil = AMBIENT;
static bool plantFrozen = false;         // true: the test sets temperatures by hand
static bool autoPing = true;
static uint64_t onMs = 0, totalMs = 0;

static void step() {
  g_ms += 1;
  if (autoPing && g_ms % 2000 == 0) for (char c : std::string("ping\n")) Serial.in.push_back(c);
  loop();
  if (!plantFrozen) {
    double p = g_heaterPin ? P_FULL : 0.0;
    tBlock += (p - LOSS * (tBlock - AMBIENT)) / HEAT_CAP * 0.001;
    tOil += ((AMBIENT + COUPLING * (tBlock - AMBIENT)) - tOil) / 20.0 * 0.001;
  }
  Wire.tempC[BLK] = tBlock;
  Wire.tempC[OIL] = tOil;
  totalMs++;
  if (g_heaterPin) onMs++;
}
static void run(double seconds) { for (long i = 0; i < (long)(seconds * 1000); i++) step(); }
static void send(const char *line) { for (const char *p = line; *p; p++) Serial.in.push_back(*p); Serial.in.push_back('\n'); }
static double onFraction(double seconds) { onMs = totalMs = 0; run(seconds); return (double)onMs / totalMs; }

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
static double field(const std::string &line, const char *key) {
  std::string k = std::string("\"") + key + "\":";
  size_t p = line.find(k);
  if (p == std::string::npos) return NAN;
  const char *s = line.c_str() + p + k.size();
  return strncmp(s, "null", 4) == 0 ? NAN : atof(s);
}
static std::string telem() { return lastLineWith("\"oil\""); }

static int failures = 0;
static void check(bool ok, const char *what) {
  printf("  %s  %s\n", ok ? "ok  " : "FAIL", what);
  if (!ok) failures++;
}
static void section(const char *name) { printf("%s\n", name); Serial.out.clear(); }
static void reset() {
  send("off"); send("clear"); send("link 10"); send("maxduty 1"); send("tmax 40"); send("sp 25");
  send("kp 0.5"); send("ki 0.004");
  Wire.present = true;
  Wire.open[0] = Wire.open[1] = Wire.shorted[0] = Wire.shorted[1] = false;
  plantFrozen = false; autoPing = true;
  tBlock = tOil = AMBIENT;
  run(3);
}

int main() {
  setup();

  section("boot and sensing");
  run(5);
  std::string t = telem();
  check(!t.empty(), "telemetry arrives");
  check(fabs(field(t, "oil") - 22.0) < 0.002 && fabs(field(t, "blk") - 22.0) < 0.002, "both channels read the simulated 22.000 C");
  check(fabs(field(t, "rb") - 11242.4) < 1.0, "block resistance matches the beta curve");
  check(t.find("\"mode\":\"off\"") != std::string::npos && field(t, "fault") == 0, "starts off with no fault");
  check(Wire.reg[1] == 0x02 && (Wire.reg[0] & 0x0F) == 0x05, "ADC left at external ref, gain 4, PGA bypassed");
  check(onFraction(5) == 0.0, "heater stays off while idle");
  {
    size_t n = 0, pos = 0;
    Serial.out.clear(); run(60);
    while ((pos = Serial.out.find("\"oil\"", pos)) != std::string::npos) { n++; pos++; }
    check(n == 60, "exactly one telemetry line per second");
  }

  section("channel swap");
  tOil = 23.0; plantFrozen = true; run(3);
  check(fabs(field(telem(), "oil") - 23.0) < 0.002, "A1 reported as oil by default");
  send("swap 1"); run(3);
  check(fabs(field(telem(), "blk") - 23.0) < 0.002, "after swap 1, A1 reported as block");
  send("swap 0"); reset();

  section("PI hold at 25 C");
  send("sp 25"); send("mode pi");
  run(2400);
  double lo = 1e9, hi = -1e9;
  for (int i = 0; i < 600; i++) { run(1); double b = field(telem(), "blk"); lo = fmin(lo, b); hi = fmax(hi, b); }
  printf("        block over the last 10 min: %.4f .. %.4f C, duty %.3f\n", lo, hi, field(telem(), "duty"));
  check(lo > 24.95 && hi < 25.05, "block holds within +/-0.05 C of setpoint");
  check(fabs(field(telem(), "duty") - 3 * LOSS / P_FULL) < 0.02, "steady duty matches the plant's loss");
  check(hi - lo < 0.02, "no oscillation");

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

  section("open block sensor while holding");
  send("mode pi"); send("sp 30"); run(10);
  check(onFraction(3) > 0.9, "heater is driving hard before the fault");
  Wire.open[BLK] = true;
  run(2.1);
  check(!g_heaterPin && onFraction(30) == 0.0, "heater off within 2 s of the lead opening, and stays off");
  t = telem();
  check(((int)field(t, "fault") & FAULT_BLOCK) && ((int)field(t, "trip") & FAULT_BLOCK), "block-sensor fault reported and latched");
  check(std::isnan(field(t, "blk")), "open sensor reports null, not a cold temperature");
  send("mode pi"); run(3);
  check(telem().find("\"mode\":\"off\"") != std::string::npos, "cannot re-enable while the fault is present");
  Wire.open[BLK] = false; run(3);
  check(field(telem(), "trip") == FAULT_BLOCK && onFraction(5) == 0.0, "stays tripped after the sensor comes back");
  send("mode pi"); run(3);
  check(telem().find("\"mode\":\"off\"") != std::string::npos, "still refuses until cleared");
  send("clear"); send("mode pi"); run(3);
  check(telem().find("\"mode\":\"pi\"") != std::string::npos, "runs again after clear");
  reset();

  section("open oil sensor, shorted sensor");
  send("mode man"); send("duty 1"); run(4);
  Wire.open[OIL] = true; run(2.1);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_OIL), "open oil sensor also shuts the heater off");
  reset();
  send("mode man"); send("duty 1"); run(4);
  Wire.shorted[BLK] = true; run(2.1);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_BLOCK), "shorted block sensor shuts the heater off");
  reset();

  section("over-temperature cutoff");
  send("mode man"); send("duty 1"); run(4);
  plantFrozen = true; tBlock = 40.5; run(2.1);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_OVERTEMP), "block above cutoff trips");
  reset();
  send("mode man"); send("duty 1"); run(4);
  plantFrozen = true; tOil = 40.5; run(2.1);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_OVERTEMP), "oil above cutoff trips too");
  reset();

  section("ADC drops off the bus");
  send("mode man"); send("duty 1"); run(4);
  Wire.present = false; run(2.1);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_ADC), "heater off and ADC fault latched");
  int resetsBefore = Wire.resets;
  Wire.present = true; run(3);
  check(Wire.resets > resetsBefore && fabs(field(telem(), "blk") - tBlock) < 0.01, "ADC is re-initialised and reads again");
  check(onFraction(5) == 0.0, "heater stays off until cleared");
  reset();

  section("screen stops talking");
  send("mode man"); send("duty 1"); run(4);
  autoPing = false;
  check(onFraction(9) == 1.0, "keeps heating inside the link timeout");
  run(2);
  check(!g_heaterPin && ((int)field(telem(), "trip") & FAULT_LINK), "heater off once the link timeout passes");
  reset();
  autoPing = false; run(30);
  check(field(telem(), "trip") == 0, "no link fault is raised while the heater is off");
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
  {
    size_t n = 0, pos = 0;
    while ((pos = Serial.out.find("\"probe\"", pos)) != std::string::npos) { n++; pos++; }
    check(n == 2 && fabs(field(lastLineWith("\"probe\":2"), "code") / 8388608.0 * 2.048 * 4 - 3.3) < 0.005, "queued probes run in order, one answer each");
  }
  Serial.out.clear(); send("probe 91 00"); send("probe 91 00 00 zz"); send("probe 91 00 00 00 00"); run(3);
  check(lastLineWith("\"probe\"").empty(), "malformed probes refused");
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
  send("this line is far too long to be a command and must be thrown away whole, not run as its tail: mode man");
  run(3);
  check(telem().find("\"mode\":\"off\"") != std::string::npos, "over-long line discarded");

  printf("worst gap between watchdog reloads: %u ms\n", IWatchdog.worstGap);
  check(IWatchdog.worstGap < 500, "main loop never stalls for long (watchdog is 4 s)");

  printf(failures ? "\n%d CHECK(S) FAILED\n" : "\nall checks passed\n", failures);
  return failures ? 1 : 0;
}
