#!/usr/bin/env python3
"""Rate-distortion-energy analysis: at the same bitrate and the same energy budget, is it better to code with a
large network at a low resolution (full MLVC 360p, B*) or with a small network at a higher resolution
(MLVC-S 540p / 720p)? Quality is compared at the displayed size (1920x1080) and at equal bitrate.

  python3 rd_energy.py [<repo root>]        (default: three levels above this file)

Inputs, all in the repository:
  baseline/10_quality_per_setting_experiment/raw_data/q.csv         quality of every setting x QP x clip (20 VCD clips)
  baseline/10_quality_per_setting_experiment/results/energy_qp.csv  energy of every setting x QP (exp. 10 method)
  baseline/09_placement_experiment/results/table_feasible.csv       frame-rate label of every setting x placement,
      and the energy of the two settings exp. 10 did not measure for energy (full MLVC 540p NE-NE, MLVC-S 720p
      NE-NE; exp. 09 at QP 26, same method)
  controller/E1_offline_evaluation_720p_on_GPU/raw_data/q.csv, results/policy.csv            E1 controllers (18 Step 8 windows)
  controller/E1b_offline_controller_evaluation/raw_data/quality/q.csv, results/policy.csv   E1b controllers (same windows)

Outputs in ../results/:
  fig_rd_display.png/.pdf    1. RD curves at display size, one per setting, labelled with energy per frame pair
  eqrate_energy.csv          2. quality of every setting at 170/287/400/600/1000 kbps and the quality-energy front
  bd_settings.csv            3. BD-rate of every setting against B* and against MLVC-S 540p, three display metrics
  controllers.csv            4. the E1 and E1b controllers: energy and BD-rate against B* and MLVC-S 540p
  fig_controllers.png/.pdf   4. controllers' RD curves (all 18 windows) and energy against BD-rate
  summary.txt                every table above as text

Method: experiment 10's own (baseline/10_quality_per_setting_experiment/scripts/quality_tables.py):
quality is interpolated with PCHIP on log bitrate only where curves overlap (no extrapolation); BD-rate is the
mean log-rate difference at equal quality over the overlapping quality range; face LPIPS is lower-is-better.
Controller curves are the mean over clips per QP (E1's e1_tables.py).
"""
import csv, math, os, statistics as st, sys

import numpy as np
from scipy.interpolate import PchipInterpolator
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(HERE, "..", "results")
E10 = os.path.join(ROOT, "baseline", "10_quality_per_setting_experiment", "results")
E09 = os.path.join(ROOT, "baseline", "09_placement_experiment", "results")
E1 = os.path.join(ROOT, "controller", "E1_offline_evaluation_720p_on_GPU")
E1B = os.path.join(ROOT, "controller", "E1b_offline_controller_evaluation")

MET = [("psnr_y_display", "display PSNR-Y (dB)", False), ("face_psnr_y", "face PSNR-Y (dB)", False),
       ("face_lpips", "face LPIPS (lower is better)", True)]
SHORT = {"psnr_y_display": "display", "face_psnr_y": "face Y", "face_lpips": "LPIPS"}
TARGETS = [170, 287, 400, 600, 1000]
QPS = [16, 24, 32, 40]
BSTAR, S540 = "mlvc_360p_npu-npu", "mlvcs_540p_npu-npu"
L = []


def say(s=""):
    print(s); L.append(s)


# ---------- experiment 10's method, unchanged (quality_tables.py) ----------
def bd(ref, test, lower_better=False):
    """BD-rate (%) of test vs ref at equal quality and BD-quality at equal rate; None if no overlap."""
    if len(ref) < 4 or len(test) < 4:
        return None, None
    sg = -1 if lower_better else 1
    r = sorted((sg * q, math.log10(k)) for k, q in ref); t = sorted((sg * q, math.log10(k)) for k, q in test)
    out = [None, None]
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi > lo:
        fr = PchipInterpolator(*zip(*r)); ft = PchipInterpolator(*zip(*t))
        qq = np.linspace(lo, hi, 1000)
        out[0] = (10 ** (np.trapezoid(ft(qq) - fr(qq), qq) / (hi - lo)) - 1) * 100
    r2 = sorted((math.log10(k), sg * q) for k, q in ref); t2 = sorted((math.log10(k), sg * q) for k, q in test)
    lo, hi = max(r2[0][0], t2[0][0]), min(r2[-1][0], t2[-1][0])
    if hi > lo:
        fr = PchipInterpolator(*zip(*r2)); ft = PchipInterpolator(*zip(*t2))
        xx = np.linspace(lo, hi, 1000)
        out[1] = sg * float(np.trapezoid(ft(xx) - fr(xx), xx) / (hi - lo))
    return out[0], out[1]


