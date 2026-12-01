#!/usr/bin/env python3
"""E1b analysis (Task 3 with Task 1): the controller with no GPU (720p step = MLVC-S 720p, NE-NE, A1) against fixed B*
and fixed MLVC-S 540p, using E1's method (e1_tables.bd, the same clips, QPs and metrics).

States: ac; battery720 (720p allowed on battery); battery540 (540p only on battery); lpm (540p only).
A policy's energy = the frame-weighted mean of its settings' chip energy in that state (Task 1 / E1 energy.csv);
on battery also the whole laptop. Measured values only, no targets.
usage: e1b_tables.py [phase2/e1b] [E1 scripts dir]      writes <e1b>/results/ (summary.txt, bd.csv, policy.csv, decisions_summary.csv)
"""
import csv, json, os, statistics as st, sys

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
OUT = sys.argv[1] if len(sys.argv) > 1 else f"{WORK}/phase2/e1b"
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "e1"))
import e1_tables as T

RES = f"{OUT}/results"
QPS, MET = T.QPS, T.MET
STATES = [("ac", "ac", "AC"), ("battery720", "battery", "battery, 720p allowed"),
          ("battery540", "battery", "battery, 540p only"), ("lpm", "lpm", "Low Power Mode, 540p only")]
SETTING_OF = {"bstar": "bstar", "s540": "s540", "s540a1": "s540", "s720n": "s720n"}


