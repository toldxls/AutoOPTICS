// Register-level model of the ADS122C04 behind a fake Wire bus, with the ways
// the bus and the chip can misbehave, and of the INA226 current monitor that
// the carrier boards have beside it. Test use only.
#pragma once
#include "Arduino.h"

struct WireSim {
  // ---- the world the test controls ----
  bool present = true;       // false: nothing ACKs
  double tempC[2] = {22, 22};
  bool open[2] = {false, false};
  bool shorted[2] = {false, false};
  int glitchSamples[2] = {0, 0};  // this many of the next samples on a channel read as open
  double excitation = 3.3;   // volts on the Ref+ node
  bool refFloating = false;  // Ref+ pin not actually connected to that node
  // The sensors' ground (where the two NTC returns meet) and the chip's ground
  // are joined by a conductor that can carry other current. groundOffset is the
  // voltage of the first above the second. On a board with a sense wire, A3 and
  // Ref- are tied to the sensors' ground; without one, A3 is left unconnected
  // and floats at a3Float, and Ref- is at the chip's ground.
  double groundOffset = 0.0;
  bool senseWired = true;    // A3 and Ref- tied to the sensors' ground
  double a3Float = 0.0;      // where an unconnected A3 sits, volts above the chip's ground
  double a3SeriesOhms = 1000.0;  // resistance between a wired A3 and the sensors' ground

  // ---- the current monitor (INA226 at 0x41): absent on a hand-wired stage ----
  bool monPresent = false;
  double monAmps = 0.0;      // through its 0.05 ohm shunt, now
  double monBusVolts = 0.0;  // on its bus pin (the heater's + side), now
  uint16_t monConfig = 0x4127;
  uint8_t monPointer = 0;
  int monReads = 0;
  uint8_t addr = 0;          // the address of the transaction in hand

  // ---- the bus ----
  uint32_t latencyUs = 0;    // time every transaction takes
  uint32_t failEvery = 0;    // every Nth transaction is not acknowledged (0: never)
  uint32_t failCostMs = 0;   // and a failed one takes this long to give up
  bool stuck = false;        // bus dead until our end is restarted with end() + begin()
  uint32_t transactions = 0;
  int begins = 0, ends = 0;
  bool ended = false;

  // ---- the chip ----
  uint8_t reg[4] = {0, 0, 0, 0};
  uint8_t creg[4] = {0, 0, 0, 0};  // configuration latched when the conversion started
  std::vector<uint8_t> tx;
  std::deque<uint8_t> rx;
  uint8_t pending = 0;
  bool converting = false, drdy = false;
  uint32_t convStart = 0;
  int32_t data = 0;
  int resets = 0;
  uint32_t usCarry = 0;

  void begin() { begins++; if (ended) { ended = false; stuck = false; } }
  void end() { ends++; ended = true; }
  void setClock(long) {}
  void beginTransmission(uint8_t a) { tx.clear(); addr = a; }
  size_t write(uint8_t b) { tx.push_back(b); return 1; }

  // The chip loses power for a moment: registers back to their defaults and
  // whatever it was converting is gone. Nothing tells the MCU.
  void powerGlitch() { memset(reg, 0, 4); converting = drdy = false; }

  // REG1: DR[7:5] | MODE[4] | CM[3] | VREF[2:1] | TS[0]
  static uint32_t convMs(uint8_t reg1) {
    static const int rate[8] = {20, 45, 90, 175, 330, 600, 1000, 1000};
    int sps = rate[reg1 >> 5] * ((reg1 & 0x10) ? 2 : 1);  // turbo mode doubles it
    return 1000 / sps + 1;
  }

  int32_t sample() {
    const uint8_t *r = creg;
    if (r[1] & 0x01) return (int32_t)(25.0 / 0.03125) << 10;  // internal temperature sensor, 25 C
    int mux = r[0] >> 4;              // 8, 9 -> AIN0, AIN1 vs AVSS; 2, 5 -> AIN0, AIN1 vs AIN3; 12, 13 -> monitors
    double gain = (double)(1 << ((r[0] >> 1) & 7));
    int vref = (r[1] >> 1) & 3;       // 0 internal 2.048 V, 1 external, 2 and 3 the supply
    double vin;
    if (mux == 12) {
      // Ref+ left unconnected: sits at Ref- until the IDAC is routed to it.
      bool pushing = (r[2] & 7) != 0 && (r[3] >> 5) == 5;
      vin = (refFloating ? (pushing ? 2.4 : 0.01) : excitation) / 4; gain = 1;
      if (vref >= 2) vin = 3.3 / 4;      // monitor follows the selected reference
      if (vref == 0) vin = 0.0012;       // internal selected: nothing useful
    }
    else if (mux == 10) vin = 0.0;
    else if (mux == 11) vin = vA3(r);
    else if (mux == 13) { vin = 3.3 / 4; gain = 1; }
    else if (mux == 8 || mux == 9 || mux == 2 || mux == 5) {
      bool againstA3 = mux < 8;
      int ch = againstA3 ? (mux == 2 ? 0 : 1) : mux - 8;
      double ratio;
      bool glitch = glitchSamples[ch] > 0;
      if (glitch) glitchSamples[ch]--;
      if (open[ch] || glitch) ratio = 1.0;
      else if (shorted[ch]) ratio = 0.0;
      else {
        double res = 10000.0 * exp(3435.0 * (1.0 / (tempC[ch] + 273.15) - 1.0 / 298.15));
        ratio = res / (res + 100000.0);
      }
      // The divider stands between the Ref+ node and the sensors' ground.
      vin = groundOffset + ratio * (excitation - groundOffset);
      if (againstA3) vin -= vA3(r);
    } else return 0;                  // firmware picked an input we did not wire
    // The external reference is Ref+ minus Ref-, and Ref- follows the sensors' ground when it is wired to it.
    double external = refFloating ? 0.01 : excitation - (senseWired ? groundOffset : 0.0);
    double ref = vref == 1 ? external : (vref == 0 ? 2.048 : 3.3);
    if (mux == 12 || mux == 13) ref = 2.048;           // monitors always use the internal reference
    double code = ref > 0.01 ? vin * gain / ref * 8388608.0 : 8388607.0;
    if (code > 8388607.0) return 8388607;
    if (code < -8388608.0) return -8388608;
    return (int32_t)code;
  }

