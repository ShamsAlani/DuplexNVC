#!/usr/bin/env python3
"""Lab GPU Runs, part 4: tables and figures from the Mac's raw data in this repository.

Rebuilds what p4_tables.py printed on the Mac (same numbers), with one wording fix in the decision:
a drift gain below minus the noise is reported as "B1 drifts more" (the Mac's script called every
gain that was not above the noise "within noise"). Adds per-QP drift, the drift along the chain
and the figures.

Inputs : ../raw_data/mac/<model>/r.csv and frames/, ../raw_data/out_p4 sanity lines,
         released MLVC from baseline experiment 11 (../../../baseline/11_correctness_drift_experiment/raw_data/r.csv)
Outputs: ../results/{quality.csv, drift.csv, drift_by_qp.csv, decision.csv, drift_along_chain.csv,
         sanity.csv, summary.txt, rd_curves.png, drift.png, drift_by_qp.png, drift_along_chain.png}
Run    : python3 analyze_part4.py   (Python 3.9+, numpy, scipy, matplotlib)
"""
import csv, glob, math, os, re, statistics as st
import numpy as np
from scipy.interpolate import PchipInterpolator

D = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(D, "..", "raw_data", "mac")
OUT = os.path.join(D, "..", "results")
E11 = os.path.join(D, "..", "..", "..", "baseline", "11_correctness_drift_experiment")
REL = os.path.join(E11, "raw_data", "r.csv")
REL_BINS = os.path.join(E11, "results", "drift.csv")      # released MLVC's drift by position (experiment 11, I-frame every 64)
BINS = [(0, 0), (1, 15), (16, 31), (32, 47), (48, 63)]
QPS = [16, 24, 32, 40]
PAIRS = [("npu", "gpu"), ("gpu", "npu")]
MODELS = ["released", "r2_control_f32_e19", "r2_b1_f32_e19", "r2_control_e19", "r2_control_s2_e19", "r2_b1_e19"]
LABEL = {"released": "released MLVC", "r2_control_f32_e19": "control, 32f", "r2_b1_f32_e19": "B1, 32f",
         "r2_control_e19": "control, 16f", "r2_control_s2_e19": "control, 16f, seed 2", "r2_b1_e19": "B1, 16f"}
PAIR_OF = {"r2_b1_f32_e19": "r2_control_f32_e19", "r2_b1_e19": "r2_control_e19"}
NOISE = ("r2_control_e19", "r2_control_s2_e19")
STRUCT = (("main", "I-frame every 64"), ("i32", "I-frame every 32"))
COL = {"released": "#222222", "r2_control_f32_e19": "#1f77b4", "r2_b1_f32_e19": "#ff7f0e",
       "r2_control_e19": "#9ecae1", "r2_control_s2_e19": "#c6dbef", "r2_b1_e19": "#fdae6b"}


def _tr(y, x):
    return (getattr(np, "trapezoid", None) or np.trapz)(y, x)


def bd(ref, test):
    r = sorted((q, math.log10(k)) for k, q in ref); t = sorted((q, math.log10(k)) for k, q in test)
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi <= lo: return None
    qq = np.linspace(lo, hi, 1000)
    return float((10 ** (_tr(PchipInterpolator(*zip(*t))(qq) - PchipInterpolator(*zip(*r))(qq), qq) / (hi - lo)) - 1) * 100)


def bdpsnr(ref, test):
    r = sorted((math.log10(k), q) for k, q in ref); t = sorted((math.log10(k), q) for k, q in test)
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi <= lo: return None
    xx = np.linspace(lo, hi, 1000)
    return float(_tr(PchipInterpolator(*zip(*t))(xx) - PchipInterpolator(*zip(*r))(xx), xx) / (hi - lo))


