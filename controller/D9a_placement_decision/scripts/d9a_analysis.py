#!/usr/bin/env python3
"""D9(a): does counting drift change the placement decision?

Reads, from this repository only:
  baseline/09_placement_experiment/results/table_feasible.csv   (setting x placement: frame rate, late frames, energy)
  baseline/11_correctness_drift_experiment/results/bd.csv       (bit cost of every encoder>decoder pair, per structure)
  algorithm_enhancements/A2_drift_bounds/results/a2.csv         (worst frame with and without A2's bound)
  algorithm_enhancements/E6_all_vcd_clips/results/e6.csv        (A2's cost on all 160 clips)
Writes ../results/: placements.csv, choices.csv, fig_energy_vs_bits.png/.pdf, summary.txt
No timing or energy is measured here; nothing is run on a processor.
"""
import pathlib, sys
import pandas as pd
import numpy as np

here = pathlib.Path(__file__).resolve().parent
root = here
while root != root.parent and not ((root / "baseline").is_dir() and (root / "algorithm_enhancements").is_dir()):
    root = root.parent
if not (root / "baseline").is_dir():
    sys.exit("run this from inside the repository")
out = here.parent / "results"
out.mkdir(exist_ok=True)

T = pd.read_csv(root / "baseline/09_placement_experiment/results/table_feasible.csv")
BD = pd.read_csv(root / "baseline/11_correctness_drift_experiment/results/bd.csv")
A2 = pd.read_csv(root / "algorithm_enhancements/A2_drift_bounds/results/a2.csv")
E6 = pd.read_csv(root / "algorithm_enhancements/E6_all_vcd_clips/results/e6.csv")

P = {"npu": "NE", "gpu": "GPU", "cpu": "CPU"}

T["setting"] = T.model + "_" + T.res
T30 = T[T.label.str.startswith("30 fps")].copy()
bd = BD.set_index(["setting", "variant", "pair"])["bd_vs_main_NE_NE"]
a2 = A2.set_index(["setting", "variant"])
e6 = E6[E6.group == "all"].set_index("setting")["bd_per_clip_mean_pct"]


def bits(setting, enc, dec, bound, clips160=False):
    """Bit cost (%) of one stream (encoder processor enc, decoder processor dec; 'npu'/'gpu'/'cpu' or 'NE'/'GPU'/'CPU'),
    against the default structure on NE>NE. With bound=True, A2's bound is switched on only if enc and dec differ."""
    e, d = P.get(enc, enc), P.get(dec, dec)
    if e == d or not bound:
        return bd[(setting, "main", f"{e}>{d}")]
    c = bd[(setting, "l32", f"{e}>{d}")]
    if clips160 and setting in e6.index:  # A2's cost on all 160 clips, plus the same mismatch increment as on the 20 clips
        c = e6[setting] + c - bd[(setting, "l32", "NE>NE")]
    return c


def worst(setting, enc, dec, bound):
    e, d = P.get(enc, enc), P.get(dec, dec)
    if e == d:
        return np.nan
    return a2.loc[(setting, "l32" if bound else "main"), f"worst_{e}>{d}"]


# Bit costs closer than TOL (percentage points) are treated as equal: TOL is the largest difference between the two
# drift-free pairs, NE>NE and GPU>GPU (main structure), rounded up to 0.1.
TOL = float(np.ceil(max(abs(bd[(s_, "main", "GPU>GPU")]) for s_ in T30.setting.unique()) * 10) / 10)

# A call has two streams. Ours (encoder on enc) is decoded by the peer; the peer's is decoded by our decoder (dec).
# Peer case: the peer runs both networks on X; or both ends use the same placement ("agreed").
def streams(r, case):
    if case == "peerNE":
        return (r.enc, "NE"), ("NE", r.dec)
    if case == "peerGPU":
        return (r.enc, "GPU"), ("GPU", r.dec)
    return (r.enc, r.dec), (r.enc, r.dec)


CASES = {"peerNE": "peer runs both networks on the NE", "peerGPU": "peer runs both networks on the GPU",
         "agreed": "both ends use the same placement"}
HAND = (("nobound", "no bound", False), ("A2", "A2 bound when mismatched", True))

rows = []
for _, r in T30.iterrows():
    s = r.setting
    r2 = pd.Series(dict(enc=P[r.enc], dec=P[r.dec]))
    row = dict(setting=s, enc=P[r.enc], dec=P[r.dec], label=r.label.split(" (")[0],
               late_send_pct=r.L_send_pct, late_recv_pct=r.L_recv_pct,
               mJ_per_pair=r.mJ_per_pair, kbps_send=r.kbps_send)
    for case in CASES:
        out_s, in_s = streams(r2, case)
        for tag, _, bound in HAND:
            o, i = bits(s, *out_s, bound), bits(s, *in_s, bound)
            row[f"out_bits_{case}_{tag}"] = round(o, 2)
            row[f"in_bits_{case}_{tag}"] = round(i, 2)
            row[f"call_bits_{case}_{tag}"] = round((o + i) / 2, 2)
            w = [x for x in (worst(s, *out_s, bound), worst(s, *in_s, bound)) if not np.isnan(x)]
            row[f"worst_frame_dB_{case}_{tag}"] = round(min(w), 1) if w else np.nan
        if s in e6.index:
            o, i = bits(s, *out_s, True, True), bits(s, *in_s, True, True)
            row[f"call_bits_{case}_A2_160clips"] = round((o + i) / 2, 2)
    rows.append(row)
PL = pd.DataFrame(rows)
PL.to_csv(out / "placements.csv", index=False)

