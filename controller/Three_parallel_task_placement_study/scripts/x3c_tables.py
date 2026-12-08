#!/usr/bin/env python3
"""Placement with the controller running (experiment 09's protocol with the face detector): tables. Measured values only.
  x3c_tables.py late  <combo dir>      exit 0 if the 30 fps runs are late or dropped on >= 1 % in either direction (median)
  x3c_tables.py combo <combo dir>      one line: T_serial, T_parallel, S, detection, the 30 fps result
  x3c_tables.py quick <run dir>        one line for a check run
  x3c_tables.py all   <x3c folder>     results/: combos.csv, serial_times.csv, parallel_times.csv, summary.txt
Per run, as experiment 09 (step4_sum.py): T per frame pair = the slower direction's mean interval between finished frames
(steady frames, after 64 warm-up frames). Serial = one thread (encode, then the controller on every 10th frame, then
decode); parallel = encoder, decoder and controller in their own threads at the same time. S = T_serial / T_parallel of
the same combination. No "best serial" is chosen here: serial_times.csv holds every serial time.
"""
import csv, glob, os, statistics as st, sys
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import n1_tables as N          # energy (both methods; the GPU counted once) and analyze_run (timing)
A = N.A

SETS = ["mlvc_360p", "mlvcs_540p", "mlvcs_720p", "mlvc_540p", "mlvcs_1080p", "mlvc_720p", "mlvc_1080p"]   # Table VIII's order
PLACES = ["npu-npu", "npu-gpu", "gpu-npu", "gpu-gpu"]
DETS = ["ne", "gpu", "cpu"]
NAME = {"npu": "NE", "gpu": "GPU", "cpu": "CPU", "ne": "NE"}


def runs(pattern):
    return sorted(r for r in glob.glob(pattern) if os.path.isdir(r) and os.path.exists(f"{N.bench_dir(r)}/frames.csv"))


def summ(run, d):
    try:
        m, rows = A.load(N.bench_dir(run))
        return A.direction_summary(m, rows, d)
    except Exception:
        return None


def med(v):
    v = [x for x in v if x is not None]
    return st.median(v) if v else None


def period(pattern):   # T per frame pair: the slower direction's frame time, median over rounds (experiment 09)
    v = []
    for r in runs(pattern):
        e, d = summ(r, "E"), summ(r, "D")
        if e and d:
            v.append(max(e["frame_time_ms_mean"], d["frame_time_ms_mean"]))
    return med(v)


def detection(pattern):   # C1 (Vision) per run: median time, count, the unit Vision used
    ms, n, units = [], [], set()
    for r in runs(pattern):
        try:
            c1 = [float(x["dur_us"]) / 1000 for x in csv.DictReader(open(f"{r}/frames.csv")) if x["task"] == "C1"]
        except OSError:   # without frames.csv: the detector's time logged with each decision
            try:
                c1 = [float(x["detect_ms"]) for x in csv.DictReader(open(f"{r}/decisions.csv")) if x.get("detect_ms") not in (None, "")]
            except OSError:
                continue
        if c1:
            ms.append(st.median(c1)); n.append(len(c1))
        try:
            units |= {x["det_unit"] for x in csv.DictReader(open(f"{r}/decisions.csv")) if x.get("det_unit")}
        except OSError:
            pass
    return med(ms), med(n), "/".join(sorted(units))


def paced(pattern):
    out = {}
    for d, k in (("E", "send"), ("D", "recv")):
        ss = [s for s in (summ(r, d) for r in runs(pattern)) if s]
        if not ss:
            continue
        m = lambda key: st.median(x[key] for x in ss)
        out.update({f"fps_{k}": m("achieved_fps"), f"L_{k}": m("late_or_dropped_pct"), f"p99_{k}": m("latency_ms_p99"),
                    f"kbps_{k}": m("kbps")})
    return out


def energy(pattern, idle):
    pm, chip = [], []
    for r in runs(pattern):
        s = N.run_stats(r, idle)
        if not s:
            continue
        pm.append(s.get("pm_mJ"))
        if s.get("chip_mJ") is not None and s.get("send_fps") and s.get("recv_fps"):
            chip.append(s["chip_mJ"] * 30 / min(s["send_fps"], s["recv_fps"]))   # per delivered frame pair
    return med(pm), med(chip)


