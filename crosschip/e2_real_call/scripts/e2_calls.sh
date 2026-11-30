#!/bin/bash
# E2: REAL CALLS between the M4 Pro and the M1 over the internet (Tailscale). Run the SAME command on both
# laptops, each with the OTHER laptop's Tailscale address and the SAME start time, at least 3 min before that time:
#     ./e2_calls.sh 100.101.102.103 10:45pm
# Then do nothing: at the start time a 10 s test call runs, then 12 calls of 60 s, one after the other (~28 min):
#     3 rounds x { B* (full MLVC 360p, NE-NE), MLVC-S 540p + A1 (NE-NE), MLVC-S 720p (GPU encoder, A1 + A2),
#                  the controller (switches between those two by E1's plan, rule a) }, the order rotated each round.
# Each call: frames.csv (every frame sent and received), clock.csv, run.txt, summary.json, the streams sent and
# received, the call's console log, UDP counters before and after. Before the calls: machine, power, Wi-Fi, Tailscale
# path (direct or relayed), ping, clock check. At the end: results/ (tables) and ~/Downloads/E2_results_<M4|M1>_<time>.zip
# (everything except the video streams, which stay in the session folder) to send to the other person. Console: out_e2_calls.txt
. "$(cd "$(dirname "$0")" && pwd)/e2_common.sh"
exec > >(tee -a "$D/out_e2_calls.txt") 2>&1
PEER=$1; WHEN=$2
[ -n "$PEER" ] && [ -n "$WHEN" ] || { echo "usage: ./e2_calls.sh <other laptop's Tailscale address> <start time, e.g. 10:45pm>"; exit 2; }
T0=$("$PY" - "$WHEN" <<'PYEOF'
import sys, datetime as dt, re
s = sys.argv[1].strip().lower().replace(" ", "")
m = re.fullmatch(r"(\d{1,2})[:.](\d{2})(am|pm)?", s)
if not m: sys.exit(1)
h, mi, ap = int(m[1]), int(m[2]), m[3]
if ap == "pm" and h < 12: h += 12
if ap == "am" and h == 12: h = 0
now = dt.datetime.now(); t = now.replace(hour=h, minute=mi, second=0, microsecond=0)
if t < now - dt.timedelta(minutes=5): t += dt.timedelta(days=1)
print(int(t.timestamp()))
PYEOF
) || { echo "could not read the start time '$WHEN' (write it like 10:45pm or 22:45)"; exit 2; }
NOW=$(date +%s); LEFT=$(( T0 - NOW ))
[ $LEFT -ge ${E2_MINLEFT:-150} ] || { echo "the start time $(date -r $T0 '+%I:%M %p') is only $LEFT s away: choose one at least 3 min ahead, the same on both laptops"; exit 2; }
[ $LEFT -le 10800 ] || { echo "the start time is more than 3 h away: check it"; exit 2; }
[ -x "$CALL" ] || { echo "no call program: run ./e2_setup.sh first"; exit 1; }
for f in "$IN/${CLIP}_960x540.nv12" "$IN/${CLIP}_1280x720.nv12" "$WORK/bundles/mlvcs_540p" "$WORK/bundles/mlvcs_720p"; do
  [ -e "$f" ] || { echo "MISSING $f: run ./e2_setup.sh first"; exit 1; }; done

