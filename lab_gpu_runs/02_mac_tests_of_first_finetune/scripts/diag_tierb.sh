#!/bin/bash
# Why do the lab models fail the sanity check? (about 10 minutes; no Wi-Fi needed)
#   A. what the converter printed for control and b1
#   B. the same checkpoints in PyTorch (fp32, no conversion) on the sanity clip, against the released weights
#   C. the released weights converted again with exactly the same command as the lab models, then the sanity check;
#      and control's bundle on the GPU and the CPU instead of the NE
# Output: out_diag_tierb.txt next to this script.
D=$(cd "$(dirname "$0")" && pwd); . "$D/../settings.sh"
exec > >(tee "$D/out_diag_tierb.txt") 2>&1
command -v uv >/dev/null || export PATH=~/.local/bin:$PATH
O="$WORK/phase2/tierb"; CK="$WORK/tierb/ckpt"; CV="$WORK/mlvc-tools/video"
REL=~/mlvc/job-outputs/pretrained/mlvc-psnr-v1.ckpt
echo "== TIER B DIAGNOSIS  $(date '+%a %d %b %I:%M %p')"
ls -l "$REL" "$CK"/control_epo199.ckpt "$CK"/b1_epo199.ckpt || { echo "== a checkpoint is missing"; exit 1; }
echo "   mlvc: $MLVC"

echo; echo "== A. converter output"
for m in control b1; do
  echo "-- $m"; grep -inE "loaded|warn|error|psnr|bpp|mismatch|nan|inf|diff|match|q.index|qp" "$O/logs/convert_$m.log" | head -40
done

