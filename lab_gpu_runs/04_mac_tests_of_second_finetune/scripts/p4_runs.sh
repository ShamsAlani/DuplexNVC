#!/bin/bash
# Lab GPU Runs, part 4: the second fine-tune's models on the Mac (about 3.5 h; the first answer after about 1.5 h).
#   1. checkpoints <run>_epo19.ckpt (20 epochs) from ~/Downloads, the shared release lab-gpu-models, or the lab releases
#   2. conversion to Core ML (640x368, as baseline experiment 08); B1 models use the converter entry dmc61sbr_reglu_b1
#   3. a 30-frame sanity check per model (decodes; bitrate at most 2x released MLVC's at QP 26)
#   4. experiment 11's job per model: 20 VCD evaluation clips x QP 16/24/32/40, NE and GPU (4 pairs),
#      I-frame every 64 (main) and every 32 (i32); RESUMABLE
#   5. analysis after each model: quality and drift against released MLVC and against the paired control
# Order: the 32-frame pair first (the main comparison), then B1 and the two controls of the 16-frame group (noise).
# Charger in, lid open, Wi-Fi on for step 1. Output: ~/Downloads/duplexnvc-baseline/phase2/p4/
D=$(cd "$(dirname "$0")" && pwd); . "$D/../settings.sh"
exec > >(tee -a "$D/out_p4.txt") 2>&1
P4M=${P4_MODELS:-r2_control_f32_e19 r2_b1_f32_e19 r2_b1_e19 r2_control_e19 r2_control_s2_e19}
O="$WORK/phase2/p4"; CK="$WORK/tierb/ckpt"; mkdir -p "$O/logs" "$CK"
CV="$WORK/mlvc-tools/video"; CFG="$CV/conversion/_full_model/model_configs.yaml"
echo; echo "== PART 4 START  $(date '+%a %d %b %I:%M %p')   models: $P4M"
bad=0
for f in "$CV/convert.py" "$CFG" "$WORK/bundles/mlvc" "$WORK/data/split.json" "$WORK/phase2/5/r.csv" "$D/../5"; do
  [ -e "$f" ] && echo "   ok  $f" || { echo "   MISSING  $f"; bad=1; }
done
grep -q "^dmc61sbr_reglu_b1:" "$CFG" && echo "   ok  converter entry dmc61sbr_reglu_b1" || { echo "   MISSING converter entry dmc61sbr_reglu_b1 (added by the part-2 test)"; bad=1; }
command -v uv >/dev/null || export PATH=~/.local/bin:$PATH
command -v uv >/dev/null && echo "   ok  uv" || { echo "   MISSING uv"; bad=1; }
[ $bad = 0 ] || { echo "== PRE-FLIGHT FAILED: nothing was run"; exit 1; }

ckname () { [[ $1 =~ ^(.+)_e([0-9]+)$ ]] && echo "${BASH_REMATCH[1]}_epo${BASH_REMATCH[2]}.ckpt"; }

echo "== 1. checkpoints"
MISS=""
for m in $P4M; do
  n=$(ckname $m); p="$CK/$n"
  if [ -s "$p" ]; then echo "   $n: have it"; continue; fi
  f=$(find ~/Downloads -maxdepth 3 -name "$n" -size +10M -not -path "*/duplexnvc-baseline/*" 2>/dev/null | head -1)
  if [ -n "$f" ]; then ln -sf "$f" "$p"; echo "   $n: using $f"; continue; fi
  MISS="$MISS $n"
done
if [ -n "$MISS" ]; then
  "$PY" - "$CK" $MISS <<'P'
import json, os, subprocess, sys
ck, names = sys.argv[1], sys.argv[2:]
urls = {}
for repo in ("ShamsAlani/DuplexNVC-lab", "ShamsAlani/DuplexNVC"):          # the shared release last, so it wins
    out = subprocess.run(["curl", "-sS", "-L", "--fail", "-m", "60", "-H", "Accept: application/vnd.github+json",
                          f"https://api.github.com/repos/{repo}/releases?per_page=100"], capture_output=True, text=True)
    if out.returncode:
        print(f"   cannot list the releases of {repo} ({out.stderr.strip()[:150]})"); continue
    for r in sorted(json.loads(out.stdout), key=lambda r: r.get("published_at") or ""):
        for a in r.get("assets", []):
            if a.get("state", "uploaded") == "uploaded":
                urls[a["name"]] = (a["browser_download_url"], f"{repo} {r['tag_name']}", a["size"])
for n in names:
    if n not in urls:
        print(f"   {n}: not on any release"); continue
    u, tag, size = urls[n]; p = os.path.join(ck, n)
    print(f"   {n}: downloading from {tag} ({size / 1e6:.0f} MB)", flush=True)
    rc = subprocess.run(["curl", "-sS", "-L", "--fail", "--retry", "5", "-o", p + ".part", u]).returncode
    if rc == 0 and os.path.getsize(p + ".part") == size:
        os.replace(p + ".part", p)
    else:
        print(f"   {n}: DOWNLOAD FAILED")
P
  MISS=""; for m in $P4M; do n=$(ckname $m); [ -s "$CK/$n" ] || MISS="$MISS $n"; done
