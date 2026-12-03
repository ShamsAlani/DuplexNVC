#!/usr/bin/env python3
"""Tables for the night of 3 Dec (and the afternoon battery block). Measured values only, no targets.
  night_tables.py gap   phase2/gpugap2   GPU-gap rerun: s720g with no flags / A1 / A1 + A2, duplex_bench and R0
  night_tables.py d8    phase2/d8        D8: A1 live, s540 NE-NE with A1 on / off in R0; bitstream check
  night_tables.py d11   phase2/d11       D11: the scripted call, every arm, per block (ac, lpm, battery)
Energy, per frame pair at 30 fps, above the idle of the same block: pm_mJ (powermetrics CPU+GPU+ANE, the baseline's
method) and chip_mJ (the chip's counters: CPU + GPU (the "GPU Energy" channel) + ANE + DRAM + video blocks). For the
5-min calls also over the whole call after warm-up (chip_call_mJ, energy per minute in J), and on battery the whole
laptop from the battery (laptop_mJ). Timing per direction, switches and decision delay from R0's logs.
"""
import csv, glob, json, os, re, statistics as st, sys
from collections import defaultdict
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import n1_tables as N

MEDIA = re.compile(r"AVE|AVD|VENC|VDEC|ProRes|PRORES|MSR|JPG|AV1", re.I)
_g = N.ch_group
N.ch_group = lambda ch: _g(ch) or ("media" if MEDIA.search(ch) else None)


def chip_window(R, idle_io, lo, hi):
    p = N.ioe_power(f"{R}/ioe.csv", lo, hi)
    if not p:
        return None
    return sum(p.get(ch, 0) - idle_io.get(ch, 0) for ch in set(p) | set(idle_io) if N.ch_group(ch))   # mW


BAT = []
def load_battery(path):
    BAT.clear()
    if os.path.exists(path):
        for r in csv.DictReader(open(path)):
            try: BAT.append((float(r["t_epoch_s"]), float(r["W"]), r.get("external", "")))
            except (ValueError, KeyError): pass


def bat_w(lo, hi):
    v = [-w for t, w, x in BAT if lo <= t <= hi and x == "0"]
    return st.mean(v) if v else None


def stats(R, idle, frames=True):
    s = N.run_stats(R, idle, frames)
    if not s:
        return None
    t = N.kv(f"{R}/t.txt"); m = N.kv(f"{R}/run.txt")
    ta, tb = float(t["t_start"]), float(t["t_end"])
    if frames and "t0_epoch_ms" in m:
        lo, hi = float(m["t0_epoch_ms"]) / 1000 + 64 / 30 + 1, min(tb, float(m["t0_epoch_ms"]) / 1000 + float(m.get("seconds", 60))) - 1
    else:
        lo, hi = ta + 5, tb - 1
        if "chip_mW" in s:
            s["chip_mJ"] = s.pop("chip_mW") / 30
        if "pm_mW" in s:
            s["pm_mJ"] = s.pop("pm_mW") / 30
    c = chip_window(R, idle.io, lo, hi)
    if c is not None:
        s["chip_call_mJ"] = c / 30; s["J_per_min"] = c * 60 / 1000
    if BAT and getattr(idle, "batw", None) is not None:
        w = bat_w(lo, hi)
        if w is not None:
            s["laptop_mJ"] = (w - idle.batw) * 1000 / 30; s["laptop_J_per_min"] = (w - idle.batw) * 60
    s["power"] = t.get("power", ""); s["lpm"] = t.get("lpm", "")
    mins = (hi - lo) / 60
    if "switches" in m and mins > 0:
        s["switches_per_min"] = int(m["switches"]) / mins
    try:
        b = [r for r in csv.DictReader(open(f"{N.bench_dir(R)}/frames.csv")) if r["dir"] == "E" and r["warmup"] == "0"]
        if b:
            sets = {k.split("=")[0][7:]: v.split("|")[0] for k, v in m.items() if re.fullmatch(r"setting\d+", k)}
            big = {v for v in sets.values() if "720" in v} | {k for k, v in sets.items() if "720" in v}
            s["sent_720p_pct"] = 100 * sum(1 for r in b if r.get("setting", "") in big) / len(b)
    except OSError:
        pass
    return s


def collect(T, pattern="*_r*", block_idle="idle"):
    idle = N.Idle(f"{T}/raw_data/{block_idle}")
    it = N.kv(f"{T}/raw_data/{block_idle}/t.txt")
    idle.batw = bat_w(float(it["t_start"]) + 5, float(it["t_end"]) - 1) if "t_end" in it else None
    runs = []
    for R in sorted(glob.glob(f"{T}/raw_data/{pattern}")):
        if not os.path.isdir(R):
            continue
        hevc = os.path.basename(R).startswith("hevc")
        s = stats(R, idle, frames=not hevc)
        if s:
            if not hevc and os.path.exists(f"{R}/decisions.csv"):
                s.update(N.ctl_extra(R))
            runs.append(s)
    return runs


