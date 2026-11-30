#!/usr/bin/env python3
"""Lab GPU Runs, Mac test analysis: quality and drift of each fine-tuned model, next to released MLVC (experiment 11's mlvc_360p rows,
same clips, QPs and procedure). Writes phase2/tierb/results/{quality.csv, drift.csv, summary.txt}.
Quality: encoder and decoder on the NE; mean curve over the 20 clips (kbps, PSNR-Y per QP); BD-rate against released
MLVC and against the control (negative = fewer bits for the same PSNR); per-clip BD-rate median.
Drift: for every encoder -> decoder pair on different processors: mean drift (PSNR-Y between the decode and the
encoder's own reconstruction; higher = less drift), worst frame, share of frames bit-identical, failures.
"""
import csv, glob, math, os, statistics as st
import numpy as np
from scipy.interpolate import PchipInterpolator

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
TB = f"{WORK}/phase2/tierb"
R = f"{TB}/results"
QPS = [16, 24, 32, 40]
UN = ["npu", "gpu", "cpu"]


def bd(ref, test):
    if len(ref) < 4 or len(test) < 4:
        return None
    r = sorted((q, math.log10(k)) for k, q in ref); t = sorted((q, math.log10(k)) for k, q in test)
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi <= lo:
        return None
    fr = PchipInterpolator(*zip(*r)); ft = PchipInterpolator(*zip(*t)); qq = np.linspace(lo, hi, 1000)
    tr = getattr(np, "trapezoid", None) or np.trapz
    return float((10 ** (tr(ft(qq) - fr(qq), qq) / (hi - lo)) - 1) * 100)


def bdpsnr(ref, test):
    """mean PSNR-Y difference (dB) over the common log-rate range; negative = test is worse"""
    if len(ref) < 4 or len(test) < 4:
        return None
    r = sorted((math.log10(k), q) for k, q in ref); t = sorted((math.log10(k), q) for k, q in test)
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi <= lo:
        return None
    fr = PchipInterpolator(*zip(*r)); ft = PchipInterpolator(*zip(*t)); xx = np.linspace(lo, hi, 1000)
    tr = getattr(np, "trapezoid", None) or np.trapz
    return float(tr(ft(xx) - fr(xx), xx) / (hi - lo))


def load(path, setting=None):
    rows = [r for r in csv.DictReader(open(path)) if r["variant"] == "main" and (setting is None or r["setting"] == setting)]
    return rows


