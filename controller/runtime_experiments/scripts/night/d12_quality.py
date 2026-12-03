#!/usr/bin/env python3
"""D12 (ablation), quality: E1b's NE-only controller (rule a, on AC) with one part removed at a time, on the same 18
Step 8 windows, QP 16/24/32/40, with E1's quality procedure (e1b_quality.py: every segment a stream of its own,
encoded with duplex_bench prepare, decoded on the NE; exp. 10 metrics).
  full     E1b's controller (its rows are copied from phase2/e1b/q.csv: identical runs)
  noA1     the same decisions, without A1 (no -8 QP on I-frames): MLVC-S 540p and 720p as released
  noseat   decisions without the seat rule (d12_decide.py: raw face boxes), with A1
The detector-placement part is measured live (D12 arm of the night: the controller with Vision choosing its own unit),
and A2 in E2 (arms 4-5 and the peer-GPU arms): the NE-only controller never turns A2 on.
usage: d12_quality.py <masters folder>      RESUMABLE (one row per policy x clip x QP in phase2/d12/q.csv)
"""
import csv, json, os, shutil, sys
D = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(D)
sys.path[:0] = [os.path.join(P, "n1"), os.path.join(P, "e1"), D]
import e1b_quality as Q   # E1b's procedure (in ~/Downloads/d/n1); its quality_runner and data are E1's

q = Q.q
OUT = f"{q.WORK}/phase2/d12"; E1B = f"{q.WORK}/phase2/e1b"
Q.OUT = OUT
q.OUT, q.TMP, q.CACHE = OUT, f"{OUT}/tmp", f"{OUT}/cache"
Q.SET["s540n"] = ("mlvcs_540p", "npu", [])          # MLVC-S 540p, no A1
Q.SET["s720n0"] = ("mlvcs_720p", "npu", [])         # MLVC-S 720p NE-NE, no A1


def segs_of(dec_csv, rule="a", state="ac", noA1=False):
    out = {}
    for r in csv.DictReader(open(dec_csv)):
        if r["rule"] != rule or r["state"] != state:
            continue
        k = r["key"]
        k = ("s540n" if k == "s540" else "s720n0") if noA1 else ("s540a1" if k == "s540" else k)
        out.setdefault(r["clip"], []).append((int(r["start"]), int(r["end"]), k, int(r["miss"])))
    return out


def policies():
    full = segs_of(f"{E1B}/decisions.csv")
    nfr = {c: v[-1][1] + 1 for c, v in full.items()}
    P_ = {"noA1": segs_of(f"{E1B}/decisions.csv", noA1=True), "noseat": segs_of(f"{OUT}/decisions.csv")}
    return P_, {}, nfr


Q.policies = policies


def main():
    for p in (OUT, q.TMP, q.CACHE):
        os.makedirs(p, exist_ok=True)
    qcsv = f"{OUT}/q.csv"
    if not os.path.exists(qcsv):   # the full controller and the fixed settings: E1b's rows, the same runs
        keep = ("bstar", "s540", "s540a1", "ctl_a_ac")
        Q.q.append(qcsv, Q.FIELDS, [dict(r, policy="full" if r["policy"] == "ctl_a_ac" else r["policy"])
                                    for r in csv.DictReader(open(f"{E1B}/q.csv")) if r["policy"] in keep])
        print("   copied E1b's rows for bstar, s540, s540a1 and its controller (full)")
    if not os.path.exists(f"{OUT}/seats.csv"):
        shutil.copy(f"{E1B}/seats.csv", f"{OUT}/seats.csv")
    Q.main()


if __name__ == "__main__":
    main()
