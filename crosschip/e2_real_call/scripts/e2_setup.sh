#!/bin/bash
# E2 SETUP, once on each laptop (about 5 min; any conditions). Builds the call program, makes the inputs, checks the
# model bundles and runs a 12 s loopback call on this Mac. On the M4 Pro it also writes the package for the M1:
# ~/Downloads/E2_pack_for_M1.tgz (the MLVC-S 540p and 720p bundles and the ce4peo master). On the M1 it
# reads that package from ~/Downloads. Console: out_e2_setup.txt
. "$(cd "$(dirname "$0")" && pwd)/e2_common.sh"
exec > >(tee "$D/out_e2_setup.txt") 2>&1
echo "== E2 setup on $TAG  $(date '+%a %d %b %I:%M %p')"; machine
bad=0; stop () { echo "== SETUP FAILED: $*"; exit 1; }
command -v ffmpeg >/dev/null || stop "ffmpeg missing: brew install ffmpeg, then run ./e2_setup.sh again"
for f in "$PY" "$TOOLS/analyze_run.py" "$WORK/bundles/mlvc" "$BSTAR_IN" "$WORK/libmlvc/examples/minimal-fetchcontent"; do
  [ -e "$f" ] || { echo "   MISSING $f"; bad=1; }; done
[ $bad = 0 ] || stop "files missing (above)"