fi
[ -z "$MISS" ] || { echo "   NOT FOUND:$MISS  (Wi-Fi on? run this script again)"; exit 1; }

echo "== 2. conversion to Core ML (640x368)"
for m in $P4M; do
  ck="$CK/$(ckname $m)"; dst="$WORK/bundles/tb_$m"; ver=dmc61sbr_reglu
  case $m in *b1*) ver=dmc61sbr_reglu_b1;; esac
  if ls "$dst"/*.tar >/dev/null 2>&1 && [ "$(cat "$dst/.from" 2>/dev/null)" = "$ck $ver" ]; then echo "   $m: already converted"; continue; fi
  echo "   $m: $ver  ($(date '+%I:%M %p'))"
  ( cd "$CV" && uv run convert.py bundle --model-version $ver --weights-path "$ck" --weights-version psnr_v1 \
      --model-input-sizes 640x368 --mlvc-version v0.1 --model-type coreml --target-device apple ) > "$O/logs/convert_$m.log" 2>&1
  tarf="$CV/output/model_bundles/${ver}-psnr_v1-coreml-apple-v0.1.tar"
  if ! grep -q "Archive created: .*${ver}-psnr_v1-coreml-apple-v0.1.tar" "$O/logs/convert_$m.log"; then
    echo "   $m: CONVERSION FAILED:"; tail -15 "$O/logs/convert_$m.log"; continue
  fi
  rm -rf "$dst"; mkdir -p "$dst"; cp "$tarf" "$dst/"; echo "$ck $ver" > "$dst/.from"; echo "   $m: ok"
done

echo "== 3. sanity check (30 frames, NE, QP 26; fails if frames are missing or the bitrate is over 2x released MLVC's)"
OKM=""; REFK=""
for m in released $P4M; do
  b="$WORK/bundles/tb_$m"; [ $m = released ] && b="$WORK/bundles/mlvc"
  ls "$b"/*.tar >/dev/null 2>&1 || { echo "   $m: no bundle, skipped"; continue; }
  r=$("$PY" - "$MLVC" "$b" "$O/sanity_$m" <<'P'
import json, os, subprocess, sys, numpy as np
mlvc, b, wd = sys.argv[1:4]; os.makedirs(wd, exist_ok=True)
W = os.path.expanduser("~/Downloads/duplexnvc-baseline")
c6 = json.load(open(f"{W}/data/split.json"))["evaluation"][0][:6]
fb = 640 * 360 * 3 // 2
open(f"{wd}/in.nv12", "wb").write(open(f"{W}/phase2/5/in/{c6}_360p.nv12", "rb").read(fb * 30))
e = subprocess.run([mlvc, "encode", "--model-bundles-dir", b, "--compute-unit", "npu", "--input", f"{wd}/in.nv12", "--input-width", "640",
                    "--input-height", "360", "--output", f"{wd}/s.mlvc", "--qp", "26", "--iframe-period", "64"], capture_output=True, text=True)
d = subprocess.run([mlvc, "decode", "--model-bundles-dir", b, "--compute-unit", "npu", "--input", f"{wd}/s.mlvc", "--output", f"{wd}/d.nv12"],
                   capture_output=True, text=True)
if e.returncode or d.returncode or not os.path.exists(f"{wd}/d.nv12"):
    print("FAIL", (e.stderr + d.stderr)[-300:].replace("\n", " ")); sys.exit()
S = np.fromfile(f"{wd}/in.nv12", np.uint8).reshape(-1, fb)[:, :640 * 360].astype(float)
X = np.fromfile(f"{wd}/d.nv12", np.uint8).reshape(-1, fb)[:, :640 * 360].astype(float)
k = min(len(S), len(X)); p = [10 * np.log10(255 ** 2 / max(1e-9, ((S[i] - X[i]) ** 2).mean())) for i in range(k)]
print(f"{k} {np.mean(p):.3f} {os.path.getsize(f'{wd}/s.mlvc') * 8 / 1000 / (k / 30):.1f}")
for f in ("in.nv12", "d.nv12"):
    os.remove(f"{wd}/{f}")
P
)
  echo "   $m: $r  (frames, PSNR-Y dB, kbps)"
  case "$r" in FAIL*) continue;; esac
  if [ $m = released ]; then REFK=$(echo $r | awk '{print $3}'); continue; fi
  ok=$(awk -v k="$(echo $r | awk '{print $3}')" -v kr="${REFK:-0}" -v n="$(echo $r | awk '{print $1}')" 'BEGIN{print (n==30 && k<=2*kr)?1:0}')
  [ "$ok" = 1 ] && OKM="$OKM $m" || echo "   $m: FAILS the sanity check: not measured"
done
[ -n "$OKM" ] || { echo "== no model passed the sanity check"; exit 1; }

echo "== 4. quality and drift:$OKM"
for m in $OKM; do
  for pass in 1 2; do P4_OK="$m" caffeinate -ims "$PY" -u "$D/p4_runner.py"; done
  echo "== analysis after $m  $(date '+%I:%M %p')"; "$PY" "$D/p4_tables.py"
done
cp "$D/out_p4.txt" "$O/results/" 2>/dev/null
echo "== PART 4 END  $(date '+%a %d %b %I:%M %p')"
