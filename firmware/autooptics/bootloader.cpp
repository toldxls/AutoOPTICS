// Software entry to the STM32's built-in USB (DFU) bootloader.
//
// The Feather has no auto-reset into DFU. rebootToBootloader() leaves a flag in
// the CCM RAM (which the core never uses and a reset does not clear) and resets.
// The constructor below then runs at the very start of the next boot, before
// the Arduino core has started clocks, SysTick or USB, and jumps to the ROM
// bootloader with the MCU still in its reset state. With the MCU in the
// bootloader the heater pin floats and the driver's pulldown holds the heater
// off.
//
// This lives in its own .cpp on purpose. In the .ino, arduino-cli generates a
// plain prototype ahead of the function, and with that in front GCC drops the
// constructor priority: the hook then ran after the core's own start-up
// (priority 101) instead of before it. Nothing is generated for a .cpp, so the
// priority holds here. To check after a build:
//   arm-none-eabi-objdump -h build/autooptics.ino.elf | grep init_array
//   arm-none-eabi-nm build/autooptics.ino.elf | grep -i -e premain -e enterBootloader
// and confirm the first word of .init_array is this function.
#ifdef ARDUINO_ARCH_STM32
#include <Arduino.h>
#include "bootloader.h"

#define BOOT_FLAG (*(volatile uint32_t *)0x1000FFF0)
#define BOOT_MAGIC 0xB00710ADu
#define SYSTEM_MEMORY 0x1FFF0000u

// Priority 100 sorts ahead of the core's premain() at 101.
__attribute__((constructor(100), used)) static void enterBootloaderIfAsked() {
  if (BOOT_FLAG != BOOT_MAGIC) return;
  BOOT_FLAG = 0;  // one shot: the next reset starts the firmware normally
  __HAL_RCC_SYSCFG_CLK_ENABLE();
  __HAL_SYSCFG_REMAPMEMORY_SYSTEMFLASH();
  const uint32_t *vectors = (const uint32_t *)SYSTEM_MEMORY;
  __set_MSP(vectors[0]);
  ((void (*)(void))vectors[1])();
  for (;;) {}
}

void rebootToBootloader() {
  BOOT_FLAG = BOOT_MAGIC;
  NVIC_SystemReset();
}
#endif