def late_any(P):
    p = paced(f"{P}/P30_r*")
    return bool(p) and (p.get("L_send", 0) >= 1 or p.get("L_recv", 0) >= 1)


def combo(P, idle=None):
    s, pl = os.path.basename(os.path.dirname(P)), os.path.basename(P)
    enc_dec, det = pl.split("_det")
    ec, dc = enc_dec.split("-")
    Ts, Tp = period(f"{P}/U_serial_r*"), period(f"{P}/U_parallel_r*")
    dms, dn, du = detection(f"{P}/U_parallel_r*")
    p30, p15 = paced(f"{P}/P30_r*"), paced(f"{P}/P15_r*")
    ok30 = bool(p30) and p30.get("L_send", 100) < 1 and p30.get("L_recv", 100) < 1
    ok15 = bool(p15) and p15.get("L_send", 100) < 1 and p15.get("L_recv", 100) < 1
    label = "30 fps" if ok30 else ("15 fps only" if ok15 else ("infeasible" if p30 else "not run"))
    pm, chip = energy(f"{P}/P30_r*", idle) if idle else (None, None)
    pm15, chip15 = energy(f"{P}/P15_r*", idle) if idle and p15 else (None, None)
    row = dict(setting=s, enc=ec, dec=dc, det=det, T_serial_ms=Ts, T_parallel_ms=Tp,
               S=(Ts / Tp) if Ts and Tp else None, det_ms_med=dms, detections_per_run=dn, det_unit_used=du,
               runs_serial=len(runs(f"{P}/U_serial_r*")), runs_parallel=len(runs(f"{P}/U_parallel_r*")),
               runs_30fps=len(runs(f"{P}/P30_r*")), runs_15fps=len(runs(f"{P}/P15_r*")))
    for k, v in p30.items():
        row[f"p30_{k}"] = v
    for k in ("L_send", "L_recv"):
        row[f"p15_{k}"] = p15.get(k)
    for k in ("fps_send", "fps_recv", "p99_send", "p99_recv"):
        row[f"p15_{k}"] = p15.get(k)
    # energy per delivered frame pair at the rate the placement sustains (30 fps, else 15 fps; none if infeasible)
    at = (pm, chip) if label == "30 fps" else ((pm15, chip15) if label == "15 fps only" else (None, None))
    row.update(pm_mJ_30fps=pm, chip_mJ_30fps=chip, pm_mJ_15fps=pm15, chip_mJ_15fps=chip15,
               pm_mJ_at_rate=at[0], chip_mJ_at_rate=at[1], label=label)
    return row


def f(x, n=2):
    return "–" if x is None else f"{x:.{n}f}"


def exp09(path):
    t = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path)):
            s = f"{r['model']}_{r['res']}"
            t[(s, r["enc"], r["dec"])] = r
    t.setdefault(("mlvc_360p", "npu", "npu"), {"T_turns_ms": "", "T_shared_ms": "", "S": "", "label": "B*: experiment 03"})
    return t


