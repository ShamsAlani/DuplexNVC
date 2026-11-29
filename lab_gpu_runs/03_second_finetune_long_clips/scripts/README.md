# Scripts

| Script | Runs on | When | Purpose |
|---|---|---|---|
| [`lab3_recipe2.ps1`](lab3_recipe2.ps1) | Lab PC (Windows, PowerShell) | Started 28 Nov, 7:14 pm | The part-1 pipeline ([`../../01_first_finetune_4frame_clips/scripts/lab.ps1`](../../01_first_finetune_4frame_clips/scripts/)) with every old command kept, plus the second fine-tune (`recipe2`) |
| [`chain_check.py`](chain_check.py) | Lab PC (written out and called by `lab3_recipe2.ps1`) | After every 2 epochs of every run | The 64-frame check against released MLVC |
| [`analyze_recipe2.py`](analyze_recipe2.py) | Any computer | Any time | Tables and figure in [`../results/`](../results/) from the logs in [`../raw_data/logs/`](../raw_data/logs/) |

## `lab3_recipe2.ps1`

```powershell
powershell -ExecutionPolicy Bypass -File .\lab3_recipe2.ps1 recipe2     # starts in a minimized window; lock the PC (Win+L), do not log out
powershell -ExecutionPolicy Bypass -File .\lab3_recipe2.ps1 status      # GPU, disk, last line of every run's log, the last 8 checks
powershell -ExecutionPolicy Bypass -File .\lab3_recipe2.ps1 upload2     # upload the 16-frame group again by hand (done automatically)
```

It needs the part-1 setup (MLVC, its environment, the prepared data, the released checkpoint and DMCI-6.0, a GitHub token); see [`../../REPRODUCE.md`](../../REPRODUCE.md). What `recipe2` does, in order, every step skipped if already done (so running it again after an interruption continues):

1. Keeps the PC awake while its window is open; pushes a start message to GitHub.
2. Writes `chain_check.py` next to MLVC and runs it once on released MLVC (cached in `logs\chain_released.json`; the reference line in `logs\chain.txt`).
3. Writes the settings file `ft2.yaml`: part 1's `ft.yaml` with `train.dataset.n_frames` set to the group's clip length and `train.dataset.desired_length: 1000`.
4. Trains the groups in order, each run 2 epochs at a time, taking turns within a group: 16 frames (`r2_control`, `r2_b1`), then `r2_control_s2`, then 32 frames (`r2_control_f32`, `r2_b1_f32`), then 24 frames (`r2_control_f24`, `r2_b1_f24`). Each 2-epoch chunk is one call of MLVC's `train_video.py` with `--overrides "{train.n_epoch: E, train.dataset.batch_size: 1, train.learning_rate: L, seed: S, <B1 settings>}"`, where `L` = 5·10⁻⁶ for chunks ending at epoch 10 or earlier, 1·10⁻⁶ after, and `S` = base × 100000 + E (base 7; 8 for `r2_control_s2`). MLVC resumes from the last checkpoint (`train.restart: true`) and sets the learning rate from the configuration at every epoch start.
5. After each chunk of each run, the 64-frame check on that run's latest checkpoint; after each round, a line in `logs\pipeline.txt` and a push of the logs to GitHub.
6. When a group finishes, uploads checkpoints of epochs 2, 4, 6, 10, 14 and 20 (`model_epo1, 3, 5, 9, 13, 19`) and the complete logs as a GitHub release of the lab repository.

The memory test (`MemTest`, used once on 28 Nov) trains 200 steps at 32, 24, 16 and 8 frames (learning rate 10⁻⁹, a separate folder) and reads the time per step from MLVC's log; its results chose the clip lengths, which are now fixed in the script.

## `chain_check.py`

```
python chain_check.py <data folder with description.json> <released checkpoint> <log file> <label> <checkpoint> <plain|b1>
```

Run from MLVC's `video` folder in MLVC's environment. Builds the P-frame model with MLVC's own model factory from `configs/train_video-mlvc.yaml` (B1: `memory_activation: hard_tanh`, `gate_activation: hard_sigmoid`), loads the checkpoint strictly, and codes 64 frames of 4 training sequences (scaled to 640 × 360 with OpenCV's area filter, converted to YCbCr with MLVC's BT.709 conversion) at q_index 46, each frame predicted from the previous one, the first from a grey frame. Writes one line to the log:

```
r2_b1 e20       PSNR-Y 36.04 dB (-2.28 vs released), 96 kbps (-22 %), growth 0.62 (released 0.64), max|mem| 1.0  stable
```

`growth` = mean kbps of frames 32–63 / frames 1–31; `max|mem|` = the largest absolute value of the memory over the chain; `UNSTABLE` if growth > 1.5 × released MLVC's. Released MLVC's numbers are computed once and cached (`chain_released.json`). Tested before use on a CPU with MLVC's current code.

## `analyze_recipe2.py`

```bash
python3 analyze_recipe2.py
```

Python 3.9+, matplotlib for the figure. Reads the logs (plain or `.gz`) and writes the four CSV files and the figure described in [`../results/README.md`](../results/README.md). Runs that have not started yet are skipped, so it can be rerun as the training continues.
