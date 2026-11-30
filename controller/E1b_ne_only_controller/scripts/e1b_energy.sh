#!/bin/bash
# Task 1 (E1b energy): MLVC-S 720p with both networks on the NE, with A1 (s720n), measured exactly as E1's energy:
# paced 30 fps duplex calls of 60 s, 5 runs per state, 60 s rest, idle (120 s) per state, chip energy from the counters
# (ioe), whole laptop from the battery (bat.py). Order: AC -> battery -> Low Power Mode on battery (asks you to unplug,
# then to plug back in). About 45 min. Resumable: run it again and finished runs are skipped.
# Output: phase2/e1b/energy/ and phase2/e1b/results/energy.csv (E1's rows + the new ones). Log: out_e1b_energy.txt
D=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$D"); . "$P/settings.sh"; . "$P/settings_phase2.sh"
exec > >(tee -a "$D/out_e1b_energy.txt") 2>&1
O="$WORK/phase2/e1b"; E="$O/energy"; B="$WORK/harness_a1/build/ninja-release/libmlvc_example"
mkdir -p "$E" "$O/results"; RUNS=${RUNS:-5}; REST=${REST:-60}
echo; echo "== E1b ENERGY (s720 NE + A1)  $(date '+%a %d %b %I:%M %p')"; sw_vers | tr '\n' ' '; echo; pmset -g batt | head -2 | tail -1
pct () { pmset -g batt | grep -oE '[0-9]+%' | head -1 | tr -d %; }
onac () { pmset -g batt | head -1 | grep -q "AC Power"; }
now () { "$PY" -c 'import time; print(f"{time.time():.3f}")'; }
bad=0
for f in "$B" "$TOOLS/ioe" "$TOOLS/thermal_log" "$TOOLS/analyze_run.py" "$P/e1/bat.py" "$P/e1/e1_tables.py" "$WORK/bundles/mlvcs_720p" \
         "$NV/cam_720p.nv12" "$INCD/mlvcs_720p-qp26/incoming.aus" "$WORK/phase2/e1/results/energy.csv"; do
  [ -e "$f" ] || { echo "   MISSING $f"; bad=1; }; done
pgrep -f "r0_selftest|e1_runs.sh|/r0 " >/dev/null && { echo "   another measurement is running (R0 self-test?): wait for it to finish"; bad=1; }
[ $bad = 0 ] || { echo "== PRE-FLIGHT FAILED: nothing was run"; exit 1; }
echo "-- password (Low Power Mode is switched with pmset), asked once:"; sudo -v || exit 1
( while true; do sudo -n -v 2>/dev/null; sleep 50; done ) & KEEP=$!
caffeinate -dims -w $$ &
lpm () { sudo -n pmset -a lowpowermode $1 >/dev/null 2>&1; echo "   Low Power Mode $1  ($(pmset -g | grep lowpowermode | awk '{print $2}'))"; }
"$PY" "$P/e1/bat.py" "$E/battery.csv" & BAT=$!
"$TOOLS/thermal_log" >> "$E/thermal.csv" & THERM=$!
cleanup () { lpm 0; kill $BAT $THERM $KEEP 2>/dev/null; }
trap 'cleanup; echo "== stopped $(date) - run ./e1b_energy.sh again to continue"; exit 1' INT TERM
cfg mlvcs_720p
call () {  # $1 folder
  local R=$1 S=60; rm -rf "$R"; mkdir -p "$R"
  "$TOOLS/ioe" 100 $(( (S + 45) * 10 )) "$R/ioe.csv" & IO=$!; sleep 3
  echo "t_start=$(now)" > "$R/t.txt"; echo "pct_start=$(pct)" >> "$R/t.txt"
  "$B" duplex --input "$(camf mlvcs_720p)" --size $VSIZE --qp 26 --iframe-period 64 --bundles "$(bund mlvcs_720p)" \
    --incoming "$(incf mlvcs_720p)" --enc-cu npu --dec-cu npu --qp-i-offset -8 --fps 30 --seconds $S --warmup-frames 64 --out-dir "$R" 2> "$R.log"
  echo "t_end=$(now)" >> "$R/t.txt"; echo "pct_end=$(pct)" >> "$R/t.txt"; onac && echo "ac=1" >> "$R/t.txt" || echo "ac=0" >> "$R/t.txt"
  wait $IO 2>/dev/null
  echo "$(grep -oE "requested=[a-z]+ resolved=[a-z]+" "$R.log" | sort -u | tr '\n' ' ') battery $(pct) %"
}
done_run () { [ -s "$1/ioe.csv" ] && grep -q t_end "$1/t.txt" 2>/dev/null; }
idle () { done_run "$1" && return; mkdir -p "$1"; echo "   $(date +%I:%M:%S) idle 120 s"
  echo "t_start=$(now)" > "$1/t.txt"; "$TOOLS/ioe" 100 1200 "$1/ioe.csv"; echo "t_end=$(now)" >> "$1/t.txt"; }
