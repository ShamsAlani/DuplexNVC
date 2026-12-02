#!/usr/bin/env python3
"""Lab GPU Runs, part 5: the learning-rate check, from the lab logs.

Three 2-epoch fine-tunes of the 16-frame control on the same samples (seed 700002), differing only in the
learning rate: 5e-6 (part 3's r2_control, its first 2 epochs), 5e-7 and 0. Each was then given part 3's
64-frame check against released MLVC.

Reads  ../raw_data/logs/chain.txt, r2_control_lr0.txt.gz, r2_control_lr5e7.txt.gz,
       and part 3's ../../03_second_finetune_long_clips/raw_data/logs/r2_control.txt.gz (first 2 epochs)
Writes ../results/lr_check.csv, training_loss.csv, lr_check.png, training_loss.png
Usage  python3 analyze_lr_check.py      (Python 3.9+; matplotlib for the figure)
"""
import csv, gzip, os, re, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(HERE, "..", "raw_data", "logs")
P3 = os.path.join(HERE, "..", "..", "03_second_finetune_long_clips", "raw_data", "logs")
OUT = os.path.join(HERE, "..", "results")
RUNS = [("released", None, "released MLVC", None),
        ("r2_control_lr0", os.path.join(LOGS, "r2_control_lr0.txt.gz"), "learning rate 0", 0.0),
        ("r2_control_lr5e7", os.path.join(LOGS, "r2_control_lr5e7.txt.gz"), "learning rate 5e-7", 5e-7),
        ("r2_control", os.path.join(P3, "r2_control.txt.gz"), "learning rate 5e-6 (part 3)", 5e-6)]
CHAIN = re.compile(r"^(\S+)(?: e(\d+))?\s+(?:64 frames x \d+ clips, QP 26: )?PSNR-Y ([\d.]+) dB.*?([\d.]+) kbps.*?growth ([\d.]+).*?max\|mem\| ([\d.]+)\s*(\w*)")
LINE = re.compile(r"Epoch (\d+): \[(\d+)/(\d+).*?loss: ([\d.]+) .*?bpp_y: ([\d.]+) .*?bpp_z: ([\d.]+) .*?psnr: ([\d.]+)")


def lines(p):
    raw = gzip.open(p, "rb").read()
    return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="ignore").splitlines()


def main():
    os.makedirs(OUT, exist_ok=True)
    chain = {}
    for l in open(os.path.join(LOGS, "chain.txt"), encoding="utf-8", errors="ignore"):
        g = CHAIN.match(l)
        if g and (g[2] in (None, "2")):
            d = re.search(r"\(([+-][\d.]+) vs released\).*?\(([+-]\d+) %\)", l)
            chain[g[1]] = dict(psnr_db=float(g[3]), kbps=float(g[4]), growth=float(g[5]), max_mem=float(g[6]),
                               dpsnr=float(d[1]) if d else 0.0, dkbps=int(d[2]) if d else 0)
    ref = chain["released"]
    rows, loss, steps = [], [], {}
    for run, log, label, lr in RUNS:
        c = chain[run]
        r = dict(run=run, learning_rate=lr if lr is not None else "", epochs=2 if lr is not None else "",
                 psnr_db=c["psnr_db"], psnr_vs_released_db=c["dpsnr"],
                 kbps=c["kbps"], kbps_vs_released_pct=c["dkbps"],
                 growth=c["growth"], max_abs_memory=c["max_mem"],
                 verdict="reference" if lr is None else ("UNSTABLE" if c["growth"] > 1.5 * ref["growth"] else "stable"))
        if log:
            per = {}
            for l in lines(log):
                g = LINE.search(l)
                if g and int(g[1]) < 2:
                    per.setdefault(int(g[1]), []).append((float(g[4]), float(g[5]) + float(g[6]), float(g[7])))
                    steps.setdefault(run, []).append((int(g[1]) * 1000 + int(g[2]), float(g[4]), float(g[7])))
            for e in sorted(per):
                loss.append(dict(run=run, learning_rate=lr, epoch=e, steps=len(per[e]) * 100,
                                 loss=round(st.mean(x[0] for x in per[e]), 4), bpp=round(st.mean(x[1] for x in per[e]), 4),
                                 psnr_db=round(st.mean(x[2] for x in per[e]), 2)))
            r["train_loss_2nd_epoch"] = next(x["loss"] for x in loss if x["run"] == run and x["epoch"] == 1)
        rows.append(r)
    keys = list(rows[1])
    with open(os.path.join(OUT, "lr_check.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=""); w.writeheader(); w.writerows(rows)
    with open(os.path.join(OUT, "training_loss.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, list(loss[0])); w.writeheader(); w.writerows(loss)
    print(f"{'':<30}{'PSNR-Y':>8}{'kbps':>8}{'growth':>8}{'max|m|':>8}  verdict    train loss (epoch 2)")
    for r, (_, _, label, _) in zip(rows, RUNS):
        print(f"{label:<30}{r['psnr_db']:8.2f}{r['kbps']:8.0f}{r['growth']:8.2f}{r['max_abs_memory']:8.1f}  {r['verdict']:<10} {r.get('train_loss_2nd_epoch', '')}")
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    except ImportError:
        return
    lab = [x[2].replace(" (part 3)", "\n(part 3)").replace("learning rate ", "lr ") for x in RUNS]
    col = ["#222222", "#9ecae1", "#1f77b4", "#d62728"]
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.6))
    for a, k, t in zip(ax, ("growth", "kbps", "psnr_db"), ("bitrate growth over 64 frames\n(frames 32-63 / 1-31)", "kbps on the 64-frame chains", "PSNR-Y (dB)")):
        a.bar(range(4), [r[k] for r in rows], color=col)
        a.set_xticks(range(4)); a.set_xticklabels(lab, fontsize=8); a.set_title(t, fontsize=10); a.grid(axis="y", alpha=.3)
        if k == "growth":
            a.axhline(1.5 * ref["growth"], color="grey", ls=":", lw=1); a.text(-0.4, 1.5 * ref["growth"] + .08, "UNSTABLE above", ha="left", fontsize=7, color="grey")
        if k == "psnr_db":
            a.set_ylim(34, 39)
    fig.suptitle("16-frame control after 2 epochs on the same samples: 64-frame check (4 clips, QP 26)", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "lr_check.png"), dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for (run, _, label, _), c in zip(RUNS[1:], col[1:]):
        xs = sorted(steps[run])
        ax[0].plot([x[0] for x in xs], [x[1] for x in xs], "o-", ms=3, color=c, label=label)
        ax[1].plot([x[0] for x in xs], [x[2] for x in xs], "o-", ms=3, color=c, label=label)
    for a, t in zip(ax, ("training loss (100-step means)", "PSNR on the 16-frame training patches (dB)")):
        a.set_title(t, fontsize=10); a.set_xlabel("training step (2 epochs = 2,000 steps, same samples)"); a.grid(alpha=.3)
    ax[0].legend(fontsize=8)
    fig.suptitle("The three runs look alike in training; only the 64-frame check tells them apart", fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "training_loss.png"), dpi=150)


if __name__ == "__main__":
    main()
