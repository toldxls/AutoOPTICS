// Software entry to the STM32's built-in USB bootloader. See bootloader.cpp.
#pragma once

#ifdef ARDUINO_ARCH_STM32
// Does not return: leaves a request for the next start-up and resets the MCU.
void rebootToBootloader();
#else
// Host-side test build: there is no bootloader to jump to.
inline void rebootToBootloader() {}
#endif
