#!/usr/bin/env python3
"""Tables for the overnight batch (Tasks 6, 2, 8, 9, 10, 11, 7). One sub-command per task; each reads
<task>/raw_data/ and writes <task>/results/*.csv plus a short printout. Measured values only, no targets.

  n1_tables.py d0     phase2/d0                        Task 6: R0 vs B* (exp 06 numbers alongside)
  n1_tables.py gpugap phase2/gpugap                    Task 2: s720g arms, energy split and GPU clocks
  n1_tables.py d6     phase2/d6                        Task 8: NE schedules
  n1_tables.py d4     phase2/d4                        Task 9: controller QoS
  n1_tables.py d5     phase2/d5 FACES.json MASTER_H    Task 10: detector unit x interval, recall vs labels
  n1_tables.py d1d7   phase2/d1_d7                     Task 11: switches, preload, memory, load times
  n1_tables.py d2     phase2/d2 table_feasible.csv     Task 7: time per task, 23 placements x shared/turns

Energy, two methods per run (both above idle, per frame pair at 30 fps):
  pm_mJ   the baseline's (exp 06): powermetrics CPU+GPU+ANE, steady window, analyze_run.py power
  chip_mJ E1's: the chip's energy counters (ioe), CPU+GPU+ANE+DRAM, last 49 s of the run
"""
import csv, glob, json, os, re, statistics as st, sys
from collections import defaultdict

WORK = os.path.expanduser("~/Downloads/duplexnvc-baseline")
sys.path.insert(0, f"{WORK}/tools")
try:
    import analyze_run as A
except Exception:
    A = None


# ---------------------------------------------------------------- helpers
def kv(path):
    try:
        return dict(l.rstrip("\n").split("=", 1) for l in open(path) if "=" in l)
    except OSError:
        return {}


def med(xs):
    xs = [x for x in xs if x is not None and x == x]
    return st.median(xs) if xs else None


def pct(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    i = (len(xs) - 1) * p / 100
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def fmt(x, d=1):
    return "" if x is None else (f"{x:.{d}f}" if isinstance(x, float) else str(x))


def write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not rows:
        open(path, "w").close(); return
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, keys); w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})


def show(rows, cols, title=None):
    if title:
        print(f"\n{title}")
    if not rows:
        print("   (no runs)"); return
    wd = {c: max(len(c), *(len(fmt(r.get(c))) for r in rows)) for c in cols}
    print("   " + "  ".join(c.rjust(wd[c]) for c in cols))
    for r in rows:
        print("   " + "  ".join(fmt(r.get(c)).rjust(wd[c]) for c in cols))


def bench_dir(R):
    return f"{R}/bench" if os.path.exists(f"{R}/bench/frames.csv") else R


# The chip reports the GPU on two channels, "GPU Energy" (the same as powermetrics' GPU power, within 0.2 %)
# and "GPU". They measure the same GPU, so only one is counted: GPU_CHANNEL (default "GPU Energy").
GPU_CH = os.environ.get("GPU_CHANNEL", "GPU Energy")


def ch_group(ch):
    if ch.endswith("CPU Energy"): return "CPU"
    if ch == GPU_CH: return "GPU"
    if ch.startswith("ANE"): return "ANE"
    if ch.startswith("DRAM"): return "DRAM"
    return None


def ioe_power(path, lo, hi):
    e, t = defaultdict(float), defaultdict(float)
    try:
        for r in csv.DictReader(open(path)):
            ts = float(r["t_epoch_s"])
            if lo <= ts <= hi:
                e[r["channel"]] += float(r["energy_mJ"]); t[r["channel"]] += float(r["dt_s"])
    except (OSError, KeyError, ValueError):
        return {}
    return {c: e[c] / t[c] for c in e if t[c] > 0}


GPU_F = re.compile(r"GPU HW active frequency: (\d+) MHz")
GPU_R = re.compile(r"GPU HW active residency:\s+([\d.]+)%")