# 1. bundles and clip
if [ $TAG = M4 ]; then
  M="$WORK/phase2/e1/masters"; SRCMP4=$(cd "$M" 2>/dev/null && ls ${CLIP}_*_30.mp4 2>/dev/null | head -1)
  [ -n "$SRCMP4" ] || stop "no $CLIP master in $M (E1's masters)"; SRCMP4=$("$PY" -c "import os,sys;print(os.path.realpath(sys.argv[1]))" "$M/$SRCMP4")
  CE=$(cd "$M" && ls ce4peo_*_30.mp4 | head -1); CE=$("$PY" -c "import os,sys;print(os.path.realpath(sys.argv[1]))" "$M/$CE")
  for b in mlvcs_540p mlvcs_720p; do ls "$WORK/bundles/$b/"*.tar >/dev/null 2>&1 || stop "no bundle in $WORK/bundles/$b"; done
  P=$(mktemp -d); mkdir -p "$P/E2_pack/bundles/mlvcs_540p" "$P/E2_pack/bundles/mlvcs_720p"
  cp "$WORK/bundles/mlvcs_540p/"*.tar "$P/E2_pack/bundles/mlvcs_540p/"; cp "$WORK/bundles/mlvcs_720p/"*.tar "$P/E2_pack/bundles/mlvcs_720p/"
  cp "$CE" "$P/E2_pack/"
  ( cd "$P/E2_pack" && shasum -a 256 bundles/*/*.tar *.mp4 > SHA256.txt )
  tar czf ~/Downloads/E2_pack_for_M1.tgz -C "$P" E2_pack; rm -rf "$P"
  echo "   package for the M1: ~/Downloads/E2_pack_for_M1.tgz ($(du -h ~/Downloads/E2_pack_for_M1.tgz | cut -f1)); send it to the M1 with the installer"
  # the plan must be E1's decision for px7ppl (rule a, AC)
  "$PY" - "$WORK/phase2/e1/decisions.csv" "$PLAN" <<'PYEOF'
import csv, sys
rows = [r for r in csv.DictReader(open(sys.argv[1])) if r["clip"] == "px7ppl" and r["rule"] == "a" and r["state"] == "ac"]
name = {"s540": "s540a1", "s540a1": "s540a1", "s720g": "s720g"}
plan = ",".join(f"{r['start']}:{name.get(r['key'], r['key'])}" for r in sorted(rows, key=lambda r: int(r["start"])))
print("   plan for px7ppl from E1:", plan, "(matches)" if plan == sys.argv[2] else f"DIFFERENT from the built-in {sys.argv[2]}")
PYEOF
else
  PK=$(find ~/Downloads -maxdepth 3 -name "E2_pack_for_M1.tgz" 2>/dev/null | head -1)
  [ -n "$PK" ] || stop "put E2_pack_for_M1.tgz (made on the M4 Pro) in ~/Downloads"
  P=$(mktemp -d); tar xzf "$PK" -C "$P"; ( cd "$P/E2_pack" && shasum -a 256 -c SHA256.txt >/dev/null ) || stop "the package is damaged: download it again"
  for b in mlvcs_540p mlvcs_720p; do mkdir -p "$WORK/bundles/$b"; cp "$P/E2_pack/bundles/$b/"*.tar "$WORK/bundles/$b/"; done
  mkdir -p "$OUT/masters"; cp "$P/E2_pack/"ce4peo_*_30.mp4 "$OUT/masters/"; SRCMP4=$(ls "$OUT/masters/"ce4peo_*_30.mp4 | head -1)
  cp "$P/E2_pack/SHA256.txt" "$OUT/pack_SHA256.txt"; rm -rf "$P"
  echo "   bundles from the M4 Pro installed (same files: checksums OK)"
fi
shasum -a 256 "$WORK/bundles/mlvc/"*.tar "$WORK/bundles/mlvcs_540p/"*.tar "$WORK/bundles/mlvcs_720p/"*.tar | tee "$OUT/${TAG}_bundles_sha256.txt"

# 2. inputs: the clip this laptop sends, at 540p and 720p (the baseline's command: lanczos, NV12, 300 frames)
for sz in 960x540 1280x720; do
  f="$IN/${CLIP}_$sz.nv12"; W=${sz%x*}; H=${sz#*x}
  if [ ! -s "$f" ]; then
    ffmpeg -v error -y -i "$SRCMP4" -frames:v 300 -vf "scale=$W:$H:flags=lanczos" -pix_fmt nv12 -f rawvideo "$f.part" && mv "$f.part" "$f" || stop "ffmpeg failed for $f"
  fi
  n=$(( $(stat -f %z "$f") / (W * H * 3 / 2) )); echo "   input $(basename "$f"): $n frames"; [ $n = 300 ] || stop "$f should have 300 frames"
done

# 3. the call program
H="$WORK/e2harness"
if ! cmp -s "$D/e2_call.cpp" "$H/main.cpp" || [ ! -x "$CALL" ]; then
  echo "   building the call program in $H (a few minutes)"
  rm -rf "$H"; cp -R "$WORK/libmlvc/examples/minimal-fetchcontent" "$H"; cp "$D/e2_call.cpp" "$H/main.cpp"
  ( cmake -S "$H" -B "$H/build/ninja-release" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
      -DBUILD_SHARED_LIBS=OFF -DFETCHCONTENT_SOURCE_DIR_LIBMLVC="$WORK/libmlvc" > "$OUT/build.log" 2>&1 \
    && cmake --build "$H/build/ninja-release" >> "$OUT/build.log" 2>&1 ) || { tail -25 "$OUT/build.log"; stop "build failed (log: $OUT/build.log)"; }
fi
echo "   call program: $CALL"
FW=/usr/libexec/ApplicationFirewall/socketfilterfw
if "$FW" --getglobalstate 2>/dev/null | grep -qi "enabled"; then
  echo "   the macOS firewall is on: allowing the call program to receive (password)"
  sudo "$FW" --add "$CALL" >/dev/null && sudo "$FW" --unblockapp "$CALL" >/dev/null && echo "   firewall: call program allowed" \
    || echo "   WARNING: could not add the call program to the firewall; if macOS asks to accept incoming connections, click Allow"
fi

# 4. loopback on this Mac: the controller call against itself (two endpoints, 12 s). Loads every model once (later
#    loads are faster) and checks that switching works: nothing lost, no decode failure. Four networks share one NE
#    here, so late frames are expected: this tests that the call works, not its speed.
cd "$OUT"; rm -rf ${TAG}_e2_loop_a ${TAG}_e2_loop_b
ST=$(( $(date +%s) + ${E2_LOOPLEAD:-120} ))
echo "   loopback (models load first, then 12 s of call; about 2.5 min)"
"$CALL" --peer 127.0.0.1 --port 5611 --listen-port 5610 $(callargs ctl) $COMMON --seconds 12 --start-at $ST --out-dir ${TAG}_e2_loop_a 2> ${TAG}_e2_loop_a.log & LA=$!
"$CALL" --peer 127.0.0.1 --port 5610 --listen-port 5611 $(callargs ctl) $COMMON --seconds 12 --start-at $ST --out-dir ${TAG}_e2_loop_b 2> ${TAG}_e2_loop_b.log
wait $LA
ok=1
for e in a b; do
  grep -E "resolved|init\) ms|done:|FAILED|rror" ${TAG}_e2_loop_$e.log | sed 's/^/     /'
  grep -q "decode failures 0" ${TAG}_e2_loop_$e.log && grep -q "(lost 0," ${TAG}_e2_loop_$e.log || ok=0
done
[ $ok = 1 ] || stop "loopback lost frames or failed to decode (see above)"
if [ -n "$TS" ]; then echo "   Tailscale: $("$TS" ip -4 2>/dev/null | head -1) (give this address to the other laptop)"; else echo "   Tailscale not found: install it from tailscale.com and sign in"; fi
echo "== SETUP OK on $TAG. Next: both laptops run ./e2_calls.sh <the other laptop's Tailscale address> <start time>"
