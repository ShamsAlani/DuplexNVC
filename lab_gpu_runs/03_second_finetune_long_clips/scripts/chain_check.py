"""Long-chain stability check for a fine-tuned MLVC P-frame model (Lab GPU Runs, recipe 2).

Codes 64 frames of a few training sequences at 640x360, every frame predicted from the previous one
(the first from a grey frame), at q_index 46 (QP 26), and compares bitrate and PSNR with released MLVC.
A model whose memory runs away needs more and more bits late in the chain: "growth" = mean kbps of
frames 32-63 / frames 1-31. A model is UNSTABLE if its growth is over 1.5x released MLVC's.

Usage (from the MLVC video folder, in MLVC's environment):
  python chain_check.py <data dir with description.json> <released ckpt> <log file> <label> <ckpt> <plain|b1>
Released MLVC's numbers are computed once and cached next to the log (chain_released.json).
"""
import json
import os
import sys

import cv2
import numpy as np
import torch
import torch.nn.functional as F
import yaml

sys.path.insert(0, os.getcwd())
try:
    from src.transforms.functional import rgb2ycbcr  # noqa: E402
except ImportError:
    def rgb2ycbcr(rgb):  # ITU-R BT.709, as MLVC
        r, g, b = rgb.chunk(3, -3)
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        return torch.cat((y, 0.5 * (b - y) / 0.9278 + 0.5, 0.5 * (r - y) / 0.7874 + 0.5), -3).clamp(0, 1)
import src.utils.model_factory as mf  # noqa: E402
create_video_model = getattr(mf, "create_video_model", None) or next(
    getattr(mf, n) for n in dir(mf) if n.startswith("create") and "video" in n)

DATA, RELEASED, LOG, LABEL, CKPT, KIND = sys.argv[1:7]
N, Q, CLIPS, W, H = 64, 46, int(os.environ.get("CC_CLIPS", 4)), 640, 360
dev = "cuda" if torch.cuda.is_available() else "cpu"


def clips():
    desc = json.load(open(os.path.join(DATA, "description.json")))
    desc = [s for s in desc if len(s["frames"]) >= N]
    picks = [desc[int(i)] for i in np.linspace(0, len(desc) - 1, CLIPS)]
    out = []
    for s in picks:
        fr = []
        for f in s["frames"][:N]:
            im = cv2.imread(os.path.join(DATA, s["path"], f), cv2.IMREAD_COLOR)
            im = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), (W, H), interpolation=cv2.INTER_AREA)
            fr.append(torch.from_numpy(im).permute(2, 0, 1).float() / 255.)
        x = rgb2ycbcr(torch.stack(fr))
        out.append((s["path"], F.pad(x, (0, 0, 0, 368 - H), mode="replicate")))
    return out


def build(ckpt, kind):
    cfg = yaml.safe_load(open("configs/train_video-mlvc.yaml"))["model"]["p_frame"]
    if kind == "b1":
        cfg = dict(cfg, memory_activation="hard_tanh", gate_activation="hard_sigmoid")
    m = create_video_model(cfg)
    sd = torch.load(ckpt, map_location="cpu", weights_only=True)
    sd = sd.get("state_dict", sd)
    sd = sd.get("net", sd)
    m.load_state_dict({k.removeprefix("module."): v for k, v in sd.items()}, strict=True)
    return m.to(dev).eval()


@torch.no_grad()
def chain(m, x):
    dpb = {"ref_frame": torch.full((1, 3, 368, W), 0.5, device=dev), "ref_feature": None}
    fmap = getattr(m, "frame_index_map", None)
    ps, kb, mem = [], [], 0.0
    for i in range(N):
        xi = x[i:i + 1].to(dev)
        r = m(xi, dpb, q_index=Q, fa_idx=fmap[i % 8]) if fmap is not None else m(xi, dpb, q_index=Q)
        dpb = r["dpb"]
        mse = ((r["x_hat"][:, 0, :H] - xi[:, 0, :H]) ** 2).mean().item()
        ps.append(10 * np.log10(1 / max(mse, 1e-12)))
        kb.append(r["bpp"].item() * W * 368 * 30 / 1000)
        if dpb.get("ref_feature") is not None:
            mem = max(mem, dpb["ref_feature"].abs().max().item())
    return ps, kb, mem


def measure(ckpt, kind, data):
    m = build(ckpt, kind)
    res = []
    for name, x in data:
        ps, kb, mem = chain(m, x)
        res.append(dict(clip=name, psnr=float(np.mean(ps[1:])), kbps=float(np.mean(kb[1:])),
                        early=float(np.mean(kb[1:32])), late=float(np.mean(kb[32:])), mem=mem))
    del m
    torch.cuda.empty_cache() if dev == "cuda" else None
    return res


def summary(res):
    return dict(psnr=np.mean([r["psnr"] for r in res]), kbps=np.mean([r["kbps"] for r in res]),
                growth=np.mean([r["late"] / max(r["early"], 1e-6) for r in res]), mem=max(r["mem"] for r in res))


def main():
    data = clips()
    cache = os.path.join(os.path.dirname(LOG), "chain_released.json")
    if os.path.exists(cache):
        rel = json.load(open(cache))
    else:
        rel = measure(RELEASED, "plain", data)
        json.dump(rel, open(cache, "w"), indent=1)
        s = summary(rel)
        with open(LOG, "a") as f:
            f.write(f"released        64 frames x {len(rel)} clips, QP 26: PSNR-Y {s['psnr']:.2f} dB, {s['kbps']:.0f} kbps,"
                    f" growth {s['growth']:.2f}, max|mem| {s['mem']:.1f}\n")
    if LABEL == "released":
        return
    s, r = summary(measure(CKPT, KIND, data)), summary(rel)
    verdict = "UNSTABLE" if s["growth"] > 1.5 * r["growth"] else "stable"
    line = (f"{LABEL:<15} PSNR-Y {s['psnr']:.2f} dB ({s['psnr'] - r['psnr']:+.2f} vs released), {s['kbps']:.0f} kbps"
            f" ({100 * (s['kbps'] / r['kbps'] - 1):+.0f} %), growth {s['growth']:.2f} (released {r['growth']:.2f}),"
            f" max|mem| {s['mem']:.1f}  {verdict}")
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    main()
