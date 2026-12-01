# D9(a): does counting drift change the placement decision?

**Question.** When each laptop chooses where to run its encoder and decoder, does counting the bit cost of drift (and of A2's bound that stops it) change which placement is chosen, compared with choosing by speed and energy only? Where, and what does it save?

This is an analysis of measurements already in the repository. Nothing was run on a processor for it.

## Answer

- **Choice 1 (speed and energy only)** is the lowest-energy placement that reaches 30 fps: NE–NE for full MLVC 360p (B\*) and MLVC-S 540p, and the encoder on the GPU with the decoder on the NE for full MLVC 540p and MLVC-S 720p, where NE–NE does not reach 30 fps.
- **If the other laptop also runs on the NE, or both ends use the same placement, counting drift changes nothing for B\* and MLVC-S 540p:** NE–NE has no drift, is the cheapest in energy and has the fewest bits. For full MLVC 540p and MLVC-S 720p every 30 fps placement mixes processors, and the lowest-energy one stays on the front; the only placement with fewer bits is GPU–GPU for MLVC-S 720p when both ends use the same placement (−4.1 pp for 2.5× the energy).
- **If the other laptop decodes on the GPU, counting drift does change the picture:** staying on the NE now costs bits (+3.0 % MLVC-S 540p, +3.7 % B\* without a bound; +10.9 % and +38.2 % with A2's bound), and the energy–bit-cost front gains placements that halve the cost or remove it, at 2.5–7.6× the energy. This is a trade-off, not a replacement: the lowest-energy placement stays on the front in every case.
- **The cheapest way to cut the drift cost is the encoder on the NE with the decoder on the GPU** (NE–GPU): for MLVC-S 540p it halves the bit cost (3.0 → 1.4 % without a bound, 10.9 → 5.4 % with A2) for 2.8× the energy (125 against 45 mJ per frame pair); for B\* it halves it (3.7 → 1.7 %, 38.2 → 19.0 %) for 3.2× (212 against 65 mJ).
- **Without a bound the worst frame falls to 26–30 dB** (B\* and MLVC-S 540p, encoder on the NE, peer on the GPU); with A2's bound it stays at 39–41 dB. The bit cost does not show this: the bound costs more bits and bounds the picture.

No energy-for-bits rate is set here, so the table reports the trade-off and does not pick a side.

## What was done

**Inputs, all in this repository:** experiment 09 `table_feasible.csv` (every setting × placement: frame rate, late frames, energy at QP 26); experiment 11 `bd.csv` (bit cost of every encoder→decoder pair, default structure and A2's bounds); A2 `a2.csv` (worst frame); E6 `e6.csv` (A2's cost on all 160 clips).

**Placements considered:** those that reach 30 fps in experiment 09, per setting: MLVC-S 540p 9, full MLVC 360p 9 (B\*, from experiment 03, plus 8), MLVC-S 720p 3, full MLVC 540p 2. Full MLVC 720p, full MLVC 1080p and MLVC-S 1080p have no placement that reaches 30 fps and are left out.

**Bit cost of a stream:** BD-rate of its encoder→decoder pair against the default structure on NE–NE (experiment 11). With A2's bound (LTR recovery every 32 frames) switched on only for a mismatched pair, the cost is that of the `l32` structure; a matched pair never needs the bound.

**A call has two streams,** and the placement sets both: our encoder's stream is decoded by the other laptop, and the other laptop's stream is decoded by our decoder. A placement's bit cost is the mean of the two streams' costs, in three cases:

| Case | Our outgoing stream | Incoming stream |
|---|---|---|
| Peer runs both networks on the NE | our encoder → NE | NE → our decoder |
| Peer runs both networks on the GPU | our encoder → GPU | GPU → our decoder |
| Both ends use the same placement | our encoder → our decoder | the same pair |

The outgoing stream alone is in `placements.csv` (`out_bits_*`), next to the incoming one (`in_bits_*`).

**Energy–bit-cost front:** a placement is dominated if another uses less energy with no more bits (or the same energy with fewer). Bit costs within **0.4 pp** are treated as equal: the largest difference between the two drift-free pairs, NE–NE and GPU–GPU (−0.07 to −0.39 pp), rounded up.

## Results

Bits are the bit cost of the call against the default structure on NE–NE. Energy is the chip's per frame pair from experiment 09.

### Peer runs both networks on the NE

No bound:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +2.2 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +2.0 % | none | | | |
| mlvc_360p | NE>NE | 65.3 | +0.0 % | none | | | |
| mlvcs_540p | NE>NE | 45.0 | +0.0 % | none | | | |

With A2's bound when mismatched:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +17.4 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +5.7 % | none | | | |
| mlvc_360p | NE>NE | 65.3 | +0.0 % | none | | | |
| mlvcs_540p | NE>NE | 45.0 | +0.0 % | none | | | |

### Peer runs both networks on the GPU

No bound:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +2.0 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +1.9 % | GPU>GPU | 835.1 | -0.1 % | 2.1 pp for 2.5× the energy |
| mlvc_360p | NE>NE | 65.3 | +3.7 % | GPU>GPU | 431.6 | -0.3 % | 4.0 pp for 6.6× the energy |
| mlvc_360p | NE>NE | 65.3 | +3.7 % | NE>GPU | 212.3 | +1.7 % | 2.0 pp for 3.2× the energy |
| mlvcs_540p | NE>NE | 45.0 | +3.0 % | GPU>GPU | 340.0 | -0.1 % | 3.1 pp for 7.6× the energy |
| mlvcs_540p | NE>NE | 45.0 | +3.0 % | NE>GPU | 125.2 | +1.4 % | 1.6 pp for 2.8× the energy |

With A2's bound when mismatched:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +17.2 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +5.6 % | GPU>GPU | 835.1 | -0.1 % | 5.8 pp for 2.5× the energy |
| mlvc_360p | NE>NE | 65.3 | +38.2 % | GPU>GPU | 431.6 | -0.3 % | 38.5 pp for 6.6× the energy |
| mlvc_360p | NE>NE | 65.3 | +38.2 % | NE>GPU | 212.3 | +19.0 % | 19.2 pp for 3.2× the energy |
| mlvcs_540p | NE>NE | 45.0 | +10.9 % | GPU>GPU | 340.0 | -0.1 % | 11.0 pp for 7.6× the energy |
| mlvcs_540p | NE>NE | 45.0 | +10.9 % | NE>GPU | 125.2 | +5.4 % | 5.5 pp for 2.8× the energy |

### Both ends use the same placement

No bound:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +4.4 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +4.0 % | GPU>GPU | 835.1 | -0.1 % | 4.1 pp for 2.5× the energy |
| mlvc_360p | NE>NE | 65.3 | +0.0 % | none | | | |
| mlvcs_540p | NE>NE | 45.0 | +0.0 % | none | | | |

With A2's bound when mismatched:

| Setting | Choice 1 (lowest energy) | Energy (mJ) | Bits | On the front, with fewer bits | Energy | Bits | Fewer bits for |
|---|---|---|---|---|---|---|---|
| mlvc_540p | GPU>NE | 635.1 | +34.9 % | none | | | |
| mlvcs_720p | GPU>NE | 333.4 | +11.4 % | GPU>GPU | 835.1 | -0.1 % | 11.5 pp for 2.5× the energy |
| mlvc_360p | NE>NE | 65.3 | +0.0 % | none | | | |
| mlvcs_540p | NE>NE | 45.0 | +0.0 % | none | | | |

![Energy against bit cost per placement](results/fig_energy_vs_bits.png)

*Each colour is a setting; a line joins its front; faded points are dominated; the ringed point is choice 1; marker shape is the encoder's processor.*

## Limits

- **E6's 160 clips cover two settings.** The table uses the 20 evaluation clips (experiment 11 and A2). On 160 clips A2's cost is +9.0 % for MLVC-S 540p (20 clips +9.7 %) and +25.1 % for B\* (20 clips +36.9 %). Replacing the cost with the 160-clip one, and keeping the same mismatch increment, gives for the peer on the GPU with A2: B\* NE–NE +27.6 % (20 clips +38.2 %), NE–GPU +13.7 % (+19.0 %); MLVC-S 540p NE–NE +10.5 % (+10.9 %), NE–GPU +5.2 % (+5.4 %). The columns `call_bits_*_A2_160clips` in `placements.csv` hold them. The pattern of the table does not change.
- **Energy is the chip's** (experiment 09, QP 26, one machine); sending the extra bits costs network energy that is not counted. Energy does not depend on the bitrate on the NE (experiment 10).
- **Bit cost is a BD-rate** (equal PSNR-Y) and does not carry the worst-frame drop; the worst frames are in `placements.csv` (`worst_frame_dB_*`).
- **Only the peers on the NE or the GPU, or the same placement,** are covered; a peer on the CPU is not.
- **No decision threshold is set:** the table reports what each choice costs and saves.

## Reproduce

`python3 scripts/d9a_analysis.py` from inside the repository (pandas and matplotlib). It reads the four CSVs above and rewrites `results/`.

| Path | Contents |
|---|---|
| `results/placements.csv` | Every 30 fps placement: energy, late frames, bit cost of each stream and of the call per case and with and without the bound, worst frame, 160-clip variant |
| `results/choices.csv` | Per setting, case and handling: every placement with its energy, bits, whether it is choice 1, whether it is on the front, and the difference from choice 1 |
| `results/fig_energy_vs_bits.png` / `.pdf` | The figure |
| `results/summary.txt` | The comparison as text |
| `scripts/d9a_analysis.py` | The analysis |
