#!/usr/bin/env python3
"""D9(a): does counting the bit cost of drift change the placement decision?

Analysis only (no runs). Reads, from the repository root:
  baseline/09_placement_experiment/results/table_feasible.csv   (energy, late frames, p99 per placement)
  baseline/11_correctness_drift_experiment/results/bd.csv       (BD-rate of every encoder->decoder pair, per variant)
  algorithm_enhancements/A2_drift_bounds/results/a2.csv         (worst frame with and without A2's bound)
  algorithm_enhancements/E6_A2_on_all_VCD_clips/results/e6.csv        (A2's cost on 160 clips)
Writes results/d9a_table.csv, results/d9a_choices.csv, results/fig_d9a.png/.pdf

Usage: python3 controller/D9a_drift_aware_placement_analysis/scripts/d9a.py   (from the repository root)
"""
import csv, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
OUT = os.path.join(os.path.dirname(__file__), '..', 'results')
os.makedirs(OUT, exist_ok=True)

UNIT = {'npu': 'NE', 'gpu': 'GPU', 'cpu': 'CPU'}
PEERS = ['NE', 'GPU']          # where the other laptop decodes our stream
PEER_ENC = 'NE'                # where the other laptop encodes the stream we decode (its cheapest unit)
BOUND = 'l32'                  # A2's bound: LTR recovery every 32 frames

def rd(p):
    with open(os.path.join(ROOT, p)) as f:
        return list(csv.DictReader(f))

feas = [r for r in rd('baseline/09_placement_experiment/results/table_feasible.csv') if r['label'].startswith('30 fps')]
bd = {(r['setting'], r['variant'], r['pair']): float(r['bd_vs_main_NE_NE'])
      for r in rd('baseline/11_correctness_drift_experiment/results/bd.csv') if r['bd_vs_main_NE_NE']}   # empty: no curve overlap (settings without a 30 fps placement)
a2 = {(r['setting'], r['variant']): r for r in rd('algorithm_enhancements/A2_drift_bounds/results/a2.csv')}
e6 = {}
for r in rd('algorithm_enhancements/E6_A2_on_all_VCD_clips/results/e6.csv'):
    if r['group'] == 'all':
        e6[r['setting']] = float(r['bd_mean_curve_pct'])

def cost(setting, enc, dec, bounded):
    """Bit cost (BD-rate %, against full-structure NE->NE of the same setting) of one stream.
    A matched pair (same unit) does not drift, so it never needs the bound."""
    pair = f'{enc}>{dec}'
    if enc == dec or not bounded:
        return bd[(setting, 'main', pair)]
    return bd[(setting, BOUND, pair)]

def worst(setting, enc, dec, bounded):
    if enc == dec:
        return None                       # no drift
    v = BOUND if bounded else 'main'
    return float(a2[(setting, v)][f'worst_{enc}>{dec}'])

rows = []
for r in feas:
    s = f"{r['model']}_{r['res']}"
    E, D = UNIT[r['enc']], UNIT[r['dec']]
    for P in PEERS:
        out_nb, out_a2 = cost(s, E, P, False), cost(s, E, P, True)
        in_nb, in_a2 = cost(s, PEER_ENC, D, False), cost(s, PEER_ENC, D, True)
        rows.append(dict(
            setting=s, placement=f'{E}-{D}', enc=E, dec=D, peer_decodes_on=P,
            mJ_per_pair=float(r['mJ_per_pair']), late_send_pct=float(r['L_send_pct']), late_recv_pct=float(r['L_recv_pct']),
            p99_send_ms=float(r['p99_send_ms']), p99_recv_ms=float(r['p99_recv_ms']),
            out_drifts='no' if E == P else 'yes',
            out_bits_no_bound_pct=round(out_nb, 2), out_bits_A2_pct=round(out_a2, 2),
            out_worst_frame_no_bound_db=worst(s, E, P, False), out_worst_frame_A2_db=worst(s, E, P, True),
            in_drifts='no' if PEER_ENC == D else 'yes',
            in_bits_A2_pct=round(in_a2, 2),
            call_bits_A2_pct=round((out_a2 + in_a2) / 2, 2),
            A2_cost_160_clips_pct=e6.get(s, ''),
        ))

