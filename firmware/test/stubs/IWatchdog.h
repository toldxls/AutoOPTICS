#pragma once
#include "Arduino.h"
struct IWatchdogSim {
  uint32_t lastReload = 0, worstGap = 0;
  bool isReset(bool = false) { return false; }
  void begin(uint32_t) { lastReload = g_ms; }
  void reload() { uint32_t gap = g_ms - lastReload; if (gap > worstGap) worstGap = gap; lastReload = g_ms; }
};
extern IWatchdogSim IWatchdog;
