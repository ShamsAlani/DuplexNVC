#!/usr/bin/env python3
"""E1 analysis: the controller against fixed B* and fixed MLVC-S 540p.

Energy (per energy state: AC, battery, Low Power Mode on battery): energy per frame pair of each setting from the
chip's counters (paced 30 fps duplex calls of 60 s; last 49 s of each call minus the block's idle, / 30 pairs per s;
median of the runs), late frames per direction, and on battery the whole laptop (battery V x I). A policy's energy =
the frame-weighted mean of its settings' energy in that state (each frame costs what its setting costs: the call
runs that setting at that moment); late frames likewise.
Quality: BD-rate (display PSNR-Y, face PSNR-Y, face LPIPS) of every policy against B* and against MLVC-S 540p, from
the mean rate-quality curve over the clips (QP 16/24/32/40), for our call clips, the stock clips and all; per clip.
Also, measured and reported without pass/fail targets: face PSNR-Y on frames with >= 3 participants against B* (group
scenes), each controller's energy against B* in every state, late frames and switches; and two one-input variants for
comparison: the content-only controller (ignores the energy state) and the energy-only controller (ignores faces =
MLVC-S 540p with A1).
usage: e1_tables.py      reads phase2/e1/, writes phase2/e1/results/ (summary.txt, energy.csv, bd.csv, policy.csv)
"""
import csv, glob, json, math, os, statistics as st, sys
import numpy as np
from scipy.interpolate import PchipInterpolator

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
OUT = f"{WORK}/phase2/e1"; RES = f"{OUT}/results"; E = f"{OUT}/energy"
sys.path.insert(0, f"{WORK}/tools")
QPS = [16, 24, 32, 40]
MET = [("psnr_y_display", "display PSNR-Y", False), ("face_psnr_y", "face PSNR-Y", False), ("face_lpips", "face LPIPS", True)]
BLOCKS = [("ac", "AC"), ("battery", "battery"), ("lpm", "Low Power Mode (battery)")]
SETTING_OF = {"bstar": "bstar", "s540": "s540", "s540a1": "s540", "s720g": "s720g"}
DESC = {"bstar": "B* (full MLVC 360p, NE-NE)", "s540": "MLVC-S 540p (NE-NE)", "s720g": "MLVC-S 720p (GPU-NE, A2 bound)"}
trap = getattr(np, "trapezoid", None) or np.trapz


def bd(ref, test, lower_better=False):
    """(BD-rate %, BD-quality) of test vs ref; None where the curves do not overlap"""
    if len(ref) < 4 or len(test) < 4:
        return None, None
    sg = -1 if lower_better else 1
    out = [None, None]
    r = sorted((sg * q, math.log10(k)) for k, q in ref); t = sorted((sg * q, math.log10(k)) for k, q in test)
    lo, hi = max(r[0][0], t[0][0]), min(r[-1][0], t[-1][0])
    if hi > lo:
        qq = np.linspace(lo, hi, 1000)
        out[0] = (10 ** (trap(PchipInterpolator(*zip(*t))(qq) - PchipInterpolator(*zip(*r))(qq), qq) / (hi - lo)) - 1) * 100
    r2 = sorted((math.log10(k), sg * q) for k, q in ref); t2 = sorted((math.log10(k), sg * q) for k, q in test)
    lo, hi = max(r2[0][0], t2[0][0]), min(r2[-1][0], t2[-1][0])
    if hi > lo:
        xx = np.linspace(lo, hi, 1000)
        out[1] = sg * float(trap(PchipInterpolator(*zip(*t2))(xx) - PchipInterpolator(*zip(*r2))(xx), xx) / (hi - lo))
    return out[0], out[1]


# ---------------------------------------------------------------- energy
# The chip reports the GPU on two channels, "GPU Energy" (the same as powermetrics' GPU power, within 0.2 %)
# and "GPU". They measure the same GPU, so only one is counted: GPU_CHANNEL (default "GPU Energy").
GPU_CH = os.environ.get("GPU_CHANNEL", "GPU Energy")


def group(ch):
    if ch.endswith("CPU Energy"): return "CPU"
    if ch == GPU_CH: return "GPU"
    if ch.startswith("ANE"): return "ANE"
    if ch.startswith("DRAM"): return "DRAM"
    return None