  // The voltage on A3 above the chip's ground. With 50 uA or so sourced into it
  // (IDAC routed to AIN3), a pin tied to ground barely moves and a floating one
  // is carried up to the current source's limit.
  double vA3(const uint8_t *r) const {
    static const double idacA[8] = {0, 10e-6, 50e-6, 100e-6, 250e-6, 500e-6, 1000e-6, 1500e-6};
    double i = (r[3] >> 5) == 4 ? idacA[r[2] & 7] : 0.0;
    if (!senseWired) return i > 0 ? 2.4 : a3Float;
    return groundOffset + i * a3SeriesOhms;
  }

  // Every transaction takes time, and some do not get through.
  bool transact() {
    transactions++;
    usCarry += latencyUs;
    g_ms += usCarry / 1000;
    usCarry %= 1000;
    bool fail = !present || stuck || ended || (failEvery && transactions % failEvery == 0);
    if (fail) g_ms += failCostMs;
    return !fail;
  }

  void finishConversion() {
    if (converting && g_ms - convStart >= convMs(creg[1])) {
      drdy = true;
      data = sample();
      if (creg[1] & 0x08) convStart = g_ms;  // continuous mode: straight into the next one
      else converting = false;
    }
  }

  uint8_t endTransmission(bool = true) {
    if (!transact()) return 2;
    if (addr == 0x41) {
      if (!monPresent) return 2;
      if (!tx.empty()) monPointer = tx[0];
      if (tx.size() >= 3 && monPointer == 0x00) monConfig = (uint16_t)((tx[1] << 8) | tx[2]);
      return 0;
    }
    if (addr != 0x40) return 2;                   // nothing else is on the bus
    uint8_t cmd = tx.empty() ? 0 : tx[0];
    pending = 0;
    if (cmd == 0x06) { memset(reg, 0, 4); converting = drdy = false; resets++; }
    else if (cmd == 0x08) { memcpy(creg, reg, 4); converting = true; drdy = false; convStart = g_ms; }
    else if ((cmd & 0xF0) == 0x40 && tx.size() >= 2) reg[(cmd >> 2) & 3] = tx[1];
    else pending = cmd;
    return 0;
  }

  uint8_t requestFrom(uint8_t a, uint8_t n) {
    rx.clear();
    if (!transact()) return 0;
    if (a == 0x41) {
      if (!monPresent) return 0;
      monReads++;
      uint16_t v = 0;
      if (monPointer == 0x00) v = monConfig;
      else if (monPointer == 0x01) v = (uint16_t)(int16_t)lround(monAmps * 0.05 / 2.5e-6);
      else if (monPointer == 0x02) v = (uint16_t)lround(monBusVolts / 1.25e-3);
      else if (monPointer == 0xFE) v = 0x5449;
      else if (monPointer == 0xFF) v = 0x2260;
      rx.push_back((uint8_t)(v >> 8)); rx.push_back((uint8_t)(v & 0xFF));
      return n;
    }
    if (a != 0x40) return 0;
    finishConversion();
    if ((pending & 0xF0) == 0x20) {
      uint8_t r = (pending >> 2) & 3;
      rx.push_back(r == 2 ? (uint8_t)((drdy ? 0x80 : 0x00) | (reg[2] & 0x7F)) : reg[r]);
    } else if (pending == 0x10) {
      rx.push_back((data >> 16) & 0xFF); rx.push_back((data >> 8) & 0xFF); rx.push_back(data & 0xFF);
      drdy = false;
    }
    return n;
  }
  int read() { uint8_t b = rx.empty() ? 0xFF : rx.front(); if (!rx.empty()) rx.pop_front(); return b; }
};
extern WireSim Wire;
