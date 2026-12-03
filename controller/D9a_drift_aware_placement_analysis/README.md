# D9(a) drift-aware placement analysis: does counting drift change the placement decision?

**Question.** When a laptop chooses where to run its encoder and decoder, does counting the bit cost of drift (and of A2's bound that stops it) change which placement it picks, compared with choosing by speed and energy only? Where, and what does it save?

**Answer.** Yes, in every case where the two laptops would otherwise decode on different processors. Choosing by energy alone keeps both networks on the NE and sends a stream the other laptop's GPU decoder drifts on; bounding that drift with A2 costs **+11 % bits on MLVC-S 540p and +38 % on full MLVC 360p (B\*)**. Moving our encoder to the processor the other laptop decodes on removes the drift completely, for **+81 mJ and +188 mJ per frame pair**. Where both laptops decode on the NE, the energy choice is already the drift-free one and nothing changes.

This is analysis of measurements already in the repository (no new runs). **All energy, frame-rate and late-frame numbers are from the M4 Pro** (experiment 09), and the bit costs are the same on any chip, because the NE decodes identically across chips. Other chips would give different energy and different sets of placements that reach 30 fps (see the chip-dependence section below), so the main tables are for the M4 Pro; the M4 Max has its own section below.

## Inputs

| Input | Used for |
|---|---|
| [Experiment 09](../../baseline/09_placement_experiment/) `table_feasible.csv` | The 23 placements that reach 30 fps: energy per frame pair, late frames, p99 |
| [Experiment 11](../../baseline/11_correctness_drift_experiment/) `bd.csv` | Bit cost (BD-rate against NE → NE) of every encoder → decoder pair, without and with A2's bound |
| [A2](../../algorithm_enhancements/A2_drift_bounds/) `a2.csv` | Worst frame of each pair, without and with the bound |
| [E6](../../algorithm_enhancements/E6_A2_on_all_VCD_clips/) `e6.csv` | A2's cost on all 160 VCD clips |

## Method

- **Placements:** every setting × encoder–decoder placement labelled 30 fps in experiment 09 (MLVC-S 540p: 9, full MLVC 360p: 9, MLVC-S 720p: 3, full MLVC 540p: 2; 23 in all, as in the baseline).
- **Peer cases:** the other laptop decodes our stream on the **NE** or on the **GPU**. The stream we decode is assumed to come from an encoder on the NE (the other laptop's cheapest choice).
- **Bit cost of a stream:** experiment 11's BD-rate of that encoder → decoder pair against NE → NE of the same setting, 20 evaluation clips. A pair on the same processor does not drift and needs no bound. A pair on different processors uses **A2's bound** (LTR recovery every 32 frames), because without it the worst frame falls to 21–30 dB.
- **Choice 1 (speed and energy only):** the lowest-energy placement that reaches 30 fps.
- **Choice 2 (drift-aware):** the same placements with their bit cost as a second column; the energy–bit-cost front is every placement no other beats on both. Where a front placement needs more than 0.5 % fewer bits than choice 1, the two choices differ.
- **Two ways to count bits:** our own stream only (what the sender controls), and both streams of the call (ours plus the one we decode).

## Results

### Where the two choices differ (our own stream)

| Setting | Peer decodes on | Choice 1: energy only | Drift-aware alternative | Extra energy | Bits saved |
|---|---|---|---|---|---|
| Full MLVC 360p (B\*) | NE | NE–NE, 65.3 mJ, +0 % | same | — | — |
| Full MLVC 360p (B\*) | **GPU** | NE–NE, 65.3 mJ, **+38.3 %** | **GPU–NE**, 253.4 mJ, −0.3 % | +188.1 mJ (3.9×) | **38.6 %** |
| MLVC-S 540p | NE | NE–NE, 45.0 mJ, +0 % | same | — | — |
| MLVC-S 540p | **GPU** | NE–NE, 45.0 mJ, **+10.9 %** | **GPU–NE**, 126.4 mJ, −0.1 % | +81.4 mJ (2.8×) | **11.0 %** |
| MLVC-S 720p | **NE** | GPU–NE, 333.4 mJ, **+11.4 %** | **NE–GPU**, 383.1 mJ, 0 % | +49.7 mJ (1.15×) | **11.4 %** |
| MLVC-S 720p | GPU | GPU–NE, 333.4 mJ, −0.1 % | same | — | — |
| Full MLVC 540p | **NE** | GPU–NE, 635.1 mJ, **+34.9 %** | **NE–GPU**, 672.0 mJ, 0 % | +36.9 mJ (1.06×) | **34.9 %** |
| Full MLVC 540p | GPU | GPU–NE, 635.1 mJ, −0.4 % | same | — | — |

Bit cost against NE → NE of the same setting; energy per frame pair at 30 fps (experiment 09). Late frames are 0–0.1 % for every placement listed.

### What it means

1. **The rule is to encode on the processor the other laptop decodes on.** Then the stream is decoded exactly as it was encoded and never drifts, so no bound is needed. Every drift-aware alternative in the table does this.
2. **On the settings the controller uses (NE only), the decision depends only on the peer.** If the other laptop decodes on the NE, NE–NE is both the cheapest and the drift-free choice. If it decodes on the GPU, the sender pays either +11 % (MLVC-S 540p) or +38 % (B\*) in bits, or 2.8–3.9× the energy. That is the trade-off the peer agreement in the controller settles; both laptops decoding on the NE avoids it, even across chip generations (cross-chip study).
3. **For the GPU-encoder settings (MLVC-S 720p, full MLVC 540p) the drift-free choice is almost free in energy (+6–15 %)**, but it only moves the drift: our decoder is then on the GPU, so the stream we receive drifts instead. Counting both streams, the call costs the same bits either way (+5.7 % and +17.4 %), and the energy choice stands.
4. **B\* pays most for drift.** A2's bound costs B\* +38 % on the 20 evaluation clips, against +11 % for MLVC-S 540p. On all 160 VCD clips (E6) the bound costs B\* +25.1 % and MLVC-S 540p +9.0 %, so B\*'s figure above is the high end, and the ranking holds.

### Both streams of the call

| Setting | Peer decodes on | Choice 1 | Drift-aware alternative | Extra energy | Bits saved |
|---|---|---|---|---|---|
| Full MLVC 360p (B\*) | GPU | NE–NE, +19.2 % | GPU–NE, −0.2 % | +188.1 mJ | 19.3 % |
| MLVC-S 540p | GPU | NE–NE, +5.5 % | GPU–NE, 0 % | +81.4 mJ | 5.5 % |
| MLVC-S 720p, full MLVC 540p | NE or GPU | GPU–NE | same | — | — |

### Energy and bit cost of every 30 fps placement

![Energy vs bit cost per placement](results/fig_d9a.png)

Outlined points are on the front; each line joins one setting's front. Placements off the front cost more energy for the same or more bits.

### On the M4 Max

The M4 Max's own measurements ([`crosschip/m4max_warda/`](../../crosschip/m4max_warda/), table 8), together with the bit costs of experiment 11 and A2 (NE decoding on the M4 Max is bit-identical to the M4 Pro's, and its GPU and CPU drift the same way). Energy is the NE plus the GPU per frame pair, at paced 30 fps.

| Setting | Peer decodes on | Choice 1: energy only | Drift-aware alternative | Extra energy | Bits saved (own stream) |
|---|---|---|---|---|---|
| Full MLVC 360p (B\*) | NE | NE–NE, 62.7 mJ, 0 % | same | — | — |
| Full MLVC 360p (B\*) | **GPU** | NE–NE, 62.7 mJ, **+38.3 %** with A2's bound | **GPU–NE**, 153.7 mJ, −0.3 % | +91.0 mJ (2.5×) | **38.6 %** |
| MLVC-S 540p | NE | NE–NE, 56.0 mJ, 0 % | same | — | — |
| MLVC-S 540p | **GPU** | NE–NE, 56.0 mJ, **+10.9 %** | **GPU–NE**, 84.7 mJ, −0.1 % | +28.7 mJ (1.5×) | **11.0 %** |
| **Full MLVC 720p** | NE | GPU–NE, 1,130.7 mJ, 30 fps, +5.1 % (A2's bound +30.6 %) | NE–GPU, 1,136.1 mJ, 2.1 % late sends (below 30 fps) | — | — |
| Full MLVC 720p | GPU | GPU–NE, 1,130.7 mJ, 0 % | same | — | — |
| **MLVC-S 1080p** | NE | GPU–NE, 856.0 mJ, 30 fps, +5.5 % (A2's bound +8.7 %) | NE–GPU, 946.7 mJ, 7.1 % late sends (below 30 fps) | — | — |
| MLVC-S 1080p | GPU | GPU–NE, 856.0 mJ, 0 % | same | — | — |

**What it shows.**
1. **The decisions are the same as on the M4 Pro.** Both laptops decoding on the NE needs no bound and is the cheapest; if the other laptop decodes on the GPU, the sender pays +11 % (MLVC-S 540p) or +38 % (B\*) in bits, or moves its encoder to the GPU for 1.5–2.5× the energy.
2. **The bigger GPU makes the drift-free choice cheaper:** the GPU–NE placements use 0.62–0.69 of the M4 Pro's NE + GPU energy for the same 30 fps call, so the price of encoding on the peer's processor is +28.7 mJ (MLVC-S 540p) and +91.0 mJ (B\*), against +80 and +223 mJ on the M4 Pro.
3. **The two settings the M4 Max adds to the 30 fps list (full MLVC 720p, MLVC-S 1080p) keep the encoder on the GPU.** With the encoder on the NE and the decoder on the GPU they run at 2.1 % and 7.1 % late sends, so the swap that removes drift for the NE-decoding peer is not available at 30 fps there; the choice is GPU–NE, which drifts for a peer decoding on the NE unless A2's bound is on.

`scripts/d9a_m4max_runs.py` computes the energy and late frames from the raw runs, and `results/d9a_m4max_measured.csv` lists them next to the M4 Pro's values.

### Other chips

The bit costs (experiment 11, A2) are measured per processor pair, and NE decoding is bit-identical on the M1, M4 Pro and M4 Max, so the cost of a mismatch does not depend on the chip. What does depend on the chip is **which placements reach 30 fps and at what energy**, so the energy-only choice and the extra energy of the drift-aware alternative would change:

- **M4 Max:** shown above, with what it measured.
- **M1:** B\* misses 30 fps with both networks sharing the NE (4–7 % late sends) and needs the networks to take turns, so its NE–NE energy and schedule differ from the M4 Pro's.

A full answer per chip would repeat experiments 09 and 11 on that chip; the script takes the tables as input, so it can be rerun on them.

## Files

| Path | Contents |
|---|---|
| `scripts/d9a.py` | The analysis: reads the four inputs, writes the tables and the figure. Run from the repository root: `python3 controller/D9a_drift_aware_placement_analysis/scripts/d9a.py` |
| `results/d9a_table.csv` | Every 30 fps placement × peer case: energy, late frames, p99, bit cost of our stream without and with A2, worst frame, bit cost of the incoming stream, both streams, A2's cost on 160 clips |
| `results/d9a_choices.csv` | Per setting, peer case and way of counting bits: choice 1, the front, the drift-aware alternative, extra energy and bits saved |
| `scripts/d9a_m4max.py`, `results/d9a_m4max.csv` | The M4 Max bit costs: from experiment 11 and A2 |
| `scripts/d9a_m4max_runs.py`, `results/d9a_m4max_measured.csv` | The M4 Max runs: late frames, p99 and NE + GPU energy of every placement, next to the M4 Pro |
| `results/fig_d9a.png`, `.pdf` | Energy vs bit cost per placement, one panel per peer case |
