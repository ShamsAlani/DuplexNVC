# Results

Built from [`../raw_data/mac/`](../raw_data/mac/) by [`../scripts/analyze_part4.py`](../scripts/). The analysis is in [`../README.md`](../README.md). Released MLVC's numbers come from baseline experiment 11 (`mlvc_360p`, same clips, QPs, structures and Mac).

| File | What it holds | Columns |
|---|---|---|
| [`summary.txt`](summary.txt) | Everything below as text, with the decision | — |
| [`sanity.csv`](sanity.csv) | The 30-frame sanity check | `model`, `frames`, `psnr_y_db`, `kbps`, `kbps_vs_released`, `result` |
| [`quality.csv`](quality.csv) | NE → NE quality per model and structure, mean of 20 clips per QP | `structure`, `model`, `clips`, `kbps_qp<Q>`, `psnr_qp<Q>`, BD-rate (%) and BD-PSNR (dB) against released MLVC with the same structure (`*_vs_released`), against the control (`*_vs_control`, B1 models) and, for `i32`, against released MLVC with an I-frame every 64 (`*_vs_released_iframe64`) |
| [`drift.csv`](drift.csv) | Drift per model, structure and pair | `structure`, `model`, `pair`, `jobs`, `decode_failures`, `drift_mean_db` (mean of the jobs' `drift_db`), `drift_worst_frame_db` |
| [`drift_by_qp.csv`](drift_by_qp.csv) | The same per QP | `structure`, `model`, `pair`, `qp`, `clips`, `drift_mean_db` |
| [`drift_along_chain.csv`](drift_along_chain.csv) | Drift per frame position after the I-frame, mean of the per-frame dB over 20 clips × 4 QPs | `structure`, `model`, `pair`, `position_after_iframe`, `drift_mean_db` |
| [`decision.csv`](decision.csv) | The criterion fixed beforehand, per B1 model, structure and pair | `drift_gain_db` (B1 − control), `noise_db` (\|`r2_control_s2` − `r2_control`\|), `drift_verdict`, `bdpsnr_vs_control_db`, `cost` (OK if > −0.2 dB), `helps` |
| [`rd_curves.png`](rd_curves.png) | NE → NE rate–distortion curves, both structures | — |
| [`drift.png`](drift.png) | Mean drift per model and pair, both structures | — |
| [`drift_by_qp.png`](drift_by_qp.png) | Drift against QP per model (mean of both pairs), both structures | — |
| [`drift_along_chain.png`](drift_along_chain.png) | Drift against the frame position after the I-frame, NE → GPU; released MLVC as range means from experiment 11 | — |

Two drift measures are used and give different numbers for the same runs: `drift.csv` averages each job's `drift_db` (the dB of the mean squared difference over the clip, so it is dominated by the worst frames), `drift_along_chain.csv` averages per-frame dB values (as experiment 11's position table). Compare models only within one measure.
