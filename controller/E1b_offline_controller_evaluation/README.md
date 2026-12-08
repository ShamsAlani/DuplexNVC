# E1b offline controller evaluation: the controller with no GPU (720p step on the Neural Engine)

E1 ([`../E1_offline_evaluation_720p_on_GPU/`](../E1_offline_evaluation_720p_on_GPU/)) used MLVC-S 720p with the encoder on the GPU (s720g) as the controller's 720p step. E1b replaces it with **MLVC-S 720p with both networks on the Neural Engine, with A1 (s720n)**, so the controller never uses the GPU. This folder holds E1b's energy measurement and its decisions and quality on E1's 18 Step 8 windows, with E1's method throughout.

**Answer.** With the 720p step on the NE (114 mJ per frame pair instead of 367–369 with the encoder on the GPU), the controller uses 15 % (rule a) and 11 % (rule b) less chip energy than B\* on AC and on battery. It gets better display PSNR-Y and face LPIPS than B\* for fewer bits; face PSNR-Y needs 19–20 % more bits. On our call clips it never needed 720p.

## Energy (1 Dec 2026)

**Method:** exactly E1's. Paced 30 fps duplex calls of 60 s with `duplex_bench` (camera stream `cam_720p`, the stored MLVC-S 720p incoming stream, `--enc-cu npu --dec-cu npu --qp-i-offset -8`). There were 5 runs per state, 60 s rest between runs, and a 120 s idle per state. The order was AC, then battery, then Low Power Mode on battery. Chip energy comes from the chip's own counters (CPU + GPU + ANE + DRAM, `ioe`), averaged over the last 49 s of each run, minus idle, per frame pair. Whole-laptop energy comes from the battery (on battery only). MacBook Pro M4 Pro, macOS 26.6.2, quiet mode.

| State | Setting | Chip mJ per frame pair (median; min–max) | Laptop mJ per frame pair | Late sent / received | p99 sent / received |
|---|---|---|---|---|---|
| AC | **s720n** (MLVC-S 720p, NE–NE, A1) | **114.4** (113.9–114.5) | – | 0.92 % / 0.06 % | 33.3 / 32.1 ms |
| Battery | **s720n** | **114.4** (114.0–114.5) | **170.1** | 0.92 % / 0.06 % | 33.3 / 31.9 ms |
| Low Power Mode | **s720n** | **95.8** (95.8–96.0) | **137.3** | 0.06 % / 0.00 % | 30.1 / 29.5 ms |

E1's rows, measured the same way (from [`../E1_offline_evaluation_720p_on_GPU/`](../E1_offline_evaluation_720p_on_GPU/)), for comparison:

| State | B\* | s540 (MLVC-S 540p, NE–NE) | s720g (MLVC-S 720p, GPU–NE) |
|---|---|---|---|
| AC, chip | 77.0 | 52.3 | 368.6 |
| Battery, chip / laptop | 76.7 / 137.4 | 52.4 / 92.8 | 366.7 / 972.6 |
| Low Power Mode, chip / laptop | 71.7 / 106.7 | 51.9 / 73.8 | 151.9 / 571.2 |

s720g's chip values were corrected on 2 Dec 2026: the first version counted the GPU twice (741.4 / 738.9 / 366.8 mJ); see E1's README. The laptop values were not affected.

### What it shows

- **Moving the 720p step from the GPU to the Neural Engine saves most of its energy.** Chip energy is 3.2× lower on AC and on battery (114 vs 367–369 mJ) and 1.6× lower in Low Power Mode (96 vs 152 mJ). On battery the whole laptop uses 170 mJ per frame pair instead of 973 (5.7× lower).
- **The 720p step costs more than the lower steps,** with 1.78× the pixels of 540p: 2.2× s540 and 1.5× B\* on the chip. The controller uses it only while the furthest participant needs it.
- **It keeps up at 30 fps.** On AC and battery, 0.92 % of sent frames were late, with the sender's p99 at the 33.3 ms deadline (experiment 09 measured 3.3 % for this setting). In Low Power Mode it used 16 % less energy and 0.06 % of sent frames were late.
- **The battery choice** (allow 720p on battery, or 540p only) is now a trade between these energy numbers and the quality numbers below.

## Decisions, quality and energy of the controller (1 Dec 2026)

**Method:** exactly E1's.

- The two decision rules (a and b) ran on the 18 Step 8 windows (7 from our call clips, 11 stock clips), with the 720p step now s720n.
- Every policy was encoded at QP 16/24/32/40.
- Quality is display PSNR-Y, face PSNR-Y and face LPIPS on the 1080p masters. BD-rate comes from the mean rate-quality curve.
- A policy's energy is the frame-weighted mean of its settings' measured energy in that state (the energy section above and E1).

The four energy states:

| State | What the controller may use |
|---|---|
| AC | 720p allowed |
| Battery, 720p allowed | Decisions identical to AC |
| Battery, 540p only | Identical to the energy-only policy (MLVC-S 540p + A1) |
| Low Power Mode | 540p only |

### Energy per frame pair, all 18 windows

| State | B\* | MLVC-S 540p + A1 | **Controller, rule a** | **Controller, rule b** |
|---|---|---|---|---|
| AC, chip | 77.0 | 52.3 | **65.6** | **68.7** |
| Battery, 720p allowed: chip / laptop | 76.7 / 137.4 | 52.4 / 92.8 | **65.7 / 109.4** | **68.7 / 113.2** |
| Battery, 540p only: chip / laptop | 76.7 / 137.4 | 52.4 / 92.8 | 52.4 / 92.8 | 52.4 / 92.8 |
| Low Power Mode: chip / laptop | 71.7 / 106.7 | 51.9 / 73.8 | 51.9 / 73.8 | 51.9 / 73.8 |

