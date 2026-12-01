#!/usr/bin/env python3
"""Summary of the M4 Max placement runs used by D9(a): python3 d9a_m4max_runs.py [runs dir] [repo dir]

<runs dir> (default crosschip/m4max_warda/raw_data) holds settings/<setting>_<enc>-<dec>/P30_r1..3 and settings/idle_d9a (from crosschip/m4max_warda/scripts/cc_d9a).
Every number is computed as in the baseline (analyze_run.py; same late-frame rule and energy method as cc_sum.py)
and put next to the M4 Pro's value from experiment 09. Energy is the NE plus the GPU (mJ_NE_GPU), the same two
rails for both chips; the CPU adds 2-4 % to the M4 Pro totals and is left out. Writes results/d9a_m4max_measured.csv.
"""
import csv, glob, os, statistics as st, sys
REPO = sys.argv[2] if len(sys.argv) > 2 else os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
RUNS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, 'crosschip', 'm4max_warda', 'raw_data')
sys.path.insert(0, os.path.join(REPO, 'baseline', 'common', 'code'))
import analyze_run as A
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'results')

def runs(pat):
    return sorted(r for r in glob.glob(pat) if os.path.isdir(r) and os.path.exists(os.path.join(r, 'frames.csv')))

def summ(run, d):
    m, fr = A.load(run); return A.direction_summary(m, fr, d)

def energy(pat, idle_pm):
    idle = A.parse_pm(idle_pm); per = {'ane': [], 'gpu': [], 'cpu': [], 'combined': []}
    for r in runs(pat):
        meta, rows = A.load(r); smp = A.parse_pm(os.path.join(r, 'power.txt'))
        t0 = float(meta['t0_epoch_ms']) / 1000
        warm = t0 + max((x['end_ms'] for x in rows if x['warmup']), default=0) / 1000
        tend = t0 + max(x['end_ms'] for x in rows) / 1000
        win = [s for s in smp if warm + 1 <= s[0] <= tend - 1]
        steady = [x for x in rows if not x['warmup']]
        pairs = min(sum(x['dir'] == 'E' for x in steady), sum(x['dir'] == 'D' for x in steady))
        secs = (max(x['end_ms'] for x in steady) - min(x['sched_ms'] for x in steady)) / 1000
        for k in per:
            per[k].append((A.mean_power(win, k) - A.mean_power(idle, k)) / 1000 * secs * 1000 / pairs)
    return {k: st.median(v) for k, v in per.items()}

ref = {(r['model'], r['res'], r['enc'], r['dec']): r for r in csv.DictReader(open(os.path.join(REPO, 'baseline/09_placement_experiment/results/table_feasible.csv')))}
idle_pm = os.path.join(RUNS, 'settings', 'idle_d9a', 'power.txt')
rows = []
for d in sorted(glob.glob(os.path.join(RUNS, 'settings', '*_*-*'))):
    name = os.path.basename(d); s, p = name.rsplit('_', 1); ec, dc = p.split('-'); model, res = s.split('_')
    rr = runs(os.path.join(d, 'P30_r*'))
    out = {}
    for dd, k in (('E', 'send'), ('D', 'recv')):
        ss = [summ(r, dd) for r in rr]
        out.update({f'fps_{k}': st.median(x['achieved_fps'] for x in ss), f'late_{k}_pct': st.median(x['late_or_dropped_pct'] for x in ss),
                    f'p99_{k}_ms': st.median(x['latency_ms_p99'] for x in ss)})
    en = energy(os.path.join(d, 'P30_r*'), idle_pm)
    label = '30 fps' if out['late_send_pct'] < 1 and out['late_recv_pct'] < 1 else 'below 30 fps'
    m = ref.get((model, res, ec, dc), {})
    rows.append(dict(setting=s, placement=f'{ec}-{dc}', label=label, runs=len(rr), mJ_NE_GPU=round(en['ane'] + en['gpu'], 1),
                     mJ_NE=round(en['ane'], 1), mJ_GPU=round(en['gpu'], 1),
                     **{k: round(v, 1) for k, v in out.items()},
                     M4Pro_label=(m.get('label') or '').split(' (')[0],
                     M4Pro_mJ_NE_GPU=round(float(m['mJ_NE']) + float(m['mJ_GPU']), 1) if m else ''))
with open(os.path.join(OUT, 'd9a_m4max_measured.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows:
    print(f"{r['setting']:12s} {r['placement']:8s} {r['label']:12s} late {r['late_send_pct']}/{r['late_recv_pct']} %  p99 {r['p99_send_ms']}/{r['p99_recv_ms']} ms  "
          f"NE+GPU {r['mJ_NE_GPU']} mJ (NE {r['mJ_NE']}, GPU {r['mJ_GPU']})   M4 Pro: {r['M4Pro_label']} {r['M4Pro_mJ_NE_GPU']}")