def gpu_clock(pm, lo, hi):
    """mean GPU active frequency and residency in the window (gpu_power sampler)"""
    if A is None or not os.path.exists(pm):
        return None, None
    text = open(pm, errors="ignore").read()
    parts = A.HDR.split(text)
    f, r = [], []
    from datetime import datetime
    for i in range(1, len(parts) - 2, 3):
        try:
            t = datetime.strptime(parts[i], "%a %b %d %H:%M:%S %Y %z").timestamp()
        except ValueError:
            continue
        if lo <= t <= hi:
            a, b = GPU_F.search(parts[i + 2]), GPU_R.search(parts[i + 2])
            if a: f.append(float(a.group(1)))
            if b: r.append(float(b.group(1)))
    return med(f), med(r)


class Idle:
    def __init__(self, d):
        self.pm = f"{d}/power.txt" if os.path.exists(f"{d}/power.txt") else None
        t = kv(f"{d}/t.txt")
        self.io = ioe_power(f"{d}/ioe.csv", float(t["t_start"]) + 5, float(t["t_end"]) - 1) if "t_end" in t else {}
        self.pmw = {}
        if self.pm and A:
            s = A.parse_pm(self.pm)
            self.pmw = {k: A.mean_power(s, k) for k in ("cpu", "gpu", "ane", "combined")}


def run_stats(R, idle, frames_needed=True):
    """one run: timing per direction, both energy methods, GPU clock. None if unfinished."""
    t = kv(f"{R}/t.txt")
    if "t_end" not in t:
        return None
    out = dict(run=os.path.basename(R), rc=t.get("rc", ""))
    B = bench_dir(R)
    meta = kv(f"{B}/run.txt")
    tb = float(t["t_end"]); ta = float(t["t_start"])
    if A and os.path.exists(f"{B}/frames.csv") and meta:
        try:
            m, rows = A.load(B)
            for d, n in (("E", "send"), ("D", "recv")):
                s = A.direction_summary(m, rows, d)
                if s:
                    out[f"{n}_late_pct"] = s["late_or_dropped_pct"]; out[f"{n}_p99_ms"] = s["latency_ms_p99"]
                    out[f"{n}_fps"] = s["achieved_fps"]; out[f"{n}_fail"] = s["failures"]
                    out[f"{n}_kbps"] = s["kbps"]
            out["dropped"] = int(m.get("encoder_dropped", 0))
            t0 = float(m["t0_epoch_ms"]) / 1000
            steady = [r for r in rows if not r["warmup"]]
            warm_end = t0 + max((r["end_ms"] for r in rows if r["warmup"]), default=0) / 1000
            t_end = t0 + max(r["end_ms"] for r in rows) / 1000
            tb = min(tb, t_end + 0.5)
            pairs = min(sum(r["dir"] == "E" for r in steady), sum(r["dir"] == "D" for r in steady)) or \
                max(sum(r["dir"] == "E" for r in steady), sum(r["dir"] == "D" for r in steady))
            steady_s = (max(r["end_ms"] for r in steady) - min(r["sched_ms"] for r in steady)) / 1000
            if os.path.exists(f"{R}/power.txt"):
                win = [s for s in A.parse_pm(f"{R}/power.txt") if warm_end + 1 <= s[0] <= t_end - 1]
                for k in ("cpu", "gpu", "ane", "combined"):
                    p = A.mean_power(win, k) - idle.pmw.get(k, 0.0)
                    out["pm_mJ" if k == "combined" else f"pm_{k}_mJ"] = p / 1000 * steady_s * 1000 / pairs
                f, r = gpu_clock(f"{R}/power.txt", warm_end + 1, t_end - 1)
                out["gpu_mhz"] = f; out["gpu_active_pct"] = r
        except Exception as e:
            out["note"] = f"timing: {e}"
    elif frames_needed:
        out["note"] = "no frames"
    else:  # idle-mode run: whole window
        if os.path.exists(f"{R}/power.txt") and A:
            win = [s for s in A.parse_pm(f"{R}/power.txt") if ta + 5 <= s[0] <= tb - 1]
            for k in ("cpu", "gpu", "ane", "combined"):
                out["pm_mW" if k == "combined" else f"pm_{k}_mW"] = A.mean_power(win, k) - idle.pmw.get(k, 0.0)
    p = ioe_power(f"{R}/ioe.csv", tb - 50, tb - 1)
    if p:
        g = defaultdict(float)
        for ch in set(p) | set(idle.io):
            if ch_group(ch):
                g[ch_group(ch)] += p.get(ch, 0) - idle.io.get(ch, 0)
        if frames_needed:
            out["chip_mJ"] = sum(g.values()) / 30
            for k in ("CPU", "GPU", "ANE", "DRAM"):
                out[f"chip_{k}_mJ"] = g[k] / 30
        else:
            out["chip_mW"] = sum(g.values())
            for k in ("CPU", "GPU", "ANE", "DRAM"):
                out[f"chip_{k}_mW"] = g[k]
    meta0 = kv(f"{R}/run.txt")
    for k in ("peak_resident_mb", "switches", "decisions", "resolved_units", "load_ms", "encoder_dropped", "decoder_failures"):
        if k in meta0:
            out[k] = meta0[k]
    return out


