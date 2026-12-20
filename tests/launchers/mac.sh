#!/usr/bin/env bash
# Tests for the Mac launcher (Mac/AutoOPTICS Stage.app/Contents/MacOS/launch).
# macOS only. Run by tools/test.sh and by CI.
#
# The launcher is run as it ships, in made-up folders, with a few fixed paths
# in a copy of it pointed somewhere harmless:
#   - "open" and "osascript" become stand-ins that write down what they were
#     asked to do, so no browser window and no alert ever appears;
#   - the four ports become four unused ones. The launcher stops an older copy
#     of its own server when it finds one on its port, so a test must never be
#     allowed near the real ports: this script refuses to go on if the copy
#     still mentions 8765;
#   - /Applications becomes a made-up folder, so the test decides which
#     browsers "exist".
# Every swap must match exactly as many times as expected. If the launcher is
# edited so that one no longer does, this fails and says which.
#
#   LAUNCHER_TRACE=1 tests/launchers/mac.sh
# also lists, at the end, where the time went inside each launcher, for
# finding out what a slow machine is slow at.
set -uo pipefail
cd "$(dirname "$0")/../.."

[ "$(uname)" = Darwin ] || { echo "  note  the Mac launcher is only tested on macOS"; exit 0; }

LAUNCH="Mac/AutoOPTICS Stage.app/Contents/MacOS/launch"
PYTHON="$(command -v python3 || true)"
[ -n "$PYTHON" ] || { echo "  FAIL  python3 is needed to run these tests"; exit 1; }

