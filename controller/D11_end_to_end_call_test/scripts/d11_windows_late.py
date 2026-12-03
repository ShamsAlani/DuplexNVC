#!/usr/bin/env python3
"""D11, two breakdowns of the live controller's runs (measured values only):
  results/windows_live_vs_offline.csv  per window of the scripted call: frames sent at 720p and switches in the call's
                                       first pass (R0, live Vision), against E1b's offline decisions (rule a, AC, Step 8
                                       face labels), and the setting each window starts with
  results/late_frames.csv              per R0 run: late received frames, by setting and by pass of the call (the first
                                       pass reads the inputs from disk for the first time), and S1's time at 720p
usage: d11_windows_late.py      (from this folder's parent: reads raw_data/, ../E1b_offline_controller_evaluation/, writes results/)
"""
import csv, glob, gzip, os, statistics as st
from collections import defaultdict

D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, RES = f"{D}/raw_data", f"{D}/results"
DEC = f"{os.path.dirname(D)}/E1b_offline_controller_evaluation/raw_data/quality/decisions.csv"
op = lambda p: gzip.open(p, "rt") if p.endswith(".gz") else open(p)
def rows(run, name):
    for p in (f"{run}/{name}", f"{run}/{name}.gz"):
        if os.path.exists(p):
            with op(p) as f:
                return list(csv.DictReader(f))
    return []

cmap = list(csv.DictReader(open(f"{RAW}/call_map.csv")))
N = sum(int(r["frames"]) for r in cmap)
win = [(r["clip"], int(r["call_start"]), int(r["frames"])) for r in cmap]

off = defaultdict(lambda: [0, 0])
for r in csv.DictReader(open(DEC)):
    if r["rule"] == "a" and r["state"] == "ac":
        if r["key"] == "s720n":
            off[r["clip"]][0] += int(r["end"]) - int(r["start"]) + 1
        if r["seg"] != "0":
            off[r["clip"]][1] += 1

def p90(v):
    return round(sorted(v)[int(0.9 * len(v))], 2) if v else ""

W, L = [], []
for run in sorted(glob.glob(f"{RAW}/*/*_r*")):
    blk, name = run.split("/")[-2], os.path.basename(run)
    arm = name.rsplit("_r", 1)[0]
    if arm.startswith("hevc") or not os.path.exists(f"{run}/run.txt"):
        continue
    sw = rows(run, "switches.csv")
    if sw:   # the live controller: state per frame of the first pass
        ev = sorted((int(r["slot"]), r["to"]) for r in sw)
        state, cur, k = [], "s540", 0
        for i in range(N):
            while k < len(ev) and ev[k][0] <= i:
                cur = ev[k][1]; k += 1
            state.append(cur)
        for c, s0, n in win:
            W.append(dict(block=blk, run=name, window=c, call_start=s0, frames=n,
                          offline_720p_frames=off[c][0], offline_switches=off[c][1],
                          live_720p_frames=sum(1 for x in state[s0:s0 + n] if x == "s720"),
                          live_switches=sum(1 for sl, _ in ev if s0 <= sl < s0 + n),
                          live_setting_at_start=state[s0]))
    B = [r for r in rows(run, "bench_frames.csv") if r["warmup"] == "0" and r["dir"] == "D"]
    S1 = {}
    for r in rows(run, "frames.csv"):
        if r["dir"] == "S" and r["task"] == "S1":
            S1[int(r["slot"])] = (float(r["dur_us"]) / 1000, r["setting"])
    out = dict(block=blk, run=name, received=len(B), late=sum(r["late"] == "1" for r in B))
    for s in ("s540", "s720"):
        out[f"received_{s}"] = sum(r["setting"] == s for r in B)
        out[f"late_{s}"] = sum(r["setting"] == s and r["late"] == "1" for r in B)
    for p, (a, b) in (("pass1", (0, N)), ("pass2", (N, 10 ** 9))):
        b7 = [r for r in B if r["setting"] == "s720" and a <= int(r["slot"]) < b]
        out[f"received_s720_{p}"] = len(b7)
        out[f"late_s720_{p}"] = sum(r["late"] == "1" for r in b7)
        out[f"s1_ms_p90_s720_{p}"] = p90([d for sl, (d, s) in S1.items() if s == "s720" and a <= sl < b])
        out[f"s1_ms_p90_s540_{p}"] = p90([d for sl, (d, s) in S1.items() if s == "s540" and a <= sl < b])
    L.append(out)

os.makedirs(RES, exist_ok=True)
for name, data in (("windows_live_vs_offline.csv", W), ("late_frames.csv", L)):
    with open(f"{RES}/{name}", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    print(f"written: results/{name} ({len(data)} rows)")

# summary on screen
for blk, run in sorted({(r["block"], r["run"]) for r in W}):
    s = [r for r in W if r["block"] == blk and r["run"] == run]
    print(f"{blk:4} {run:16} first pass: 720p on {100 * sum(r['live_720p_frames'] for r in s) / N:4.1f} % of frames, "
          f"{sum(r['live_switches'] for r in s)} switches (offline: {100 * sum(r['offline_720p_frames'] for r in s) / N:.1f} %, "
          f"{sum(r['offline_switches'] for r in s)}); windows starting at 720p: {sum(r['live_setting_at_start'] == 's720' for r in s)}")
for r in L:
    if r["received_s720"]:
        print(f"{r['block']:4} {r['run']:16} late {100 * r['late'] / r['received']:4.1f} %  (720p {r['late_s720']}/{r['received_s720']}, "
              f"540p {r['late_s540']}/{r['received_s540']});  720p late pass 1 {r['late_s720_pass1']}/{r['received_s720_pass1']}, "
              f"pass 2 {r['late_s720_pass2']}/{r['received_s720_pass2']};  S1 p90 at 720p {r['s1_ms_p90_s720_pass1']} / {r['s1_ms_p90_s720_pass2']} ms")
