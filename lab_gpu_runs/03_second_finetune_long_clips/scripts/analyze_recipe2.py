#!/usr/bin/env python3
"""Second fine-tune (recipe 2, long training clips): tables and figures from the lab logs.

Reads ../raw_data/logs:
  chain.txt                 the 64-frame check written by chain_check.py after every 2 epochs of every run
  r2_<run>.txt(.gz)         MLVC's training log of each run (one line every 100 steps)
  memtest_<N>.txt(.gz)      the memory test of each clip length (200 steps)
  pipeline_recipe2.txt      the time of every 2-epoch round
Writes ../results:
  chain_checks.csv          every 64-frame check: PSNR-Y, kbps, growth, largest memory value, verdict, against released MLVC
  training_per_epoch.csv    per run and epoch: mean loss, bpp, PSNR on the training clips, seconds per 100 steps
  training_pairs.csv        B1 against the control trained on the same samples, and the two 16-frame controls, per 2 epochs
  cost.csv                  seconds per step, minutes per epoch and hours per 20-epoch run, per clip length
  chain_checks.png          growth, PSNR-Y and kbps of every check against epoch, released MLVC as a line
  training_vs_chain.png     training loss and PSNR per epoch next to the 64-frame growth, per run
Usage:  python3 analyze_recipe2.py      (Python 3.9+; matplotlib for the figure)
"""
import csv
import datetime as dt
import gzip
import os
import re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(HERE, "..", "raw_data", "logs")
OUT = os.path.join(HERE, "..", "results")
RUNS = {"r2_control": 16, "r2_b1": 16, "r2_control_s2": 16, "r2_control_f32": 32, "r2_b1_f32": 32,
        "r2_control_f24": 24, "r2_b1_f24": 24}
LINE = re.compile(r"Epoch (\d+): \[(\d+)/(\d+).*?time: ([\d.]+)s,\s+loss: ([\d.]+) .*?bpp_y: ([\d.]+) .*?bpp_z: ([\d.]+) .*?psnr: ([\d.]+)")
CHAIN = re.compile(r"^(\S+)(?: e(\d+))?\s+(?:64 frames x \d+ clips, QP 26: )?PSNR-Y ([\d.]+) dB.*?([\d.]+) kbps.*?growth ([\d.]+).*?max\|mem\| ([\d.]+)\s*(\w*)")


def read(name):
    for p in (os.path.join(LOGS, name + ".gz"), os.path.join(LOGS, name)):
        if os.path.exists(p):
            raw = gzip.open(p, "rb").read() if p.endswith(".gz") else open(p, "rb").read()
            enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
            return raw.decode(enc, errors="ignore").splitlines()
    return None


def epochs_of(lines, per_epoch):
    ep = {}
    for line in lines:
        m = LINE.search(line)
        if m:
            t, loss, by, bz, ps = (float(x) for x in m.groups()[3:])
            ep.setdefault(int(m[1]), {})[int(m[2])] = (loss, by + bz, ps, t)
    return {e: [st.mean(v[i] for v in w.values()) for i in range(4)] for e, w in ep.items() if len(w) == per_epoch}