# choices
ch = []
for st, g in PL.groupby("setting", sort=False):
    for case, cname in CASES.items():
        for tag, tagname, _ in HAND:
            d = g.reset_index(drop=True)
            b = d[f"call_bits_{case}_{tag}"]
            e = d.mJ_per_pair
            c1 = e.idxmin()
            # i is dominated if another placement uses less energy and no more bits (beyond TOL),
            # or the same energy and fewer bits
            front = [i for i in d.index
                     if not any(((e[j] < e[i]) and (b[j] <= b[i] + TOL)) or ((e[j] == e[i]) and (b[j] < b[i] - TOL))
                                for j in d.index if j != i)]
            for i in d.index:
                ch.append(dict(setting=st, peer_case=cname, handling=tagname,
                               placement=f"{d.enc[i]}>{d.dec[i]}", mJ_per_pair=e[i], call_bits_pct=b[i],
                               is_choice1_min_energy=(i == c1), on_front=(i in front),
                               delta_mJ_vs_choice1=round(e[i] - e[c1], 1),
                               energy_x_choice1=round(e[i] / e[c1], 2),
                               delta_bits_pp_vs_choice1=round(b[i] - b[c1], 2),
                               fewer_bits_than_choice1=bool(b[i] < b[c1] - TOL)))
CH = pd.DataFrame(ch)
CH.to_csv(out / "choices.csv", index=False)

# summary text
L = []
L.append("30 fps placements per setting: " + ", ".join(f"{s} {len(g)}" for s, g in PL.groupby('setting', sort=False)))
miss = sorted(set(T.setting) - set(PL.setting))
L.append("Settings with no 30 fps placement: " + ", ".join(miss))
L.append(f"Bit costs within {TOL} pp are treated as equal (largest GPU>GPU difference from NE>NE, rounded up); GPU>GPU against NE>NE (main structure): " +
         ", ".join(f"{s} {bd[(s,'main','GPU>GPU')]:+.2f}" for s in sorted(set(PL.setting))))
L.append("")
for case, cname in CASES.items():
    for tag, tagname, _ in HAND:
        L.append(f"== {cname}; {tagname}")
        sub = CH[(CH.peer_case == cname) & (CH.handling == tagname)]
        for s, g in sub.groupby("setting", sort=False):
            c1 = g[g.is_choice1_min_energy].iloc[0]
            other = g[g.fewer_bits_than_choice1 & g.on_front]
            if other.empty:
                L.append(f"  {s}: choice 1 {c1.placement} ({c1.mJ_per_pair:.1f} mJ, {c1.call_bits_pct:+.2f} % bits); no other placement on the front has fewer bits")
            else:
                for _, o in other.iterrows():
                    L.append(f"  {s}: choice 1 {c1.placement} ({c1.mJ_per_pair:.1f} mJ, {c1.call_bits_pct:+.2f} % bits) -> {o.placement} "
                             f"({o.mJ_per_pair:.1f} mJ, {o.call_bits_pct:+.2f} % bits): {o.delta_bits_pp_vs_choice1:+.2f} pp bits for {o.energy_x_choice1:.1f}x energy")
        L.append("")
(out / "summary.txt").write_text("\n".join(L))
print("\n".join(L))

# figure
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
settings = list(dict.fromkeys(PL.setting))
cmap = plt.get_cmap("tab10")
col = {s: cmap(i) for i, s in enumerate(settings)}
mk = {"NE": "o", "GPU": "s", "CPU": "^"}
fig, axs = plt.subplots(2, 3, figsize=(17, 9), sharex=True)
for ci, (case, cname) in enumerate(CASES.items()):
    for ri, (tag, tagname, _) in enumerate(HAND):
        ax = axs[ri, ci]
        sub = CH[(CH.peer_case == cname) & (CH.handling == tagname)]
        for s in settings:
            g = sub[sub.setting == s]
            f = g[g.on_front].sort_values("mJ_per_pair")
            ax.plot(f.mJ_per_pair, f.call_bits_pct, "-", color=col[s], lw=1, alpha=.7)
            for _, r in g.iterrows():
                ax.scatter(r.mJ_per_pair, r.call_bits_pct, marker=mk[r.placement.split(">")[0]], color=col[s],
                           s=46, edgecolor="k" if r.is_choice1_min_energy else "none", linewidth=1.6,
                           alpha=1 if r.on_front else .35)
        ax.set_xscale("log")
        ax.set_title(f"{cname}\n{tagname}", fontsize=10)
        ax.grid(alpha=.25)
        if ci == 0:
            ax.set_ylabel("bit cost of the call vs default structure, NE>NE (%)")
        if ri == 1:
            ax.set_xlabel("chip energy per frame pair (mJ, log)")
from matplotlib.lines import Line2D
h = [Line2D([], [], color=col[s], marker="o", ls="", label=s) for s in settings]
h += [Line2D([], [], color="gray", marker=mk[k], ls="", label=f"encoder on {k}") for k in mk]
h += [Line2D([], [], color="w", marker="o", markeredgecolor="k", markeredgewidth=1.6, ls="", label="choice 1 (lowest energy)")]
fig.legend(handles=h, loc="lower center", ncol=6, fontsize=9, frameon=False)
fig.suptitle("30 fps placements: energy against the bit cost of drift (line = energy-bit-cost front; faded = dominated)", fontsize=12)
fig.tight_layout(rect=(0, .07, 1, .96))
fig.savefig(out / "fig_energy_vs_bits.png", dpi=150)
fig.savefig(out / "fig_energy_vs_bits.pdf")
