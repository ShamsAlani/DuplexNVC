#!/bin/bash
# E1: the controller (controller/README.md, choices of 29 Nov) against fixed B* and fixed MLVC-S 540p, one run.
#   1. decisions: the seat rule on the 18 Step 8 windows -> what the controller does, per rule (a / b) and energy state
#   2. builds the measurement program with A1/A2/A3 options ($WORK/harness_a1) if needed; a check on one clip
#   3. ENERGY ON BATTERY: unplug the charger when asked. Paced 30 fps duplex calls (60 s, 5 runs each) of
#      B*, MLVC-S 540p (NE) and MLVC-S 720p (GPU encoder, A2 bound), normal and in Low Power Mode (~70 min)
#   4. plug the charger back in when asked; ENERGY ON AC: the same three settings (~35 min)
#   5. QUALITY on AC: every policy x 18 windows x QP 16/24/32/40 (~2 h; unattended)
#   6. the analysis (e1_tables.py)
# QUIET MAC: run ../quiet_mode_on.sh (or ./p) first; Wi-Fi and Bluetooth off, brightness max, lid open. Password once
# (Low Power Mode via pmset). Needs the Step 8 masters (all 18: <id>_1920x1080_30.mp4 or <id>_1280x720_30.mp4)
# somewhere under ~/Downloads (Drive folder "Step 8 master videos"). RESUMABLE: ./e1_runs.sh again continues.
# Output: ~/Downloads/duplexnvc-baseline/phase2/e1/ ; console: out_e1_runs.txt
D=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$D"); . "$P/settings.sh"; . "$P/settings_phase2.sh"
exec > >(tee -a "$D/out_e1_runs.txt") 2>&1
O="$WORK/phase2/e1"; E="$O/energy"; H="$WORK/harness_a1"; B="$H/build/ninja-release/libmlvc_example"
mkdir -p "$O" "$E"; RUNS=${RUNS:-5}; REST=${REST:-60}
echo; echo "== E1 START  $(date '+%a %d %b %I:%M %p')"; sw_vers | tr '\n' ' '; echo; pmset -g batt | head -2 | tail -1
pct () { pmset -g batt | grep -oE '[0-9]+%' | head -1 | tr -d %; }
onac () { pmset -g batt | head -1 | grep -q "AC Power"; }
now () { "$PY" -c 'import time; print(f"{time.time():.3f}")'; }
# ---------------- pre-flight ----------------
bad=0
for f in "$MLVC" "$PY" "$TOOLS/facebox" "$TOOLS/analyze_run.py" "$TOOLS/thermal_log" "$CAM" "$BINC/incoming.aus" \
         "$WORK/bundles/mlvc" "$WORK/bundles/mlvcs_540p" "$WORK/bundles/mlvcs_720p" "$NV/cam_540p.nv12" "$NV/cam_720p.nv12" \
         "$INCD/mlvcs_540p-qp26/incoming.aus" "$INCD/mlvcs_720p-qp26/incoming.aus" "$WORK/libmlvc/examples/minimal-fetchcontent"; do
  [ -e "$f" ] || { echo "   MISSING $f"; bad=1; }; done
"$PY" -c "import lpips, cv2, scipy, numpy" 2>/dev/null || { echo "   MISSING python packages (lpips, cv2, scipy, numpy) in $PY"; bad=1; }
SRC="$O/masters"; mkdir -p "$SRC"; miss=""
for c in ce4peo cejohn cekris px2ent px4ppl px5ppl px7ppl pxcrwd pxdown pxentr pxleav rc2to1 rcbck1 rcbck2 rcjoin rcleav rclook rcwalk; do
  ls "$SRC/${c}_"*_30.mp4 >/dev/null 2>&1 && continue
  f=$(find ~/Downloads -maxdepth 6 \( -name "${c}_1920x1080_30.mp4" -o -name "${c}_1280x720_30.mp4" \) -not -path "$WORK/*" 2>/dev/null | head -1)
  [ -n "$f" ] && ln -sf "$f" "$SRC/$(basename "$f")" || miss="$miss $c"
done
if [ -n "$miss" ]; then
  echo "   MISSING Step 8 masters under ~/Downloads:$miss"
  echo "   Download them from the Drive folder 'Step 8 master videos' (controller_data/README.md) into ~/Downloads."
  bad=1