def main():
    os.makedirs(OUT, exist_ok=True)
    # --- 64-frame checks -------------------------------------------------------------------------------------
    checks, rel = [], None
    for line in read("chain.txt") or []:
        m = CHAIN.match(line)
        if not m:
            continue
        run, e, ps, kb, gr, mem, verdict = m.groups()
        row = dict(run=run, clip_frames=RUNS.get(run, ""), epochs=int(e) if e else 0, psnr_db=float(ps), kbps=float(kb),
                   growth=float(gr), max_abs_memory=float(mem), verdict=verdict or "reference")
        if run == "released":
            rel = row
        checks.append(row)
    for r in checks:
        r["psnr_vs_released_db"] = round(r["psnr_db"] - rel["psnr_db"], 2)
        r["kbps_vs_released_pct"] = round(100 * (r["kbps"] / rel["kbps"] - 1), 1)
        r["growth_vs_released"] = round(r["growth"] / rel["growth"], 2)
    keys = ["run", "clip_frames", "epochs", "psnr_db", "psnr_vs_released_db", "kbps", "kbps_vs_released_pct", "growth",
            "growth_vs_released", "max_abs_memory", "verdict"]
    with open(os.path.join(OUT, "chain_checks.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(checks)

    # --- training logs ---------------------------------------------------------------------------------------
    data = {}
    for run in RUNS:
        lines = read(f"{run}.txt")
        if lines:
            data[run] = epochs_of(lines, 10)
    with open(os.path.join(OUT, "training_per_epoch.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["run", "clip_frames", "epoch", "loss", "bpp", "psnr_db", "s_per_100_steps"])
        for run, d in data.items():
            for e in sorted(d):
                w.writerow([run, RUNS[run], e, f"{d[e][0]:.5f}", f"{d[e][1]:.5f}", f"{d[e][2]:.3f}", f"{d[e][3]:.2f}"])
    pairs = [("r2_b1", "r2_control"), ("r2_control_s2", "r2_control"), ("r2_b1_f32", "r2_control_f32"), ("r2_b1_f24", "r2_control_f24")]
    with open(os.path.join(OUT, "training_pairs.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "compared_with", "same_samples", "epochs", "loss_minus", "psnr_minus_db", "bpp_vs_pct"])
        for a, b in pairs:
            if a not in data or b not in data:
                continue
            common = sorted(set(data[a]) & set(data[b]))
            for lo in range(0, (common[-1] + 1) if common else 0, 2):
                es = [e for e in common if lo <= e < lo + 2]
                if es:
                    w.writerow([a, b, "yes" if not a.startswith("r2_control_s2") else "no", f"{es[0]}-{es[-1]}",
                                f"{st.mean(data[a][e][0] - data[b][e][0] for e in es):+.4f}",
                                f"{st.mean(data[a][e][2] - data[b][e][2] for e in es):+.3f}",
                                f"{100 * st.mean(data[a][e][1] / data[b][e][1] - 1 for e in es):+.2f}"])

    # --- cost -----------------------------------------------------------------------------------------------
    rounds = {}
    prev = None
    for line in read("pipeline_recipe2.txt") or []:
        m = re.match(r"R2 (\d+)f (.+?) at epoch (\d+)\s+(\d+/\d+/\d+ \d+:\d+:\d+)", line)
        if m:
            t = dt.datetime.strptime(m[4], "%m/%d/%Y %H:%M:%S")
            key = (int(m[1]), m[2])
            if prev and prev[0] == key and int(m[3]) == prev[1] + 2:
                rounds.setdefault(key, []).append((t - prev[2]).total_seconds())
            prev = (key, int(m[3]), t)
        elif line.startswith("R2 "):
            prev = None
    with open(os.path.join(OUT, "cost.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["clip_frames", "source", "seconds_per_step", "minutes_per_epoch_wall", "hours_per_20_epoch_run", "note"])
        for nf in (32, 24, 16):
            mt = read(f"memtest_{nf}.txt")
            if mt:
                ts = [float(x) for x in re.findall(r"time: ([\d.]+)s", "\n".join(mt))]
                if ts:
                    w.writerow([nf, "memory test", f"{ts[-1] / 100:.2f}", "", f"{ts[-1] / 100 * 20000 / 3600:.1f}", "last 100 of 200 steps; batch 1, 256x256"])
            runs = [r for r in data if RUNS[r] == nf]
            if runs:
                s = st.median(v[3] for r in runs for v in data[r].values()) / 100
                rr = [(k, v) for k, v in rounds.items() if k[0] == nf]
                for (n, label), v in rr:
                    k = 2 if "+" in label else 1
                    mpe = st.median(v) / (2 * k) / 60
                    w.writerow([nf, f"training ({label})", f"{s:.2f}", f"{mpe:.1f}", f"{mpe * 20 / 60:.1f}",
                                f"median of {len(v)} rounds / ({k} run(s) x 2 epochs); includes restarts and the 64-frame checks"])

    # --- figure ---------------------------------------------------------------------------------------------
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: CSVs written, figure skipped"); return
    style = {"r2_control": ("tab:blue", "-"), "r2_control_s2": ("tab:cyan", "--"), "r2_b1": ("tab:orange", "-"),
             "r2_control_f32": ("tab:blue", ":"), "r2_b1_f32": ("tab:orange", ":"),
             "r2_control_f24": ("tab:blue", "-."), "r2_b1_f24": ("tab:orange", "-.")}
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
    for run in RUNS:
        rs = [r for r in checks if r["run"] == run]
        if not rs:
            continue
        c, ls = style[run]
        x = [r["epochs"] for r in rs]
        lab = f"{run} ({RUNS[run]}-frame clips)"
        for a, k in zip(ax, ("growth", "psnr_db", "kbps")):
            a.plot(x, [r[k] for r in rs], color=c, ls=ls, marker="o", ms=3, label=lab)
    for a, k, t in zip(ax, ("growth", "psnr_db", "kbps"),
                       ("bitrate growth over 64 frames\n(kbps of frames 32-63 / frames 1-31)", "PSNR-Y (dB), frames 1-63", "kbps, frames 1-63")):
        a.axhline(rel[k], color="k", lw=1.2, label="released MLVC")
        a.set_title(t, fontsize=10); a.set_xlabel("epochs trained (1,000 steps each)"); a.grid(alpha=0.3)
    ax[0].axhline(1.5 * rel["growth"], color="r", lw=0.8, ls="--", label="UNSTABLE above (1.5 x released)")
    ax[0].legend(fontsize=7)
    fig.suptitle("Second fine-tune: 64-frame check against released MLVC after every 2 epochs (4 training sequences, QP 26)")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "chain_checks.png"), dpi=150)

    # training on the clips against the 64-frame check: the loss does not see what breaks
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
    for run in RUNS:
        if run not in data:
            continue
        c, ls = style[run]
        es = sorted(data[run])
        lab = f"{run} ({RUNS[run]}-frame clips)"
        ax[0].plot(es, [data[run][e][0] for e in es], color=c, ls=ls, marker="o", ms=2, label=lab)
        ax[1].plot(es, [data[run][e][2] for e in es], color=c, ls=ls, marker="o", ms=2, label=lab)
        rs = [r for r in checks if r["run"] == run]
        ax[2].plot([r["epochs"] - 1 for r in rs], [r["growth"] for r in rs], color=c, ls=ls, marker="o", ms=3, label=lab)
    ax[2].axhline(rel["growth"], color="k", lw=1.2, label="released MLVC")
    ax[2].axhline(1.5 * rel["growth"], color="r", lw=0.8, ls="--", label="UNSTABLE above")
    for a, t in zip(ax, ("training loss (mean per epoch)", "PSNR on the training clips (dB)", "64-frame check: bitrate growth")):
        a.set_title(t, fontsize=10); a.set_xlabel("epoch (from 0)"); a.grid(alpha=0.3)
    ax[0].legend(fontsize=7); ax[2].legend(fontsize=7)
    fig.suptitle("Second fine-tune: the training numbers stay flat while the long-chain behaviour breaks (control) or holds (B1)")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "training_vs_chain.png"), dpi=150)
    print("written to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