def main():
    os.makedirs(RES, exist_ok=True)
    L = []; say = lambda s="": (print(s), L.append(s))
    alias = json.load(open(f"{OUT}/aliases.json"))
    dec = list(csv.DictReader(open(f"{OUT}/decisions.csv")))
    R = {}
    for r in csv.DictReader(open(f"{OUT}/q.csv")):
        R.setdefault(r["policy"], {}).setdefault(r["clip"], {})[int(r["qp"])] = r
    for a, p in alias.items():
        if p in R:
            R[a] = R[p]
    EN = {}
    for r in csv.DictReader(open(f"{RES}/energy.csv")):
        EN[(r["state"], r["setting"])] = {k: (float(v) if v not in ("", None) and k not in ("state", "setting", "desc") else v) for k, v in r.items()}
    clips = sorted({r["clip"] for r in dec})
    groups = {"our call clips": [c for c in clips if c.startswith("rc")], "stock clips": [c for c in clips if not c.startswith("rc")], "all": clips}
    nfr = {c: max(int(r["end"]) for r in dec if r["clip"] == c) + 1 for c in clips}
    say("E1b: the controller with no GPU (720p step = MLVC-S 720p NE-NE + A1) against fixed B* and fixed MLVC-S 540p")
    say("(18 Step 8 windows: 7 from our call clips, 11 stock clips; QP 16/24/32/40; E1's method)")

    say("\n== decisions (share of frames at 720p, switches, frames whose faces would need 1080p)")
    pol = []
    for rule in ("a", "b"):
        for state, _, sd in STATES:
            for gname, gcl in groups.items():
                d = [r for r in dec if r["rule"] == rule and r["state"] == state and r["clip"] in gcl]
                f720 = sum(int(r["frames"]) for r in d if r["key"] == "s720n"); ftot = sum(nfr[c] for c in gcl)
                sw = sum(1 for r in d if int(r["seg"]) > 0); miss = sum(int(r["miss"]) for r in d)
                pol.append(dict(rule=rule, state=state, group=gname, frames=ftot, frames_720p=f720, switches=sw, miss_frames=miss))
                if gname == "all":
                    say(f"   rule {rule}, {sd:<26} 720p {100 * f720 / ftot:5.1f} % of frames, {sw:2d} switches, "
                        f"faces needing 1080p {100 * miss / ftot:4.1f} % of frames")

    def frames_of(policy, c):
        if policy in SETTING_OF:
            return [(SETTING_OF[policy], nfr[c])]
        _, rule, state = policy.split("_", 2)
        return [(SETTING_OF["s540a1" if r["key"] == "s540" else r["key"]], int(r["frames"]))
                for r in dec if r["clip"] == c and r["rule"] == rule and r["state"] == state]

    def pol_energy(policy, etag, gcl, field="chip_mJ"):
        tot, n, late = 0.0, 0, []
        for c in gcl:
            for s, k in frames_of(policy, c):
                r = EN.get((etag, s))
                if r is None or r.get(field) in ("", None):
                    return None, None
                tot += r[field] * k; n += k
                late.append(max(r["late_E"] or 0, r["late_D"] or 0))
        return tot / n, max(late) if late else None

    say("\n== energy per frame pair of each policy (frame-weighted over the 18 windows; chip mJ; laptop mJ on battery; worst late %)")
    prow = []
    for state, etag, sd in STATES:
        for name, p in [("B*", "bstar"), ("MLVC-S 540p", "s540"), ("energy-only (MLVC-S 540p + A1)", "s540a1"),
                        ("controller rule a", f"ctl_a_{state}"), ("controller rule b", f"ctl_b_{state}")]:
            for gname, gcl in groups.items():
                e_, l_ = pol_energy(p, etag, gcl)
                lap, _ = pol_energy(p, etag, gcl, "laptop_mJ") if etag != "ac" else (None, None)
                if e_ is None:
                    continue
                prow.append(dict(state=state, policy=name, group=gname, chip_mJ=round(e_, 2), laptop_mJ=None if lap is None else round(lap, 1), late_max=l_))
                if gname == "all":
                    say(f"   {sd:<26} {name:<32} {e_:6.1f} mJ" + (f"   laptop {lap:6.1f}" if lap else "") + f"   late {l_:.2f} %")

    bdrows = []
    POL = ["s540", "s540a1", "ctl_a_ac", "ctl_b_ac"]
    for ref in ("bstar", "s540"):
        say(f"\n== quality: BD-rate against {'B*' if ref == 'bstar' else 'MLVC-S 540p'} (negative = fewer bits for the same quality); BD-quality in brackets")
        say("   (the battery720 controllers make the same decisions as AC; battery540 and LPM = energy-only)")
        for gname, gcl in groups.items():
            say(f"   {gname}")
            for p in POL:
                if p == ref:
                    continue
                cl = [c for c in gcl if c in R[p] and c in R[ref] and all(q in R[p][c] and q in R[ref][c] for q in QPS)]
                cells = []
                for m, mn, lb in MET:
                    def mc(cf):
                        out = []
                        for q in QPS:
                            v = [float(R[cf][c][q][m]) for c in cl if R[cf][c][q][m] not in ("", "nan")]
                            out.append((st.mean(float(R[cf][c][q]["kbps"]) for c in cl), st.mean(v) if v else float("nan")))
                        return out
                    b, dq = T.bd(mc(ref), mc(p), lb)
                    bdrows.append(dict(ref=ref, group=gname, policy=p, metric=m, clips=len(cl), bd_rate_pct=b, bd_quality=dq))
                    cells.append(f"{mn} {'-' if b is None else f'{b:+6.1f} %'} ({'-' if dq is None else f'{dq:+.3f}'})")
                say(f"     {p:<10} " + "   ".join(cells))

    FA = list(csv.DictReader(open(f"{OUT}/faces.csv")))
    say("\n== group scenes (>= 3 participants): face PSNR-Y against B* at equal bitrate")
    for rule in ("a", "b"):
        def curve(cf):
            pts = []
            for q in QPS:
                rows = [r for r in FA if r["policy"] == cf and int(r["qp"]) == q and r["participants"] != "" and int(r["participants"]) >= 3]
                cl = sorted({r["clip"] for r in rows})
                if rows and all(c in R[cf] and q in R[cf][c] for c in cl):
                    pts.append((st.mean(float(R[cf][c][q]["kbps"]) for c in cl), st.mean(float(r["face_psnr_y"]) for r in rows)))
            return pts
        _, h = T.bd(curve("bstar"), curve(f"ctl_{rule}_ac"))
        say(f"   rule {rule}: {'-' if h is None else f'{h:+.2f} dB'}")
    for n, rows in (("bd.csv", bdrows), ("policy.csv", prow), ("decisions_summary.csv", pol)):
        with open(f"{RES}/{n}", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    open(f"{RES}/summary.txt", "w").write("\n".join(L) + "\n")
    print(f"\n== written: {RES}/summary.txt, bd.csv, policy.csv, decisions_summary.csv")


if __name__ == "__main__":
    main()