fi
free=$(df -g "$WORK" | tail -1 | awk '{print $4}'); [ "$free" -ge 20 ] || { echo "   free disk ${free} GB (need 20)"; bad=1; }
[ $bad = 0 ] || { echo "== PRE-FLIGHT FAILED: nothing was run"; exit 1; }
echo "   masters: 18 found (links in $SRC)"
echo "-- password (Low Power Mode is switched with pmset), asked once:"; sudo -v || exit 1
( while true; do sudo -n -v 2>/dev/null; sleep 50; done ) & KEEP=$!
trap 'kill $KEEP 2>/dev/null; echo "== stopped $(date) - run ./e1_runs.sh again to continue"; exit 1' INT TERM
# ---------------- 1. decisions ----------------
echo; echo "== 1. the controller's decisions"
"$PY" "$D/e1_decide.py" "$D/data" "$O" > "$O/decisions.txt" || { echo "decisions FAILED"; exit 1; }
grep -E " ac | lpm " "$O/decisions.txt" | grep " a " | sed 's/^/   /'
echo "   (full list: $O/decisions.txt)"
# ---------------- 2. measurement program + check ----------------
if ! cmp -s "$D/duplex_bench.cpp" "$H/main.cpp" || [ ! -x "$B" ]; then
  echo; echo "== 2. building the measurement program in $H (a few minutes)"
  rm -rf "$H"; cp -R "$WORK/libmlvc/examples/minimal-fetchcontent" "$H"; cp "$D/duplex_bench.cpp" "$H/main.cpp"
  ( cd "$H" && cmake -S . -B build/ninja-release -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
      -DBUILD_SHARED_LIBS=OFF -DFETCHCONTENT_SOURCE_DIR_LIBMLVC="$WORK/libmlvc" > "$O/build.log" 2>&1 \
    && cmake --build build/ninja-release >> "$O/build.log" 2>&1 ) || { echo "BUILD FAILED, see $O/build.log"; tail -20 "$O/build.log"; exit 1; }
fi
[ -x "$TOOLS/ioe" ] || cc -O2 -o "$TOOLS/ioe" "$D/ioe.c" -framework CoreFoundation || { echo "ioe build FAILED"; exit 1; }
if [ ! -f "$O/check_ok" ]; then
  echo; echo "== 2. check: clip ce4peo, QP 26, every policy (a few minutes)"
  rm -f "$O/check.csv" "$O/check_faces.csv"
  caffeinate -ims "$PY" -u "$D/e1_quality.py" "$SRC" check || { echo "== CHECK FAILED"; exit 1; }
  "$PY" - "$O" <<'PY' || exit 1
import csv, sys, glob
O = sys.argv[1]
rows = list(csv.DictReader(open(f"{O}/check.csv")))
bad = []
for r in rows:
    if int(r["frames"]) != 300: bad.append(f"{r['policy']}: {r['frames']} frames")
    if int(r["i_frames"]) < int(r["segments"]): bad.append(f"{r['policy']}: {r['i_frames']} I-frames for {r['segments']} segments")
for f in glob.glob(f"{O}/flog/*/ce4peo_qp26_seg*.csv"):
    fl = list(csv.DictReader(open(f)))
    if not fl or fl[0]["type"] != "0": bad.append(f"{f}: does not start with an I-frame")
    a1 = "/bstar/" not in f and "/s540/" not in f
    for r in fl:
        if r["type"] == "0" and int(r["qp"]) != (18 if a1 else 26): bad.append(f"{f}: I-frame QP {r['qp']}"); break
ctl = [r for r in rows if r["policy"].startswith("ctl_")]
if not ctl or not any(int(r["frames_s720g"]) > 0 for r in ctl): bad.append("no controller policy used 720p on ce4peo")
print("   " + "\n   ".join(f"{r['policy']:<14} {float(r['kbps']):7.1f} kbps  display {float(r['psnr_y_display']):.2f}  face {float(r['face_psnr_y']):.2f}  "
                          f"segments {r['segments']}  I-frames {r['i_frames']}" for r in rows))
if bad: print("== CHECK FAILED:\n   " + "\n   ".join(bad)); sys.exit(1)
print("   check OK: every stream decodes all 300 frames, every segment starts with an I-frame, A1 on the controller's I-frames")
PY
  touch "$O/check_ok"
