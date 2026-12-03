#!/usr/bin/env python3
"""D12 (ablation) tables: what each part of the controller adds. BD-rate (display PSNR-Y, face PSNR-Y, face LPIPS) of the
controller without A1 and without the seat rule against the full controller, and each against fixed B* and fixed
MLVC-S 540p + A1, on our call clips, the stock clips and all 18 windows (E1's method: mean rate-quality curve over the
clips, QP 16/24/32/40). Also per variant: switches, frames at 720p, and chip energy per frame pair as the
frame-weighted mean of its settings' energy (E1b's energy.csv, AC). Measured values only, no targets.
usage: d12_tables.py      reads phase2/d12/, writes phase2/d12/results/
"""
import csv, os, statistics as st, sys
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(D), "e1"))
import e1_tables as T

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
O = f"{WORK}/phase2/d12"; E1B = f"{WORK}/phase2/e1b"; RES = f"{O}/results"
os.makedirs(RES, exist_ok=True)
L = []; say = lambda s="": (print(s), L.append(s))

R = {}
for r in csv.DictReader(open(f"{O}/q.csv")):
    R.setdefault(r["policy"], {}).setdefault(r["clip"], {})[int(r["qp"])] = r
clips = sorted(R.get("full", {}))
groups = {"our call clips": [c for c in clips if c.startswith("rc")], "stock clips": [c for c in clips if not c.startswith("rc")], "all": clips}


def curve(pol, cl, key):
    pts = []
    for qp in T.QPS:
        rr = [R[pol][c][qp] for c in cl if c in R.get(pol, {}) and qp in R[pol][c]]
        if len(rr) != len(cl):
            return []
        try:
            pts.append((st.mean(float(r["kbps"]) for r in rr), st.mean(float(r[key]) for r in rr)))
        except (ValueError, KeyError):
            return []
    return pts


rows = []
say("D12 (ablation): the controller (E1b, rule a, AC) with one part removed, against the full controller and the fixed settings")
for test in ("noA1", "noseat", "full"):
    for ref in ("full", "bstar", "s540a1"):
        if test == ref:
            continue
        for g, cl in groups.items():
            out = dict(test=test, ref=ref, group=g, clips=len(cl))
            for key, name, lower in T.MET:
                b, dq = T.bd(curve(ref, cl, key), curve(test, cl, key), lower)
                out[f"bd_{key}_pct"] = None if b is None else round(b, 2)
                out[f"bdq_{key}"] = None if dq is None else round(dq, 4)
            rows.append(out)
with open(f"{RES}/bd.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
fmt = lambda v: "   -  " if v is None else f"{v:+6.1f} %"
for r in rows:
    if r["group"] == "all" or r["ref"] == "full":
        say(f"   {r['test']:<7} vs {r['ref']:<7} {r['group']:<15} display PSNR-Y {fmt(r['bd_psnr_y_display_pct'])}   "
            f"face PSNR-Y {fmt(r['bd_face_psnr_y_pct'])}   face LPIPS {fmt(r['bd_face_lpips_pct'])}")

# decisions: switches and 720p frames per variant; energy from E1b's per-setting energy on AC
EN = {}
for r in csv.DictReader(open(f"{E1B}/results/energy.csv")):
    if r["state"] == "ac":
        EN[r["setting"]] = float(r["chip_mJ"])
say("\n   decisions on AC (all 18 windows): switches, share of frames at 720p, chip energy (frame-weighted, E1b's AC energy)")
summ = []
for name, path in (("full", f"{E1B}/decisions.csv"), ("noseat", f"{O}/decisions.csv")):
    seg = [r for r in csv.DictReader(open(path)) if r["rule"] == "a" and r["state"] == "ac"]
    n = sum(int(r["frames"]) for r in seg); n720 = sum(int(r["frames"]) for r in seg if r["key"] == "s720n")
    sw = sum(1 for r in seg if r["seg"] != "0")
    e = (sum(int(r["frames"]) * EN.get("s540", 0) for r in seg if r["key"] == "s540")
         + sum(int(r["frames"]) * EN.get("s720n", 0) for r in seg if r["key"] == "s720n")) / n if n else None
    summ.append(dict(variant=name, frames=n, switches=sw, frames_720p_pct=round(100 * n720 / n, 1), chip_mJ=round(e, 1) if e else None))
    say(f"   {name:<7} switches {sw:3d}   720p {100 * n720 / n:5.1f} % of frames   chip {e:6.1f} mJ per frame pair")
say("   noA1 uses the full controller's decisions; A1's own time and energy cost is D8 (A1 on/off in R0)")
with open(f"{RES}/decisions_summary.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(summ[0])); w.writeheader(); w.writerows(summ)
open(f"{RES}/summary.txt", "w").write("\n".join(L) + "\n")
print(f"\n   written: {RES}/bd.csv, decisions_summary.csv, summary.txt")
