#!/usr/bin/env python3
"""Figures for the Mac tests of the first fine-tune, from the tables in ../results and the chain tests in ../raw_data.

  rd_curves.png        quality on the 20 VCD evaluation clips (encoder and decoder on the NE): released MLVC, b1, b1_e399, b1gate
  chain_32f.png        bitrate and PSNR-Y along a 32-frame chain for checkpoints of every epoch (27 Nov test)
  chain_64f_epoch9.png the same along 64 frames for the epoch-9 checkpoints (28 Nov test, clip vtest)
  drift_by_qp.png      drift between the NE and the GPU per QP, released MLVC and the B1 models
Usage: python3 make_figures.py   (needs matplotlib)
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
RAW = os.path.join(HERE, "..", "raw_data")

# --- RD curves ---------------------------------------------------------------------------------------------------
rows = list(csv.DictReader(open(os.path.join(RES, "quality_ne.csv"))))
fig, ax = plt.subplots(figsize=(6.5, 4.6))
for r in rows:
    k = [float(r[f"kbps_qp{q}"]) for q in (40, 32, 24, 16)]
    p = [float(r[f"psnr_qp{q}"]) for q in (40, 32, 24, 16)]
    lab = r["model"] + ("" if r["model"] == "released" else f"  (BD-rate {float(r['bdrate_vs_released_pct']):+.0f} %, BD-PSNR {float(r['bdpsnr_vs_released_db']):+.2f} dB)")
    ax.plot(k, p, marker="o", lw=2 if r["model"] == "released" else 1.2, color="k" if r["model"] == "released" else None, label=lab)
ax.set_xscale("log"); ax.set_xlabel("kbps (mean over 20 VCD clips, 360p)"); ax.set_ylabel("PSNR-Y (dB)")
ax.set_title("First fine-tune on the Mac: quality, encoder and decoder on the NE\n(QP 40, 32, 24, 16; I-frame every 64 frames)", fontsize=10)
ax.grid(alpha=0.3, which="both"); ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(os.path.join(RES, "rd_curves.png"), dpi=150)


# --- chain tests -------------------------------------------------------------------------------------------------
def chains(path, section=None):
    out, sec = {}, None
    for line in open(path):
        if line.startswith("# Run"):
            sec = line.split(":")[0][2:].strip()
        if line.startswith("#") or not line.strip():
            continue
        if section and sec != section:
            continue
        parts = line.split()
        vals = [x for x in parts[1:] if "/" in x and x[0].isdigit()]
        out[parts[0]] = [(float(v.split("/")[0]), float(v.split("/")[1])) for v in vals]
    return out


c32 = chains(os.path.join(RAW, "chain_32f_27nov.txt"))
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
for name, v in c32.items():
    x = [3 * i for i in range(len(v))]
    ls = "--" if name.startswith("b1") else "-"
    ax[0].plot(x, [b for _, b in v], ls=ls, marker="o", ms=3, label=name)
    ax[1].plot(x, [p for p, _ in v], ls=ls, marker="o", ms=3, label=name)
ax[0].set_yscale("log"); ax[0].set_ylabel("estimated kbps of the frame"); ax[1].set_ylabel("PSNR-Y of the frame (dB)")
for a in ax:
    a.set_xlabel("frame in the chain (0 = predicted from grey)"); a.grid(alpha=0.3)
ax[0].legend(fontsize=7, ncol=2)
fig.suptitle("First fine-tune, 32-frame chain in PyTorch (QP 26): unbounded-memory models (solid) run away, B1 (dashed) does not", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(RES, "chain_32f.png"), dpi=150)

c64 = chains(os.path.join(RAW, "chain_64f_epoch9_28nov.txt"), "Run 1")
fig, ax = plt.subplots(figsize=(6.5, 4.4))
for name, v in c64.items():
    x = [7 * i for i in range(len(v))]
    ax.plot(x[1:], [b for _, b in v][1:], marker="o", ms=3, ls="--" if name.startswith("b1") else "-", label=name)
ax.set_xlabel("frame in the chain"); ax.set_ylabel("estimated kbps of the frame"); ax.grid(alpha=0.3); ax.legend(fontsize=7)
ax.set_title("Epoch-9 checkpoints, 64-frame chain (clip vtest, QP 26):\nthe controls' bitrate starts to climb after about frame 40", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(RES, "chain_64f_epoch9.png"), dpi=150)
# --- drift per QP -------------------------------------------------------------------------------------------------
dq = list(csv.DictReader(open(os.path.join(RES, "drift_by_qp.csv"))))
fig, ax = plt.subplots(figsize=(6.5, 4.4))
for m in ("released", "b1", "b1_e399", "b1gate"):
    for pair, ls in (("npu>gpu", "-"), ("gpu>npu", "--")):
        g = [r for r in dq if r["model"] == m and r["pair"] == pair]
        if g:
            ax.plot([int(r["qp"]) for r in g], [float(r["drift_mean_db"]) for r in g], marker="o", ls=ls,
                    color={"released": "k", "b1": "tab:orange", "b1_e399": "tab:red", "b1gate": "tab:green"}[m], label=f"{m} {pair}")
ax.set_xlabel("QP"); ax.set_ylabel("drift: PSNR-Y of the other processor's decode (dB)\nhigher = less drift"); ax.grid(alpha=0.3)
ax.set_xticks([16, 24, 32, 40]); ax.legend(fontsize=7, ncol=2)
ax.set_title("Drift between the NE and the GPU per QP (20 VCD clips, I-frame every 64)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(RES, "drift_by_qp.png"), dpi=150)
print("written to", os.path.abspath(RES))
