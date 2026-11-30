#!/bin/bash
# Lab GPU Runs, Mac test of the fine-tuned models: quality and drift of the fine-tuned models against each other and against released MLVC.
#   1. finds the models (<run>_epo199.ckpt) here or in ~/Downloads, or downloads them from the public repository's releases
#   2. converts each to a Core ML bundle at 640x368 (B*'s size) with MLVC's converter, as baseline experiment 08;
#      B1's gate functions (hard_tanh memory, hard_sigmoid gates) are added to the converter's model list
#   3. a 30-frame sanity check per bundle (decodes; bitrate at most twice released MLVC's, i.e. a stable chain)
#   4. baseline experiment 11's procedure for every model: 20 VCD evaluation clips x QP 16/24/32/40, encoder on
#      NE/GPU/CPU x decoder on NE/GPU/CPU (9 pairs): quality, failures, drift. RESUMABLE.
#   5. the analysis (BD-rate against control and released MLVC; drift per pair)
# Models: TB_MODELS="control b1" (default); e.g. TB_MODELS="b1gate b2p25 b2p75 control_s2 b1_e399" ./tierb_runs.sh
#   (<run> = its epoch-199 checkpoint; <run>_e<N> = epoch N, so b1_e399 is Run 6)
# Quick screen: TB_UNITS="npu gpu" leaves out the CPU (4 pairs instead of 9, about a third of the time); its results
#   go to phase2/tierb/<model>_ne_gpu/, so the full run later starts from scratch
# Wi-Fi on for step 1. Quality only: no quiet mode. Charger in, lid open. ~1.5 h per model. Output: phase2/tierb/
D=$(cd "$(dirname "$0")" && pwd); . "$D/../settings.sh"
exec > >(tee -a "$D/out_tierb_runs.txt") 2>&1
TBM=${TB_MODELS:-control b1}
O="$WORK/phase2/tierb"; CK="$WORK/tierb/ckpt"; mkdir -p "$O/logs" "$CK"
CV="$WORK/mlvc-tools/video"; CFG="$CV/conversion/_full_model/model_configs.yaml"
echo; echo "== TIER B START  $(date '+%a %d %b %I:%M %p')   models: $TBM"
bad=0
for f in "$CV/convert.py" "$CFG" "$WORK/bundles/mlvc" "$WORK/data/split.json" "$WORK/phase2/5/r.csv"; do
  [ -e "$f" ] && echo "   ok  $f" || { echo "   MISSING  $f"; bad=1; }
done
command -v uv >/dev/null || { [ -x ~/.local/bin/uv ] && export PATH=~/.local/bin:$PATH; }
command -v uv >/dev/null && echo "   ok  uv" || { echo "   MISSING uv (the converter runs with uv)"; bad=1; }
[ $bad = 0 ] || { echo "== PRE-FLIGHT FAILED: nothing was run"; exit 1; }

# --- 1. models ----------------------------------------------------------------------------------------------------
# Order: (a) a copy already in $CK or in ~/Downloads; (b) curl from the releases of the public repository
# ShamsAlani/DuplexNVC (release lab-gpu-models mirrors the lab's releases); (c) otherwise the missing files are
# listed and the script stops before anything else runs.
echo "== 1. models"
ckname () { if [[ $1 =~ ^(.+)_e([0-9]+)$ ]]; then echo "${BASH_REMATCH[1]}_epo${BASH_REMATCH[2]}.ckpt"; else echo "${1}_epo199.ckpt"; fi; }
MISS=""
for m in $TBM; do
  n=$(ckname $m); p="$CK/$n"
  if [ -s "$p" ]; then echo "   $n: have it"; continue; fi
  f=$(find ~/Downloads -maxdepth 3 -name "$n" -size +10M -not -path "*/duplexnvc-baseline/*" 2>/dev/null | head -1)
  if [ -n "$f" ]; then ln -sf "$f" "$p"; echo "   $n: using $f"; continue; fi
  MISS="$MISS $n"
done
if [ -n "$MISS" ]; then   # the public repository's release (lab-gpu-models, a mirror of the lab releases): curl, no login
  "$PY" - "$CK" $MISS <<'P'
import json, os, subprocess, sys
ck, names = sys.argv[1], sys.argv[2:]
out = subprocess.run(["curl", "-sS", "-L", "--fail", "-m", "60", "-H", "Accept: application/vnd.github+json",
                      "https://api.github.com/repos/ShamsAlani/DuplexNVC/releases?per_page=100"], capture_output=True, text=True)
