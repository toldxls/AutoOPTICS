// Register-level model of the ADS122C04 behind a fake Wire bus.
#pragma once
#include "Arduino.h"

struct WireSim {
  bool present = true;       // false: nothing ACKs
  double tempC[2] = {22, 22};
  bool open[2] = {false, false};
  bool shorted[2] = {false, false};
  uint8_t reg[4] = {0, 0, 0, 0};
  std::vector<uint8_t> tx;
  std::deque<uint8_t> rx;
  uint8_t pending = 0;
  bool converting = false, drdy = false;
  uint32_t convStart = 0;
  int32_t data = 0;
  int resets = 0;

  void begin() {}
  void setClock(long) {}
  void beginTransmission(uint8_t) { tx.clear(); }
  size_t write(uint8_t b) { tx.push_back(b); return 1; }

  double excitation = 3.3;   // volts on the Ref+ node
  bool refFloating = false;  // Ref+ pin not actually connected to that node

  int32_t sample() {
    int mux = reg[0] >> 4;            // 8, 9 -> AIN0, AIN1 vs AVSS; 12, 13 -> monitors
    double gain = (double)(1 << ((reg[0] >> 1) & 7));
    double vin;
    if (mux == 12) {
      // Ref+ left unconnected: sits at Ref- until the IDAC is routed to it.
      bool pushing = (reg[2] & 7) != 0 && (reg[3] >> 5) == 5;
      vin = (refFloating ? (pushing ? 2.4 : 0.01) : excitation) / 4; gain = 1;
      if ((reg[1] & 0x06) == 0x04) vin = 3.3 / 4;      // monitor follows the selected reference
      if ((reg[1] & 0x06) == 0x00) vin = 0.0012;       // internal selected: nothing useful
    }
    else if (mux == 10 || mux == 11) vin = 0.0;
    else if (mux == 13) { vin = 3.3 / 4; gain = 1; }
    else if (mux == 8 || mux == 9) {
      int ch = mux - 8;
      double ratio;
      if (open[ch]) ratio = 1.0;
      else if (shorted[ch]) ratio = 0.0;
      else {
        double r = 10000.0 * exp(3435.0 * (1.0 / (tempC[ch] + 273.15) - 1.0 / 298.15));
        ratio = r / (r + 100000.0);
      }
      vin = ratio * excitation;
    } else return 0;                  // firmware picked an input we did not wire
    double ref = ((reg[1] & 0x06) == 0x02) ? (refFloating ? 0.01 : excitation) : ((reg[1] & 0x06) == 0 ? 2.048 : 3.3);
    if (mux == 12 || mux == 13) ref = 2.048;           // monitors always use the internal reference
    double code = ref > 0.01 ? vin * gain / ref * 8388608.0 : 8388607.0;
    return code > 8388607.0 ? 8388607 : (int32_t)code;
  }

  uint8_t endTransmission(bool = true) {
    if (!present) return 2;
    uint8_t cmd = tx.empty() ? 0 : tx[0];
    pending = 0;
    if (cmd == 0x06) { memset(reg, 0, 4); converting = drdy = false; resets++; }
    else if (cmd == 0x08) { converting = true; drdy = false; convStart = g_ms; }
    else if ((cmd & 0xF0) == 0x40 && tx.size() >= 2) reg[(cmd >> 2) & 3] = tx[1];
    else pending = cmd;
    return 0;
  }

  uint8_t requestFrom(uint8_t, uint8_t n) {
    rx.clear();
    if (!present) return 0;
    if (converting && g_ms - convStart >= 51) { converting = false; drdy = true; data = sample(); }
    if ((pending & 0xF0) == 0x20) {
      uint8_t r = (pending >> 2) & 3;
      rx.push_back(r == 2 ? (uint8_t)(drdy ? 0x80 : 0x00) : reg[r]);
    } else if (pending == 0x10) {
      rx.push_back((data >> 16) & 0xFF); rx.push_back((data >> 8) & 0xFF); rx.push_back(data & 0xFF);
      drdy = false;
    }
    return n;
  }
  int read() { uint8_t b = rx.empty() ? 0xFF : rx.front(); if (!rx.empty()) rx.pop_front(); return b; }
};
extern WireSim Wire;