fi
# ---------------- 3-4. energy ----------------
lpm () { sudo -n pmset -a lowpowermode $1 >/dev/null 2>&1; echo "   Low Power Mode $1  ($(pmset -g | grep lowpowermode | awk '{print $2}'))"; }
"$PY" "$D/bat.py" "$E/battery.csv" & BAT=$!
"$TOOLS/thermal_log" >> "$E/thermal.csv" & THERM=$!
cleanup () { lpm 0; kill $BAT $THERM $KEEP 2>/dev/null; }
trap 'cleanup; echo "== stopped $(date) - run ./e1_runs.sh again to continue"; exit 1' INT TERM
A1="--qp-i-offset -8"; L32="--ltr-period 16 --ltr-recovery-period 2"
call () {  # $1 setting, $2 folder
  local c=$1 R=$2 S=60; rm -rf "$R"; mkdir -p "$R"
  "$TOOLS/ioe" 100 $(( (S + 45) * 10 )) "$R/ioe.csv" & IO=$!; sleep 3
  echo "t_start=$(now)" > "$R/t.txt"; echo "pct_start=$(pct)" >> "$R/t.txt"
  case $c in
    bstar) "$B" duplex $BL --enc-cu npu --dec-cu npu --fps 30 --seconds $S --warmup-frames 64 --out-dir "$R" 2> "$R.log";;
    s540)  cfg mlvcs_540p; "$B" duplex --input "$(camf mlvcs_540p)" --size $VSIZE --qp 26 --iframe-period 64 --bundles "$(bund mlvcs_540p)" \
             --incoming "$(incf mlvcs_540p)" --enc-cu npu --dec-cu npu $A1 --fps 30 --seconds $S --warmup-frames 64 --out-dir "$R" 2> "$R.log";;
    s720g) cfg mlvcs_720p; "$B" duplex --input "$(camf mlvcs_720p)" --size $VSIZE --qp 26 --iframe-period 64 --bundles "$(bund mlvcs_720p)" \
             --incoming "$(incf mlvcs_720p)" --enc-cu gpu --dec-cu npu $A1 $L32 --fps 30 --seconds $S --warmup-frames 64 --out-dir "$R" 2> "$R.log";;
  esac
  echo "t_end=$(now)" >> "$R/t.txt"; echo "pct_end=$(pct)" >> "$R/t.txt"; onac && echo "ac=1" >> "$R/t.txt" || echo "ac=0" >> "$R/t.txt"
  wait $IO 2>/dev/null
  echo "$(grep -oE "requested=[a-z]+ resolved=[a-z]+" "$R.log" | sort -u | tr '\n' ' ') battery $(pct) %"
}
done_run () { [ -s "$1/ioe.csv" ] && grep -q t_end "$1/t.txt" 2>/dev/null; }
idle () { done_run "$1" && return; mkdir -p "$1"; echo "   $(date +%I:%M:%S) idle 120 s"
  echo "t_start=$(now)" > "$1/t.txt"; "$TOOLS/ioe" 100 1200 "$1/ioe.csv"; echo "t_end=$(now)" >> "$1/t.txt"; }
block () {  # $1 state tag, $2 Low Power Mode 0/1, $3 need (bat/ac)
  local tag=$1 lp=$2 need=$3 conds=(bstar s540 s720g)
  echo; echo "== energy: $tag (Low Power Mode $lp)  $(date +%I:%M\ %p)  battery $(pct) %"; lpm $lp
  idle "$E/$tag/idle"
  for r in $(seq 1 $RUNS); do for i in 0 1 2; do c=${conds[$(( (i + r - 1) % 3 ))]}; R="$E/$tag/$c/r$r"
    done_run "$R" && { echo "   skip (done) $tag $c r$r"; continue; }
    if [ $need = bat ] && { onac || [ "$(pct)" -le 20 ]; }; then echo "   battery block stopped: charger back or battery <= 20 %"; lpm 0; return 1; fi
    if [ $need = ac ] && ! onac; then echo "   waiting for the charger"; until onac; do sleep 30; done; fi
    echo -n "   [$tag r$r] $(date +%I:%M:%S) $c  "; call $c "$R"; sleep $REST
  done; done
  lpm 0
}
lpm 0
if [ ! -f "$E/battery_done" ]; then
  if onac; then echo; echo "== 3. ENERGY ON BATTERY: UNPLUG THE CHARGER NOW (waiting up to 15 min)"; for i in $(seq 1 90); do onac || break; sleep 10; done; fi
  if onac; then echo "== still on AC: the battery part is skipped (run ./e1_runs.sh again later to do it)"; else
    echo "== on battery: $(pct) %"; sleep 30
    block battery 0 bat && block lpm 1 bat && touch "$E/battery_done"
  fi
  if ! onac; then echo; echo "== 4. PLUG THE CHARGER BACK IN NOW  $(date +%I:%M\ %p)"; until onac; do sleep 20; done
    echo "== charger connected; 5 min to settle"; sleep 300; fi
fi
block ac 0 ac
cleanup; trap - INT TERM
# ---------------- 5. quality ----------------
for pass in 1 2; do echo; echo "== 5. quality, pass $pass  $(date '+%I:%M %p')"; caffeinate -ims "$PY" -u "$D/e1_quality.py" "$SRC" || QFAIL=1; done
[ -n "$QFAIL" ] && echo "   (a quality pass reported a problem; the analysis below uses whatever finished, and running ./e1_runs.sh again resumes)"
# ---------------- 6. analysis ----------------
echo; echo "== 6. analysis  $(date '+%I:%M %p')"
"$PY" "$D/e1_tables.py"
mkdir -p "$O/results"; cp "$D/out_e1_runs.txt" "$O/results/" 2>/dev/null
echo "== E1 END  $(date '+%a %d %b %I:%M %p')"
