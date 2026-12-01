#!/usr/bin/env python3
"""D9(a) on the M4 Max, measured values only.

Energy and 30 fps from crosschip/m4max_warda/results/ (B* energy; the encoder-GPU / decoder-NE 30 fps calls for
full MLVC 720p and MLVC-S 1080p). Bit costs from experiment 11 and A2 (NE decoding is bit-identical across chips,
and GPU/CPU decoding drifts the same way). Nothing is estimated. Writes results/d9a_m4max.csv.
Run from the repository root.
"""
import csv, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
OUT = os.path.join(os.path.dirname(__file__), '..', 'results')
rd = lambda p: list(csv.DictReader(open(os.path.join(ROOT, p))))
bd = {(r['setting'], r['variant'], r['pair']): r['bd_vs_main_NE_NE'] for r in rd('baseline/11_correctness_drift_experiment/results/bd.csv')}
a2 = {(r['setting'], r['variant']): float(r['cost_bd_pct']) for r in rd('algorithm_enhancements/A2_drift_bounds/results/a2.csv')}
gpune = {r['setting']: r for r in rd('crosschip/m4max_warda/results/M4Max_GPU_NE_30fps.csv')}
bstar = float(next(r for r in rd('crosschip/m4max_warda/results/M4Max_Bstar_vs_M4Pro.csv') if r['metric'] == 'energy_mJ_per_pair_total')['this_mac'])

rows = [dict(setting='mlvc_360p', placement='NE-NE', mJ_per_pair=round(bstar, 1),
             peer_NE_bits_pct=0.0, peer_GPU_bits_unbounded_pct=float(bd[('mlvc_360p', 'main', 'NE>GPU')]),
             peer_GPU_bits_A2_pct=float(bd[('mlvc_360p', 'l32', 'NE>GPU')]))]
for s in ('mlvc_720p', 'mlvcs_1080p'):
    rows.append(dict(setting=s, placement='GPU-NE', mJ_per_pair=float(gpune[s]['M4Max_mJ_per_pair']),
                     peer_NE_bits_pct=float(bd[(s, 'main', 'GPU>NE')]), peer_NE_bits_A2_pct=a2[(s, 'l32')],
                     peer_GPU_bits_unbounded_pct=0.0))
cols = list(dict.fromkeys(k for r in rows for k in r))
with open(os.path.join(OUT, 'd9a_m4max.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
