# Raw data

Everything here was recorded on the lab PC by [`../scripts/lab3_recipe2.ps1`](../scripts/) and MLVC's training script, and pushed to the lab repository during the runs. Nothing is edited by hand; training logs are compressed with gzip.

| File | What it records |
|---|---|
| [`logs/chain.txt`](logs/chain.txt) | Every 64-frame check: first released MLVC (the reference), then one line per run after every 2 epochs (format in [`../scripts/README.md`](../scripts/README.md)). Part 5's two checks were appended to the same file on the lab PC ([`../../05_learning_rate_check/raw_data/`](../../05_learning_rate_check/raw_data/)) |
| [`logs/chain_err.txt`](logs/chain_err.txt) | Everything `chain_check.py` printed on the console, kept in case a check failed. It holds the same 72 result lines as `chain.txt` (parts 3 and 5, without the released line, which was cached) and **no errors**: every check ran |
| [`logs/r2_control.txt.gz`](logs/), `r2_b1`, `r2_control_s2` | Complete training logs of the 16-frame group, epochs 0–19 |
| `logs/r2_control_f32.txt.gz`, `r2_b1_f32` | Complete training logs of the 32-frame group, epochs 0–19 |
| `logs/r2_control_f24.txt.gz`, `r2_b1_f24` | Complete training logs of the 24-frame group, epochs 0–19 |
| `logs/memtest_32.txt.gz`, `memtest_24`, `memtest_16` | The 200-step memory tests of 28 Nov |
| [`logs/pipeline_recipe2.txt`](logs/pipeline_recipe2.txt) | The pipeline log from the start of part 3: memory test, every finished round with its time, uploads |
| [`logs/upload_r2_f32.txt`](logs/upload_r2_f32.txt), [`logs/upload_r2_f24.txt`](logs/upload_r2_f24.txt) | The uploads of the 32-frame group (release `models-20261130-0710`) and the 24-frame group (`models-20261130-2238`) to the lab repository. The 16-frame group went to `models-20261129-1036` (its upload log was overwritten by the next one; the upload is recorded in `pipeline_recipe2.txt`). Every file is now also on this repository's release `lab-gpu-models` |
| [`nvidia-smi.txt`](nvidia-smi.txt) | A GPU snapshot (RTX 3060 Ti, driver 560.94, CUDA 12.6) taken between two chunks |

## Training logs

The same format as part 1 ([`../../01_first_finetune_4frame_clips/raw_data/logs/README.md`](../../01_first_finetune_4frame_clips/raw_data/logs/README.md)): a block of setup lines at the start of every 2-epoch chunk (the full configuration, so `n_frames`, `batch_size`, `learning_rate` and `seed` of every chunk can be checked), then one line every 100 steps with loss, bitrate (`bpp_y` + `bpp_z`) and PSNR on the training clips, the learning rate and the time for those 100 steps. Here an epoch is 1,000 steps of 1 sample.

## `pipeline_recipe2.txt`

| Line | Meaning |
|---|---|
| `recipe 2 start <time>` | The pipeline was started. The first start (6:59 pm) still had an automatic choice of clip length; it was stopped after the memory test and restarted at 7:14 pm with all three lengths |
| `memtest: N frames fit, S s per step, about H h for the 3 runs` | Result of the memory test for one clip length |
| `R2 <N>f <group>: ...` | A group starts, with its settings |
| `R2 <N>f <group> at epoch E <time>` | Every run of the group finished epoch E (counting from 1), its 64-frame checks included |
| `upload <runs>: done: <release URL>` | The group's checkpoints and logs were uploaded |

All times are the lab PC's local time (UTC+4).
