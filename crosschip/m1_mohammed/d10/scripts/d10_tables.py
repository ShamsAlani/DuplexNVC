#!/usr/bin/env python3
"""Task 14 (D10) tables for one chip: R0 running B* against this chip's own B* result, with the D0 method
(controller/runtime_experiments/scripts/n1_tables.py, imported from the clone, so the numbers are computed the same way).

  d10_tables.py <T = runs/m1_d10> <TOOLS = the folder with analyze_run.py> <REPO = your clone>

Writes <T>/results/runs.csv (per run), summary.csv (median over runs, with this chip's B* row) and
d10_comparison.csv (one row: R0 against this chip's B*, difference in %, and the bitstream hashes).
"""
import csv, os, sys

T, TOOLS, REPO = (os.path.expanduser(a) for a in sys.argv[1:4])
sys.path.insert(0, TOOLS)
sys.path.insert(0, f"{REPO}/controller/runtime_experiments/scripts")
import analyze_run
import n1_tables as N
N.A = analyze_run

CHIP = "M1"
# This chip's own B* (crosschip/m1_mohammed/): Day 2 paced 30 fps duplex, 5 x 60 s (02_m1_timing/results/M1_duplex30.csv),
# p99 = due-to-done (the same quantity as D0's p99); energy from Day 5 (05_m1_energy, 5 x 60 s, powermetrics, idle subtracted).
REF = dict(arm="M1 B* (duplex_bench: Day 2 timing, Day 5 energy)", runs=5, send_fps=30.01, recv_fps=30.0,
           send_late_pct=7.14, recv_late_pct=1.32, send_p99_ms=37.18, recv_p99_ms=33.47, pm_mJ=121.2)
SHA_D0 = "a3ab4471622647d91f09e7751b0fb3b2528ada5f77e04902f4c6cfae078eb5af"   # D0, reference Mac (M4 Pro)
KEYS = ["send_fps", "recv_fps", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ"]

os.makedirs(f"{T}/results", exist_ok=True)
runs = N.collect(T)
N.write(f"{T}/results/runs.csv", runs)
s = N.summarise(runs, N.TIM)
N.write(f"{T}/results/summary.csv", s + [REF])
N.show(runs, ["run", "send_fps", "recv_fps", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "dropped"],
       f"Task 14 (D10) on the {CHIP}: R0 running B* (file loopback, A1 off), per run")
N.show(s + [REF], ["arm", "runs"] + KEYS, f"median over runs, with the {CHIP}'s own B*")

sha = N.kv(f"{T}/raw_data/sha.txt")
row = dict(chip=CHIP, runs=len(runs))
if s:
    m = s[0]
    for k in KEYS:
        row[f"r0_{k}"] = m.get(k)
        row[f"b_{k}"] = REF[k]
        a, b = m.get(k), REF[k]
        row[f"diff_{k}"] = (a - b) if k.endswith("late_pct") and isinstance(a, (int, float)) else \
            ((a - b) / b * 100 if isinstance(a, (int, float)) and b else None)
    row["pm_mJ_min"] = m.get("pm_mJ_min"); row["pm_mJ_max"] = m.get("pm_mJ_max")
row["sha_r0"] = sha.get("r0"); row["sha_duplex_bench"] = sha.get("duplex_bench"); row["sha_reference_mac_d0"] = SHA_D0
row["r0_equals_duplex_bench"] = int(bool(sha) and sha.get("r0") == sha.get("duplex_bench"))
row["r0_equals_reference_mac"] = int(sha.get("r0") == SHA_D0)
N.write(f"{T}/results/d10_comparison.csv", [row])

print(f"\n== D10 on the {CHIP}: R0 against the {CHIP}'s own B* (difference in %; late frames: difference in points)")
for k in KEYS:
    if f"r0_{k}" in row:
        print(f"   {k:15s} R0 {N.fmt(row[f'r0_{k}'], 2):>8s}   B* {N.fmt(REF[k], 2):>8s}   diff {N.fmt(row[f'diff_{k}'], 2):>7s}")
print(f"   bitstream: R0 = duplex_bench: {'yes' if row['r0_equals_duplex_bench'] else 'NO'};"
      f"  R0 = the reference Mac's D0 bitstream: {'yes' if row['r0_equals_reference_mac'] else 'NO'}")
print(f"   -> {T}/results/d10_comparison.csv")