def task_rows(R, warm=64):
    """R0's frames.csv: list of rows with numeric slot, dur_ms"""
    rows = []
    try:
        for r in csv.DictReader(open(f"{R}/frames.csv")):
            r["slot"] = int(r["slot"]); r["dur_ms"] = int(r["dur_us"]) / 1000
            r["start_us"] = int(r["start_us"]); r["end_us"] = int(r["end_us"])
            rows.append(r)
    except (OSError, KeyError, ValueError):
        pass
    return rows


def arm_of(run):
    return re.sub(r"_r\d+$", "", run)


def summarise(runs, keys, extra=None):
    """median over runs of each key, per arm"""
    by = defaultdict(list)
    for r in runs:
        by[arm_of(r["run"])].append(r)
    out = []
    for arm, rs in by.items():
        s = dict(arm=arm, runs=len(rs))
        for k in keys:
            v = [x.get(k) for x in rs if isinstance(x.get(k), (int, float))]
            if v:
                s[k] = med(v)
                if k in ("pm_mJ", "chip_mJ", "pm_mW", "chip_mW"):
                    s[k + "_min"] = min(v); s[k + "_max"] = max(v)
            for k2 in ("send_late_pct", "recv_late_pct"):
                v2 = [x.get(k2) for x in rs if isinstance(x.get(k2), (int, float))]
                if v2:
                    s[k2 + "_max"] = max(v2)
        if extra:
            s.update(extra(arm, rs))
        out.append(s)
    return out


def collect(T, frames_needed=True, pattern="*_r*"):
    idle = Idle(f"{T}/raw_data/idle")
    runs = []
    for R in sorted(glob.glob(f"{T}/raw_data/{pattern}")):
        if os.path.isdir(R):
            s = run_stats(R, idle, frames_needed)
            if s:
                runs.append(s)
    return runs


TIM = ["send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "send_fps", "recv_fps", "pm_mJ", "chip_mJ",
       "pm_cpu_mJ", "pm_gpu_mJ", "pm_ane_mJ", "chip_CPU_mJ", "chip_GPU_mJ", "chip_ANE_mJ", "chip_DRAM_mJ", "dropped"]


