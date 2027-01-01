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
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define LED_BUILTIN 13
#define A0 192
#define A1 193
#define A2 194
#define A3 195
#define A4 196
#define A5 197

extern uint32_t g_ms;
extern bool g_heaterPin;
inline uint32_t millis() { return g_ms; }
inline void delay(uint32_t ms) { g_ms += ms; }

// The pins the sketch touches, and the board they are soldered to. The test
// program supplies the board (host_test.cpp): what a pin reads, and what happens
// when one is written.
struct PinSim {
  uint8_t mode[256] = {0};
  bool everOutput[256] = {false};
  int analogWriteBits = 8, analogReadBits = 10;
  int dacWrites = 0;
};
extern PinSim g_pins;
int boardDigitalRead(uint8_t pin);
void boardDigitalWrite(uint8_t pin, uint8_t v);
int boardAnalogRead(uint8_t pin);            // in counts at 12 bits
void boardAnalogWrite(uint8_t pin, int v);   // in counts at 12 bits
inline void pinMode(uint8_t pin, uint8_t m) { g_pins.mode[pin] = m; if (m == OUTPUT) g_pins.everOutput[pin] = true; }
inline void digitalWrite(uint8_t pin, uint8_t v) { if (pin == 6) g_heaterPin = (v != 0); boardDigitalWrite(pin, v); }
inline int digitalRead(uint8_t pin) { return boardDigitalRead(pin); }
inline void analogWriteResolution(int bits) { g_pins.analogWriteBits = bits; }
inline void analogReadResolution(int bits) { g_pins.analogReadBits = bits; }
// Scaled the way the core scales them, so that forgetting to ask for 12 bits shows.
inline void analogWrite(uint8_t pin, int v) { g_pins.dacWrites++; boardAnalogWrite(pin, g_pins.analogWriteBits >= 12 ? v >> (g_pins.analogWriteBits - 12) : v << (12 - g_pins.analogWriteBits)); }
inline int analogRead(uint8_t pin) { int c = boardAnalogRead(pin); return g_pins.analogReadBits >= 12 ? c << (g_pins.analogReadBits - 12) : c >> (12 - g_pins.analogReadBits); }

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