def at_rate(pts, kbps):
    """Quality at kbps along a curve (PCHIP on log rate); None outside the curve's measured range."""
    pts = sorted(pts)
    if not pts or kbps < pts[0][0] or kbps > pts[-1][0]:
        return None
    return float(PchipInterpolator([math.log10(k) for k, _ in pts], [q for _, q in pts])(math.log10(kbps)))


def rcsv(path):
    return list(csv.DictReader(open(path, newline="")))


def wcsv(name, rows):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else ("" if v is None else v)) for k, v in r.items()})


def fmt(v, n=2, pct=False):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return f"{v:+.{n}f} %" if pct else f"{v:.{n}f}"


def dominated(a, b, m, lower):
    """True if b is at least as good as a in energy and quality m, and strictly better in one of them."""
    qa, qb = a[m], b[m]
    if qa is None or qb is None:
        return False
    better_q = qb < qa if lower else qb > qa
    eq_q = qb == qa
    return b["mJ"] <= a["mJ"] and (better_q or eq_q) and (b["mJ"] < a["mJ"] or better_q)


# ---------- 0. settings: quality curves, energy, frame-rate label ----------
def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


def load_settings():
    # mean over the 20 clips per setting and QP, from exp. 10's per-clip file and with exp. 10's own averaging
    # (rd_mean.csv holds the same means rounded to 4 decimals; unrounded keeps BD-rates identical to exp. 10's)
    q = rcsv(os.path.join(E10, "..", "raw_data", "q.csv"))
    rd = []
    for c in sorted({r["cfg"] for r in q}):
        for qp in (16, 24, 26, 32, 40):  # every QP of exp. 10's curves
            g = [r for r in q if r["cfg"] == c and int(r["qp"]) == qp]
            if not g:
                continue
            row = dict(cfg=c, qp=qp, kbps=st.mean(num(r["kbps"]) for r in g))
            for m, _, _ in MET:
                v = [num(r[m]) for r in g if num(r[m]) is not None]
                row[m] = st.mean(v) if v else None
            rd.append(row)
    names = {r["cfg"]: r["setting"] for r in rcsv(os.path.join(E10, "rd_mean.csv"))}
    feas = {(r["model"], r["res"], r["enc"], r["dec"]): r for r in rcsv(os.path.join(E09, "table_feasible.csv"))}
    en = {}
    for r in rcsv(os.path.join(E10, "energy_qp.csv")):
        en.setdefault(r["cfg"], []).append(float(r["mJ_combined"]))
    S = {}
    for r in rd:
        c = r["cfg"]
        s = S.setdefault(c, dict(cfg=c, name=names[c], pts={m: [] for m, _, _ in MET}, kbps=[]))
        for m, _, _ in MET:
            if r[m] is not None:
                s["pts"][m].append((r["kbps"], r[m]))
        s["kbps"].append(r["kbps"])
    for c, s in S.items():
        model, res, place = c.split("_")[0], c.split("_")[1], c.split("_")[2]
        enc, dec = place.split("-")
        f = feas.get((model, res, enc, dec))
        lab = (f["label"] if f else "")
        s["label"] = "30 fps" if lab.startswith("30 fps") else lab
        if c in en:
            s["mJ"], s["mJ_source"] = st.median(en[c]), "exp. 10, median of QP 16-40"
        else:
            s["mJ"], s["mJ_source"] = float(f["mJ_per_pair"]), "exp. 09, QP 26"
        s["short"] = s["name"].replace("Full MLVC", "MLVC").replace(" (GPU enc)", " GPU-NE")
        if c == BSTAR:
            s["short"] += " (B*)"
    return S


