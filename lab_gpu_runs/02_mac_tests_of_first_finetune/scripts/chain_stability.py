#!/usr/bin/env python3
"""Long-chain stability of MLVC P-frame checkpoints in PyTorch (fp32, no conversion, CPU or GPU).

Codes N frames of a 640x360 NV12 clip, every frame predicted from the previous one (the first from a grey frame),
at one q_index, and prints PSNR-Y / estimated kbps of every k-th frame, the mean over frames 1..N-1 and the
largest absolute value of the decoder's memory (dpb["ref_feature"]). A model whose memory runs away shows a
rising bitrate and a falling PSNR late in the chain; a bounded memory (B1) stays at or below 1.

Used for: the 32-frame test of 27 Nov (one 640x360 clip, every 3rd frame printed) and the 64-frame test of
28 Nov on the epoch-9 checkpoints (two public OpenCV sample clips, vtest.avi and Megamind.avi, scaled to 640x360
with ffmpeg: ffmpeg -i X.avi -vf scale=640:360:flags=lanczos -frames:v 70 -pix_fmt nv12 -f rawvideo X.nv12).

Usage:
  python3 chain_stability.py <mlvc/video folder> <checkpoint folder> <clip.nv12> <N> <q_index> <run1,run2,...> [k]
  e.g. python3 chain_stability.py ~/mlvc/code/video ./ckpt v.nv12 64 46 control_epo9,b1_epo9 4
Checkpoints are <checkpoint folder>/<run>.ckpt; names starting with b1 get hard_tanh / hard_sigmoid,
names starting with b1gate also the input gate (needs patch_input_gate.py applied to the MLVC folder).
"""
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F
import yaml

CODE, CK, CLIP, N, Q, RUNS = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
K = int(sys.argv[7]) if len(sys.argv) > 7 else 7
sys.path.insert(0, CODE)
from src.models.dmc_6.dmc_61sb import DMC  # noqa: E402

cfg = yaml.safe_load(open(f"{CODE}/conversion/_full_model/model_configs_example.yaml"))["dmc61sbr_reglu"]["params"]
cfg = {k: v for k, v in cfg.items() if k != "disable_feature_reset"}
dev = "cuda" if torch.cuda.is_available() else "cpu"
W, H = 640, 360
raw = np.fromfile(CLIP, np.uint8)


def frame(i):
    f = raw[i * W * H * 3 // 2:(i + 1) * W * H * 3 // 2]
    y = f[:W * H].reshape(H, W); uv = f[W * H:].reshape(H // 2, W // 2, 2)
    yuv = np.stack([y, uv[..., 0].repeat(2, 0).repeat(2, 1), uv[..., 1].repeat(2, 0).repeat(2, 1)])
    return F.pad(torch.from_numpy(yuv).float()[None] / 255., (0, 0, 0, 8), mode="replicate").to(dev)


for run in RUNS.split(","):
    p = dict(cfg)
    if run.startswith("b1"):
        p.update(memory_activation="hard_tanh", gate_activation="hard_sigmoid")
    if run.startswith("b1gate"):
        p["input_gate"] = True
    m = DMC(**p)
    m.load_state_dict(torch.load(f"{CK}/{run}.ckpt", map_location="cpu", weights_only=True), strict=True)
    m = m.to(dev).eval()
    out, t0 = [], time.time()
    with torch.no_grad():
        dpb = {"ref_frame": torch.full((1, 3, 368, W), 0.5, device=dev), "ref_feature": None}
        for i in range(N):
            x = frame(i)
            r = m(x, dpb, q_index=Q, fa_idx=m.frame_index_map[i % 8]); dpb = r["dpb"]
            ps = 10 * np.log10(1 / ((r["x_hat"][:, 0, :H] - x[:, 0, :H]) ** 2).mean().item())
            out.append((ps, r["bpp"].item() * W * 368 * 30 / 1000, dpb["ref_feature"].abs().max().item()))
    a = np.array(out)
    print(f"{run:<16} q{Q} " + " ".join(f"{a[i, 0]:.1f}/{a[i, 1]:.0f}" for i in range(0, N, K))
          + f" | mean P 1-{N - 1}: {a[1:, 0].mean():.2f} dB {a[1:, 1].mean():.0f} kbps | max|mem| {a[:, 2].max():.1f} | {time.time() - t0:.0f}s",
          flush=True)