- On AC and on battery with 720p allowed, the controller uses **15 % (rule a) and 11 % (rule b) less chip energy than B\***. On battery the whole laptop uses **20 % and 18 % less**.
- With 540p only, the saving grows to 32 % (chip) and 32 % (laptop) on battery, and 28 % and 31 % in Low Power Mode.
- The worst late rate of any setting used is 0.92 % of sent frames, from the 720p step on AC and battery.

### Quality: BD-rate against B\*, all 18 windows

Negative means fewer bits for the same quality; BD-quality is in brackets.

| Policy | Display PSNR-Y | Face PSNR-Y | Face LPIPS |
|---|---|---|---|
| MLVC-S 540p | +2.6 % (+0.22 dB) | +16.5 % (−0.41 dB) | −11.8 % |
| MLVC-S 540p + A1 (energy-only; battery 540p only; LPM) | −5.1 % (+0.37 dB) | +17.3 % (−0.44 dB) | −16.6 % |
| **Controller, rule a** (AC; battery 720p allowed) | **−4.2 % (+0.43 dB)** | +19.8 % (−0.47 dB) | **−21.5 %** |
| **Controller, rule b** (AC; battery 720p allowed) | **−5.6 % (+0.48 dB)** | +19.0 % (−0.45 dB) | **−21.8 %** |

- **Display and perceptual quality:** the controller gets better display PSNR-Y and face LPIPS than B\* for fewer bits, while using 11–15 % less energy.
- **Face PSNR-Y:** it needs 19–20 % more bits than B\* for the same face PSNR-Y. That is the trade-off of coding at MLVC-S's resolution steps.
- **Against fixed MLVC-S 540p:** the controller saves 4.1 % (rule a) and 5.8 % (rule b) on display PSNR-Y, and 6.5 % and 6.6 % on face LPIPS. Face PSNR-Y costs 3.2 % and 2.5 % more bits.
- **By clip group:** all of the 720p use, and so all of the difference from the 540p-only policy, is on the stock clips. On our call clips the controller never needed 720p (0 % of frames), so there it equals MLVC-S 540p + A1.

### Decisions

| | Rule a | Rule b |
|---|---|---|
| Frames at 720p (AC, battery 720p allowed) | 21.4 % | 26.3 % |
| Switches over the 18 windows | 10 | 11 |
| Frames whose faces need more than the highest setting allowed (1080p on AC) | 14.5 % | 14.5 % |

With 540p only, the frames whose faces need more than the highest setting allowed rise to 21.4 % and 26.3 %: exactly the frames that would otherwise get 720p.

**Group scenes (≥ 3 participants):** face PSNR-Y against B\* at equal bitrate is −0.10 dB (rule a) and −0.03 dB (rule b).

### Against E1 (720p step on the GPU), rule a on AC, all windows

| | E1 (GPU 720p) | E1b (NE 720p) |
|---|---|---|
| Chip energy | 120.1 mJ | **65.6 mJ (−45 %)** |
| Display PSNR-Y BD-rate vs B\* | −0.3 % | **−4.2 %** |
| Face PSNR-Y BD-rate vs B\* | +24.1 % | **+19.8 %** |
| Face LPIPS BD-rate vs B\* | −17.8 % | **−21.5 %** |
| Group scenes, face PSNR-Y vs B\* | −0.45 dB | **−0.10 dB** |

Moving the 720p step to the Neural Engine cuts the controller's chip energy by 45 % and improves every quality measure against B\*.

The tables come from [`results/summary.txt`](results/summary.txt), `bd.csv` (every policy, metric and clip group, against B\* and against MLVC-S 540p), `policy.csv` and `decisions_summary.csv`.

## Files

| Path | Contents |
|---|---|
| `results/energy.csv` | One row per state and setting: E1's rows plus the three s720n rows (chip mJ median, min, max; laptop mJ; late %; p99) |
| `raw_data/energy/<ac,battery,lpm>/s720n/r1–r5/` | Per run: `frames.csv` and `run.txt` (`duplex_bench`), `t.txt` (start, end, battery %, AC), `ioe.csv.gz` (chip energy counters, 100 ms) |
| `raw_data/energy/<state>/idle/` | The idle recording of each state |
| `raw_data/energy/battery.csv`, `thermal.csv` | Battery power and thermal state through the whole session |
| `raw_data/logs/out_e1b_energy.txt` | The console log |
| `raw_data/quality/` | Decisions and quality: `q.csv` (bitrate and quality per policy, clip and QP), `faces.csv` (per face), `decisions.csv` / `decisions.txt` (segments per clip, rule and state), `seats.csv`, `aliases.json` (states with identical decisions), `flog/` (encoder logs), `cache/` (faces per clip) |
| `results/bd.csv`, `policy.csv`, `decisions_summary.csv`, `summary.txt` | The decision and quality tables |
| `scripts/e1b_decide.py`, `e1b_quality.py`, `e1b_tables.py` | The decisions, the encodes and quality, the tables (E1's scripts with the 720p step on the NE) |
| `scripts/e1b_energy.sh` | The script. It uses E1's tools (`bat.py`, `ioe`, `e1_tables.py`) from [`../E1_offline_evaluation_720p_on_GPU/scripts/`](../E1_offline_evaluation_720p_on_GPU/scripts/) |