if out.returncode:
    print(f"   cannot list the releases of ShamsAlani/DuplexNVC ({out.stderr.strip()[:200]}); Wi-Fi on?"); sys.exit()
urls = {}
for r in sorted(json.loads(out.stdout), key=lambda r: r.get("published_at") or ""):
    for a in r.get("assets", []):
        if a.get("state", "uploaded") == "uploaded":
            urls[a["name"]] = (a["browser_download_url"], r["tag_name"], a["size"])
for n in names:
    if n not in urls:
        print(f"   {n}: not on a release of ShamsAlani/DuplexNVC yet"); continue
    u, tag, size = urls[n]; p = os.path.join(ck, n)
    print(f"   {n}: downloading from release {tag} ({size / 1e6:.0f} MB)", flush=True)
    rc = subprocess.run(["curl", "-sS", "-L", "--fail", "--retry", "5", "-o", p + ".part", u]).returncode
    if rc == 0 and os.path.getsize(p + ".part") == size:
        os.replace(p + ".part", p)
    else:
        print(f"   {n}: DOWNLOAD FAILED")
P
  MISS=""; for m in $TBM; do n=$(ckname $m); [ -s "$CK/$n" ] || MISS="$MISS $n"; done
fi
if [ -n "$MISS" ]; then
  echo "   NOT FOUND:$MISS"
  echo "   Not on the release yet (is the mirror still uploading?), or the download failed. Start this script again"
  echo "   when they are there; or download them from https://github.com/ShamsAlani/DuplexNVC/releases into ~/Downloads."
  echo "   Nothing else was run."
  exit 1
fi
ls -l "$CK"

# --- 2. conversion -----------------------------------------------------------------------------------------------
echo "== 2. conversion to Core ML (640x368)"
# converter entries for the changed networks (added once; the released entries are not touched)
if ! grep -q "^dmc61sbr_reglu_b1:" "$CFG"; then
  cp "$CFG" "$O/model_configs.yaml.before_tierb"
  ( cd "$CV" && uv run python - "$CFG" ) <<'P'
import sys, yaml
p = sys.argv[1]; c = yaml.safe_load(open(p))
b = dict(c["dmc61sbr_reglu"]); b["params"] = dict(b["params"], memory_activation="hard_tanh", gate_activation="hard_sigmoid")
g = dict(b); g["params"] = dict(b["params"], input_gate=True)
with open(p, "a") as f:
    f.write("\n# Tier B (added by tierb_runs.sh): B1 = piecewise-linear gate functions; B1 + input gate\n")
    yaml.safe_dump({"dmc61sbr_reglu_b1": b, "dmc61sbr_reglu_b1gate": g}, f, sort_keys=False)
