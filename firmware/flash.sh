#!/usr/bin/env bash
# Build the firmware and flash it to the Feather STM32F405 over USB DFU.
#
#   ./flash.sh                 build, flash, then check the board reports the new version
#   ./flash.sh --build-only    build only (no board needed)
#   ./flash.sh --bin FILE      flash a ready-made .bin (a release download) without building
#   ./flash.sh --port DEVICE   talk to this serial device instead of finding the board by its USB ID
#
# If the board is already running this firmware, nothing else is needed: the
# script asks it to reboot into the bootloader. For a blank or unresponsive
# board, jumper the B0 pin to 3.3V and press RESET first, and take the jumper
# off afterwards.
#
# Written for macOS. The Linux paths (/dev/ttyACM*) are in place but untested.
set -euo pipefail
cd "$(dirname "$0")"

FQBN="STMicroelectronics:stm32:GenF4:pnum=FEATHER_F405,usb=CDCgen"
SKETCH="autooptics/autooptics.ino"
BIN="build/autooptics.ino.bin"
USB_RUNNING="0483:5740"      # the firmware's USB serial port
USB_BOOTLOADER="0483:df11"   # the STM32 ROM bootloader

BUILD_ONLY=0
PREBUILT=""
PORT_ARG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --build-only) BUILD_ONLY=1 ;;
    --bin)  [ $# -ge 2 ] || { echo "--bin needs a file" >&2; exit 2; }; PREBUILT="$2"; shift ;;
    --port) [ $# -ge 2 ] || { echo "--port needs a device" >&2; exit 2; }; PORT_ARG="$2"; shift ;;
    -h|--help) sed -n '2,14p' "$(basename "$0")" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
  esac
  shift
done

need() {
  command -v "$1" >/dev/null 2>&1 && return 0
  echo "$1 is not installed. $2" >&2
  exit 1
}
fail() { echo >&2; echo "FAILED: $*" >&2; exit 1; }