# ---------------------------------------------------------------- Task 6: D0
def d0(T):
    runs = collect(T)
    write(f"{T}/results/runs.csv", runs)
    s = summarise(runs, TIM)
    ref = dict(arm="B* exp 06 (duplex_bench)", runs=5, send_fps=30.01, recv_fps=30.01, send_late_pct=0.0, recv_late_pct=0.0,
               send_p99_ms=29.3, recv_p99_ms=28.9, pm_mJ=65.3)
    write(f"{T}/results/summary.csv", s + [ref])
    show(runs, ["run", "send_fps", "recv_fps", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ"],
         "Task 6 (D0): R0 running B* (file loopback, A1 off), per run")
    show(s + [ref], ["arm", "runs", "send_fps", "recv_fps", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ"],
         "median over runs, with exp 06's B* for comparison")
    sha = kv(f"{T}/raw_data/sha.txt")
    if sha:
        same = len(set(sha.values())) == 1
        print(f"\n   bitstream, same clip and QP: R0 offline vs duplex_bench prepare: {'identical' if same else 'different'}")


# ---------------------------------------------------------------- Task 2: GPU gap
def gpugap(T):
    runs = collect(T)
    write(f"{T}/results/runs.csv", runs)
    s = summarise(runs, TIM + ["gpu_mhz", "gpu_active_pct"])
    write(f"{T}/results/summary.csv", s)
    show(s, ["arm", "runs", "pm_mJ", "chip_mJ", "pm_gpu_mJ", "chip_GPU_mJ", "chip_ANE_mJ", "chip_DRAM_mJ", "gpu_mhz", "gpu_active_pct",
             "send_late_pct", "recv_late_pct"],
         "Task 2: s720g (GPU encoder, NE decoder), both energy methods at once; E1 measured 741 mJ, exp 09/10 333-339 mJ")


# ---------------------------------------------------------------- Task 8: D6
def d6(T):
    runs = collect(T)
    write(f"{T}/results/runs.csv", runs)
    s = summarise(runs, TIM)
    for r in s:
        r["setting"], r["schedule"] = r["arm"].rsplit("_", 1)
    s.sort(key=lambda r: (r["setting"], r["schedule"]))
    write(f"{T}/results/summary.csv", s)
    show(s, ["setting", "schedule", "runs", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ"],
         "Task 8 (D6): NE schedules (median over runs; late % = late or dropped)")


# ---------------------------------------------------------------- controller tasks
def decisions(R):
    try:
        return list(csv.DictReader(open(f"{R}/decisions.csv")))
    except OSError:
        return []


def ctl_extra(R):
    """controller costs from frames.csv: C1 (detection) and C2-C7, and the delay from frame to decision"""
    rows = task_rows(R)
    c1 = [r["dur_ms"] for r in rows if r["task"] == "C1" and r["slot"] >= 64]
    rest = defaultdict(float)
    for r in rows:
        if r["dir"] == "C" and r["task"] not in ("C1", "LOAD", "UNLOAD") and r["slot"] >= 64:
            rest[(r["slot"], r["src"])] += r["dur_ms"]
    # decision delay: from the S2 end of the frame the detector read (the frame is available) to C5's end
    s2 = {r["slot"]: r["end_us"] for r in rows if r["task"] == "S2"}
    c5 = defaultdict(int)
    for r in rows:
        if r["task"] == "C5":
            c5[r["slot"]] = max(c5[r["slot"]], r["end_us"])
    delay = [(c5[k] - s2[k]) / 1000 for k in c5 if k in s2 and k >= 64]
    units = sorted({d.get("det_unit", "") for d in decisions(R)} - {""})
    return dict(detect_ms_med=med(c1), detect_ms_p99=pct(c1, 99), detections=len(c1),
                ctl_other_ms_med=med(list(rest.values())), decision_delay_ms_med=med(delay), decision_delay_ms_p99=pct(delay, 99),
                det_unit_used="/".join(units))


def with_ctl(T, runs):
    for r in runs:
        r.update(ctl_extra(f"{T}/raw_data/{r['run']}"))
    return runs


CTL = ["detect_ms_med", "detect_ms_p99", "ctl_other_ms_med", "decision_delay_ms_med", "decision_delay_ms_p99"]


def d4(T):
    runs = with_ctl(T, collect(T))
    write(f"{T}/results/runs.csv", runs)
    s = summarise(runs, TIM + CTL)
    for r in s:
        r["setting"] = "bstar" if r["arm"].startswith("mlvc_360p") else "s540"; r["qos"] = r["arm"].split("_", 2)[2]
    s.sort(key=lambda r: (r["setting"], r["qos"]))
    write(f"{T}/results/summary.csv", s)
    show(s, ["setting", "qos", "runs", "send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "detect_ms_med",
             "decision_delay_ms_med", "decision_delay_ms_p99", "pm_mJ", "chip_mJ", "chip_CPU_mJ"],
         "Task 9 (D4): controller thread QoS (median over runs)")


def iou(a, b):
    ax, ay, aw, ah = a; bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx)); iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    i = ix * iy; u = aw * ah + bw * bh - i
    return i / u if u > 0 else 0


def match(ref, test, thr):
    pairs = sorted(((iou(r, t), i, j) for i, r in enumerate(ref) for j, t in enumerate(test)), reverse=True)
    ur, ut, n = set(), set(), 0
    for v, i, j in pairs:
        if v < thr:
            break
        if i in ur or j in ut:
            continue
        ur.add(i); ut.add(j); n += 1
    return n


def recall(R, labels, master_h, clip_len=300):
    lab = {f["frame"]: f["faces"] for f in labels["frames"]}
    s = 360.0 / master_h
    n = d5_ = d3 = extra = 0
    for d in decisions(R):
        k = int(d["slot"])
        if k < 64 or not d.get("boxes_360") and d.get("faces", "") == "":
            continue
        f = k % clip_len
        if f not in lab:
            continue
        ref = [[v * s for v in b] for b in lab[f]]
        test = [[float(v) for v in b.split(":")] for b in (d.get("boxes_360") or "").split(";") if b.count(":") == 3]
        n += len(ref); d5_ += match(ref, test, 0.5); d3 += match(ref, test, 0.3)
        extra += max(0, len(test) - match(ref, test, 0.3))
    return dict(label_faces=n, recall_iou05_pct=100 * d5_ / n if n else None, recall_iou03_pct=100 * d3 / n if n else None,
                unmatched_boxes=extra)


def d5(T, faces, master_h):
    labels = json.load(open(faces))
    runs = with_ctl(T, collect(T))
    for r in runs:
        r.update(recall(f"{T}/raw_data/{r['run']}", labels, float(master_h)))
    write(f"{T}/results/runs.csv", runs)
    s = summarise(runs, TIM + CTL + ["recall_iou05_pct", "recall_iou03_pct", "unmatched_boxes"])
    for r in s:
        p = r["arm"].split("_")
        r["setting"] = "bstar" if r["arm"].startswith("mlvc_360p") else "s540"; r["unit"] = p[-2]; r["every"] = int(p[-1])
    s.sort(key=lambda r: (r["setting"], r["unit"], r["every"]))
    write(f"{T}/results/summary.csv", s)
    show(s, ["setting", "unit", "every", "runs", "detect_ms_med", "detect_ms_p99", "recall_iou05_pct", "recall_iou03_pct",
             "send_late_pct", "recv_late_pct", "pm_mJ", "chip_mJ", "chip_ANE_mJ", "chip_GPU_mJ"],
         "Task 10 (D5): Vision compute unit x detection interval (median over runs; recall against the Step 8 labels of rcjoin)")


# ---------------------------------------------------------------- Task 11: D1 + D7
def d1d7(T):
    idle = Idle(f"{T}/raw_data/idle")
    sw, idl = [], []
    for R in sorted(glob.glob(f"{T}/raw_data/switch_*_r*")):
        s = run_stats(R, idle)
        if not s:
            continue
        rows = task_rows(R)
        loads = [r for r in rows if r["task"] == "LOAD"]
        s["loads"] = len(loads); s["load_ms_med"] = med([r["dur_ms"] for r in loads]); s["load_ms_max"] = max((r["dur_ms"] for r in loads), default=None)
        s["unloads"] = sum(r["task"] == "UNLOAD" for r in rows)
        # late frames around switches: within +-15 slots of each plan switch vs elsewhere
        try:
            bf = list(csv.DictReader(open(f"{R}/bench_frames.csv")))
            swk = [int(x["slot"]) for x in csv.DictReader(open(f"{R}/switches.csv"))]
            near = lambda k: any(abs(k - w) <= 15 for w in swk)
            for d, n in (("E", "send"), ("D", "recv")):
                a = [int(x["late"]) for x in bf if x["dir"] == d and x["warmup"] == "0" and near(int(x["slot"]))]
                b = [int(x["late"]) for x in bf if x["dir"] == d and x["warmup"] == "0" and not near(int(x["slot"]))]
                s[f"{n}_late_near_switch_pct"] = 100 * sum(a) / len(a) if a else None
                s[f"{n}_late_elsewhere_pct"] = 100 * sum(b) / len(b) if b else None
                lat = {int(x["slot"]): float(x["latency_ms"]) for x in bf if x["dir"] == d}
                s[f"{n}_max_ms_at_switch"] = max((lat.get(w + i, 0) for w in swk for i in range(0, 4)), default=None)
        except (OSError, KeyError, ValueError):
            pass
        try:
            mem = [float(x["resident_mb"]) for x in csv.DictReader(open(f"{R}/memory.csv"))]
            s["mem_mb_med"] = med(mem); s["mem_mb_peak"] = max(mem)
        except (OSError, ValueError):
            pass
        s["policy"] = "all" if "_all_" in s["run"] else "ondemand"
        sw.append(s)
    for R in sorted(glob.glob(f"{T}/raw_data/idle_models_*_r*")):
        s = run_stats(R, idle, frames_needed=False)
        if not s:
            continue
        try:
            mem = [float(x["resident_mb"]) for x in csv.DictReader(open(f"{R}/memory.csv"))]
            s["mem_mb_med"] = med(mem); s["mem_mb_peak"] = max(mem)
        except (OSError, ValueError):
            pass
        m = kv(f"{R}/run.txt")
        s["models_load_ms"] = m.get("load_ms", "")
        s["policy"] = "all" if "_all_" in s["run"] else "ondemand"
        idl.append(s)
    write(f"{T}/results/switch_runs.csv", sw); write(f"{T}/results/idle_models_runs.csv", idl)
    k1 = ["send_late_pct", "recv_late_pct", "send_late_near_switch_pct", "recv_late_near_switch_pct", "send_late_elsewhere_pct",
          "recv_late_elsewhere_pct", "send_max_ms_at_switch", "recv_max_ms_at_switch", "loads", "load_ms_med", "load_ms_max", "unloads",
          "mem_mb_med", "mem_mb_peak", "pm_mJ", "chip_mJ"]
    s1 = summarise(sw, k1); s2 = summarise(idl, ["pm_mW", "chip_mW", "chip_DRAM_mW", "mem_mb_med", "mem_mb_peak"])
    write(f"{T}/results/switch_summary.csv", s1); write(f"{T}/results/idle_models_summary.csv", s2)
    show(s1, ["arm", "runs", "send_late_pct", "recv_late_pct", "send_late_near_switch_pct", "recv_late_near_switch_pct",
              "send_max_ms_at_switch", "loads", "load_ms_med", "load_ms_max", "mem_mb_peak", "pm_mJ", "chip_mJ"],
         "Task 11 (D1): 11 switches s540 <-> s720 NE per run (median over runs)")
    show(s2, ["arm", "runs", "pm_mW", "chip_mW", "chip_DRAM_mW", "mem_mb_med", "mem_mb_peak"],
         "Task 11 (D7): models held in memory, no call (power above the empty idle)")
    print("\n   quality around switches: frames saved in raw_data/switch_*/decoded (received_index.csv); scored afterwards")


# ---------------------------------------------------------------- Task 7: D2
ENC, DEC = ("S3", "S4", "S5"), ("R2", "R3", "R4")


def per_task(R):
    rows = [r for r in task_rows(R) if r["slot"] >= 64 and r["task"] not in ("LOAD", "UNLOAD")]
    by = defaultdict(list)
    for r in rows:
        by[r["task"]].append(r["dur_ms"])
    out = {}
    for t, v in by.items():
        out[f"{t}_med"] = med(v); out[f"{t}_p99"] = pct(v, 99)
    # per-frame chains: send S1 start -> S6 end; receive R1 start -> R5 end; codec calls
    chain = defaultdict(dict)
    for r in rows:
        key = (r["dir"], r["slot"], r["src"]); c = chain[key]
        c["a"] = min(c.get("a", r["start_us"]), r["start_us"]); c["b"] = max(c.get("b", r["end_us"]), r["end_us"])
        c.setdefault("t", {})[r["task"]] = r["dur_ms"]
    se = [(c["b"] - c["a"]) / 1000 for (d, _, _), c in chain.items() if d == "S"]
    re_ = [(c["b"] - c["a"]) / 1000 for (d, _, _), c in chain.items() if d == "R"]
    te = [sum(c["t"].get(x, 0) for x in ENC) for (d, _, _), c in chain.items() if d == "S"]
    td = [sum(c["t"].get(x, 0) for x in DEC) for (d, _, _), c in chain.items() if d == "R"]
    ov_s = [sum(c["t"].get(x, 0) for x in ("S1", "S2", "S6")) for (d, _, _), c in chain.items() if d == "S"]
    ov_r = [sum(c["t"].get(x, 0) for x in ("R1", "R5")) for (d, _, _), c in chain.items() if d == "R"]
    out.update(send_chain_med=med(se), send_chain_p99=pct(se, 99), recv_chain_med=med(re_), recv_chain_p99=pct(re_, 99),
               t_enc_med=med(te), t_dec_med=med(td), overhead_send_med=med(ov_s), overhead_recv_med=med(ov_r))
    return out


def d2(T, feasible):
    runs = collect(T)
    for r in runs:
        r.update(per_task(f"{T}/raw_data/{r['run']}"))
    write(f"{T}/results/runs.csv", runs)
    keys = sorted({k for r in runs for k in r if k.endswith("_med") or k.endswith("_p99")}) + TIM
    s = summarise(runs, keys)
    for r in s:
        p = r["arm"].split("_")
        r["model"], r["res"], r["enc"], r["dec"], r["schedule"] = p[0], p[1], p[2], p[3], p[4]
    ref = {}
    try:
        for x in csv.DictReader(open(feasible)):
            ref[(x["model"], x["res"], x["enc"], x["dec"])] = x
    except OSError:
        pass
    # per placement: shared vs turns, measured S, the (t_enc + t_dec) / max ceiling, Amdahl's parallel fraction
    pl = defaultdict(dict)
    for r in s:
        pl[(r["model"], r["res"], r["enc"], r["dec"])][r["schedule"]] = r
    out = []
    for k, d in sorted(pl.items()):
        sh, tu = d.get("shared", {}), d.get("turns", {})
        o = dict(model=k[0], res=k[1], enc=k[2], dec=k[3])
        te, td = sh.get("t_enc_med"), sh.get("t_dec_med")
        o["t_enc_shared_ms"] = te; o["t_dec_shared_ms"] = td
        o["t_enc_turns_ms"] = tu.get("t_enc_med"); o["t_dec_turns_ms"] = tu.get("t_dec_med")
        if tu.get("t_enc_med") is not None and tu.get("t_dec_med") is not None:
            o["T_turns_ms"] = tu["t_enc_med"] + tu["t_dec_med"]
        if te is not None and td is not None:
            o["T_shared_ms"] = max(sh.get("send_chain_med") or te, sh.get("recv_chain_med") or td)
            o["ceiling"] = (te + td) / max(te, td) if max(te, td) > 0 else None
        if o.get("T_turns_ms") and o.get("T_shared_ms"):
            S = o["T_turns_ms"] / o["T_shared_ms"]; o["S"] = S
            o["amdahl_parallel_fraction"] = 2 * (1 - 1 / S) if S > 0 else None
        for n in ("send_late_pct", "recv_late_pct", "send_p99_ms", "recv_p99_ms", "pm_mJ", "chip_mJ", "overhead_send_med", "overhead_recv_med"):
            o[f"shared_{n}"] = sh.get(n); o[f"turns_{n}"] = tu.get(n)
        x = ref.get(k)
        if x:
            o["exp09_t_enc_ms"] = float(x["t_enc_ms"]); o["exp09_t_dec_ms"] = float(x["t_dec_ms"]); o["exp09_S"] = float(x["S"])
            o["exp09_mJ"] = float(x["mJ_per_pair"]) if x["mJ_per_pair"] else None
        out.append(o)
    write(f"{T}/results/summary_runs.csv", s); write(f"{T}/results/placements.csv", out)
    tasks = sorted({k[:-4] for r in s for k in r if re.fullmatch(r"[SRC]\d_med", k)})
    write(f"{T}/results/per_task.csv", [dict(model=r["model"], res=r["res"], enc=r["enc"], dec=r["dec"], schedule=r["schedule"],
                                              **{f"{t}_med": r.get(f"{t}_med") for t in tasks}, **{f"{t}_p99": r.get(f"{t}_p99") for t in tasks})
                                         for r in s])
    show(out, ["model", "res", "enc", "dec", "t_enc_shared_ms", "t_dec_shared_ms", "T_turns_ms", "T_shared_ms", "S", "ceiling",
               "exp09_S", "shared_send_late_pct", "shared_recv_late_pct", "shared_pm_mJ", "exp09_mJ"],
         "Task 7 (D2): per placement (medians over runs). T_turns = t_enc + t_dec in turns; T_shared = the longer pipeline in shared (paced); S = T_turns / T_shared; ceiling = (t_enc + t_dec) / max")


if __name__ == "__main__":
    c = sys.argv[1]
    {"d0": lambda: d0(sys.argv[2]), "gpugap": lambda: gpugap(sys.argv[2]), "d6": lambda: d6(sys.argv[2]), "d4": lambda: d4(sys.argv[2]),
     "d5": lambda: d5(sys.argv[2], sys.argv[3], sys.argv[4]), "d1d7": lambda: d1d7(sys.argv[2]),
     "d2": lambda: d2(sys.argv[2], sys.argv[3])}[c]()
