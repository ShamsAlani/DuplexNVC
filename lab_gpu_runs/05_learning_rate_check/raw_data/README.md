# Raw data

Written by the lab PC on 2 Dec 2026 and pushed to the lab repository by [`../scripts/lab4_final.ps1`](../scripts/); copied here without changes (training logs compressed with gzip).

| File | What it records |
|---|---|
| `logs/r2_control_lr0.txt.gz` | MLVC's training log of the learning-rate-0 run: the full configuration (`learning_rate: 0.0`, `seed: 700002`, `n_frames: 16`, `memory_activation: identity`), then one line every 100 steps (loss, bits per pixel, MSE, PSNR on the training clips, learning rate), 2 epochs. PowerShell's warnings about the logger (`NativeCommandError` around `uv run`) are harmless and appear in every lab log |
| `logs/r2_control_lr5e7.txt.gz` | The same for learning rate 5·10⁻⁷ (the log prints it rounded as `lr: 0.000000`) |
| [`logs/chain.txt`](logs/chain.txt) | Every 64-frame check run on the lab PC, parts 3 and 5: released MLVC first, then one line per run and epoch. This part's lines are the last two, `r2_control_lr0 e2` and `r2_control_lr5e7 e2`; part 3's `r2_control e2` is the comparison |
| [`logs/pipeline_final_tests.txt`](logs/pipeline_final_tests.txt) | Start, end of each run and end of the pipeline, with times |
| [`updated.txt`](updated.txt) | The lab PC's last status line, pushed with the logs: time, step (`final tests done`) and free disk space (192 GB) |

Part 3's `r2_control` log, used for the comparison, is in [`../../03_second_finetune_long_clips/raw_data/logs/`](../../03_second_finetune_long_clips/raw_data/logs/).