block () {  # $1 state tag, $2 Low Power Mode 0/1, $3 need (bat/ac)
  local tag=$1 lp=$2 need=$3
  echo; echo "== energy: $tag (Low Power Mode $lp)  $(date +%I:%M\ %p)  battery $(pct) %"; lpm $lp
  idle "$E/$tag/idle"
  for r in $(seq 1 $RUNS); do R="$E/$tag/s720n/r$r"
    done_run "$R" && { echo "   skip (done) $tag r$r"; continue; }
    if [ $need = bat ] && { onac || [ "$(pct)" -le 20 ]; }; then echo "   battery block stopped: charger back or battery <= 20 %"; lpm 0; return 1; fi
    if [ $need = ac ] && ! onac; then echo "   waiting for the charger"; until onac; do sleep 30; done; fi
    echo -n "   [$tag r$r] $(date +%I:%M:%S) s720n  "; call "$R"; sleep $REST
  done
  lpm 0
}
lpm 0
if ! onac; then echo "== PLUG THE CHARGER IN (the AC block comes first)"; until onac; do sleep 20; done; echo "== charger connected; 5 min to settle"; sleep 300; fi
block ac 0 ac
if [ ! -f "$E/battery_done" ]; then
  echo; echo "== UNPLUG THE CHARGER NOW  $(date +%I:%M\ %p)  (waiting up to 15 min)"
  for i in $(seq 1 90); do onac || break; sleep 10; done
  if onac; then echo "== still on AC: battery part skipped (run ./e1b_energy.sh again to do it)"; else
    echo "== on battery: $(pct) %"; sleep 30
    block battery 0 bat && block lpm 1 bat && touch "$E/battery_done"
  fi
  if ! onac; then echo; echo "== PLUG THE CHARGER BACK IN NOW  $(date +%I:%M\ %p)"; until onac; do sleep 20; done; echo "== charger connected"; fi
fi
cleanup; trap - INT TERM
echo; echo "== analysis"
"$PY" - "$E" "$WORK/phase2/e1/results/energy.csv" "$O/results/energy.csv" "$P/e1" "$TOOLS" <<'PY'
import csv, os, sys
E, E1CSV, OUTCSV, D, TOOLS = sys.argv[1:6]
sys.path[:0] = [D, TOOLS]
import e1_tables as T
T.E = E
T.DESC = {"s720n": "MLVC-S 720p (NE-NE, A1)"}
rows = T.energy()
import analyze_run as A
old = list(csv.DictReader(open(E1CSV)))
fields = list(old[0].keys())
for extra in ("p99_E_ms", "p99_D_ms"):
    if extra not in fields: fields.append(extra)
new = []
for (tag, c), r in rows.items():
    p99 = {"E": [], "D": []}
    for o in sorted(os.listdir(f"{E}/{tag}/{c}")):
        try:
            m, fr = A.load(f"{E}/{tag}/{c}/{o}")
            for d in "ED": p99[d].append(A.direction_summary(m, fr, d)["latency_ms_p99"])
        except Exception: pass
    r["p99_E_ms"] = round(max(p99["E"]), 1) if p99["E"] else ""; r["p99_D_ms"] = round(max(p99["D"]), 1) if p99["D"] else ""
    new.append({k: r.get(k, "") for k in fields})
with open(OUTCSV, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(old + new)
name = {"ac": "AC", "battery": "battery", "lpm": "Low Power Mode"}
print("   energy per frame pair (chip, mJ, median of runs; min-max), late sent/received %, p99 sent/received ms, laptop mJ on battery")
for r in old + new:
    try: line = f"   {name.get(r['state'], r['state']):<15} {r['desc']:<34} {float(r['chip_mJ']):7.1f} ({float(r['chip_min']):.1f}-{float(r['chip_max']):.1f})"
    except Exception: continue
    late = f"  late {float(r['late_E']):.2f}/{float(r['late_D']):.2f}" if r.get("late_E") not in ("", None) else ""
    p99 = f"  p99 {r['p99_E_ms']}/{r['p99_D_ms']}" if r.get("p99_E_ms") else ""
    lap = f"  laptop {float(r['laptop_mJ']):.1f}" if r.get("laptop_mJ") not in ("", None) else ""
    print(line + late + p99 + lap)
print(f"   written: {OUTCSV}")
PY
echo "== E1b ENERGY END  $(date '+%I:%M %p')"
