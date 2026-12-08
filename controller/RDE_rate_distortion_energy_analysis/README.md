# RDE rate–distortion–energy analysis: rate, distortion and energy together

**Question.** At the same bitrate and the same energy budget, is it better to code with a large network at a low resolution (full MLVC at 360p, B\*) or with a small network at a higher resolution (MLVC-S at 540p or 720p)?

**Short answer.** On this chip, MLVC-S 540p beats B\* on most of the bitrate range while using **32 % less energy** (43 vs 63 mJ per frame pair). B\* stays better only at low bitrates and on face PSNR-Y. If the budget allows about 110 mJ, MLVC-S 720p on the Neural Engine is the next step up. Settings that run a network on the GPU never pay off.

No new measurement was made. Every number comes from data already in the repository, so the analysis runs on any machine.

## Method

| Input | What it gives |
|---|---|
| `baseline/10_quality_per_setting_experiment/raw_data/q.csv` | Quality of every setting × QP (16, 24, 26, 32, 40) × clip, on the 20 VCD clips, measured at the displayed size (1920×1080): display PSNR-Y, face PSNR-Y, face LPIPS |
| `baseline/10_quality_per_setting_experiment/results/energy_qp.csv` | Energy of each setting per frame pair (NE + CPU + GPU, idle subtracted); the median over the five QPs |
| `baseline/09_placement_experiment/results/table_feasible.csv` | Frame-rate label of each setting (30 fps / 15 fps only / infeasible). It also gives the energy, at QP 26, of the two settings experiment 10 did not measure for energy: full MLVC 540p NE–NE (184.2 mJ) and MLVC-S 720p NE–NE (108.9 mJ) |
| `controller/E1_offline_evaluation_720p_on_GPU/`, `controller/E1b_offline_controller_evaluation/` | The controllers' quality on the 18 Step 8 windows and their energy per state |

- **Curves.** Each setting's rate–quality curve is the mean over clips at each QP.
- **Comparisons.** Quality at equal bitrate and BD-rate both follow experiment 10's own method (`quality_tables.py`): PCHIP on log bitrate, only where the curves overlap, with no extrapolation. Face LPIPS is lower-is-better.
- **Check.** The script reproduces experiment 10's `bd.csv` (46 values) and `eqrate.csv` (90 values) with zero difference. The controllers' BD-rates match the E1 and E1b READMEs.
- **Quality–energy front.** A setting is on the front when no other setting has both lower or equal energy and better or equal quality at that bitrate. The front is computed twice: over all settings, and over the 30 fps settings only.

## How to run

```bash
python3 controller/RDE_rate_distortion_energy_analysis/scripts/rd_energy.py
```

Run it from the repository root. It needs `numpy`, `scipy` and `matplotlib`.

| Output in `results/` | Contents |
|---|---|
| `fig_rd_display.png/.pdf` | RD curves of every setting at display size, labelled with energy per frame pair |
| `eqrate_energy.csv` | Quality of every setting at 170, 287, 400, 600 and 1000 kbps, with front flags (all settings, 30 fps only) |
| `bd_settings.csv` | BD-rate and BD-quality of every setting against B\* and against MLVC-S 540p, three metrics |
| `controllers.csv` | E1 and E1b controllers per energy state and clip group: energy, BD-rate against B\* and against MLVC-S 540p |
| `fig_controllers.png/.pdf` | Controllers' RD curves (all 18 windows) and energy against BD-rate |
| `summary.txt` | All the tables above as text |

## Results

### Settings and energy