def write(name, rows, keys=None):
    keys = keys or list(rows[0])
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=""); w.writeheader(); w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = {"released": [r for r in csv.DictReader(open(REL)) if r["setting"] == "mlvc_360p"]}
    for m in MODELS[1:]:
        rows[m] = list(csv.DictReader(open(os.path.join(RAW, m, "r.csv"))))
    lines = []
    say = lambda x="": (print(x), lines.append(x))

    # sanity check, from the Mac's console log
    san = []
    for l in open(os.path.join(RAW, "out_p4.txt")):
        g = re.match(r"\s+(released|r2_\w+): (\d+) ([\d.]+) ([\d.]+)\s+\(frames", l)
        if g:
            san.append(dict(model=g[1], frames=int(g[2]), psnr_y_db=float(g[3]), kbps=float(g[4])))
    ref_k = next(s["kbps"] for s in san if s["model"] == "released")
    for s in san:
        s["kbps_vs_released"] = round(s["kbps"] / ref_k, 2)
        s["result"] = "reference" if s["model"] == "released" else ("passes" if s["frames"] == 30 and s["kbps"] <= 2 * ref_k else "fails")
    write("sanity.csv", san)
    say("Sanity check (30 frames of the first evaluation clip, NE, QP 26)")
    for s in san:
        say(f"  {LABEL[s['model']]:<22} {s['psnr_y_db']:.2f} dB  {s['kbps']:.1f} kbps ({s['kbps_vs_released']}x)  {s['result']}")

    Q, Dr, DQ, DEC, pts_all, dm_all = [], [], [], [], {}, {}
    for v, label in STRUCT:
        say(f"\n==== {label} ====")
        pts = {}
        for m in MODELS:
            ne = {(r["clip"], int(r["qp"])): r for r in rows[m] if r["variant"] == v and r["enc"] == "npu" and r["dec"] == "npu" and r["dec_ok"] == "1"}
            cs = sorted({c for c, _ in ne if all((c, q) in ne for q in QPS)})
            pts[m] = [(st.mean(float(ne[(c, q)]["kbps"]) for c in cs), st.mean(float(ne[(c, q)]["psnr_y"]) for c in cs)) for q in QPS]
            row = dict(structure=v, model=m, clips=len(cs), **{f"kbps_qp{q}": round(pts[m][i][0], 2) for i, q in enumerate(QPS)},
                       **{f"psnr_qp{q}": round(pts[m][i][1], 3) for i, q in enumerate(QPS)})
            for ref, tag in (("released", "released"), (PAIR_OF.get(m), "control")):
                if ref and ref != m and ref in pts:
                    row[f"bdrate_vs_{tag}_pct"] = round(bd(pts[ref], pts[m]), 2)
                    row[f"bdpsnr_vs_{tag}_db"] = round(bdpsnr(pts[ref], pts[m]), 3)
            if v != "main":                    # also against released MLVC's default structure (I-frame every 64)
                row["bdrate_vs_released_iframe64_pct"] = round(bd(pts_all["main"]["released"], pts[m]), 2)
                row["bdpsnr_vs_released_iframe64_db"] = round(bdpsnr(pts_all["main"]["released"], pts[m]), 3)
            Q.append(row)
        pts_all[v] = pts
        say("Quality, NE -> NE, mean over 20 clips: BD against released MLVC (and against the control)")
        for r in [x for x in Q if x["structure"] == v]:
            t = "" if r["model"] == "released" else f"BD-rate {r['bdrate_vs_released_pct']:+.1f} %, BD-PSNR {r['bdpsnr_vs_released_db']:+.2f} dB"
            if "bdpsnr_vs_control_db" in r:
                t += f"   vs control: BD-rate {r['bdrate_vs_control_pct']:+.1f} %, BD-PSNR {r['bdpsnr_vs_control_db']:+.2f} dB"
            if "bdrate_vs_released_iframe64_pct" in r:
                t += f"   vs released, I-frame every 64: BD-rate {r['bdrate_vs_released_iframe64_pct']:+.1f} %, BD-PSNR {r['bdpsnr_vs_released_iframe64_db']:+.2f} dB"
            say(f"  {LABEL[r['model']]:<22} {t}")
        dm = {}
        for m in MODELS:
            for e, d in PAIRS:
                g = [r for r in rows[m] if r["variant"] == v and r["enc"] == e and r["dec"] == d and r["dec_ok"] == "1" and r["drift_db"] != ""]
                f = sum(1 for r in rows[m] if r["variant"] == v and r["enc"] == e and r["dec"] == d and r["dec_ok"] != "1")
                dm[(m, e, d)] = st.mean(float(r["drift_db"]) for r in g)
                Dr.append(dict(structure=v, model=m, pair=f"{e}>{d}", jobs=len(g), decode_failures=f, drift_mean_db=round(dm[(m, e, d)], 2),
                               drift_worst_frame_db=round(min(float(r["drift_min_db"]) for r in g), 2)))
                for q in QPS:
                    gq = [float(r["drift_db"]) for r in g if int(r["qp"]) == q]
                    DQ.append(dict(structure=v, model=m, pair=f"{e}>{d}", qp=q, clips=len(gq), drift_mean_db=round(st.mean(gq), 2)))
        dm_all[v] = dm
        say("Drift (PSNR-Y of the other processor's decode against the encoder's reconstruction; higher = less drift)")
        for m in MODELS:
            a, b = [x for x in Dr if x["structure"] == v and x["model"] == m]
            say(f"  {LABEL[m]:<22} NE>GPU {a['drift_mean_db']:6.2f} dB (worst frame {a['drift_worst_frame_db']:5.2f})   "
                f"GPU>NE {b['drift_mean_db']:6.2f} dB (worst frame {b['drift_worst_frame_db']:5.2f})   failures {a['decode_failures'] + b['decode_failures']}")
        say("Decision (fixed before the tests): B1's drift gain over its control > |control_s2 - control| (16f), at BD-PSNR vs the control > -0.2 dB")
        for b, c in PAIR_OF.items():
            q = next(r["bdpsnr_vs_control_db"] for r in Q if r["structure"] == v and r["model"] == b)
            for e, d in PAIRS:
                gain = dm[(b, e, d)] - dm[(c, e, d)]
                nz = abs(dm[(NOISE[1], e, d)] - dm[(NOISE[0], e, d)])
                verdict = "above the noise: B1 drifts less" if gain > nz else ("below the noise: B1 drifts more" if gain < -nz else "within the noise")
                cost = "OK" if q > -0.2 else "too high"
                DEC.append(dict(structure=v, b1=b, control=c, pair=f"{e}>{d}", drift_gain_db=round(gain, 2), noise_db=round(nz, 2),
                                drift_verdict=verdict, bdpsnr_vs_control_db=q, cost=cost,
                                helps="yes" if gain > nz and q > -0.2 else "no"))
                say(f"  {LABEL[b]} vs {LABEL[c]}, {e.upper().replace('NPU', 'NE')}>{d.upper().replace('NPU', 'NE')}: gain {gain:+.2f} dB, noise {nz:.2f} dB -> {verdict}; "
                    f"BD-PSNR vs control {q:+.2f} dB (cost {cost}) -> helps: {DEC[-1]['helps']}")
        say("  Note: in the 16f pair the control is unstable on long chains (part 3), so a gain there measures that instability, not B1 alone.")

    write("quality.csv", Q, sorted({k for r in Q for k in r}, key=lambda k: (k not in ("structure", "model", "clips"), k)))
    write("drift.csv", Dr); write("drift_by_qp.csv", DQ); write("decision.csv", DEC)

    # drift along the chain: mean over 20 clips x 4 QPs, per frame position within an I-frame period
    AL, per = [], {}
    for v, _ in STRUCT:
        n = 64 if v == "main" else 32
        for m in MODELS[1:]:
            acc = {(e, d): [[] for _ in range(n)] for e, d in PAIRS}
            for p in glob.glob(os.path.join(RAW, m, "frames", "*", v, "*.csv")):
                for r in csv.DictReader(open(p)):
                    for e, d in PAIRS:
                        acc[(e, d)][int(r["i"]) % n].append(float(r[f"drift_{e}_{d}"]))
            for e, d in PAIRS:
                mean = [st.mean(x) for x in acc[(e, d)]]
                per[(v, m, e, d)] = mean
                for i, x in enumerate(mean):
                    AL.append(dict(structure=v, model=m, pair=f"{e}>{d}", position_after_iframe=i, drift_mean_db=round(x, 2)))
    write("drift_along_chain.csv", AL)
    rb = next(r for r in csv.DictReader(open(REL_BINS)) if r["setting"] == "mlvc_360p" and r["pair"] == "NE>GPU")
    rel_bins = [float(rb[f"mean_db_{a}-{b}"]) for a, b in BINS]
    say("\nDrift by position after the I-frame, I-frame every 64, NE>GPU, mean of the per-frame dB over clips and QPs")
    say(f"  {'':<22} " + "  ".join(f"{a}-{b}".rjust(6) for a, b in BINS))
    say(f"  {LABEL['released']:<22} " + "  ".join(f"{x:6.1f}" for x in rel_bins) + "   (experiment 11)")
    for m in MODELS[1:]:
        x = per[("main", m, "npu", "gpu")]
        say(f"  {LABEL[m]:<22} " + "  ".join(f"{st.mean(x[a:b + 1]):6.1f}" for a, b in BINS))
    open(os.path.join(OUT, "summary.txt"), "w").write("\n".join(lines) + "\n")
    figures(pts_all, dm_all, per, rel_bins, DQ)
    print(f"\nwritten to {os.path.abspath(OUT)}")


