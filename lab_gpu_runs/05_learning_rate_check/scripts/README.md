# Scripts

| Script | Runs on | When | Purpose |
|---|---|---|---|
| [`lab4_final.ps1`](lab4_final.ps1) | Lab PC (Windows, NVIDIA GPU) | 2 Dec, 3:54–4:59 pm | Part 3's pipeline ([`lab3_recipe2.ps1`](../../03_second_finetune_long_clips/scripts/)) plus the command `final`: the two learning-rate runs and their 64-frame checks |
| [`analyze_lr_check.py`](analyze_lr_check.py) | Any computer | Any time | [`../results/`](../results/) from [`../raw_data/logs/`](../raw_data/logs/) and part 3's `r2_control` log |

## `lab4_final.ps1`

Every command of `lab3_recipe2.ps1` works the same (setup, data preparation, the memory test, recipe 2, `status`, `upload`), so it can replace it. What it adds:

- `TrainToLr <run> <epochs> <extra> <seed base> <learning rate>`: like part 3's `TrainTo2`, with a fixed learning rate instead of part 3's schedule (5·10⁻⁶ for epochs 1–10, 1·10⁻⁶ after). The seed is `seed base × 100000 + epochs`, as in part 3, so seed base 7 and 2 epochs give `r2_control`'s first 2-epoch chunk exactly (700002).
- `final`: starts the pipeline in a separate minimized window (keeps the PC awake), writes part 3's 16-frame settings, trains `r2_control_lr0` (learning rate `0.`) and `r2_control_lr5e7` (`5.e-7`) for 2 epochs each, runs part 3's 64-frame check on each `model_epo1.ckpt`, and pushes the logs to the lab repository after each run. A run already trained or checked is skipped, so it can be started again.

```powershell
cd $HOME\Downloads
powershell -ExecutionPolicy Bypass -File .\lab4_final.ps1 final      # about 65 min on an RTX 3060 Ti
Get-Content $HOME\mlvc\logs\pipeline.txt -Tail 4                      # "FINAL TESTS DONE" at the end
```

It needs part 3's setup on the PC (MLVC's code, the training data in `mlvc\data\OpenVidHD\sub64`, the pretrained models): see [`../../REPRODUCE.md`](../../REPRODUCE.md). The upload to GitHub needs the token file described there; without it the runs still complete.

## `analyze_lr_check.py`

```bash
python3 analyze_lr_check.py
```

Python 3.9+ (matplotlib for the figure). Reads the 64-frame check results after 2 epochs from `chain.txt`, and the training lines (one every 100 steps) of the two runs and of part 3's `r2_control` for its first 2 epochs. Writes `lr_check.csv` (the check, against released MLVC, and the training loss of the 2nd epoch), `training_loss.csv` (mean loss, bits per pixel and PSNR on the training clips per run and epoch) `lr_check.png` and `training_loss.png` (the training numbers every 100 steps).