fail=0
ok()  { printf '  ok    %s\n' "$1"; }
bad() { printf '  FAIL  %s\n' "$1"; [ $# -gt 1 ] && printf '          got: %s\n' "$2"; fail=1; }
is()  { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "$2  (expected $3)"; fi; }
has() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "$2" ;; esac; }

now() { /usr/bin/perl -MTime::HiRes=time -e 'printf "%.1f", time'; }
STARTED=$(now)
T="$(cd "$(mktemp -d)" && pwd -P)"
STUBS="$T/stubs"; LOG="$T/log"; APPS="$T/Applications"; HOME_DIR="$T/home"
mkdir -p "$STUBS" "$LOG" "$APPS" "$HOME_DIR"

# ---- four ports nobody is listening on
listening() { /usr/sbin/lsof -nP -iTCP:"$1" -sTCP:LISTEN -t 2>/dev/null | head -1; }
BASE=$(( 21000 + ($$ % 20000) ))
while [ -n "$(listening $BASE)$(listening $((BASE+1)))$(listening $((BASE+2)))$(listening $((BASE+3)))" ]; do BASE=$((BASE+7)); done
P0=$BASE; P1=$((BASE+1)); P2=$((BASE+2)); P3=$((BASE+3))

stop_port() { local pid; pid="$(listening "$1")"; [ -n "$pid" ] && kill "$pid" 2>/dev/null; return 0; }
cleanup() { for p in $P0 $P1 $P2 $P3; do stop_port "$p"; done; rm -rf "$T"; }
trap cleanup EXIT

# ---- stand-ins
cat > "$STUBS/open" <<EOF
#!/bin/bash
printf '%s\n' "\$@" > "$LOG/open"
EOF
cat > "$STUBS/osascript" <<EOF
#!/bin/bash
printf '%s\n' "\$@" >> "$LOG/osascript"
EOF
# A Python that takes five seconds to get going, as a cold or busy Mac's can.
printf '#!/bin/bash\nsleep 5\nexec "%s" "$@"\n' "$PYTHON" > "$STUBS/slowpython"
# A Python on a Mac where looking up the computer's own name takes half a minute,
# as it does on GitHub's test Macs. Python's ready-made web server does that
# lookup before it starts listening.
mkdir -p "$STUBS/slowsite"
printf 'import socket, time\ndef getfqdn(name=""):\n    time.sleep(30)\n    return "slow.example"\nsocket.getfqdn = getfqdn\n' > "$STUBS/slowsite/sitecustomize.py"
printf '#!/bin/bash\nPYTHONPATH="%s" exec "%s" "$@"\n' "$STUBS/slowsite" "$PYTHON" > "$STUBS/slowlookup"
chmod 755 "$STUBS/open" "$STUBS/osascript" "$STUBS/slowpython" "$STUBS/slowlookup"

# ---- a copy of the launcher with its fixed paths swapped
swap() {   # swap <file> <text> <replacement> <times it must occur>
  FROM="$2" TO="$3" N="$4" /usr/bin/perl -0pi -e '
    my $c = () = /\Q$ENV{FROM}\E/g;
    die "the launcher has \"$ENV{FROM}\" $c times, and this test expects $ENV{N}\n" unless $c == $ENV{N};
    s/\Q$ENV{FROM}\E/$ENV{TO}/g' "$1"
}
copy_launcher() {   # copy_launcher <bundle> [nopython|slowpython|slowlookup]
  mkdir -p "$1/Contents/MacOS"
  cp "$LAUNCH" "$1/Contents/MacOS/launch" && chmod 755 "$1/Contents/MacOS/launch" && prepare_launcher "$1" "${2:-}"
}
prepare_launcher() {   # the same swaps, in a launcher that is already in place
  local dest="$1/Contents/MacOS/launch"
  swap "$dest" '/usr/bin/open' "$STUBS/open" 1 &&
  swap "$dest" '/usr/bin/osascript' "$STUBS/osascript" 2 &&
  swap "$dest" 'FIRST_PORT=8765' "FIRST_PORT=$P0" 1 &&
  swap "$dest" 'in $FIRST_PORT 8766 8767 8768;' "in \$FIRST_PORT $P1 $P2 $P3;" 1 &&
  swap "$dest" '"/Applications/Google Chrome.app"' "\"$APPS/Google Chrome.app\"" 1 &&
  swap "$dest" '"/Applications/Microsoft Edge.app"' "\"$APPS/Microsoft Edge.app\"" 1 || return 1
  if [ "${2:-}" = nopython ]; then
    swap "$dest" 'in /opt/homebrew/bin/python3 /usr/local/bin/python3;' "in $T/no/python3 $T/none/python3;" 1 &&
    swap "$dest" '/usr/bin/xcode-select -p' '/usr/bin/false' 1 || return 1
  elif [ "${2:-}" = slowpython ] || [ "${2:-}" = slowlookup ]; then
    swap "$dest" 'in /opt/homebrew/bin/python3 /usr/local/bin/python3;' "in $STUBS/$2 $T/none/python3;" 1 || return 1
  fi
  if grep -q '876[5-8]' "$dest"; then echo "the copy still mentions the screen's real ports" >&2; return 1; fi
}
page() { mkdir -p "$1"; echo "<!-- $2 -->" > "$1/index.html"; }      # a "screen" that can be told from the others
# Runs a launcher, and keeps count of how long the launchers themselves take.
IN_LAUNCHER=0
TRACE=""; [ -n "${LAUNCHER_TRACE:-}" ] && TRACE="$T/trace"
launch() { rm -f "$LOG/open" "$LOG/osascript"; local a b code; a=$(now)
           if [ -n "$TRACE" ]; then
             echo "== ${1#"$T"/}" >> "$TRACE"
             HOME="$HOME_DIR" PS4='+ $(/usr/bin/perl -MTime::HiRes=time -e "printf q(%.2f), time") ' /bin/bash -x "$1/Contents/MacOS/launch" 2>> "$TRACE"; code=$?
           else HOME="$HOME_DIR" "$1/Contents/MacOS/launch"; code=$?; fi
           b=$(now)
           IN_LAUNCHER=$(echo "$IN_LAUNCHER + $b - $a" | bc); return $code; }
opened()   { [ -f "$LOG/open" ] && tr '\n' '|' < "$LOG/open" || echo "(nothing opened)"; }
said()     { [ -f "$LOG/osascript" ] && tr '\n' ' ' < "$LOG/osascript" || echo "(nothing said)"; }
served()   { /usr/bin/curl -fs --max-time 2 "http://127.0.0.1:$1/index.html" || echo "(no answer on $1)"; }
browsers() { rm -rf "$APPS" "$HOME_DIR/Applications"; mkdir -p "$APPS"; local b; for b in "$@"; do mkdir -p "$b"; done; }

# How quick this machine is, so that a slow run can be told from a stuck one.
t0=$(now); "$PYTHON" -c pass; t1=$(now)
( cd "$T" && exec "$PYTHON" -m http.server "$P3" --bind 127.0.0.1 >/dev/null 2>&1 ) & disown
until /usr/bin/curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$P3/" || [ "$(echo "$(now) - $t1 > 60" | bc)" = 1 ]; do sleep 0.1; done
t2=$(now); stop_port $P3
printf '  note  on this machine Python starts in %.1f s and its web server answers after %.1f s\n' "$(echo "$t1 - $t0" | bc)" "$(echo "$t2 - $t1" | bc)"

A="$T/x/AutoOPTICS Stage.app"
if ! copy_launcher "$A"; then
  echo "  FAIL  the launcher could not be prepared for testing (see above)"; exit 1
fi
rm -rf "$T/x"
ok "the launcher's fixed paths are where this test expects them"

CHROME="$APPS/Google Chrome.app"; EDGE="$APPS/Microsoft Edge.app"

echo "which screen it opens"
browsers "$CHROME"

# In a copy of the repository: Mac/<app>, with the screen one folder up.
R="$T/repo"; copy_launcher "$R/Mac/AutoOPTICS Stage.app"; page "$R/app" "repository"
launch "$R/Mac/AutoOPTICS Stage.app"; is "exit code is 0" "$?" 0
is "from the repository's Mac folder it serves app/ one folder up" "$(served $P0)" "<!-- repository -->"
is "and opens it in its own Chrome window" "$(opened)" "-na|$CHROME|--args|--app=http://127.0.0.1:$P0/|"
is "without saying anything" "$(said)" "(nothing said)"
PID_FIRST="$(listening $P0)"
launch "$R/Mac/AutoOPTICS Stage.app"
is "started again, it uses the server that is already there" "$(listening $P0)|$(opened)" "$PID_FIRST|-na|$CHROME|--args|--app=http://127.0.0.1:$P0/|"

# A download: the screen is inside the bundle. A folder called "app" nearby must not be picked up.
D="$T/down load/AutoOPTICS Stage"; copy_launcher "$D/AutoOPTICS Stage.app"
page "$D/AutoOPTICS Stage.app/Contents/Resources/app" "inside the bundle"; page "$T/down load/app" "a stranger's app folder"
launch "$D/AutoOPTICS Stage.app"
is "a download serves the copy inside the bundle, not an \"app\" folder one level up" "$(served $P0)" "<!-- inside the bundle -->"
is "an older copy's server on the same port is replaced, and no other port is used" "$(listening $P0 | grep -c -x "$PID_FIRST")|$(listening $P1)" "0|"
has "the window opens on the first port" "$(opened)" "--app=http://127.0.0.1:$P0/"
stop_port $P0

# The old layout: app/ right beside the .app.
O="$T/old"; copy_launcher "$O/AutoOPTICS Stage.app"; page "$O/app" "beside the app"
launch "$O/AutoOPTICS Stage.app"
is "with app/ beside it (the old layout) it serves that" "$(served $P0)" "<!-- beside the app -->"
stop_port $P0

# Dragged into a folder that happens to be called Mac, with nothing one level up: its own copy.
M="$T/elsewhere/Mac"; copy_launcher "$M/AutoOPTICS Stage.app"; page "$M/AutoOPTICS Stage.app/Contents/Resources/app" "own copy"
launch "$M/AutoOPTICS Stage.app"
is "in a folder called Mac with no app/ above it, it falls back to its own copy" "$(served $P0)" "<!-- own copy -->"
stop_port $P0

# Nothing to find at all.
N="$T/nothing/Mac"; copy_launcher "$N/AutoOPTICS Stage.app"
launch "$N/AutoOPTICS Stage.app"; is "with no screen anywhere it exits with an error" "$?" 1
has "and says it cannot find its screen" "$(said)" "AutoOPTICS Stage cannot find its screen"
is "and opens nothing" "$(opened)|$(listening $P0)" "(nothing opened)|"

echo "which browser"
browsers
launch "$R/Mac/AutoOPTICS Stage.app"; is "with neither Chrome nor Edge it exits with an error" "$?" 1
has "and says which browsers it needs" "$(said)" "AutoOPTICS Stage needs Google Chrome or Microsoft Edge"
is "and starts nothing" "$(opened)|$(listening $P0)" "(nothing opened)|"
browsers "$EDGE"
launch "$R/Mac/AutoOPTICS Stage.app"; has "with only Edge it uses Edge" "$(opened)" "-na|$EDGE|--args|--app=http://127.0.0.1:$P0/|"
browsers "$EDGE" "$CHROME"
launch "$R/Mac/AutoOPTICS Stage.app"; has "with both it prefers Chrome" "$(opened)" "-na|$CHROME|"
browsers "$EDGE" "$HOME_DIR/Applications/Google Chrome.app"
launch "$R/Mac/AutoOPTICS Stage.app"; has "Chrome in the user's own Applications folder counts, and still comes before Edge" "$(opened)" "-na|$HOME_DIR/Applications/Google Chrome.app|"
stop_port $P0

echo "when its usual address is taken"
browsers "$CHROME"
# Somebody else's server: not started the way the launcher starts its own.
other() { mkdir -p "$T/other$1"; echo "<!-- somebody else -->" > "$T/other$1/index.html"
          ( cd "$T/other$1" && exec "$PYTHON" -m http.server "$1" --bind 127.0.0.1 >/dev/null 2>&1 ) & disown
          local i; for i in $(seq 1 150); do [ -n "$(listening "$1")" ] && return 0; sleep 0.2; done; return 1; }
other $P0; OTHER_PID="$(listening $P0)"
launch "$R/Mac/AutoOPTICS Stage.app"
is "another program's server is left running" "$(listening $P0)|$(served $P0)" "$OTHER_PID|<!-- somebody else -->"
is "and the screen is served on the next port" "$(served $P1)" "<!-- repository -->"
has "which is the address the window opens" "$(opened)" "--app=http://127.0.0.1:$P1/"
has "and a notice says the port will be asked for again" "$(said)" "opened on a different one"
other $P2; other $P3; stop_port $P1; other $P1
launch "$R/Mac/AutoOPTICS Stage.app"
is "with all four addresses taken it opens the page straight from disk" "$(opened)" "-na|$CHROME|--args|--app=file://$R/app/index.html|"
has "and says so" "$(said)" "opened straight from disk"
for p in $P0 $P1 $P2 $P3; do stop_port $p; done

echo "the download itself"
# The Mac zip as tools/package.sh builds it, unpacked the way a double-click in Finder unpacks it.
mkdir -p "$T/zips" "$T/Downloads"
if tools/package.sh --for-test "$T/zips" >/dev/null 2>&1 && /usr/bin/ditto -x -k "$T/zips"/*-Mac.zip "$T/Downloads"; then
  Z="$T/Downloads/AutoOPTICS Stage/AutoOPTICS Stage.app"
  [ -x "$Z/Contents/MacOS/launch" ] && ok "unpacked, the app's launcher can be run" || bad "unpacked, the app's launcher can be run"
  if prepare_launcher "$Z"; then
    launch "$Z"; is "exit code is 0" "$?" 0
    /usr/bin/curl -fs --max-time 2 "http://127.0.0.1:$P0/index.html" | cmp -s - app/index.html && ok "it serves the real screen, from inside the app" || bad "it serves the real screen, from inside the app" "$(served $P0 | head -c 80)"
    /usr/bin/curl -fs --max-time 2 "http://127.0.0.1:$P0/index.html.sig" | cmp -s - app/index.html.sig && ok "with its signature beside it" || bad "with its signature beside it"
    has "and opens it at the usual address" "$(opened)" "--app=http://127.0.0.1:$P0/"
    [ -f "$T/Downloads/AutoOPTICS Stage/READ ME FIRST.txt" ] && ok "the read-me is beside the app" || bad "the read-me is beside the app"
  else bad "the unpacked launcher has the fixed paths this test expects"; fi
  stop_port $P0
else bad "the Mac zip builds and unpacks" "$(ls "$T/zips" 2>&1 | tr '\n' ' ')"; fi

echo "when Python is slow to start"
S="$T/slow"; copy_launcher "$S/Mac/AutoOPTICS Stage.app" slowpython; page "$S/app" "slow start"
launch "$S/Mac/AutoOPTICS Stage.app"
is "it waits for its server and opens the usual address, not the page from disk" "$(opened)" "-na|$CHROME|--args|--app=http://127.0.0.1:$P0/|"
is "the server is serving by then" "$(served $P0)" "<!-- slow start -->"
sleep 6   # long enough for any server it gave up on to have come up
is "no server is left behind on the other ports" "$(listening $P1)$(listening $P2)$(listening $P3)" ""
is "and nothing is said" "$(said)" "(nothing said)"
for p in $P0 $P1 $P2 $P3; do stop_port $p; done

echo "when looking up the computer's name is slow"
[ "$("$STUBS/slowlookup" -c 'import socket; print(socket.getfqdn.__module__)' 2>/dev/null)" = sitecustomize ] && ok "(the stand-in Python really does have a 30-second name lookup)" || bad "(the stand-in Python really does have a 30-second name lookup)"
N2="$T/lookup"; copy_launcher "$N2/Mac/AutoOPTICS Stage.app" slowlookup; page "$N2/app" "slow lookup"
began=$(now); launch "$N2/Mac/AutoOPTICS Stage.app"; took=$(echo "$(now) - $began" | bc)
is "it still opens the usual address" "$(opened)" "-na|$CHROME|--args|--app=http://127.0.0.1:$P0/|"
is "with the screen being served" "$(served $P0)" "<!-- slow lookup -->"
[ "$(echo "$took < 10" | bc)" = 1 ] && ok "and does not wait for the lookup: the window opens within 10 s (it took $took s)" || bad "and does not wait for the lookup: the window opens within 10 s" "it took $took s"
for p in $P0 $P1 $P2 $P3; do stop_port $p; done

echo "an older copy's server"
# Copies up to screen 0.9.1 started Python's ready-made server. One of those left running from
# another folder must still be recognised as this launcher's own, and replaced.
mkdir -p "$T/olderpage"; echo "<!-- an older copy -->" > "$T/olderpage/index.html"
( nohup "$PYTHON" -m http.server "$P0" --bind 127.0.0.1 --directory "$T/olderpage" >/dev/null 2>&1 & )
for i in $(seq 1 150); do [ "$(served $P0)" = "<!-- an older copy -->" ] && break; sleep 0.2; done
OLDER="$(listening $P0)"
launch "$R/Mac/AutoOPTICS Stage.app"
is "a server started the way older copies started theirs is replaced on the same address" "$(listening $P0 | grep -c -x "$OLDER")|$(served $P0)|$(listening $P1)" "0|<!-- repository -->|"
for p in $P0 $P1 $P2 $P3; do stop_port $p; done

echo "without Python"
# A folder name with every character that would break a file address.
W="$T/50% of #1 what? yes"; copy_launcher "$W/Mac/AutoOPTICS Stage.app" nopython; page "$W/app" "awkward"
launch "$W/Mac/AutoOPTICS Stage.app"; is "exit code is 0" "$?" 0
URL="$(sed -n 's/^--app=//p' "$LOG/open" 2>/dev/null)"
has "it opens the page straight from disk" "$URL" "file:///"
case "${URL#file://}" in *[\ \#?]*) bad "the address has no bare space, # or ?" "$URL" ;; *) ok "the address has no bare space, # or ?" ;; esac
DECODED="$("$PYTHON" -c 'import sys, urllib.parse; print(urllib.parse.unquote(urllib.parse.urlsplit(sys.argv[1]).path))' "$URL")"
is "and a browser reading it arrives at the very file" "$DECODED" "$W/app/index.html"
is "no server is started and nothing is said" "$(listening $P0)|$(said)" "|(nothing said)"

if [ -n "$TRACE" ]; then
  echo "where the time went inside each launcher (commands adding up to 0.5 s or more)"
  T="$T" /usr/bin/perl -ne '
    sub flush { for (sort { $sum{$b} <=> $sum{$a} } grep { $sum{$_} >= 0.5 } keys %sum) { printf "    %5.1f s in %3d x  %s\n", $sum{$_}, $n{$_}, $_ } %sum = %n = (); undef $at }
    if (/^== (.*)/) { flush(); print "  $1\n"; next }
    next unless /^\++ (\d+\.\d+) (.*)/;
    if (defined $at) { $sum{$was} += $1 - $at; $n{$was}++ }
    ($at, $was) = ($1, $2); $was =~ s/\Q$ENV{T}\E/T/g; $was = substr($was, 0, 110);
    END { flush() }' "$TRACE"
fi
printf '  note  the whole run took %.0f s, %.0f s of it inside the launcher\n' "$(echo "$(now) - $STARTED" | bc)" "$IN_LAUNCHER"
echo
[ "$fail" = 0 ] && echo "Mac launcher tests passed" || echo "MAC LAUNCHER TESTS FAILED"
exit "$fail"