def figures(pts_all, dm_all, per, rel_bins, dq):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, matplotlib.ticker
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for a, (v, label) in zip(ax, STRUCT):
        for m in MODELS:
            k, p = zip(*pts_all[v][m])
            a.plot(k, p, "o-", color=COL[m], lw=2.2 if m in ("released", "r2_control_f32_e19", "r2_b1_f32_e19") else 1.2, label=LABEL[m])
        a.set_xscale("log"); a.set_xticks([30, 50, 100, 200, 400, 700]); a.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
        a.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); a.set_title(label); a.set_xlabel("kbps (NE → NE, mean of 20 VCD clips)"); a.grid(alpha=.3)
    ax[0].set_ylabel("PSNR-Y (dB)"); ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "rd_curves.png"), dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for a, (v, label) in zip(ax, STRUCT):
        x = np.arange(len(MODELS))
        for j, (e, d) in enumerate(PAIRS):
            a.bar(x + (j - .5) * .38, [dm_all[v][(m, e, d)] for m in MODELS], .38, color=[COL[m] for m in MODELS],
                  hatch="" if j == 0 else "//", edgecolor="white", label=f"{e.upper()}→{d.upper()}".replace("NPU", "NE"))
        a.set_xticks(x); a.set_xticklabels([LABEL[m] for m in MODELS], rotation=30, ha="right", fontsize=8)
        a.set_title(label); a.grid(axis="y", alpha=.3); a.set_ylim(20, 58)
    ax[0].set_ylabel("drift: PSNR-Y of the cross decode (dB), higher = less"); ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "drift.png"), dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True, gridspec_kw=dict(width_ratios=[2, 1]))
    for a, (v, label) in zip(ax, STRUCT):
        for m in MODELS[1:]:
            a.plot(per[(v, m, "npu", "gpu")], color=COL[m], lw=2 if "f32" in m else 1.2, label=LABEL[m])
        a.set_title(f"{label}, NE → GPU"); a.set_xlabel("frames after the I-frame"); a.grid(alpha=.3)
        if v == "main":
            a.axvline(32, color="grey", ls=":", lw=1)
            for k, (lo, hi) in enumerate(BINS):
                a.hlines(rel_bins[k], lo - .5, hi + .5, color=COL["released"], lw=2, label=LABEL["released"] + " (exp. 11, means per range)" if k == 0 else None)
    ax[0].set_ylabel("drift (dB), mean of 20 clips × 4 QPs"); ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "drift_along_chain.png"), dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for a, (v, label) in zip(ax, STRUCT):
        for m in MODELS:
            ys = [st.mean(r["drift_mean_db"] for r in dq if r["structure"] == v and r["model"] == m and r["qp"] == q) for q in QPS]
            a.plot(QPS, ys, "o-", color=COL[m], lw=2.2 if m in ("released", "r2_control_f32_e19", "r2_b1_f32_e19") else 1.2, label=LABEL[m])
        a.set_title(f"{label}, mean of NE→GPU and GPU→NE"); a.set_xlabel("QP"); a.set_xticks(QPS); a.grid(alpha=.3)
    ax[0].set_ylabel("drift (dB), higher = less"); ax[1].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "drift_by_qp.png"), dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