# ---------------------------------------------------------------- build
if [ -n "$PREBUILT" ]; then
  [ "$BUILD_ONLY" = 0 ] || fail "--bin and --build-only do not go together"
  case "$PREBUILT" in /*) ;; *) PREBUILT="$OLDPWD/$PREBUILT" ;; esac
  [ -f "$PREBUILT" ] || fail "no such file: $PREBUILT"
  BIN="$PREBUILT"
else
  need arduino-cli "Install it with: brew install arduino-cli"
  # autooptics/build_opt.h holds two options for the Arduino core's own USB code: the board describes
  # itself to the computer as powered from the bus and asks for 500 mA, which carrier revision H can
  # take. The core keeps compiled copies of itself that do not notice that file changing, hence --clean.
  arduino-cli compile --clean --fqbn "$FQBN" --output-dir build autooptics
  # The image must carry that description: configuration descriptor, bus powered (0x80), 0xFA x 2 mA.
  python3 - "$BIN" <<'PY' || fail "the built image does not ask the computer for 500 mA: autooptics/build_opt.h was not applied"
import re, sys
sys.exit(0 if re.search(rb"\x09\x02.\x00\x02\x01\x00\x80\xfa", open(sys.argv[1], "rb").read(), re.S) else 1)
PY
  if [ "$BUILD_ONLY" = 1 ]; then
    echo "built $BIN"
    exit 0
  fi
fi

need dfu-util "Install it with: brew install dfu-util"
need python3 "It is needed to talk to the board."

# The version the board should report afterwards. For our own build it is
# FW_VERSION in the sketch. A ready-made file carries it as text.
if [ -n "$PREBUILT" ]; then
  python3 - "$BIN" <<'PY' || fail "$BIN is not a firmware image for this board. Use the autooptics-firmware .bin from the release page."
import struct, sys
data = open(sys.argv[1], "rb").read()
# An STM32F405 image starts with its stack pointer (in RAM) and its reset
# address (in flash, odd because it is Thumb code), and fits in 1 MB.
ok = 1024 <= len(data) <= 1024 * 1024
if ok:
    sp, reset = struct.unpack_from("<II", data)
    ok = (sp >> 24) in (0x20, 0x10) and 0x08000000 < reset < 0x08100000 and reset & 1
sys.exit(0 if ok else 1)
PY
  EXPECT="$(LC_ALL=C grep -a -o '"fw":"[0-9][0-9.]*"' "$BIN" | head -1 | sed 's/.*:"\(.*\)"/\1/' || true)"
else
  EXPECT="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' "$SKETCH" | head -1)"
  [ -n "$EXPECT" ] || fail "could not read FW_VERSION from $SKETCH"
fi

# ---------------------------------------------------------------- finding the board
in_dfu() {
  # Capture first, then test: piping straight into grep -q can fail under
  # pipefail when grep exits before dfu-util has finished writing.
  local out
  out="$(dfu-util -l 2>/dev/null || true)"
  case "$out" in *"$USB_BOOTLOADER"*) return 0 ;; esac
  return 1
}

# Print the serial device(s) of boards running the firmware, one per line,
# matched by USB vendor and product ID rather than by "the first one found".
find_ports() {
  if [ -n "$PORT_ARG" ]; then
    if [ -e "$PORT_ARG" ]; then echo "$PORT_ARG"; fi
    return 0
  fi
  case "$(uname -s)" in
    Darwin)
      python3 - <<'PY' || true
import glob, plistlib, subprocess
VENDOR, PRODUCT = 0x0483, 0x5740
try:
    raw = subprocess.run(["ioreg", "-r", "-c", "IOUSBHostDevice", "-l", "-a"],
                         capture_output=True, timeout=20).stdout
    tree = plistlib.loads(raw) if raw.strip() else []
except Exception:
    tree = []

def callouts(node, found):
    if isinstance(node, dict):
        if isinstance(node.get("IOCalloutDevice"), str):
            found.append(node["IOCalloutDevice"])
        for child in node.get("IORegistryEntryChildren", []):
            callouts(child, found)
    return found

def boards(node, found):
    if isinstance(node, dict):
        if node.get("idVendor") == VENDOR and node.get("idProduct") == PRODUCT:
            found.append(node)
            return found
        for child in node.get("IORegistryEntryChildren", []):
            boards(child, found)
    return found

ports = []
for top in (tree if isinstance(tree, list) else [tree]):
    for board in boards(top, []):
        here = callouts(board, [])
        if not here:
            # The device name is built from the USB serial number.
            serial = board.get("USB Serial Number") or board.get("kUSBSerialNumberString") or ""
            if serial:
                here = sorted(glob.glob("/dev/cu.usbmodem" + serial + "*"))[:1]
        ports += here
for port in dict.fromkeys(ports):
    print(port)
PY
      ;;
    Linux)
      local dev sys
      for dev in /dev/ttyACM*; do
        [ -e "$dev" ] || continue
        sys="/sys/class/tty/${dev##*/}/device/.."
        if [ "$(cat "$sys/idVendor" 2>/dev/null || true)" = "${USB_RUNNING%%:*}" ] &&
           [ "$(cat "$sys/idProduct" 2>/dev/null || true)" = "${USB_RUNNING##*:}" ]; then
          echo "$dev"
        fi
      done
      ;;
  esac
}

# talk PORT dfu   ask the firmware to reboot into the bootloader
# talk PORT fw    print the firmware version the board reports
# Exit status: 0 done, 3 the port is in use, 4 no permission, 5 cannot open, 6 no answer.
talk() {
  python3 - "$1" "$2" <<'PY'
import errno, os, re, select, sys, time, tty
port, what = sys.argv[1], sys.argv[2]
try:
    fd = os.open(port, os.O_RDWR | os.O_NONBLOCK | os.O_NOCTTY)
except OSError as e:
    sys.exit(3 if e.errno == errno.EBUSY else 4 if e.errno in (errno.EACCES, errno.EPERM) else 5)
try:
    tty.setraw(fd)          # raw: otherwise the tty echoes the board's output back at it
    time.sleep(0.3)
    if what == "dfu":
        os.write(fd, b"off\n")
        time.sleep(0.2)
        os.write(fd, b"dfu\n")
        time.sleep(0.5)
        sys.exit(0)
    seen, deadline, asked = b"", time.time() + 6, 0.0
    while time.time() < deadline:
        if time.time() - asked > 1.0:
            os.write(fd, b"get\n")
            asked = time.time()
        if select.select([fd], [], [], 0.2)[0]:
            try:
                seen += os.read(fd, 4096)
            except BlockingIOError:
                pass
        m = re.search(rb'"fw":"([^"]+)"', seen)
        if m:
            print(m.group(1).decode("ascii", "replace"))
            sys.exit(0)
    sys.exit(6)
except OSError:
    sys.exit(5)
finally:
    try:
        os.close(fd)
    except OSError:
        pass
PY
}

