# Results

Built from the logs in [`../raw_data/logs/`](../raw_data/logs/) by [`../scripts/analyze_recipe2.py`](../scripts/) (`python3 analyze_recipe2.py`). The analysis is in [`../README.md`](../README.md). State: final (all seven runs complete, 30 Nov, 10:41 pm).

| File | What it holds | Columns |
|---|---|---|
| [`chain_checks.csv`](chain_checks.csv) | Every 64-frame check against released MLVC | `run`, `clip_frames`, `epochs` (trained so far), `psnr_db`, `psnr_vs_released_db`, `kbps`, `kbps_vs_released_pct`, `growth` (kbps of frames 32–63 / frames 1–31), `growth_vs_released`, `max_abs_memory`, `verdict` (`UNSTABLE` if growth > 1.5 × released MLVC's) |
| [`training_per_epoch.csv`](training_per_epoch.csv) | Every complete epoch of every run, on the training clips | `run`, `clip_frames`, `epoch` (from 0), `loss`, `bpp`, `psnr_db`, `s_per_100_steps` (each the mean of the epoch's 10 log lines) |
| [`training_pairs.csv`](training_pairs.csv) | B1 against the control of its group (same samples) and the two 16-frame controls against each other (different samples), per 2 epochs | `run`, `compared_with`, `same_samples`, `epochs`, `loss_minus`, `psnr_minus_db`, `bpp_vs_pct` |
| [`cost.csv`](cost.csv) | Seconds per step, minutes per epoch and hours per 20-epoch run, per clip length, from the memory test and from training | `clip_frames`, `source`, `seconds_per_step`, `minutes_per_epoch_wall`, `hours_per_20_epoch_run`, `note` |
| [`chain_checks.png`](chain_checks.png) | Growth, PSNR-Y and kbps of every check against the epochs trained, released MLVC as a black line | — |
| [`training_vs_chain.png`](training_vs_chain.png) | Training loss and PSNR on the training clips per epoch, next to the 64-frame growth, for every run: the training numbers stay flat (controls) or recover smoothly (B1) while the controls' growth stays far above released MLVC's | — |

## Cost

| Clip length | Seconds per step (training) | Minutes per epoch (wall, with restarts and checks) | 20-epoch run |
|---|---|---|---|
| 16 frames | 0.89 | 15.3 | **5.1 h** |
| 24 frames | 1.36 | 23.1 | **7.7 h** |
| 32 frames | 1.82 | 30.8 | **10.3 h** |

The time per step grows in proportion to the number of frames per clip: about 18 frames per second of GPU time at every length. Each 64-frame check adds about 1 minute. The memory test's short runs (200 steps) are 5–30 % off these figures because they include the start-up of the first steps.