print("   converter entries dmc61sbr_reglu_b1, dmc61sbr_reglu_b1gate added")
P
fi
# the converter's test clip at 640x360 (Lanczos from the 1080p MP4, as baseline experiment 08)
ID=0380a333cb0fef69001fb4260e2a705f; TD=~/mlvc/data/VCD/yuv/640x360_30fps/s1; TF="$TD/${ID}_640x360_30fps.yuv"; mkdir -p "$TD"
[ -s "$TF" ] || ffmpeg -v error -i "$WORK/data/vcd_1080p/mp4/th/${ID}_1920x1080_30.mp4" -vf scale=640:360:flags=lanczos -pix_fmt yuv420p -f rawvideo "$TF"
conv () {  # conv <run>
  local run=$1 base=$1 ep=199 ver=dmc61sbr_reglu
  if [[ $run =~ ^(.+)_e([0-9]+)$ ]]; then base=${BASH_REMATCH[1]}; ep=${BASH_REMATCH[2]}; fi
  local ck="$CK/${base}_epo${ep}.ckpt" dst="$WORK/bundles/tb_$run"
  case $base in b1) ver=dmc61sbr_reglu_b1;; b1gate) ver=dmc61sbr_reglu_b1gate;; esac
  [ -s "$ck" ] || { echo "   $run: no checkpoint, skipped"; return; }
  if [ $base = b1gate ] && ! grep -q input_gate "$CV/src/models/dmc_6/dmc_61sb.py"; then   # the lab's input-gate option
    ( cd "$CV" && uv run python "$D/patch_input_gate.py" "$CV" ) > "$O/logs/patch_input_gate.log" 2>&1 || { echo "   b1gate: patch failed"; return; }
  fi
  if ls "$dst"/*.tar >/dev/null 2>&1 && [ "$dst/.from" -nt "$ck" ] && [ "$(cat "$dst/.from")" = "$ck $ver" ]; then echo "   $run: bundle already converted"; return; fi
  echo "   $run: $ver  ($(date '+%I:%M %p'))"
  ( cd "$CV" && uv run convert.py bundle --model-version $ver --weights-path "$ck" --weights-version psnr_v1 \
      --model-input-sizes 640x368 --mlvc-version v0.1 --model-type coreml --target-device apple ) > "$O/logs/convert_$run.log" 2>&1
  local tarf="$CV/output/model_bundles/${ver}-psnr_v1-coreml-apple-v0.1.tar"
  if ! grep -q "Archive created: .*${ver}-psnr_v1-coreml-apple-v0.1.tar" "$O/logs/convert_$run.log"; then
    echo "   $run: CONVERSION FAILED, last lines of $O/logs/convert_$run.log:"; tail -15 "$O/logs/convert_$run.log"; return
  fi
  rm -rf "$dst"; mkdir -p "$dst"; cp "$tarf" "$dst/"; echo "$ck $ver" > "$dst/.from"
  echo "   $run: ok  $(ls -lh "$dst"/*.tar | awk '{print $5}')"
}
for m in $TBM; do conv $m; done

# --- 3. sanity check: 30 frames, NE, QP 26 ------------------------------------------------------------------------
echo "== 3. sanity check (30 frames of the first evaluation clip, encoder and decoder on the NE, QP 26; fails if frames are missing or the bitrate is over twice released MLVC's)"
OKM=""
for m in released $TBM; do
  b="$WORK/bundles/tb_$m"; [ $m = released ] && b="$WORK/bundles/mlvc"
  [ $m = released ] || ls "$b"/*.tar >/dev/null 2>&1 || continue
  r=$("$PY" - "$MLVC" "$b" "$O/sanity_$m" <<'P'
import json, os, subprocess, sys, numpy as np
mlvc, b, wd = sys.argv[1:4]; os.makedirs(wd, exist_ok=True)
W = os.path.expanduser("~/Downloads/duplexnvc-baseline")
c6 = json.load(open(f"{W}/data/split.json"))["evaluation"][0][:6]
inp = f"{W}/phase2/5/in/{c6}_360p.nv12"; fb = 640 * 360 * 3 // 2
open(f"{wd}/in.nv12", "wb").write(open(inp, "rb").read(fb * 30))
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
P
)
  echo "   $m: $r  (frames, PSNR-Y dB, kbps)"
  case "$r" in FAIL*) ;; *) [ $m = released ] && REFK=$(echo $r | awk '{print $3}') || {
      # a fine-tuned model may sit at another rate for the same QP, so PSNR at one QP is no test; what the check
      # catches is a model that does not decode or whose bitrate explodes (an unstable reference chain)
      ok=$(awk -v k="$(echo $r | awk '{print $3}')" -v kr="${REFK:-0}" -v n="$(echo $r | awk '{print $1}')" 'BEGIN{print (n==30 && k<=2*kr)?1:0}')
      [ "$ok" = 1 ] && OKM="$OKM $m" || echo "   $m: FAILS the sanity check (frames missing, or more than twice released MLVC's bitrate at QP 26): not measured"; };;
  esac
done
[ -n "$OKM" ] || { echo "== no model passed the sanity check: nothing to measure"; exit 1; }

# --- 4. quality and drift (experiment 11's procedure) --------------------------------------------------------------
echo "== 4. quality and drift:$OKM"
# one model at a time, analysis after each, so the first comparisons are ready while the rest run
for m in $OKM; do
  for pass in 1 2; do
    TB_OK="$m" TB_UNITS="${TB_UNITS:-npu gpu cpu}" caffeinate -ims "$PY" -u "$D/tierb_runner.py"
  done
  echo "== analysis after $m  $(date '+%I:%M %p')"
  "$PY" "$D/tierb_tables.py"
done
# --- 5. analysis ---------------------------------------------------------------------------------------------------
echo "== 5. final analysis  $(date '+%I:%M %p')"
"$PY" "$D/tierb_tables.py"
cp "$D/out_tierb_runs.txt" "$O/results/" 2>/dev/null
echo "== TIER B END  $(date '+%a %d %b %I:%M %p')"