one_port() {
  # Sets PORT to the single matching board, or fails if there are several.
  local found count
  found="$(find_ports)"
  count="$(printf '%s\n' "$found" | grep -c . || true)"
  if [ "$count" -gt 1 ]; then
    fail "more than one board is attached:
$found
Unplug the others, or name the one to use with --port."
  fi
  PORT="$found"
}

wait_for_port() {
  local _
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
    one_port
    [ -n "$PORT" ] && return 0
    sleep 0.5
  done
  return 1
}

# ---------------------------------------------------------------- into the bootloader
# Firmware 0.2.0 and later can be asked to reboot into the bootloader, so the
# jumper is only needed for a board that is blank or not answering.
PORT=""
if ! in_dfu; then
  one_port
  if [ -n "$PORT" ]; then
    echo "Asking the running firmware to enter the bootloader ($PORT)..."
    status=0
    talk "$PORT" dfu || status=$?
    case "$status" in
      0) ;;
      3) fail "$PORT is in use by another program, most likely the AutoOPTICS screen.
Click Disconnect on the screen (or close its window) and run this again." ;;
      4) fail "no permission to open $PORT. On Linux, add yourself to the dialout group." ;;
      *) echo "Could not talk to the board on $PORT; looking for the bootloader anyway." ;;
    esac
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do in_dfu && break; sleep 0.5; done
  fi
fi

if ! in_dfu; then
  fail "no board found: neither one running the AutoOPTICS firmware nor one in its bootloader.
Check the USB cable. For a blank or unresponsive board, jumper B0 to 3.3V, press RESET, and run this again.
If the board is running but was not recognised, name its port with --port."
fi

# ---------------------------------------------------------------- write
# Write first, without ":leave", so that a failed write is seen as a failure.
LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT
echo "Writing $BIN${EXPECT:+ (firmware $EXPECT)}..."
if ! dfu-util -d "$USB_BOOTLOADER" -a 0 --dfuse-address 0x08000000 -D "$BIN" 2>&1 | tee "$LOG"; then
  fail "dfu-util reported an error. The board has NOT been updated.
It may hold a partly written firmware: leave the heater supply off and flash again."
fi
if ! grep -q "File downloaded successfully" "$LOG"; then
  fail "dfu-util did not confirm the download. The board has NOT been updated.
Leave the heater supply off and flash again."
fi

# ---------------------------------------------------------------- start it and check
# ":leave" starts the new firmware, with or without the jumper. Its exit
# status means nothing: the device vanishes from USB as it leaves.
dfu-util -d "$USB_BOOTLOADER" -a 0 --dfuse-address 0x08000000:leave >/dev/null 2>&1 || true
# With the B0 jumper fitted, "dfu" resets straight into the ROM bootloader and
# the firmware's own bootloader request is still pending, so the first start
# bounces back here once. A second "leave" starts it for real.
if ! wait_for_port && in_dfu; then
  dfu-util -d "$USB_BOOTLOADER" -a 0 --dfuse-address 0x08000000:leave >/dev/null 2>&1 || true
  wait_for_port || true
fi

echo
WANT="${EXPECT:-the one you meant to install}"
if [ -z "$PORT" ]; then
  fail "the firmware was written, but the board has not come back on USB, so it could not be checked.
Remove the B0 jumper, press RESET, and check the firmware version shown on the screen is $WANT."
fi

status=0
GOT="$(talk "$PORT" fw)" || status=$?
if [ "$status" = 3 ]; then
  fail "the firmware was written, but $PORT is in use by another program, so it could not be checked.
Check the firmware version shown on the screen is $WANT."
elif [ "$status" != 0 ] || [ -z "$GOT" ]; then
  fail "the firmware was written, but the board on $PORT did not answer, so it could not be checked.
Remove the B0 jumper, press RESET, and check the firmware version shown on the screen is $WANT."
elif [ -z "$EXPECT" ]; then
  echo "Flashed: the board is running firmware $GOT."
  echo "(The file did not say which version it holds, so check that is the one you meant.)"
elif [ "$GOT" != "$EXPECT" ]; then
  fail "the board reports firmware $GOT, not $EXPECT. The new firmware is NOT running."
else
  echo "Flashed and checked: the board is running firmware $GOT."
fi
echo "If the B0 jumper is fitted, remove it now."
