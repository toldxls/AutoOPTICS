#!/usr/bin/env bash
# Build the firmware and flash it to the Feather STM32F405 over USB DFU.
#   ./flash.sh               build, then flash
#   ./flash.sh --build-only  build only (no board needed)
#
# If the board is already running this firmware, nothing else is needed: the
# script asks it to reboot into the bootloader. For a blank or unresponsive
# board, jumper the B0 pin to 3.3V and press RESET first, and take the jumper
# off afterwards.
set -euo pipefail
cd "$(dirname "$0")"

FQBN="STMicroelectronics:stm32:GenF4:pnum=FEATHER_F405,usb=CDCgen"
BIN="build/autooptics.ino.bin"

arduino-cli compile --fqbn "$FQBN" --output-dir build autooptics

if [ "${1:-}" = "--build-only" ]; then
  echo "built $BIN"
  exit 0
fi

in_dfu() { dfu-util -l 2>/dev/null | grep -q "0483:df11"; }

# Firmware 0.2.0 and later can be asked to reboot into the bootloader, so the
# jumper is only needed for a board that is blank or not answering.
if ! in_dfu; then
  PORT="$(ls /dev/cu.usbmodem* 2>/dev/null | head -1 || true)"
  if [ -n "$PORT" ]; then
    echo "Asking the running firmware to enter the bootloader ($PORT)..."
    python3 - "$PORT" <<'PY' || true
import os, sys, time, tty
fd = os.open(sys.argv[1], os.O_RDWR | os.O_NONBLOCK | os.O_NOCTTY)
tty.setraw(fd)          # raw: otherwise the tty echoes the board's output back at it
time.sleep(0.3)
os.write(fd, b"off\n")
time.sleep(0.2)
os.write(fd, b"dfu\n")
time.sleep(0.5)
os.close(fd)
PY
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do in_dfu && break; sleep 0.5; done
  fi
fi

if ! in_dfu; then
  echo "No STM32 bootloader found on USB." >&2
  echo "Jumper B0 to 3.3V, press RESET, then run this again." >&2
  exit 1
fi

# ":leave" starts the new firmware straight away, with or without the jumper.
dfu-util -a 0 --dfuse-address 0x08000000:leave -D "$BIN" || true
running() { ls /dev/cu.usbmodem* >/dev/null 2>&1; }
for _ in 1 2 3 4 5 6 7 8 9 10; do running && break; sleep 0.5; done
# With the B0 jumper fitted, "dfu" resets straight into the ROM bootloader and
# the firmware's own bootloader request is still pending, so the first start
# bounces back here once. A second "leave" starts it for real.
if ! running && in_dfu; then
  dfu-util -a 0 --dfuse-address 0x08000000:leave >/dev/null 2>&1 || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do running && break; sleep 0.5; done
fi
echo
if running; then
  echo "Flashed and running. If the B0 jumper is fitted, remove it now."
else
  echo "Flashed, but the board has not come back on USB. Remove the B0 jumper and press RESET."
fi