def write(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(rows)


def all_tables(O):
    raw, res = f"{O}/raw_data", f"{O}/results"
    os.makedirs(res, exist_ok=True)
    e09 = exp09(f"{D}/exp09_table_feasible.csv")
    rows = []
    for s in SETS:
        idle = N.Idle(f"{raw}/{s}/idle") if os.path.exists(f"{raw}/{s}/idle/t.txt") else None
        for p in PLACES:
            for det in DETS:
                P = f"{raw}/{s}/{p}_det{det}"
                if not os.path.isdir(P):
                    continue
                r = combo(P, idle)
                ec, dc = p.split("-")
                x = e09.get((s, ec, dc), {})
                num = lambda k: float(x[k]) if x.get(k) not in (None, "") else None
                r.update(exp09_T_turns_ms=num("T_turns_ms"), exp09_T_shared_ms=num("T_shared_ms"), exp09_S=num("S"),
                         exp09_label=x.get("label", ""))
                rows.append(r)
    if not rows:
        print("no runs yet"); return
    write(f"{res}/combos.csv", rows)
    write(f"{res}/serial_times.csv", [dict(setting=r["setting"], enc=r["enc"], dec=r["dec"], det=r["det"], T_serial_ms=r["T_serial_ms"],
                                            runs=r["runs_serial"]) for r in rows])
    write(f"{res}/parallel_times.csv", [dict(setting=r["setting"], enc=r["enc"], dec=r["dec"], det=r["det"], T_parallel_ms=r["T_parallel_ms"],
                                              runs=r["runs_parallel"]) for r in rows])
    L = []
    say = lambda x="": (print(x), L.append(x))
    have = [s for s in SETS if any(r["setting"] == s for r in rows)]
    for det in DETS:
        say(f"\n== Face detector on the {NAME[det]} (every 10 frames). T_serial / T_parallel (ms) and S = T_serial / T_parallel")
        say(f"   {'encoder-decoder':<16}" + "".join(f"{s:>24}" for s in have))
        for p in PLACES:
            cells = []
            for s in have:
                r = next((r for r in rows if r["setting"] == s and r["enc"] + "-" + r["dec"] == p and r["det"] == det), None)
                cells.append("–" if not r else f"{f(r['T_serial_ms'])} / {f(r['T_parallel_ms'])}  {f(r['S'])}")
            say(f"   {NAME[p.split('-')[0]] + '-' + NAME[p.split('-')[1]]:<16}" + "".join(f"{c:>24}" for c in cells))
    say("\n== Without the detector, experiment 09 (duplex_bench, Nov 2026): T_turns / T_shared (ms) and S")
    say(f"   {'encoder-decoder':<16}" + "".join(f"{s:>24}" for s in have))
    for p in PLACES:
        ec, dc = p.split("-")
        cells = []
        for s in have:
            x = e09.get((s, ec, dc), {})
            cells.append(f"{x.get('T_turns_ms') or '–'} / {x.get('T_shared_ms') or '–'}  {x.get('S') or '–'}")
        say(f"   {NAME[ec] + '-' + NAME[dc]:<16}" + "".join(f"{c:>24}" for c in cells))
    say("\n== Paced calls (offset2): label, late send/receive % at 30 fps, energy per frame pair at the rate the placement sustains"
        " (30 fps, else 15 fps; none if infeasible), chip and powermetrics; experiment 09's label (shared, no detector)")
    for r in rows:
        say(f"   {r['setting']:<12} {NAME[r['enc']]}-{NAME[r['dec']]:<4} det {NAME[r['det']]:<3}  {r['label']:<12} "
            f"late {f(r.get('p30_L_send'), 1)} / {f(r.get('p30_L_recv'), 1)} %   chip {f(r.get('chip_mJ_at_rate'), 1)}  pm {f(r.get('pm_mJ_at_rate'), 1)}"
            f"   det {f(r['det_ms_med'], 1)} ms ({r['det_unit_used'] or '?'})   exp 09: {r['exp09_label']}")
    open(f"{res}/summary.txt", "w").write("\n".join(L) + "\n")
    print(f"\n   written: {res}/combos.csv, serial_times.csv, parallel_times.csv, summary.txt")


if __name__ == "__main__":
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "late":
        sys.exit(0 if late_any(arg) else 1)
    elif cmd == "combo":
        r = combo(arg)
        print(f"   => T serial {f(r['T_serial_ms'])} ms, parallel {f(r['T_parallel_ms'])} ms, S {f(r['S'])}; "
              f"detection {f(r['det_ms_med'], 1)} ms x {r['detections_per_run']} ({r['det_unit_used'] or '?'}); "
              f"30 fps late {f(r.get('p30_L_send'), 1)}/{f(r.get('p30_L_recv'), 1)} % -> {r['label']}")
    elif cmd == "quick":
        e, d = summ(arg, "E"), summ(arg, "D")
        dms, dn, du = detection(arg)
        T = max(e["frame_time_ms_mean"], d["frame_time_ms_mean"]) if e and d else None
        print(f"T {f(T)} ms per pair, frames {e['frames'] if e else 0}/{d['frames'] if d else 0}, "
              f"late {f(e['late_or_dropped_pct'] if e else None, 1)}/{f(d['late_or_dropped_pct'] if d else None, 1)} %, "
              f"detections {dn or 0} ({f(dms, 1)} ms, unit {du or '?'})")
        sys.exit(0 if (e and d and dn) else 1)
    elif cmd == "all":
        all_tables(arg)
