// Host-side stand-ins for the Arduino core, so the sketch's logic can be run
// on the Mac against a simulated ADS122C04 and thermal plant. Test use only.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>
#include <vector>

#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define LED_BUILTIN 13

extern uint32_t g_ms;
extern bool g_heaterPin;
inline uint32_t millis() { return g_ms; }
inline void delay(uint32_t ms) { g_ms += ms; }
inline void pinMode(uint8_t, uint8_t) {}
inline void digitalWrite(uint8_t pin, uint8_t v) { if (pin == 6) g_heaterPin = (v != 0); }

struct SerialSim {
  std::string out;
  std::deque<char> in;
  void begin(long) {}
  int available() { return (int)in.size(); }
  int read() { char c = in.front(); in.pop_front(); return (unsigned char)c; }
  void print(char c) { out += c; }
  void print(const char *s) { out += s; }
  void print(int v) { out += std::to_string(v); }
  void print(long v) { out += std::to_string(v); }
  void flush() {}
  void print(unsigned char v) { out += std::to_string((int)v); }
  void print(double v, int digits) { char b[48]; snprintf(b, sizeof b, "%.*f", digits, v); out += b; }
  void println(char c) { out += c; out += "\r\n"; }
  void println(const char *s) { out += s; out += "\r\n"; }
};
extern SerialSim Serial;
