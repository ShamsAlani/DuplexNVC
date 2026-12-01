#!/usr/bin/env python3
"""Lab GPU Runs, part 4 analysis: quality and drift of the second fine-tune's models next to released MLVC.
For each structure (I-frame every 64 = main, every 32 = i32):
  quality: encoder and decoder on the NE, mean curve over the clips; BD-rate and BD-PSNR against released MLVC
           (experiment 11, mlvc_360p, same structure) and against the control trained on the same samples
  drift:   NE>GPU and GPU>NE, PSNR-Y of the other processor's decode against the encoder's reconstruction (higher = less)
  decision (criterion fixed before the Mac tests): B1's drift gain over its control must exceed the gap between the two
           16-frame controls (r2_control, r2_control_s2), at BD-PSNR above -0.2 dB against its control
Writes phase2/p4/results/{quality.csv, drift.csv, summary.txt}.
"""
import csv, glob, math, os, statistics as st
import numpy as np
from scipy.interpolate import PchipInterpolator

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
P4 = f"{WORK}/phase2/p4"; R = f"{P4}/results"
QPS = [16, 24, 32, 40]; PAIRS = [("npu", "gpu"), ("gpu", "npu")]
PAIR_OF = {"r2_b1_f32_e19": "r2_control_f32_e19", "r2_b1_e19": "r2_control_e19", "r2_b1_f24_e19": "r2_control_f24_e19"}
NOISE = ("r2_control_e19", "r2_control_s2_e19")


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


def main():
    os.makedirs(R, exist_ok=True)
    rows = {}
    rel = [r for r in csv.DictReader(open(f"{WORK}/phase2/5/r.csv")) if r["setting"] == "mlvc_360p"]
    rows["released"] = rel
    for p in sorted(glob.glob(f"{P4}/*/r.csv")):
        rows[p.split("/")[-2]] = list(csv.DictReader(open(p)))
    lines = []
    say = lambda x="": (print(x), lines.append(x))
    Q, Dr = [], []
    for v, label in (("main", "I-frame every 64"), ("i32", "I-frame every 32")):
        say(f"\n==== {label} ====")
        pts, ncl = {}, {}
        for m, rr in rows.items():
            ne = {(r["clip"], int(r["qp"])): r for r in rr if r["variant"] == v and r["enc"] == "npu" and r["dec"] == "npu" and r["dec_ok"] == "1"}
            cs = sorted({c for c, _ in ne if all((c, q) in ne for q in QPS)})
            if cs:
                pts[m] = [(st.mean(float(ne[(c, q)]["kbps"]) for c in cs), st.mean(float(ne[(c, q)]["psnr_y"]) for c in cs)) for q in QPS]
                ncl[m] = len(cs)
        for m in pts:
            row = dict(structure=v, model=m, clips=ncl[m], **{f"kbps_qp{q}": round(pts[m][i][0], 2) for i, q in enumerate(QPS)},
                       **{f"psnr_qp{q}": round(pts[m][i][1], 3) for i, q in enumerate(QPS)})
            for ref in ("released", PAIR_OF.get(m)):
                if ref and ref in pts and ref != m:
                    b, bp = bd(pts[ref], pts[m]), bdpsnr(pts[ref], pts[m])
                    tag = "released" if ref == "released" else "control"
                    row[f"bdrate_vs_{tag}_pct"] = "" if b is None else round(b, 2)
                    row[f"bdpsnr_vs_{tag}_db"] = "" if bp is None else round(bp, 3)
            Q.append(row)
        say("Quality, NE -> NE (mean over clips)")
        for r in [x for x in Q if x["structure"] == v]:
            say(f"  {r['model']:<20} clips {r['clips']:>2}  " + "  ".join(f"QP{q} {r[f'kbps_qp{q}']} kbps {r[f'psnr_qp{q}']} dB" for q in QPS))
            for tag in ("released", "control"):
                if f"bdrate_vs_{tag}_pct" in r:
                    say(f"  {'':<20} vs {tag}: BD-rate {r[f'bdrate_vs_{tag}_pct']} %, BD-PSNR {r[f'bdpsnr_vs_{tag}_db']} dB")
        dm = {}
        for m, rr in rows.items():
            for e, d in PAIRS:
                g = [r for r in rr if r["variant"] == v and r["enc"] == e and r["dec"] == d and r["dec_ok"] == "1" and r.get("drift_db") not in ("", None)]
                f = sum(1 for r in rr if r["variant"] == v and r["enc"] == e and r["dec"] == d and r["dec_ok"] != "1")
                if g:
                    dm[(m, e, d)] = st.mean(float(r["drift_db"]) for r in g)
                    Dr.append(dict(structure=v, model=m, pair=f"{e}>{d}", jobs=len(g), decode_failures=f, drift_mean_db=round(dm[(m, e, d)], 2),
                                   drift_worst_frame_db=round(min(float(r["drift_min_db"]) for r in g), 2)))
        say("Drift (PSNR-Y of the other processor's decode vs the encoder's reconstruction; higher = less drift)")
        for x in [x for x in Dr if x["structure"] == v]:
            say(f"  {x['model']:<20} {x['pair']:<8} mean {x['drift_mean_db']:>6} dB  worst frame {x['drift_worst_frame_db']:>6} dB  ({x['jobs']} jobs, {x['decode_failures']} failures)")
        say("Decision: B1's drift gain over its control > |r2_control_s2 - r2_control|, BD-PSNR vs the control > -0.2 dB")
        for b, c in PAIR_OF.items():
            for e, d in PAIRS:
                if (b, e, d) in dm and (c, e, d) in dm:
                    gain = dm[(b, e, d)] - dm[(c, e, d)]
                    nz = abs(dm[(NOISE[1], e, d)] - dm[(NOISE[0], e, d)]) if all((n, e, d) in dm for n in NOISE) else None
                    q = next((r.get("bdpsnr_vs_control_db", "") for r in Q if r["structure"] == v and r["model"] == b), "")
                    say(f"  {b} vs {c} {e}>{d}: drift gain {gain:+.2f} dB, noise " + ("not measured yet" if nz is None else f"{nz:.2f} dB -> "
                        + ("ABOVE noise" if gain > nz else "within noise")) + (f"; BD-PSNR vs control {q} dB" + ("" if q == "" else (" (cost OK)" if q > -0.2 else " (cost too high)")) if q != "" else ""))
    keys = sorted({k for r in Q for k in r}, key=lambda k: (k not in ("structure", "model", "clips"), k))
    with open(f"{R}/quality.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=""); w.writeheader(); w.writerows(Q)
    with open(f"{R}/drift.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["structure", "model", "pair", "jobs", "decode_failures", "drift_mean_db", "drift_worst_frame_db"]); w.writeheader(); w.writerows(Dr)
    open(f"{R}/summary.txt", "w").write("\n".join(lines) + "\n")
    print(f"\n== written: {R}/summary.txt, quality.csv, drift.csv")


if __name__ == "__main__":
    main()