# the schedule, identical on both laptops: test call at T0 (10 s); call i (1..12) at T0 + 90 + (i-1)*130 (60 s each)
ORDER=(bstar s540a1 s720g ctl  s540a1 s720g ctl bstar  s720g ctl bstar s540a1)
FIRST=${E2_FIRST:-90}; SLOT=${E2_SLOT:-130}; LEAD=${E2_LEAD:-45}; SEC=${E2_SEC:-60}
SESSION="${TAG}_e2_$(date -r $T0 +%Y%m%d_%H%M)"; S="$OUT/$SESSION"; mkdir -p "$S"; cd "$S"
END=$(( T0 + FIRST + 11 * SLOT + SEC + 10 ))
echo; echo "== E2 CALLS on $TAG with $PEER  $(date '+%a %d %b %I:%M:%S %p')"
echo "   start $(date -r $T0 '+%I:%M %p'): test call, then 12 calls; last call ends about $(date -r $END '+%I:%M %p'). Session: $S"
PKG=$(cat "$D/e2_call.cpp" "$D/e2_common.sh" "$D/e2_calls.sh" | shasum -a 256 | cut -c1-8)
echo "   package version $PKG (must be the same on both laptops)"
echo "   leave this laptop alone, charger in, lid open, Wi-Fi on; do not use the internet on it or stream on your home network"
caffeinate -dims -w $$ & 
# ---------- before the calls ----------
{
  echo "session=$SESSION"; echo "tag=$TAG"; echo "peer=$PEER"; echo "t0_epoch=$T0"; echo "launched=$(date '+%F %T %z')"
  echo "my_tailscale_ip=$([ -n "$TS" ] && "$TS" ip -4 2>/dev/null | head -1)"; echo "plan=$PLAN"; echo "clip=$CLIP"
  echo "order=${ORDER[*]}"; echo "package=$PKG"; echo "slot_s=$SLOT"; echo "seconds=$SEC"
} > session.txt
{
  echo "== machine"; machine
  echo "== power"; pmset -g batt; pmset -g | grep -E "lowpowermode|powermode"
  echo "== thermal"; pmset -g therm 2>/dev/null
  echo "== clock (Set time automatically must be on)"; systemsetup -getusingnetworktime 2>/dev/null; sntp -t 2 time.apple.com 2>&1 | tail -2
  echo "== firewall"; /usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>/dev/null
  echo "== Wi-Fi"; system_profiler SPAirPortDataType 2>/dev/null | sed -n '/Current Network Information:/,/Other Local Wi-Fi Networks:/p' | head -16
  echo "== network interfaces"; ifconfig | grep -E "^[a-z]|inet " | grep -B1 "inet " | grep -v -- "--"
  if [ -n "$TS" ]; then
    echo "== Tailscale status"; "$TS" status 2>&1 | head -10
    echo "== Tailscale ping (direct = 'via <ip>:<port>', relayed = 'via DERP')"; "$TS" ping -c 10 "$PEER" 2>&1 | tail -6
    echo "== Tailscale netcheck"; "$TS" netcheck 2>&1 | head -14
  else echo "== Tailscale CLI not found"; fi
  echo "== ping"; ping -c 20 -i 0.2 "$PEER" 2>&1 | tail -3
  echo "== other apps running"; osascript -e 'tell application "System Events" to get name of (processes where background only is false)' 2>/dev/null
} > pre_checks.txt 2>&1
grep -E "AC Power|Battery Power|via|round-trip|packet loss|lowpowermode|offset|\+[0-9.]+ \+/-|DERP latency" pre_checks.txt | head -12 | sed 's/^/   /'
pmset -g batt | head -1 | grep -q "AC Power" || echo "   WARNING: on battery: plug the charger in"
TL=""; [ -x "$TOOLS/thermal_log" ] && { "$TOOLS/thermal_log" > thermal.csv 2>/dev/null & TL=$!; }
udp () { netstat -s -p udp 2>/dev/null | grep -E "datagrams received|dropped due to full socket buffers|dropped due to no socket|datagrams output" | sed 's/^ *//' | tr '\n' ';'; }

# ---------- the calls ----------
run_call () {  # n kind round start seconds
  local n=$1 kind=$2 r=$3 st=$4 sec=$5
  local L; L=$(printf "%s_c%02d_%s_r%s" "$TAG" "$n" "$kind" "$r"); [ "$n" = 0 ] && L="${TAG}_c00_test"
  while [ $(( $(date +%s) )) -lt $(( st - LEAD )) ]; do sleep 1; done
  if [ $(date +%s) -ge $(( st - ${E2_SKIPM:-15} )) ]; then echo "   $L: SKIPPED (behind schedule: too late to load the models before its start)"; return; fi
  echo; echo "-- [$n/12] $L  $(date -r $st '+%I:%M:%S %p')  ($kind)"
  local u0; u0=$(udp)
  "$CALL" --peer "$PEER" --port ${E2_PORT:-5600} --listen-port ${E2_LISTEN:-5600} $(callargs $kind) $COMMON --seconds $sec --start-at $st --out-dir "$L" 2> "$L.log"
  echo "rc=$?" >> "$L.log"
  { echo "udp_before=$u0"; echo "udp_after=$(udp)"; echo "kind=$kind"; echo "round=$r"; echo "n=$n"; } > "$L/extra.txt"
  grep -E "past|FAILED|rror" "$L.log" | head -3 | sed 's/^/   /'
  [ -f "$L/run.txt" ] && "$PY" "$D/call_sum.py" "$L" "$TOOLS" 2>&1 | sed 's/^/   /'
}
run_call 0 bstar 0 $T0 10
for i in $(seq 1 12); do
  r=$(( (i - 1) / 4 + 1 ))
  run_call $i ${ORDER[$((i-1))]} $r $(( T0 + FIRST + (i - 1) * SLOT )) $SEC
done
[ -n "$TL" ] && kill $TL 2>/dev/null
{ echo "== after the calls  $(date)"; pmset -g batt; pmset -g therm 2>/dev/null; [ -n "$TS" ] && "$TS" ping -c 5 "$PEER" 2>&1 | tail -3; } > post_checks.txt 2>&1

# ---------- tables and the zip for the other person ----------
echo; "$PY" "$D/e2_sum.py" "$S" | tee "$S/e2_summary.txt"
Z=~/Downloads/E2_results_${TAG}_$(date -r $T0 +%Y%m%d_%H%M).zip
( cd "$OUT" && zip -qr "$Z" "$SESSION" -x "*.nv12" "*.mlvc" "*.aus" ) && echo "== zip for the other laptop and for the repository: $Z ($(du -h "$Z" | cut -f1))"
echo "== E2 END  $(date '+%I:%M %p')"
