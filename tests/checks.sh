#!/usr/bin/env bash
# Static checks: fast, no browser, no board. Run by tools/test.sh and by CI.
#   REQUIRE_SIGNATURE=1   the screen's update signature must exist and verify (set for releases)
#   RELEASE_TAG=v1.2.3    the screen tag being released; must equal "v" + the screen's version
#   FIRMWARE_TAG=firmware-v1.2.3   the firmware tag being released; must equal "firmware-v" + the firmware's version
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
ok()   { printf '  ok    %s\n' "$1"; }
bad()  { printf '  FAIL  %s\n' "$1"; fail=1; }
note() { printf '  note  %s\n' "$1"; }
check() { if "${@:2}" >/dev/null 2>&1; then ok "$1"; else bad "$1"; fi; }

echo "scripts"
while IFS= read -r f; do check "shell syntax: $f" bash -n "$f"; done < <(git ls-files '*.sh'; echo "Mac/AutoOPTICS Stage.app/Contents/MacOS/launch")
if LC_ALL=C grep -q $'\r$' "Windows/AutoOPTICS Stage.bat"; then ok "Windows launcher has CRLF line endings"; else bad "Windows launcher has CRLF line endings"; fi
for f in tools/*.mjs app/sw.js; do [ -f "$f" ] && check "javascript syntax: $f" node --check "$f"; done
check "manifest is valid JSON" node -e "JSON.parse(require('fs').readFileSync('app/manifest.webmanifest','utf8'))"

echo "protocol"
check "the protocol reference and the test cases match docs/protocol.json" node tools/protocol.mjs check

echo "screen (app/index.html)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
node - "$tmp" <<'JS' && ok "every inline script parses" || bad "every inline script parses"
const fs = require('fs'), cp = require('child_process'), dir = process.argv[2];
const html = fs.readFileSync('app/index.html', 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
if (!scripts.length) process.exit(1);
scripts.forEach((js, i) => { const f = `${dir}/s${i}.js`; fs.writeFileSync(f, js); cp.execFileSync('node', ['--check', f], { stdio: 'pipe' }); });
JS
SCREEN="$(sed -n "s/.*var BUILT_IN = '\([0-9][0-9.]*\)'.*/\1/p" app/index.html | head -1)"
FW="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' firmware/autooptics/autooptics.ino)"
[[ "$SCREEN" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] && ok "screen version is $SCREEN" || bad "screen version (BUILT_IN) is not x.y.z: '$SCREEN'"
[[ "$FW" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] && ok "firmware version is $FW" || bad "firmware version (FW_VERSION) is not x.y.z: '$FW'"
# The build guide's flashing commands name the release's firmware file, which has its version in it.
NAMED="$(grep -h -o 'autooptics-firmware-[0-9][0-9.]*\.bin' README.md docs/*.md | sort -u | tr '\n' ' ')"
[ "$NAMED" = "autooptics-firmware-$FW.bin " ] && ok "the build guide names the firmware download as autooptics-firmware-$FW.bin" || bad "the guides should name the firmware download autooptics-firmware-$FW.bin, and name: ${NAMED:-nothing}"
[ "$(grep -c "var BUILT_IN = '[0-9]" app/index.html)" = 1 ] && ok "BUILT_IN is defined exactly once" || bad "BUILT_IN must be defined exactly once (the updater checks for it)"
grep -q "UPDATE_PUBLIC_KEY = '[A-Za-z0-9+/=]\{80,\}'" app/index.html && ok "update public key is present" || bad "update public key is present"

# Guards against the classes of hole the audit looked for.
n="$(grep -c 'innerHTML\|insertAdjacentHTML\|outerHTML\|new Function\|[^a-zA-Z]eval(' app/index.html)"
[ "$n" = 0 ] && ok "no HTML or code injection sinks" || bad "found $n use(s) of innerHTML / insertAdjacentHTML / eval / new Function"
n="$(grep -c 'document\.write' app/index.html)"
[ "$n" -le 1 ] && ok "document.write only in the update bootstrap ($n)" || bad "document.write appears $n times; only the update bootstrap may use it"
ext="$(grep -o 'https\?://[A-Za-z0-9./_-]*' app/index.html app/sw.js | sed 's/^[^:]*://' | grep -v '^https://api\.github\.com/repos/toldxls/AutoOPTICS\|^https://raw\.githubusercontent\.com/toldxls/AutoOPTICS\|^https://github\.com/toldxls/AutoOPTICS\|^http://www\.w3\.org/' | sort -u)"
[ -z "$ext" ] && ok "the screen contacts nothing but this project's GitHub" || bad "unexpected address in the screen: $(echo $ext)"
grep -q '<script[^>]*src=\|<link[^>]*href="http' app/index.html && bad "the screen loads an external script or stylesheet" || ok "no external scripts or stylesheets"

echo "release state"
if [ -n "${RELEASE_TAG:-}" ]; then
  [ "$RELEASE_TAG" = "v$SCREEN" ] && ok "tag $RELEASE_TAG matches the screen version" || bad "tag $RELEASE_TAG does not match the screen version v$SCREEN"
fi
last="$(git tag --list 'v*' --sort=-v:refname | head -1)"
if [ -n "$last" ]; then
  newest="$(printf '%s\n%s\n' "${last#v}" "$SCREEN" | sort -t. -k1,1n -k2,2n -k3,3n | tail -1)"
  [ "$newest" = "$SCREEN" ] && ok "screen version is not behind the latest tag ($last)" || bad "screen version $SCREEN is older than the latest tag $last"
fi
if [ -f app/index.html.sig ]; then
  if node tools/sign-update.mjs verify >/dev/null 2>&1; then ok "update signature verifies"
  elif [ "${REQUIRE_SIGNATURE:-0}" = 1 ]; then bad "update signature does not match app/index.html"
  else note "update signature is out of date (expected between releases; tools/release.sh re-signs)"; fi
elif [ "${REQUIRE_SIGNATURE:-0}" = 1 ]; then bad "app/index.html.sig is missing"
else note "no update signature yet (tools/release.sh creates it)"; fi

echo "release notes"
check "CHANGELOG.md has a section for some screen release" grep -q '^## Screen [0-9]' CHANGELOG.md
if [ -n "${RELEASE_TAG:-}" ]; then check "CHANGELOG.md has notes for screen $SCREEN" tools/notes.sh "Screen $SCREEN"; fi
if [ -n "${FIRMWARE_TAG:-}" ]; then
  [ "$FIRMWARE_TAG" = "firmware-v$FW" ] && ok "firmware tag $FIRMWARE_TAG matches the firmware's version" || bad "firmware tag $FIRMWARE_TAG does not match the firmware's version ($FW)"
  check "CHANGELOG.md has notes for firmware $FW" tools/notes.sh "Firmware $FW"
fi

echo "repository hygiene"
git ls-files --error-unmatch CLAUDE.md >/dev/null 2>&1 && bad "CLAUDE.md is tracked; it is a local notes file" || ok "local notes file is not tracked"
leak="$(git grep -l -I -e '/Users/' -e 'BEGIN [A-Z ]*PRIVATE KEY' -- . ':!tests/checks.sh' 2>/dev/null | head -5)"
[ -z "$leak" ] && ok "no home-directory paths or private keys in tracked files" || bad "home-directory path or private key in: $(echo $leak)"

big="$(git ls-files -z data | xargs -0 -I{} sh -c '[ -f "{}" ] && [ "$(wc -c < "{}")" -gt 300000 ] && echo "{}"' | head -3)"
[ -z "$big" ] && ok "no recording over 300 KB is in the repository (those go on the Recordings release)" || bad "a recording over 300 KB is in the repository: $(echo $big). Use tools/add-recording.sh"

[ "$fail" = 0 ] && echo "static checks passed" || echo "STATIC CHECKS FAILED"
exit "$fail"
