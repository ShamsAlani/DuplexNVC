#!/bin/bash
# Makes the 7 call-clip masters (rcleav rc2to1 rcbck1 rcbck2 rcjoin rclook rcwalk) for E1 from the 6 recordings
# (rcleav.mov rc2to1.mov rcback.mov rcjoin.mov rclook.mov rcwalk.mov, Drive folder "Our recorded call clips"),
# found anywhere under ~/Downloads. Same ffmpeg command, start times and frame counts as the repo's
# controller_data/scripts/s8_prep.py. Writes only into ~/Downloads/duplexnvc-baseline/phase2/e1/masters.
D=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$D"); . "$P/settings.sh"
exec > >(tee "$D/out_make_rc_masters.txt") 2>&1
eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null)"
OUT="$WORK/phase2/e1/masters"; mkdir -p "$OUT"; bad=0
for id_src_st in rcleav:rcleav:0 rc2to1:rc2to1:15 rcbck1:rcback:3 rcbck2:rcback:14 rcjoin:rcjoin:3 rclook:rclook:0 rcwalk:rcwalk:0; do
  IFS=: read id src st <<< "$id_src_st"
  out="$OUT/${id}_1280x720_30.mp4"
  want=$("$PY" -c "import json,sys; print(json.load(open('$D/data/meta.json'))['$id']['frames'])")
  if [ ! -s "$out" ]; then
    f=$(find ~/Downloads -maxdepth 6 -name "$src.mov" -not -path "$WORK/*" 2>/dev/null | head -1)
    [ -n "$f" ] || { echo "   MISSING $src.mov under ~/Downloads"; bad=1; continue; }
    ffmpeg -v error -y -ss "$st" -i "$f" -vf "setpts=N/(30*TB),crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale=1280:720:flags=lanczos" \
      -r 30 -frames:v "$want" -an -c:v libx264 -preset slow -crf 10 -pix_fmt yuv420p "$out.part.mp4" \
      && mv "$out.part.mp4" "$out" || { echo "   $id: ffmpeg FAILED"; rm -f "$out.part.mp4"; bad=1; continue; }
  fi
  got=$(ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=width,height,nb_read_frames -of csv=p=0 "$out")
  if [ "$got" = "1280,720,$want" ]; then echo "   ok $id  1280x720, $want frames (from $src.mov at $st s)"
  else echo "   $id WRONG: got $got, want 1280,720,$want"; rm -f "$out"; bad=1; fi
done
[ $bad = 0 ] && echo "== 7 call-clip masters ready in $OUT" || { echo "== NOT all made (see above)"; exit 1; }