| Setting | mJ per frame pair | Frame rate (exp. 09) | Bitrate range (kbps) |
|---|---|---|---|
| MLVC-S 540p, NE–NE | **43.3** | 30 fps | 74–843 |
| MLVC 360p, NE–NE (B\*) | 63.3 | 30 fps | 40–384 |
| MLVC-S 720p, NE–NE | 108.9 | 15 fps only (0.92 % late with A1 in E1b) | 108–1416 |
| MLVC 540p, NE–NE | 184.2 | 15 fps only | 71–784 |
| MLVC-S 1080p, NE–NE | 292.6 | 15 fps only | 191–3033 |
| MLVC-S 720p, GPU–NE | 335.9 | 30 fps | 108–1412 |
| MLVC 720p, NE–NE | 405.2 | 15 fps only | 100–1304 |
| MLVC 540p, GPU–NE | 625.7 | 30 fps | 70–779 |
| MLVC 1080p, NE–NE | 1563.6 | infeasible | 181–2825 |

### Quality at equal bitrate

Values marked **bold** are on the quality–energy front at that bitrate (all settings).

| kbps | Setting | mJ | Display PSNR-Y (dB) | Face PSNR-Y (dB) | Face LPIPS |
|---|---|---|---|---|---|
| 170 | MLVC-S 540p | 43 | **34.03** | **33.33** | **0.238** |
| 170 | B\* | 63 | 33.51 | **33.67** | 0.255 |
| 170 | MLVC-S 720p | 109 | **34.23** | 33.15 | **0.233** |
| 287 | MLVC-S 540p | 43 | **35.50** | **35.05** | **0.202** |
| 287 | B\* | 63 | 34.26 | 34.80 | 0.233 |
| 287 | MLVC-S 720p | 109 | **36.08** | **35.11** | **0.192** |
| 600 | MLVC-S 540p | 43 | **36.85** | **36.82** | **0.168** |
| 600 | MLVC-S 720p | 109 | **37.92** | **37.27** | **0.151** |

B\*'s curve ends at 384 kbps, so it has no values at 400 kbps and above. `eqrate_energy.csv` has every setting at every target.

### BD-rate (negative = fewer bits for the same quality)

| Setting | mJ | vs B\*: display | face Y | LPIPS | vs MLVC-S 540p: display | face Y | LPIPS |
|---|---|---|---|---|---|---|---|
| MLVC-S 540p | 43 | −4.3 % | +15.7 % | −11.8 % | – | – | – |
| B\* | 63 | – | – | – | +4.5 % | −13.6 % | +13.4 % |
| MLVC-S 720p | 109 | −18.1 % | +15.4 % | −26.6 % | −14.8 % | −1.5 % | −13.4 % |
| MLVC 540p | 184 | −27.7 % | −7.7 % | −31.9 % | −22.1 % | −19.0 % | −18.7 % |
| MLVC-S 720p GPU–NE | 336 | −16.4 % | +17.7 % | −25.7 % | −12.7 % | +1.1 % | −13.0 % |

### Where the curves cross

| Pair | Display PSNR-Y | Face PSNR-Y | Face LPIPS | Better below the crossing |
|---|---|---|---|---|
| MLVC-S 540p vs B\* | 119 kbps | 229 kbps | 103 kbps | B\* |
| MLVC-S 720p vs MLVC-S 540p | 137 kbps | 247 kbps | 109 kbps | MLVC-S 540p |
| MLVC-S 720p NE–NE vs GPU–NE | none | none | none | NE–NE at every bitrate |

![Quality at the displayed size against bitrate for every setting, display PSNR-Y, face PSNR-Y and face LPIPS](results/fig_rd_display.png)

## Answer by bitrate range and metric

**Budget of about 45–65 mJ (B\* or MLVC-S 540p)**

- **Below 74 kbps:** only B\* reaches these bitrates.
- **74–about 120 kbps:** B\* is better on all three metrics.
- **About 120–230 kbps:** MLVC-S 540p is better on display PSNR-Y and face LPIPS. B\* is still better on face PSNR-Y (+0.34 dB at 170 kbps).
- **Above about 230 kbps:** MLVC-S 540p is better on all three metrics (+1.24 dB display PSNR-Y at 287 kbps). B\* stops at 384 kbps; MLVC-S 540p continues to 843 kbps.
- MLVC-S 540p does all of this at 32 % less energy than B\*. Over the whole range, B\* needs 4.3 % more bits for the same display PSNR-Y and 13.4 % more for the same face LPIPS, but 13.6 % fewer for the same face PSNR-Y.

