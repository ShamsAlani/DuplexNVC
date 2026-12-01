#!/usr/bin/env python3
"""D10 summary: python3 d10_sum.py <raw_data dir> <repo dir> [out dir]

R0's B* runs (raw_data/r0_bstar_r1..5, idle, sha.txt) against this chip's own B* result from the cross-chip study
(crosschip/m4max_warda/results/M4Max_Bstar_vs_M4Pro.csv). Every number is computed as in the baseline: analyze_run.py
(first 64 frames of each direction discarded, late-or-dropped rule, p99 of due-to-done) and the energy of experiment 06
(powermetrics CPU + GPU + ANE over the steady window, idle subtracted, per frame pair). Writes runs.csv and summary.csv.
"""
import csv, glob, os, statistics as st, sys
RAW, REPO = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, 'baseline', 'common', 'code')); import analyze_run as A

ref = {r['metric']: float(r['this_mac']) for r in csv.DictReader(open(os.path.join(REPO, 'crosschip/m4max_warda/results/M4Max_Bstar_vs_M4Pro.csv')))}
idle = A.parse_pm(os.path.join(RAW, 'idle', 'power.txt'))

def energy(run):
    meta, rows = A.load(os.path.join(run, 'bench')); smp = A.parse_pm(os.path.join(run, 'power.txt'))
    t0 = float(meta['t0_epoch_ms']) / 1000
    warm = t0 + max((x['end_ms'] for x in rows if x['warmup']), default=0) / 1000
    tend = t0 + max(x['end_ms'] for x in rows) / 1000
    win = [s for s in smp if warm + 1 <= s[0] <= tend - 1]
    steady = [x for x in rows if not x['warmup']]
    pairs = min(sum(x['dir'] == 'E' for x in steady), sum(x['dir'] == 'D' for x in steady))
    secs = (max(x['end_ms'] for x in steady) - min(x['sched_ms'] for x in steady)) / 1000
    return {k: (A.mean_power(win, k) - A.mean_power(idle, k)) / 1000 * secs * 1000 / pairs for k in ('ane', 'gpu', 'cpu', 'combined')}

rows = []
for run in sorted(glob.glob(os.path.join(RAW, 'r0_bstar_r?'))):
    meta, fr = A.load(os.path.join(run, 'bench')); e = energy(run)
    s, d = A.direction_summary(meta, fr, 'E'), A.direction_summary(meta, fr, 'D')
    rows.append(dict(run=os.path.basename(run), send_fps=s['achieved_fps'], recv_fps=d['achieved_fps'],
                     send_late_pct=s['late_or_dropped_pct'], recv_late_pct=d['late_or_dropped_pct'],
                     send_p99_ms=s['latency_ms_p99'], recv_p99_ms=d['latency_ms_p99'],
                     send_kbps=s['kbps'], recv_kbps=d['kbps'],
                     mJ_NE=e['ane'], mJ_GPU=e['gpu'], mJ_CPU=e['cpu'], mJ_total=e['combined']))
if not rows: sys.exit('no runs found in ' + RAW)
with open(os.path.join(OUT, 'runs.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows([{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in rows])
med = lambda k: st.median(r[k] for r in rows)
sha = dict(l.strip().split('=') for l in open(os.path.join(RAW, 'sha.txt')) if '=' in l) if os.path.exists(os.path.join(RAW, 'sha.txt')) else {}
table = [('Frame rate, send (fps)', med('send_fps'), ref['send_fps']),
         ('Frame rate, receive (fps)', med('recv_fps'), ref['receive_fps']),
         ('Late or dropped, send (%)', med('send_late_pct'), ref['send_late_or_dropped_pct']),
         ('Late or dropped, receive (%)', med('recv_late_pct'), ref['receive_late_or_dropped_pct']),
         ('p99 latency, send (ms)', med('send_p99_ms'), ref['send_due_to_done_p99_ms']),
         ('p99 latency, receive (ms)', med('recv_p99_ms'), ref['receive_due_to_done_p99_ms']),
         ('Bitrate, send (kbps)', med('send_kbps'), ref['send_kbps']),
         ('Bitrate, receive (kbps)', med('recv_kbps'), ref['receive_kbps']),
         ('Energy per frame pair, NE (mJ)', med('mJ_NE'), ref['energy_mJ_per_pair_neural_engine']),
         ('Energy per frame pair, total (mJ)', med('mJ_total'), ref['energy_mJ_per_pair_total'])]
with open(os.path.join(OUT, 'summary.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['metric', 'R0', 'B*_this_chip', 'R0_over_B*', 'runs'])
    for m, a, b in table: w.writerow([m, round(a, 3), round(b, 3), round(a / b, 3) if b else '', len(rows)])
for m, a, b in table: print(f'{m:38s} R0 {a:9.3f}   B* {b:9.3f}   ratio {a / b if b else float("nan"):.3f}')
print('runs:', len(rows), '| SHA-256', sha)
