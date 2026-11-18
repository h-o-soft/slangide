# Helpers for checking the IDE in CSpect on a private X display (source this).
# See docs/emulator-check.md. ZXN is the folder with cspect/, mtools/ and
# work/ (it must be set); the other paths can be overridden from the environment.
if [ -z "${ZXN:-}" ]; then
  echo "ZXN is not set: the folder with cspect/, mtools/ and work/ (docs/emulator-check.md)" >&2
  return 1 2>/dev/null || exit 1
fi
IMG=${IMG:-$ZXN/work/zxslang-sd.img}       # a copy of the card image, never the original
M=${M:-$ZXN/mtools/bin}
CSPECT=${CSPECT:-$ZXN/cspect}
STAGE=${STAGE:-$ZXN/work/stage/SLANGIDE}
OUT=${OUT:-${TMPDIR:-/tmp}/zxslang-emu}
EMU_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export DISPLAY=${EMU_DISPLAY:-:55}
mkdir -p "$OUT"

wait_s() { python3 -c "import time; time.sleep($1)"; }
# Start the private display once (no TCP); leave it running between checks.
xvfb_start() {
  pgrep -u "$(id -u)" -f "Xvfb $DISPLAY " >/dev/null && return
  (Xvfb "$DISPLAY" -nolisten tcp -screen 0 1600x1200x24 >/dev/null 2>&1 &)
  wait_s 2
}
press() { xdotool keydown "$1"; wait_s 0.12; xdotool keyup "$1"; wait_s 0.3; }
hold() { xdotool keydown $1; wait_s "$2"; xdotool keyup $1; wait_s 0.3; }
# shot NAME [HEIGHT]: the top of the Spectrum screen as $OUT/NAME.png
shot() {
  xwd -display "$DISPLAY" -root -silent -out "$OUT/$1.xwd" &&
    python3 "$EMU_DIR/xwd2png.py" "$OUT/$1.xwd" "$OUT/$1.png" 480 344 640 ${2:-512}
}
cspect_pid() { ps -eo pid,args | grep "[m]ono $CSPECT/CSpect.exe" | awk '{print $1}'; }
cspect_start() {
  ( cd "$CSPECT" && mono "$CSPECT/CSpect.exe" -zxnext -nextrom -w2 -mmc="$IMG" >"$OUT/cspect.log" 2>&1 & )
  wait_s 15
}
# Escape quits CSpect and writes the card image back. Killing it loses writes.
cspect_quit() { xdotool mousemove 800 600; press Escape; wait_s 5; }
# Index of NAME in the NextZXOS browser listing of DIR ("." and ".." first,
# then case-insensitive name order), plus OFFSET.
browser_index() {
  $M/mdir -i "$IMG@@32256" "::$1" 2>/dev/null | python3 -c "
import sys
names=[]
for line in sys.stdin:
    if not line.strip() or line.startswith(' ') or line.startswith('Directory'): continue
    parts=line.split()
    if parts[0] in ('.','..'): continue
    long=line[42:].strip() if len(line)>42 else ''
    if long: names.append(long)
    else:
        base=parts[0]; ext=parts[1] if len(parts)>1 and not parts[1].startswith('<') and not parts[1].isdigit() else ''
        names.append(base+('.'+ext if ext else ''))
names.sort(key=str.lower)
print(names.index(sys.argv[1]) + int(sys.argv[2]))
" "$2" "$3"
}
# From the NextZXOS menu: browser -> C:/SLANGIDE -> SLANGIDE.NEX
launch_ide() {
  local root_i nex_i
  root_i=$(browser_index / SLANGIDE 0)
  nex_i=$(browser_index /SLANGIDE SLANGIDE.NEX 2)
  xdotool mousemove 800 600; press b; wait_s 4
  for i in $(seq $root_i); do press Down; done; press Return; wait_s 3
  for i in $(seq $nex_i); do press Down; done; press Return; wait_s 6
}
# put_nex FILE / put_run BIN: copy into C:/SLANGIDE (CSpect must not be running)
put_nex() { $M/mcopy -o -i "$IMG@@32256" "$1" ::/SLANGIDE/SLANGIDE.NEX; }
put_run() { $M/mcopy -o -i "$IMG@@32256" "$STAGE/$1" ::/SLANGIDE/RUN.BIN; }
# run_case BIN TAG [break]: RUN.BIN := BIN, launch, R, (BREAK), shot TAG, Q, quit
run_case() {
  put_run "$1"; cspect_start; launch_ide; press r; wait_s 4
  case "$3" in break) hold "shift+space" 1.5; wait_s 3;; esac
  shot "$2" 200; press q; wait_s 8; cspect_quit
}
# Session records on the card: generation, state (1 RUNNING, 2 CLEAN), slot
sess_show() {
  local f
  for f in SESS0.DAT SESS1.DAT; do
    $M/mcopy -o -n -i "$IMG@@32256" ::/SLANGIDE/$f "$OUT/$f" 2>/dev/null || continue
    python3 -c "
import struct,sys
d=open(sys.argv[1],'rb').read(); print(sys.argv[2],'gen',struct.unpack_from('<H',d,4)[0],'state',d[8],'slot',d[9])" "$OUT/$f" "$f"
  done
}