**Budget of about 110 mJ (MLVC-S 720p on the Neural Engine)**

- It beats MLVC-S 540p above about 110 kbps on face LPIPS, above about 140 kbps on display PSNR-Y, and above about 250 kbps on face PSNR-Y. Below those points the cheaper MLVC-S 540p is as good or better.
- **Cost:** 2.5× the energy of MLVC-S 540p for −14.8 % BD-rate on display PSNR-Y and −13.4 % on face LPIPS, but only −1.5 % on face PSNR-Y.
- **Frame rate:** experiment 09 labels it "15 fps only" (3.3 % late). E1b measured it with A1 at 0.92 % late, under the 1 % limit. With the half-period decoder offset (the D6 NE-scheduling test, [`../runtime_tests/`](../runtime_tests/)) it has no late frames at 30 fps.

**Larger budgets**

- Full MLVC at 540p (184 mJ) and 720p (405 mJ) give the best quality per bit, but run at 15 fps only.
- Settings with a network on the GPU (336–626 mJ) give no better quality than MLVC-S 720p on the Neural Engine at 3–6× its energy. MLVC-S 720p NE–NE is better than MLVC-S 720p GPU–NE at every bitrate.

**Trade-offs**

- **Face PSNR-Y favours B\*** up to about 230 kbps. It is the one metric where the larger network at lower resolution wins on BD-rate (+15.7 % for MLVC-S 540p). Display PSNR-Y and face LPIPS favour the higher resolution.
- **Energy and frame rate.** With the library's schedule (experiment 09), the 30 fps quality–energy front is MLVC-S 540p at every bitrate it covers, and the next 30 fps points are on the GPU (MLVC-S 720p GPU–NE, MLVC 540p GPU–NE), at 8–15× the energy. With the half-period decoder offset, MLVC-S 720p on the Neural Engine also reaches 30 fps and is the next step up.

## The controllers in the same picture

The controllers from E1 and E1b are scored on the 18 Step 8 windows with the same method. B\* uses 77.0 mJ on these windows.

| Policy (AC) | Chip mJ | vs B\*: display | face Y | LPIPS | vs MLVC-S 540p: display | face Y | LPIPS |
|---|---|---|---|---|---|---|---|
| Energy-only (MLVC-S 540p + A1) | 52.3 | −5.1 % | +17.3 % | −16.6 % | −2.3 % | +2.3 % | −0.2 % |
| E1b controller, rule a | 65.6 | −4.2 % | +19.8 % | −21.5 % | −4.1 % | +3.2 % | −6.5 % |
| E1b controller, rule b | 68.7 | −5.6 % | +19.0 % | −21.8 % | −5.8 % | +2.5 % | −6.6 % |
| E1 controller, rule a (720p on GPU) | 120.1 | −0.3 % | +24.1 % | −17.8 % | −0.0 % | +7.2 % | −2.5 % |

![The controllers on the 18 Step 8 windows: quality against bitrate, and BD-rate against B* against chip energy](results/fig_controllers.png)

- **E1b.** With the 720p step on the Neural Engine, the controller uses 15 % less energy than B\* and needs 4–6 % fewer bits on display PSNR-Y and 22 % fewer on face LPIPS.
- **E1.** With the 720p step on the GPU, the controller costs 1.6× B\*'s energy for no gain on display PSNR-Y (corrected 2 Dec 2026: E1's first tables counted the GPU twice and gave 199.9 mJ, 2.6×).
- **Low Power Mode and battery with 540p only.** Both controllers reduce to the energy-only policy (51.9–52.4 mJ).