def main():
    os.makedirs(R, exist_ok=True)
    M = {}
    if os.path.exists(f"{WORK}/phase2/5/r.csv"):
        M["released"] = load(f"{WORK}/phase2/5/r.csv", "mlvc_360p")
    # quick-screen folders (<model>_ne_gpu) count as <model> unless the full run of that model exists
    found = {p.split("/")[-2]: p for p in sorted(glob.glob(f"{TB}/*/r.csv"))}
    for d, p in found.items():
        m = d[:-len("_ne_gpu")] if d.endswith("_ne_gpu") else d
        if d.endswith("_ne_gpu") and m in found:
            continue
        rows = load(p)
        if rows:
            M[m] = rows
    if len(M) < 2:
        print("nothing to compare yet"); return
    clips = sorted({r["clip"] for r in M.get("control", next(iter(M.values())))})
    lines = []
    say = lambda x="": (print(x), lines.append(x))
    say("Tier B on the Mac: quality and drift (B* size 360p, 20 VCD evaluation clips, QP 16/24/32/40, experiment 11's procedure)")
    # --- quality ------------------------------------------------------------------------------------------------
    pts, per = {}, {}
    for m, rows in M.items():
        ne = {(r["clip"], int(r["qp"])): r for r in rows if r["enc"] == "npu" and r["dec"] == "npu" and r["dec_ok"] == "1"}
        cs = [c for c in clips if all((c, q) in ne for q in QPS)]
        per[m] = {c: [(float(ne[(c, q)]["kbps"]), float(ne[(c, q)]["psnr_y"])) for q in QPS] for c in cs}
        pts[m] = [(st.mean(per[m][c][i][0] for c in cs), st.mean(per[m][c][i][1] for c in cs)) for i in range(4)] if cs else []
    Q = []
    for m in M:
        row = dict(model=m, clips=len(per[m]))
        for i, q in enumerate(QPS):
            if pts[m]:
                row[f"kbps_qp{q}"] = round(pts[m][i][0], 2); row[f"psnr_qp{q}"] = round(pts[m][i][1], 3)
        for ref in ("released", "control"):
            if ref in M and ref != m and pts[m] and pts[ref]:
                b = bd(pts[ref], pts[m]); row[f"bd_vs_{ref}_pct"] = round(b, 2) if b is not None else ""
                pc = [bd(per[ref][c], per[m][c]) for c in per[m] if c in per[ref]]
                pc = [x for x in pc if x is not None]
                row[f"bd_vs_{ref}_median_clip_pct"] = round(st.median(pc), 2) if pc else ""
                b2 = bdpsnr(pts[ref], pts[m]); row[f"bdpsnr_vs_{ref}_db"] = round(b2, 3) if b2 is not None else ""
        Q.append(row)
    keys = sorted({k for r in Q for k in r}, key=lambda k: (k != "model", k != "clips", k))
    with open(f"{R}/quality.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval=""); w.writeheader(); w.writerows(Q)
    say("\nQuality, encoder and decoder on the NE (mean over clips; BD-rate: negative = fewer bits for the same PSNR-Y)")
    for r in Q:
        say(f"  {r['model']:<11} clips {r['clips']:>2}  " + "  ".join(f"QP{q} {r.get(f'kbps_qp{q}', '-')} kbps {r.get(f'psnr_qp{q}', '-')} dB" for q in QPS))
        for ref in ("released", "control"):
            if f"bd_vs_{ref}_pct" in r:
                say(f"  {'':<11} BD-rate vs {ref}: {r[f'bd_vs_{ref}_pct']} % (per-clip median {r[f'bd_vs_{ref}_median_clip_pct']} %),"
                    f" BD-PSNR {r.get(f'bdpsnr_vs_{ref}_db', '')} dB")
    # --- drift ---------------------------------------------------------------------------------------------------
    Dr = []
    for m, rows in M.items():
        for e in UN:
            for d in UN:
                g = [r for r in rows if r["enc"] == e and r["dec"] == d]
                if not g:
                    continue
                ok = [r for r in g if r["dec_ok"] == "1" and r.get("drift_db") not in ("", None)]
                fails = sum(1 for r in g if r["dec_ok"] != "1")
                row = dict(model=m, enc=e, dec=d, jobs=len(g), failures=fails)
                if e != d and ok:
                    row["drift_mean_db"] = round(st.mean(float(r["drift_db"]) for r in ok), 2)
                    row["drift_worst_frame_db"] = round(min(float(r["drift_min_db"]) for r in ok), 2)
                    row["identical_frames_pct"] = round(100 * sum(float(r["identical_frames"] or 0) for r in ok) / sum(float(r["frames"]) for r in ok), 2)
                    row["psnr_y_mean"] = round(st.mean(float(r["psnr_y"]) for r in ok), 3)
                Dr.append(row)
    with open(f"{R}/drift.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "enc", "dec", "jobs", "failures", "drift_mean_db", "drift_worst_frame_db",
                                          "identical_frames_pct", "psnr_y_mean"], restval=""); w.writeheader(); w.writerows(Dr)
    say("\nDrift: decode on another processor vs the encoder's own reconstruction (PSNR-Y, higher = less drift)")
    say(f"  {'pair':<10} " + "".join(f" {m:>30}" for m in M))
    for e in UN:
        for d in UN:
            if e == d:
                continue
            cells = []
            for m in M:
                x = next((r for r in Dr if r["model"] == m and r["enc"] == e and r["dec"] == d), None)
                cells.append(f"{x.get('drift_mean_db', '-')} (worst {x.get('drift_worst_frame_db', '-')}, fail {x['failures']})" if x else "-")
            say(f"  {e + '>' + d:<10} " + "".join(f" {c:>30}" for c in cells))
    # --- decision against the criterion fixed before the Mac tests -------------------------------------------------
    # a change helps if it reduces drift by more than the control-to-control difference (control vs control_s2),
    # at a VCD quality cost below about 0.2 dB (BD-PSNR against the control)
    # the reference: the control trained alongside; if it is not measured (unstable), released MLVC, with no noise estimate
    ref_m = "control" if "control" in M else "released"
    if ref_m == "released":
        say("\n(no control measured: the decision below compares against released MLVC, without a control-to-control noise estimate)")
    if True:
        dm = lambda m, e, d: next((x.get("drift_mean_db") for x in Dr if x["model"] == m and x["enc"] == e and x["dec"] == d), None)
        pairs = [(e, d) for e in UN for d in UN if e != d and dm(ref_m, e, d) not in (None, "")]
        noise = {pr: abs(dm("control_s2", *pr) - dm(ref_m, *pr)) for pr in pairs if dm("control_s2", *pr) not in (None, "")}
        say("\nDecision (criterion fixed before the Mac tests): drift gain vs the reference must exceed the control-to-control"
            " difference; BD-PSNR vs the reference must be above -0.2 dB")
        say("  noise (|control_s2 - control| mean drift, dB): " + (", ".join(f"{e}>{d} {v:.2f}" for (e, d), v in noise.items()) or "control_s2 not measured yet"))
        for r in Q:
            m = r["model"]
            if m in ("released", ref_m):
                continue
            g = {pr: dm(m, *pr) - dm(ref_m, *pr) for pr in pairs if dm(m, *pr) not in (None, "")}
            gains = ", ".join(f"{e}>{d} {v:+.2f}" + ("" if (e, d) not in noise else (" *" if v > noise[(e, d)] else "")) for (e, d), v in g.items())
            q = r.get(f"bdpsnr_vs_{ref_m}_db", "")
            say(f"  {m:<11} drift gain (dB, * = above noise): {gains or '-'}   BD-PSNR vs {ref_m} {q} dB"
                + ("" if q == "" else ("  (cost OK)" if q > -0.2 else "  (cost TOO HIGH)")))
    open(f"{R}/summary.txt", "w").write("\n".join(lines) + "\n")
    print(f"\n== written: {R}/quality.csv, drift.csv, summary.txt")


if __name__ == "__main__":
    main()