cols = list(rows[0].keys())
with open(os.path.join(OUT, 'd9a_table.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

# Choices per setting and peer case
def front(group, key):
    """Placements not beaten on both energy and bits (lower is better for both)."""
    keep = []
    for a in group:
        if not any((b['mJ_per_pair'] <= a['mJ_per_pair'] and b[key] <= a[key]) and
                   (b['mJ_per_pair'] < a['mJ_per_pair'] or b[key] < a[key]) for b in group):
            keep.append(a)
    return sorted(keep, key=lambda x: x['mJ_per_pair'])

choices = []
for s in dict.fromkeys(r['setting'] for r in rows):
    for P in PEERS:
        g = [r for r in rows if r['setting'] == s and r['peer_decodes_on'] == P]
        c1 = min(g, key=lambda x: x['mJ_per_pair'])
        for key, label in (('out_bits_A2_pct', 'own stream'), ('call_bits_A2_pct', 'both streams')):
            fr = front(g, key)
            fewer = [x for x in fr if x[key] < c1[key] - 0.5]       # > 0.5 % fewer bits: beyond BD noise
            alt = min(fewer, key=lambda x: x['mJ_per_pair']) if fewer else None
            choices.append(dict(
                setting=s, peer_decodes_on=P, bits_counted=label,
                choice1=c1['placement'], choice1_mJ=c1['mJ_per_pair'], choice1_bits_pct=c1[key],
                front=' ; '.join(f"{x['placement']} ({x['mJ_per_pair']:.0f} mJ, {x[key]:+.1f} %)" for x in fr),
                cheaper_bits_alternative=alt['placement'] if alt else '',
                extra_mJ=round(alt['mJ_per_pair'] - c1['mJ_per_pair'], 1) if alt else '',
                bits_saved_pct=round(c1[key] - alt[key], 1) if alt else '',
                choices_differ='yes' if alt else 'no',
            ))
with open(os.path.join(OUT, 'd9a_choices.csv'), 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(choices[0].keys())); w.writeheader(); w.writerows(choices)

for c in choices:
    print(f"{c['setting']:12s} peer {c['peer_decodes_on']:3s} {c['bits_counted']:12s} choice1 {c['choice1']:7s} "
          f"{c['choice1_mJ']:7.1f} mJ {c['choice1_bits_pct']:+6.1f} %  -> "
          + (f"{c['cheaper_bits_alternative']} +{c['extra_mJ']} mJ, -{c['bits_saved_pct']} % bits" if c['cheaper_bits_alternative'] else 'same'))

# Figure: energy vs bit cost (own stream, A2 where it drifts), one panel per peer case
try:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
except ImportError:
    sys.exit('matplotlib not installed: tables written, figure skipped')
settings = list(dict.fromkeys(r['setting'] for r in rows))
names = {'mlvc_360p': 'Full MLVC 360p', 'mlvc_540p': 'Full MLVC 540p', 'mlvcs_540p': 'MLVC-S 540p', 'mlvcs_720p': 'MLVC-S 720p'}
colors = dict(zip(settings, ['#1240e0', '#d1495b', '#0b7a43', '#e0a100', '#7a3fb0']))
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
for ax, P in zip(axes, PEERS):
    for s in settings:
        g = sorted([r for r in rows if r['setting'] == s and r['peer_decodes_on'] == P], key=lambda x: x['mJ_per_pair'])
        fr = front(g, 'out_bits_A2_pct')
        ax.plot([x['mJ_per_pair'] for x in fr], [x['out_bits_A2_pct'] for x in fr], '-', color=colors[s], lw=1, alpha=.6)
        for x in g:
            on = x in fr
            ax.scatter(x['mJ_per_pair'], x['out_bits_A2_pct'], s=46 if on else 22, color=colors[s],
                       edgecolor='k' if on else 'none', zorder=3, label=names.get(s, s) if x is g[0] else None)
            if on:
                ax.annotate(x['placement'], (x['mJ_per_pair'], x['out_bits_A2_pct']), fontsize=7,
                            xytext=(4, 3), textcoords='offset points')
    ax.set_xscale('log'); ax.set_xlabel('Energy per frame pair (mJ, log)')
    ax.set_title(f'Peer decodes on the {P}'); ax.grid(alpha=.3)
axes[0].set_ylabel('Bit cost of our stream vs NE→NE (%, A2 where it drifts)')
axes[0].legend(fontsize=8)
fig.suptitle('D9(a): energy and bit cost of every 30 fps placement (outlined = on the front)', fontsize=11)
fig.tight_layout()
for ext in ('png', 'pdf'):
    fig.savefig(os.path.join(OUT, f'fig_d9a.{ext}'), dpi=160)