def power(path, lo, hi):
    e, t = {}, {}
    for r in csv.DictReader(open(path)):
        ts = float(r["t_epoch_s"])
        if lo <= ts <= hi:
            e[r["channel"]] = e.get(r["channel"], 0.0) + float(r["energy_mJ"]); t[r["channel"]] = t.get(r["channel"], 0.0) + float(r["dt_s"])
    return {c: e[c] / t[c] for c in e if t[c] > 0}


def tfile(o):
    return dict(l.strip().split("=", 1) for l in open(f"{o}/t.txt") if "=" in l)


def energy():
    try:
        import analyze_run as A
    except Exception:
        A = None
    BAT = []
    if os.path.exists(f"{E}/battery.csv"):
        for r in csv.DictReader(open(f"{E}/battery.csv")):
            try: BAT.append((float(r["t_epoch_s"]), float(r["W"])))
            except (ValueError, KeyError): pass
    batw = lambda lo, hi: (lambda v: st.mean(v) if v else None)([-w for t, w in BAT if lo <= t <= hi])
    rows = {}
    for tag, _ in BLOCKS:
        io = f"{E}/{tag}/idle"
        if not os.path.exists(f"{io}/ioe.csv"):
            continue
        t = tfile(io); a, b = float(t["t_start"]), float(t["t_end"])
        idle = power(f"{io}/ioe.csv", a + 5, b - 1); ib = batw(a + 5, b - 1)
        for c in DESC:
            chip, lap, late = [], [], []
            for o in sorted(glob.glob(f"{E}/{tag}/{c}/r*")):
                if not (os.path.exists(f"{o}/ioe.csv") and os.path.exists(f"{o}/t.txt")):
                    continue
                t = tfile(o)
                if "t_end" not in t:
                    continue
                tb = float(t["t_end"])
                try:
                    kv = dict(l.strip().split("=", 1) for l in open(f"{o}/run.txt") if "=" in l)
                    fe = max(float(r["end_ms"]) for r in csv.DictReader(open(f"{o}/frames.csv")))
                    tb = min(tb, float(kv["t0_epoch_ms"]) / 1000 + fe / 1000 + 0.5)
                except Exception:
                    pass
                p = power(f"{o}/ioe.csv", tb - 50, tb - 1)
                chip.append(sum(p.get(ch, 0) - idle.get(ch, 0) for ch in set(p) | set(idle) if group(ch)) / 30)
                bw = batw(tb - 50, tb - 1)
                if bw is not None and ib is not None and t.get("ac") == "0":
                    lap.append((bw - ib) * 1000 / 30)
                if A is not None:
                    try:
                        m, fr = A.load(o)
                        late.append(tuple(A.direction_summary(m, fr, d)["late_or_dropped_pct"] for d in "ED"))
                    except Exception:
                        pass
            if chip:
                rows[(tag, c)] = dict(state=tag, setting=c, desc=DESC[c], runs=len(chip), chip_mJ=st.median(chip),
                                      chip_min=min(chip), chip_max=max(chip), laptop_mJ=st.median(lap) if lap else "",
                                      late_E=max(x[0] for x in late) if late else "", late_D=max(x[1] for x in late) if late else "")
    return rows