KEYS = ["send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ", "chip_call_mJ", "J_per_min",
        "laptop_mJ", "laptop_J_per_min", "switches_per_min", "sent_720p_pct", "decision_delay_ms_med", "detect_ms_med",
        "chip_GPU_mJ", "pm_gpu_mJ", "gpu_mhz", "gpu_active_pct", "dropped"]


def gap(T):
    runs = collect(T)
    N.write(f"{T}/results/runs.csv", runs)
    s = N.summarise(runs, KEYS)
    N.write(f"{T}/results/summary.csv", s)
    N.show(runs, ["run", "pm_mJ", "chip_mJ", "pm_gpu_mJ", "chip_GPU_mJ", "gpu_mhz", "gpu_active_pct", "send_late_pct"],
           "GPU-gap rerun: every run (db = duplex_bench, r0 = R0; s720g, GPU encoder, NE decoder)")
    N.show(s, ["arm", "runs", "pm_mJ", "pm_mJ_min", "pm_mJ_max", "chip_mJ", "chip_mJ_min", "chip_mJ_max", "gpu_mhz", "gpu_active_pct"],
           "per arm: median (min-max) over runs")


def d8(T):
    runs = collect(T)
    N.write(f"{T}/results/runs.csv", runs)
    s = N.summarise(runs, KEYS)
    N.write(f"{T}/results/summary.csv", s)
    N.show(s, ["arm", "runs", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ"],
           "D8: A1 live (R0, s540 NE-NE, self loopback), median over runs")
    sha = N.kv(f"{T}/raw_data/sha.txt")
    if sha:
        print("\n   bitstreams, same input and QP:")
        for k, v in sha.items():
            print(f"      {k:<28} {v[:16]}")
        pairs = [("r0_a1", "db_a1"), ("r0_noa1", "db_noa1")]
        for a, b in pairs:
            if a in sha and b in sha:
                print(f"      {a} vs {b}: {'identical' if sha[a] == sha[b] else 'DIFFERENT'}")


def d11(T):
    out = []
    for blk in ("ac", "lpm", "battery"):
        if not os.path.isdir(f"{T}/raw_data/{blk}"):
            continue
        load_battery(f"{T}/raw_data/{blk}/battery.csv")
        runs = collect(T, pattern=f"{blk}/*_r*", block_idle=f"{blk}/idle")
        long_ = collect(T, pattern=f"{blk}/long30min*", block_idle=f"{blk}/idle") if glob.glob(f"{T}/raw_data/{blk}/long30min*") else []
        for r in runs + long_:
            r["block"] = blk
        N.write(f"{T}/results/runs_{blk}.csv", runs + long_)
        s = N.summarise(runs, KEYS)
        for r in s:
            r["block"] = blk
        out += s + [dict(r, arm="long30 " + r["run"]) for r in long_]
        N.show(s, ["arm", "runs", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ", "chip_call_mJ",
                   "J_per_min", "laptop_J_per_min", "switches_per_min", "sent_720p_pct", "decision_delay_ms_med"],
               f"D11, block {blk}: 5-min scripted call, median of 3 runs")
        if long_:
            N.show(long_, ["run", "send_late_pct", "recv_late_pct", "chip_call_mJ", "J_per_min", "laptop_J_per_min", "switches_per_min"],
                   f"D11, block {blk}: the 30-min call")
    N.write(f"{T}/results/summary.csv", out)
    # the live controller against the offline decisions on the same windows (E1b, labels; AC)
    try:
        dec = list(csv.DictReader(open(os.path.expanduser("~/Downloads/duplexnvc-baseline/phase2/e1b/decisions.csv"))))
        seg = [r for r in dec if r["rule"] == "a" and r["state"] == "ac"]
        n = sum(int(r["frames"]) for r in seg); n7 = sum(int(r["frames"]) for r in seg if r["key"] == "s720n")
        print(f"\n   offline (E1b, face labels, AC): 720p on {100 * n7 / n:.1f} % of the call's frames, "
              f"{sum(1 for r in seg if r['seg'] != '0')} switches over {n / 30 / 60:.2f} min")
    except (OSError, ZeroDivisionError):
        pass
    print(f"\n   written: {T}/results/")


if __name__ == "__main__":
    {"gap": gap, "d8": d8, "d11": d11}[sys.argv[1]](sys.argv[2])