echo; echo "== B. PyTorch, fp32, no conversion: 12 frames of the sanity clip (first frame from a grey reference)"
c6=$("$PY" -c "import json;print(json.load(open('$WORK/data/split.json'))['evaluation'][0][:6])")
IN="$WORK/phase2/5/in/${c6}_360p.nv12"; ls -l "$IN" || exit 1
( cd "$CV" && uv run python - "$IN" "$REL" "$CK/control_epo199.ckpt" "$CK/b1_epo199.ckpt" ) <<'P'
import sys, numpy as np, torch, torch.nn.functional as F, yaml
sys.path.insert(0, ".")
from src.models.dmc_6.dmc_61sb import DMC
inp, rel, ctl, b1 = sys.argv[1:5]
cfg = yaml.safe_load(open("conversion/_full_model/model_configs.yaml"))["dmc61sbr_reglu"]["params"]
cfg = {k: v for k, v in cfg.items() if k != "disable_feature_reset"}
W, H, N = 640, 360, 12
raw = np.fromfile(inp, np.uint8, count=W * H * 3 // 2 * N)
def frame(i):
    f = raw[i * W * H * 3 // 2:(i + 1) * W * H * 3 // 2]
    y = f[:W * H].reshape(H, W); uv = f[W * H:].reshape(H // 2, W // 2, 2)
    yuv = np.stack([y, uv[..., 0].repeat(2, 0).repeat(2, 1), uv[..., 1].repeat(2, 0).repeat(2, 1)])
    return F.pad(torch.from_numpy(yuv).float()[None] / 255., (0, 0, 0, 8), mode="replicate")
def load(ck, extra):
    m = DMC(**dict(cfg, **extra)); sd = torch.load(ck, map_location="cpu", weights_only=True)
    sd = sd.get("state_dict", sd); sd = sd.get("net", sd)
    m.load_state_dict({k.removeprefix("module."): v for k, v in sd.items()}, strict=True); return m.eval()
@torch.no_grad()
def run(m, q):
    dpb = {"ref_frame": torch.full((1, 3, 368, 640), 0.5), "ref_feature": None}; ps, bp = [], []
    for i in range(N):
        x = frame(i); r = m(x, dpb, q_index=q, fa_idx=m.frame_index_map[i % 8]); dpb = r["dpb"]
        ps.append(10 * np.log10(1 / ((r["x_hat"][:, 0, :360] - x[:, 0, :360]) ** 2).mean().item())); bp.append(r["bpp"].item())
    return np.mean(ps), np.mean(bp) * 640 * 368 * 30 / 1000
for name, ck, extra in [("released", rel, {}), ("control", ctl, {}), ("b1", b1, {"memory_activation": "hard_tanh", "gate_activation": "hard_sigmoid"})]:
    m = load(ck, extra)
    for q in (46, 63):
        p, k = run(m, q); print(f"   {name:<9} q_index {q} (QP {'26' if q == 46 else '18'}): PSNR-Y {p:.2f} dB, estimated {k:.0f} kbps", flush=True)
P

echo; echo "== C. the released weights through the same conversion, then the sanity check"
ver=dmc61sbr_reglu; dst="$WORK/bundles/tb_relconv"
echo "   converting  $(date '+%I:%M %p')"
( cd "$CV" && uv run convert.py bundle --model-version $ver --weights-path "$REL" --weights-version psnr_v1 \
    --model-input-sizes 640x368 --mlvc-version v0.1 --model-type coreml --target-device apple ) > "$O/logs/convert_relconv.log" 2>&1
tarf="$CV/output/model_bundles/${ver}-psnr_v1-coreml-apple-v0.1.tar"
if grep -q "Archive created" "$O/logs/convert_relconv.log"; then rm -rf "$dst"; mkdir -p "$dst"; cp "$tarf" "$dst/"; echo "   ok"
else echo "   CONVERSION FAILED:"; tail -15 "$O/logs/convert_relconv.log"; fi
echo "-- converter output for the released weights"; grep -inE "loaded|warn|error|psnr|bpp|mismatch|nan|diff" "$O/logs/convert_relconv.log" | head -40
sanity () {  # sanity <bundle dir> <unit> <label>
  "$PY" - "$MLVC" "$1" "$O/diag_$3" "$2" <<'P'
import json, os, subprocess, sys, numpy as np
mlvc, b, wd, unit = sys.argv[1:5]; os.makedirs(wd, exist_ok=True)
W = os.path.expanduser("~/Downloads/duplexnvc-baseline")
c6 = json.load(open(f"{W}/data/split.json"))["evaluation"][0][:6]
fb = 640 * 360 * 3 // 2
open(f"{wd}/in.nv12", "wb").write(open(f"{W}/phase2/5/in/{c6}_360p.nv12", "rb").read(fb * 30))
e = subprocess.run([mlvc, "encode", "--model-bundles-dir", b, "--compute-unit", unit, "--input", f"{wd}/in.nv12", "--input-width", "640",
                    "--input-height", "360", "--output", f"{wd}/s.mlvc", "--qp", "26", "--iframe-period", "64"], capture_output=True, text=True)
d = subprocess.run([mlvc, "decode", "--model-bundles-dir", b, "--compute-unit", unit, "--input", f"{wd}/s.mlvc", "--output", f"{wd}/d.nv12"],
                   capture_output=True, text=True)
if e.returncode or d.returncode or not os.path.exists(f"{wd}/d.nv12"):
    print("FAIL", (e.stderr + d.stderr)[-300:].replace("\n", " ")); sys.exit()
S = np.fromfile(f"{wd}/in.nv12", np.uint8).reshape(-1, fb)[:, :640 * 360].astype(float)
X = np.fromfile(f"{wd}/d.nv12", np.uint8).reshape(-1, fb)[:, :640 * 360].astype(float)
k = min(len(S), len(X)); p = [10 * np.log10(255 ** 2 / max(1e-9, ((S[i] - X[i]) ** 2).mean())) for i in range(k)]
print(f"{k} frames, PSNR-Y {np.mean(p):.2f} dB (first {p[0]:.2f}, last {p[-1]:.2f}), {os.path.getsize(f'{wd}/s.mlvc') * 8 / 1000 / (k / 30):.1f} kbps")
P
}
for x in "mlvc npu released" "tb_relconv npu relconv" "tb_control npu control_npu" "tb_control gpu control_gpu" "tb_control cpu control_cpu" "tb_b1 npu b1_npu"; do
  set -- $x; echo "   $3: $(sanity "$WORK/bundles/$1" $2 $3)"
done
echo "-- bundle manifests (released vs relconv vs control)"
for b in mlvc tb_relconv tb_control; do
  echo "   $b: $(ls -l "$WORK"/bundles/$b/*.tar | awk '{print $5, $9}')"
  tar -xOf "$WORK"/bundles/$b/*.tar '*manifest*.json' 2>/dev/null | "$PY" -c "
import json,sys
try:
    m=json.load(sys.stdin); s=json.dumps(m)
    print('     ', s[:600])
except Exception as e: print('      (no manifest json)', e)"
done
echo "== END  $(date '+%I:%M %p')"
