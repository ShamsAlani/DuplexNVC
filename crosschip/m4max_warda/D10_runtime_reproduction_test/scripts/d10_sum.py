#!/usr/bin/env python3
"""D10 summary: python3 d10_sum.py <raw_data dir> <raw_data_control dir> <repo dir> [out dir]

R0's B* runs (raw_data/r0_bstar_r1..5, idle, sha.txt) against the baseline program's B* runs measured on the same day
with the same protocol (raw_data_control/W_r1..5, idle). Every number is computed as in the baseline: analyze_run.py
(first 64 frames of each direction discarded, late-or-dropped rule, p99 of due-to-done) and the energy of experiment 06
(powermetrics CPU + GPU + ANE over the steady window, 120 s idle subtracted, per frame pair). Writes runs.csv and summary.csv.
"""
import csv, glob, os, statistics as st, sys
RAW, CTL, REPO = sys.argv[1], sys.argv[2], sys.argv[3]
OUT = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, 'baseline', 'common', 'code')); import analyze_run as A

def energy(run, bench, idle):
    meta, rows = A.load(bench); smp = A.parse_pm(os.path.join(run, 'power.txt'))
    t0 = float(meta['t0_epoch_ms']) / 1000
    warm = t0 + max((x['end_ms'] for x in rows if x['warmup']), default=0) / 1000
    tend = t0 + max(x['end_ms'] for x in rows) / 1000
    win = [s for s in smp if warm + 1 <= s[0] <= tend - 1]
    steady = [x for x in rows if not x['warmup']]
    pairs = min(sum(x['dir'] == 'E' for x in steady), sum(x['dir'] == 'D' for x in steady))
    secs = (max(x['end_ms'] for x in steady) - min(x['sched_ms'] for x in steady)) / 1000
    return {k: (A.mean_power(win, k) - A.mean_power(idle, k)) / 1000 * secs * 1000 / pairs for k in ('ane', 'gpu', 'cpu', 'combined')}

def measure(prog, runs, idle_pm, sub):
    idle = A.parse_pm(idle_pm); out = []
    for run in runs:
        bench = os.path.join(run, sub); meta, fr = A.load(bench); e = energy(run, bench, idle)
        s, d = A.direction_summary(meta, fr, 'E'), A.direction_summary(meta, fr, 'D')
        out.append(dict(program=prog, run=os.path.basename(run), send_fps=s['achieved_fps'], recv_fps=d['achieved_fps'],
                        send_late_pct=s['late_or_dropped_pct'], recv_late_pct=d['late_or_dropped_pct'],
                        send_p99_ms=s['latency_ms_p99'], recv_p99_ms=d['latency_ms_p99'],
                        send_kbps=s['kbps'], recv_kbps=d['kbps'],
                        mJ_NE=e['ane'], mJ_GPU=e['gpu'], mJ_CPU=e['cpu'], mJ_total=e['combined']))
    return out

r0 = measure('R0', sorted(glob.glob(os.path.join(RAW, 'r0_bstar_r?'))), os.path.join(RAW, 'idle', 'power.txt'), 'bench')
bs = measure('B* (duplex_bench)', sorted(glob.glob(os.path.join(CTL, 'W_r?'))), os.path.join(CTL, 'idle', 'power.txt'), '')
if not r0 or not bs: sys.exit('runs missing')
with open(os.path.join(OUT, 'runs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(r0[0])); w.writeheader()
    w.writerows([{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in r0 + bs])
med = lambda rows, k: st.median(r[k] for r in rows)
names = [('Frame rate, send (fps)', 'send_fps'), ('Frame rate, receive (fps)', 'recv_fps'),
         ('Late or dropped, send (%)', 'send_late_pct'), ('Late or dropped, receive (%)', 'recv_late_pct'),
         ('p99 latency, send (ms)', 'send_p99_ms'), ('p99 latency, receive (ms)', 'recv_p99_ms'),
         ('Bitrate, send (kbps)', 'send_kbps'), ('Bitrate, receive (kbps)', 'recv_kbps'),
         ('Energy per frame pair, NE (mJ)', 'mJ_NE'), ('Energy per frame pair, total (mJ)', 'mJ_total')]
with open(os.path.join(OUT, 'summary.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['metric', 'R0', 'B*_same_day', 'R0_over_B*', 'runs_each'])
    for m, k in names:
        a, b = med(r0, k), med(bs, k)
        w.writerow([m, round(a, 3), round(b, 3), round(a / b, 3) if b else '', len(r0)])
        print(f'{m:38s} R0 {a:9.3f}   B* {b:9.3f}   ratio {a / b if b else float("nan"):.3f}')
sha = os.path.join(RAW, 'sha.txt')
print('SHA-256', dict(l.strip().split('=') for l in open(sha) if '=' in l) if os.path.exists(sha) else {})