# ---------------------------------------------------------------- main
def main():
    os.makedirs(RES, exist_ok=True)
    L = []; say = lambda s="": (print(s), L.append(s))
    alias = json.load(open(f"{OUT}/aliases.json")) if os.path.exists(f"{OUT}/aliases.json") else {}
    dec = list(csv.DictReader(open(f"{OUT}/decisions.csv")))
    R = {}
    if os.path.exists(f"{OUT}/q.csv"):
        for r in csv.DictReader(open(f"{OUT}/q.csv")):
            R.setdefault(r["policy"], {}).setdefault(r["clip"], {})[int(r["qp"])] = r
    for a, p in alias.items():
        if p in R:
            R[a] = R[p]
    clips = sorted({r["clip"] for r in dec})
    groups = {"our call clips": [c for c in clips if c.startswith("rc")], "stock clips": [c for c in clips if not c.startswith("rc")], "all": clips}
    nfr = {c: max(int(r["end"]) for r in dec if r["clip"] == c) + 1 for c in clips}
    say("E1: the controller against fixed B* and fixed MLVC-S 540p (Step 8 windows: 7 from our call clips, 11 stock clips)")

    # what the controller did
    say("\n== decisions (frames per setting, switches, threshold misses; * = segments shown per clip in decisions.csv)")
    pol = []
    for rule in ("a", "b"):
        for state in ("ac", "battery", "lpm"):
            for gname, gcl in groups.items():
                d = [r for r in dec if r["rule"] == rule and r["state"] == state and r["clip"] in gcl]
                f720 = sum(int(r["frames"]) for r in d if r["key"] == "s720g"); ftot = sum(nfr[c] for c in gcl)
                sw = sum(1 for r in d if int(r["seg"]) > 0); miss = sum(int(r["miss"]) for r in d)
                gaps = []
                for c in gcl:
                    st_ = sorted(int(r["start"]) for r in d if r["clip"] == c and int(r["seg"]) > 0)
                    gaps += [b - a for a, b in zip(st_, st_[1:])]
                shortest = round(min(gaps) / 30, 1) if gaps else ""
                pol.append(dict(rule=rule, state=state, group=gname, frames=ftot, frames_720p=f720, switches=sw,
                                shortest_s_between_switches=shortest, miss_frames=miss))
                say(f"   rule {rule}, {state:<8} {gname:<15} 720p (GPU encoder) {100 * f720 / ftot:5.1f} % of frames, {sw:2d} switches"
                    f"{f' (shortest gap {shortest} s)' if gaps else ''}, faces needing 1080p {100 * miss / ftot:5.1f} % of frames")

    # energy
    EN = energy()
    if EN:
        say("\n== energy per frame pair of each setting (chip, mJ, median of runs; min-max), late frames send/receive (%), laptop mJ on battery")
        for tag, td in BLOCKS:
            for c in DESC:
                r = EN.get((tag, c))
                if r:
                    fm = lambda v: "-" if v == "" else f"{v:.2f}"
                    say(f"   {td:<26} {DESC[c]:<32} {r['chip_mJ']:7.1f} ({r['chip_min']:.1f}-{r['chip_max']:.1f})  late "
                        f"{fm(r['late_E'])}/{fm(r['late_D'])}" + (f"  laptop {r['laptop_mJ']:.1f}" if r["laptop_mJ"] != "" else ""))
        with open(f"{RES}/energy.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(next(iter(EN.values())).keys())); w.writeheader(); w.writerows(EN.values())

    def frames_of(policy, c):
        """[(setting, frames)] of a policy on a clip"""
        if policy in ("bstar", "s540", "s540a1"):
            return [(SETTING_OF[policy], nfr[c])]
        _, rule, state = policy.split("_")
        return [(SETTING_OF["s540a1" if r["key"] == "s540" else r["key"]], int(r["frames"]))
                for r in dec if r["clip"] == c and r["rule"] == rule and r["state"] == state]

    def pol_energy(policy, tag, gcl, dec_state=None):
        """frame-weighted energy and worst late % of a policy in energy state tag (dec_state: whose decisions)"""
        p = policy if dec_state is None else policy.rsplit("_", 1)[0] + "_" + dec_state
        tot, n, late = 0.0, 0, []
        for c in gcl:
            for s, k in frames_of(p, c):
                r = EN.get((tag, s))
                if r is None:
                    return None, None
                tot += r["chip_mJ"] * k; n += k
                if r["late_E"] != "":
                    late.append(max(r["late_E"], r["late_D"]))
        return tot / n, max(late) if late else None

    # quality
    bdrows = []
    POL = ["s540", "s540a1"] + [f"ctl_{r}_{s}" for r in ("a", "b") for s in ("ac", "battery", "lpm")]
    for ref in ("bstar", "s540"):
        if ref not in R:
            continue
        say(f"\n== quality: BD-rate against {'B*' if ref == 'bstar' else 'MLVC-S 540p'} (negative = fewer bits for the same quality); "
            f"BD-quality in brackets")
        for gname, gcl in groups.items():
            say(f"   {gname}")
            for p in POL:
                if p == ref or p not in R:
                    continue
                cl = [c for c in gcl if c in R[p] and c in R[ref] and all(q in R[p][c] and q in R[ref][c] for q in QPS)]
                if not cl:
                    continue
                cells = []
                for m, mn, lb in MET:
                    def mc(cf):
                        out = []
                        for q in QPS:
                            v = [float(R[cf][c][q][m]) for c in cl if R[cf][c][q][m] not in ("", "nan")]
                            out.append((st.mean(float(R[cf][c][q]["kbps"]) for c in cl), st.mean(v) if v else float("nan")))
                        return out
                    b, dq = bd(mc(ref), mc(p), lb)
                    bdrows.append(dict(ref=ref, group=gname, policy=p, alias_of=alias.get(p, ""), metric=m, clips=len(cl),
                                       bd_rate_pct=b, bd_quality=dq))
                    cells.append(f"{mn} {'-' if b is None else f'{b:+6.1f} %'} ({'-' if dq is None else f'{dq:+.3f}'})")
                say(f"     {p:<14}{'(= ' + alias[p] + ')' if p in alias else '':<16} " + "   ".join(cells))
    if bdrows:
        with open(f"{RES}/bd.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(bdrows[0].keys())); w.writeheader(); w.writerows(bdrows)

    # group scenes, energy against B*, smoothness: measured values, no pass/fail targets
    say("\n== against B*: group scenes, energy and smoothness (measured; no targets)")
    FA = []
    if os.path.exists(f"{OUT}/faces.csv"):
        FA = [r for r in csv.DictReader(open(f"{OUT}/faces.csv"))]
    for rule in ("a", "b"):
        p = f"ctl_{rule}_ac"; base = alias.get(p, p)
        h1 = None
        if FA and "bstar" in R:
            def curve(cf):
                pts = []
                for q in QPS:
                    v = [float(r["face_psnr_y"]) for r in FA if r["policy"] == cf and int(r["qp"]) == q and r["participants"] not in ("",) and int(r["participants"]) >= 3]
                    cl = sorted({r["clip"] for r in FA if r["policy"] == cf and int(r["qp"]) == q and r["participants"] not in ("",) and int(r["participants"]) >= 3})
                    if v and cl and all(c in R[cf] and q in R[cf][c] for c in cl):
                        pts.append((st.mean(float(R[cf][c][q]["kbps"]) for c in cl), st.mean(v)))
                return pts
            _, h1 = bd(curve("bstar"), curve(base))
        say(f"   rule {rule}, group scenes (>= 3 participants): face PSNR-Y against B* at equal bitrate "
            + ("-" if h1 is None else f"{h1:+.2f} dB"))
        for tag in ("ac", "battery", "lpm"):
            pe, pl = pol_energy(f"ctl_{rule}_{tag}", tag, clips) if EN else (None, None)
            be, _ = pol_energy("bstar", tag, clips) if EN else (None, None)
            pr = next((r for r in pol if r["rule"] == rule and r["state"] == tag and r["group"] == "all"), None)
            if pe is not None and be:
                say(f"   rule {rule}, {tag:<8} energy {pe:6.1f} vs B* {be:5.1f} mJ per frame pair ({(pe - be) / be * 100:+.1f} %), "
                    f"worst late {'-' if pl is None else f'{pl:.2f} %'}, {pr['switches'] if pr else '-'} switches")

    # energy of every policy, and the one-input controllers
    if EN:
        say("\n== energy per frame pair of each policy in each state (frame-weighted over all 18 windows; worst late %)")
        prow = []
        for tag, td in BLOCKS:
            for name, p, ds in [("B*", "bstar", None), ("MLVC-S 540p", "s540", None), ("energy-only (MLVC-S 540p + A1)", "s540a1", None)] + \
                               [(f"controller rule {r}", f"ctl_{r}_{tag}", None) for r in ("a", "b")] + \
                               [(f"content-only rule {r} (ignores the energy state)", f"ctl_{r}_{tag}", "ac") for r in ("a", "b")]:
                for gname, gcl in groups.items():
                    e_, l_ = pol_energy(p, tag, gcl, ds)
                    if e_ is None:
                        continue
                    prow.append(dict(state=tag, policy=name, group=gname, mJ=round(e_, 2), late_max=l_))
                    if gname == "all":
                        say(f"   {td:<26} {name:<48} {e_:7.1f} mJ   late {'-' if l_ is None else f'{l_:.2f} %'}")
        with open(f"{RES}/policy.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(prow[0].keys())); w.writeheader(); w.writerows(prow)
    with open(f"{RES}/decisions_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(pol[0].keys())); w.writeheader(); w.writerows(pol)
    open(f"{RES}/summary.txt", "w").write("\n".join(L) + "\n")
    print(f"\n== written: {RES}/summary.txt, energy.csv, bd.csv, policy.csv, decisions_summary.csv")


if __name__ == "__main__":
    main()