def main():
    os.makedirs(OUT, exist_ok=True)
    S = load_settings()
    order = sorted(S, key=lambda c: S[c]["mJ"])
    say("== settings (experiment 10 quality on 20 VCD clips; energy per frame pair, NE + CPU + GPU, idle subtracted)")
    for c in order:
        s = S[c]
        say(f"   {s['short']:<26} {s['mJ']:7.1f} mJ  ({s['mJ_source']})  {s['label']:<12}"
            f"  {min(s['kbps']):6.0f}-{max(s['kbps']):6.0f} kbps")

    # ---------- 1. RD curves at display size ----------
    cols = plt.get_cmap("tab10").colors
    fig, axs = plt.subplots(1, 3, figsize=(16, 5.2))
    for i, c in enumerate(order):
        s = S[c]
        ls = "-" if s["label"] == "30 fps" else "--"
        lw = 2.6 if c in (BSTAR, S540) else 1.5
        for ax, (m, lab, _) in zip(axs, MET):
            p = sorted(s["pts"][m])
            ax.plot([k for k, _ in p], [q for _, q in p], ls, marker="o", ms=4, lw=lw, color=cols[i % 10],
                    label=f"{s['short']}: {s['mJ']:.0f} mJ, {s['label']}")
    for ax, (m, lab, lower) in zip(axs, MET):
        ax.set_xscale("log"); ax.set_xlabel("bitrate (kbps)"); ax.set_ylabel(lab); ax.grid(alpha=.3, which="both")
        for t in TARGETS:
            ax.axvline(t, color="0.85", lw=.8, zorder=0)
        if lower:
            ax.invert_yaxis()
    axs[0].legend(fontsize=7.5, loc="lower right", title="setting: energy per frame pair, frame rate", title_fontsize=8)
    fig.suptitle("Quality at the displayed size (1080p) against bitrate, 20 VCD clips (experiment 10). "
                 "Solid: 30 fps; dashed: 15 fps only or infeasible. Vertical lines: 170/287/400/600/1000 kbps.", fontsize=9)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"fig_rd_display.{ext}"), dpi=150)
    plt.close(fig)

    # ---------- 2. equal bitrate: quality and the quality-energy front ----------
    rows = []
    say("\n== quality at equal bitrate (PCHIP on log rate, no extrapolation) and the quality-energy front")
    say("   front = no other setting has less or equal energy and better or equal quality; * all settings, + 30 fps only")
    for t in TARGETS:
        cand = []
        for c in order:
            s = S[c]
            v = {m: at_rate(s["pts"][m], t) for m, _, _ in MET}
            cand.append(dict(cfg=c, short=s["short"], label=s["label"], mJ=s["mJ"], **v))
        for a in cand:
            for m, _, lower in MET:
                a[f"front_{SHORT[m]}_all"] = a[m] is not None and not any(dominated(a, b, m, lower) for b in cand if b is not a)
                a[f"front_{SHORT[m]}_30fps"] = (a[m] is not None and a["label"] == "30 fps" and not any(
                    dominated(a, b, m, lower) for b in cand if b is not a and b["label"] == "30 fps"))
        say(f"\n   {t} kbps        {'mJ':>6}  {'display':>8}  {'face Y':>8}  {'LPIPS':>7}")
        for a in cand:
            if all(a[m] is None for m, _, _ in MET):
                continue
            fl = lambda m: ("*" if a[f"front_{SHORT[m]}_all"] else " ") + ("+" if a[f"front_{SHORT[m]}_30fps"] else " ")
            say(f"   {a['short']:<17}{a['mJ']:6.0f}  {fmt(a['psnr_y_display']):>6}{fl('psnr_y_display')}"
                f"{fmt(a['face_psnr_y']):>8}{fl('face_psnr_y')}{fmt(a['face_lpips'], 3):>7}{fl('face_lpips')}"
                f"  {a['label']}")
            rows.append(dict(target_kbps=t, cfg=a["cfg"], setting=a["short"], label=a["label"], mJ_per_pair=a["mJ"],
                             psnr_y_display=a["psnr_y_display"], face_psnr_y=a["face_psnr_y"], face_lpips=a["face_lpips"],
                             **{k: int(v) for k, v in a.items() if k.startswith("front_")}))
    wcsv("eqrate_energy.csv", rows)

    # ---------- 3. BD-rate of every setting against B* and against MLVC-S 540p ----------
    bdrows = []
    for ref in (BSTAR, S540):
        say(f"\n== BD-rate against {S[ref]['short']} (negative = fewer bits for the same quality; - = no overlap); "
            "BD-quality in brackets")
        for c in order:
            if c == ref:
                continue
            cells = []
            for m, _, lower in MET:
                b, q = bd(S[ref]["pts"][m], S[c]["pts"][m], lower)
                bdrows.append(dict(ref=S[ref]["short"], setting=S[c]["short"], cfg=c, label=S[c]["label"],
                                   mJ_per_pair=S[c]["mJ"], energy_vs_ref_pct=100 * (S[c]["mJ"] / S[ref]["mJ"] - 1),
                                   metric=m, bd_rate_pct=b, bd_quality=q))
                cells.append(f"{SHORT[m]} {fmt(b, 1, True):>8} ({fmt(q, 3 if lower else 2)})")
            say(f"   {S[c]['short']:<17} {S[c]['mJ']:6.0f} mJ ({100 * (S[c]['mJ'] / S[ref]['mJ'] - 1):+5.0f} %)  "
                + "  ".join(cells))
    wcsv("bd_settings.csv", bdrows)

    # ---------- 4. the controllers of E1 and E1b on the 18 Step 8 windows ----------
    gens = {"E1": (os.path.join(E1, "raw_data", "q.csv"), os.path.join(E1, "results", "policy.csv"),
                   "720p step: MLVC-S 720p, encoder on the GPU (s720g)"),
            "E1b": (os.path.join(E1B, "raw_data", "quality", "q.csv"), os.path.join(E1B, "results", "policy.csv"),
                    "720p step: MLVC-S 720p on the NE with A1 (s720n)")}
    # which quality curve each policy x state uses (E1 and E1b README / bd.csv aliases: identical decisions)
    curve_of = {
        "E1": {"ac": {"controller rule a": "ctl_a_ac", "controller rule b": "ctl_b_ac"},
               "battery": {"controller rule a": "ctl_a_ac", "controller rule b": "ctl_a_ac"},
               "lpm": {"controller rule a": "s540a1", "controller rule b": "s540a1"}},
        "E1b": {"ac": {"controller rule a": "ctl_a_ac", "controller rule b": "ctl_b_ac"},
                "battery720": {"controller rule a": "ctl_a_ac", "controller rule b": "ctl_b_ac"},
                "battery540": {"controller rule a": "s540a1", "controller rule b": "s540a1"},
                "lpm": {"controller rule a": "s540a1", "controller rule b": "s540a1"}}}
    fixed = {"B*": "bstar", "MLVC-S 540p": "s540", "energy-only (MLVC-S 540p + A1)": "s540a1",
             "content-only rule a (ignores the energy state)": "ctl_a_ac",
             "content-only rule b (ignores the energy state)": "ctl_b_ac"}
    groups = {"all": lambda c: True, "our call clips": lambda c: c.startswith("rc"),
              "stock clips": lambda c: not c.startswith("rc")}
    crows, curves = [], {}
    for g, (qf, pf, desc) in gens.items():
        Q = rcsv(qf)
        R = {}
        for r in Q:
            R.setdefault(r["policy"], {}).setdefault(r["clip"], {})[int(r["qp"])] = r
        clips = sorted({r["clip"] for r in Q})

        def mc(pol, m, gname):
            cl = [c for c in clips if groups[gname](c)]
            out = []
            for q in QPS:
                v = [float(R[pol][c][q][m]) for c in cl if R[pol][c][q][m] not in ("", "nan")]
                out.append((st.mean(float(R[pol][c][q]["kbps"]) for c in cl), st.mean(v) if v else float("nan")))
            return out
        for pol in R:
            curves[(g, pol)] = {m: mc(pol, m, "all") for m, _, _ in MET}
        P = rcsv(pf)
        say(f"\n== {g} controllers ({desc}); 18 Step 8 windows")
        for r in P:
            state, name, gname = r["state"], r["policy"], r["group"]
            pol = fixed.get(name) or curve_of[g].get(state, {}).get(name)
            if pol is None:
                continue
            chip = float(r.get("chip_mJ") or r.get("mJ"))
            lap = float(r["laptop_mJ"]) if r.get("laptop_mJ") not in (None, "") else None
            row = dict(generation=g, state=state, policy=name, quality_curve=pol, group=gname, chip_mJ=chip,
                       laptop_mJ=lap, late_max_pct=float(r["late_max"]))
            for refname, ref in (("bstar", "bstar"), ("s540", "s540")):
                for m, _, lower in MET:
                    b, q = (None, None) if pol == ref else bd(mc(ref, m, gname), mc(pol, m, gname), lower)
                    row[f"bd_vs_{refname}_{SHORT[m].replace(' ', '_')}_pct"] = b
                    row[f"bdq_vs_{refname}_{SHORT[m].replace(' ', '_')}"] = q
            crows.append(row)
        say(f"   {'state':<11}{'policy':<46}{'chip mJ':>8}{'laptop':>8}   BD-rate vs B* (all windows): "
            "display / face Y / LPIPS")
        for row in crows:
            if row["generation"] != g or row["group"] != "all":
                continue
            say(f"   {row['state']:<11}{row['policy']:<46}{row['chip_mJ']:8.1f}{fmt(row['laptop_mJ'], 1):>8}   "
                f"{fmt(row['bd_vs_bstar_display_pct'], 1, True):>8} / {fmt(row['bd_vs_bstar_face_Y_pct'], 1, True):>8}"
                f" / {fmt(row['bd_vs_bstar_LPIPS_pct'], 1, True):>8}")
    wcsv("controllers.csv", crows)

    # figure: controllers' RD curves (all windows, AC decisions) and energy (AC) against BD-rate vs B*
    fig, axs = plt.subplots(2, 3, figsize=(16, 9.5))
    show = [("E1b", "bstar", "B*", "k", "-"), ("E1b", "s540", "MLVC-S 540p", "tab:blue", "-"),
            ("E1b", "s540a1", "MLVC-S 540p + A1 (energy-only)", "tab:cyan", "-"),
            ("E1", "ctl_a_ac", "E1 controller rule a (GPU 720p)", "tab:red", "--"),
            ("E1", "ctl_b_ac", "E1 controller rule b (GPU 720p)", "tab:orange", "--"),
            ("E1b", "ctl_a_ac", "E1b controller rule a (NE 720p)", "tab:green", "-"),
            ("E1b", "ctl_b_ac", "E1b controller rule b (NE 720p)", "tab:olive", "-")]
    acE = {(r["generation"], r["quality_curve"]): r["chip_mJ"] for r in crows
           if r["state"] == "ac" and r["group"] == "all"}
    for ax, (m, lab, lower) in zip(axs[0], MET):
        for g, pol, name, col, ls in show:
            p = curves[(g, pol)][m]
            ax.plot([k for k, _ in p], [q for _, q in p], ls, marker="o", ms=4, color=col,
                    label=f"{name}: {acE.get((g, pol), float('nan')):.0f} mJ (AC)")
        ax.set_xscale("log"); ax.set_xlabel("bitrate (kbps)"); ax.set_ylabel(lab); ax.grid(alpha=.3, which="both")
        if lower:
            ax.invert_yaxis()
    axs[0][0].legend(fontsize=7.5, loc="lower right")
    marks = {"ac": "o", "battery": "s", "battery720": "s", "battery540": "D", "lpm": "^"}
    for ax, (m, lab, lower) in zip(axs[1], MET):
        key = f"bd_vs_bstar_{SHORT[m].replace(' ', '_')}_pct"
        for r in crows:
            if r["group"] != "all" or r[key] is None and r["quality_curve"] != "bstar":
                continue
            y = 0.0 if r["quality_curve"] == "bstar" else r[key]
            col = {"bstar": "k", "s540": "tab:blue", "s540a1": "tab:cyan"}.get(
                r["quality_curve"], {"E1": "tab:red", "E1b": "tab:green"}[r["generation"]])
            ax.scatter(r["chip_mJ"], y, marker=marks.get(r["state"], "x"), color=col, s=40, alpha=.8)
        ax.axhline(0, color="0.6", lw=.8)
        ax.set_xscale("log"); ax.set_xlabel("chip energy per frame pair (mJ, E1 method)")
        ax.set_ylabel(f"BD-rate vs B* on {SHORT[m]} (%)  (lower = better)"); ax.grid(alpha=.3, which="both")
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls="", marker=mk, color="0.4", label=s) for s, mk in
         (("AC", "o"), ("battery", "s"), ("battery, 540p only (E1b)", "D"), ("Low Power Mode", "^"))]
    h += [Line2D([], [], ls="", marker="o", color=c, label=n) for n, c in
          (("B*", "k"), ("MLVC-S 540p", "tab:blue"), ("MLVC-S 540p + A1", "tab:cyan"), ("E1 controllers", "tab:red"),
           ("E1b controllers", "tab:green"))]
    axs[1][2].legend(handles=h, fontsize=7.5, loc="upper right")
    fig.suptitle("Controllers on the 18 Step 8 windows (mean curve over windows). Top: quality against bitrate. "
                 "Bottom: chip energy against BD-rate vs B*, every power state.", fontsize=9)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"fig_controllers.{ext}"), dpi=150)
    plt.close(fig)

    open(os.path.join(OUT, "summary.txt"), "w").write("\n".join(L) + "\n")
    print(f"\n== written to {os.path.abspath(OUT)}")


if __name__ == "__main__":
    main()
