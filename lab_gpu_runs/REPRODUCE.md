# Reproducing the Lab GPU Runs

Two parts: **training** on a Windows PC with an NVIDIA GPU (any CUDA GPU with 8 GB or more), and **rebuilding the tables and figure** from the logs on any computer.

## 1. Rebuild the results from the logs (any computer)

```bash
cd lab_gpu_runs/01_first_finetune_4frame_clips/scripts
python3 analyze_training.py                 # reads ../raw_data/logs, writes ../results
cd ../../03_second_finetune_long_clips/scripts
python3 analyze_recipe2.py                  # 64-frame checks, training tables, cost, figure
python3 analyze_training.py /path/to/logs   # or another log folder, e.g. the full logs from the release
cd ../../04_mac_tests_of_second_finetune/scripts
python3 analyze_part4.py                    # Mac tests of the second fine-tune: quality, drift, decision, figures
cd ../../05_learning_rate_check/scripts
python3 analyze_lr_check.py                 # learning-rate check: 64-frame checks and training loss
```

Part 2's tables are rebuilt by its own scripts (section 3). Needs Python 3.9+ and matplotlib (part 4 also numpy and scipy; `pip install matplotlib numpy scipy`); without matplotlib only the CSV files are written.

## 2. Train (Windows PC with an NVIDIA GPU)

No administrator rights are needed. About 150 GB of free disk; the first setup takes about 15 minutes plus about 8 hours of data preparation, then about 13 hours per run.

### One-time setup

1. Copy `01_first_finetune_4frame_clips/scripts/lab.ps1` (or, for the second fine-tune, `03_second_finetune_long_clips/scripts/lab3_recipe2.ps1`, which contains every command of `lab.ps1`) to the PC (e.g. into Downloads) and open PowerShell there:
   ```powershell
   cd $HOME\Downloads
   powershell -ExecutionPolicy Bypass -File .\lab.ps1 setup
   ```
   Expected: `torch 2.10.0+cu128 cuda True <your GPU>` and `SETUP DONE`.
2. Download the DMCI-6.0 I-frame model (`cvpr2025_image.pth.tar`, from the DCVC release on OneDrive linked in [microsoft/DCVC](https://github.com/microsoft/DCVC)), rename it and move it into place:
   ```powershell
   Move-Item $HOME\Downloads\cvpr2025_image.pth.tar $HOME\mlvc\job-outputs\pretrained\DMCI-6.0.pth.tar
   ```
3. Install ffmpeg (portable) and check it:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\lab.ps1 ffmpeg      # prints "ffmpeg version ..."
   ```
4. Optional, for progress on GitHub: create a fine-grained token with *Contents: read and write* on one repository, then
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\lab.ps1 github <owner>/<repo> "Your Name" your@email
   ```
   If pasting into the hidden prompt fails, write the token directly: `Set-Content $HOME\.gh\token "<token>"`.

### Run everything

```powershell
powershell -ExecutionPolicy Bypass -File .\lab.ps1 weekend
```

This opens a minimized window that runs the whole pipeline. **Do not close it, and lock the PC (Win+L) instead of logging out**; logging out stops it. Avoid clicking inside a PowerShell window while it runs: Windows pauses a console in selection mode ("Select" in the title; press Esc).

The pipeline, in order:

1. Downloads OpenVidHD part 10 (50 GB) from Hugging Face over 32 connections and unzips it.
2. Keeps the 5,411 sequences of MLVC's `openvidhd_60k64_frame_sequences.csv` that are in part 10 and extracts their frames with MLVC's `extract_frame_sequences.py` (about 8 hours), then keeps only fully extracted sequences.
3. Moves the first runs, if present, to `v1_control` and `v1_b1`. Queue A: `control` and `b1`, 200 epochs each, taking turns 2 epochs at a time, with a new seed every chunk.
4. Queue B+C: `b1gate`, `b2p25`, `b2p75`, `control_s2`, the same way.
5. Run 6: `b1` continued to 400 epochs.

Every step resumes where it stopped: run `weekend` again after a crash or restart. Each run's settings are in `Write-FtYaml` (shared) and `$PHASES` (per run) in `lab.ps1`; the seed of each 2-epoch chunk is `base × 100000 + last epoch of the chunk`.

Check progress with
```powershell
powershell -ExecutionPolicy Bypass -File .\lab.ps1 status
Get-Content $HOME\mlvc\logs\pipeline.txt -Tail 5
```

### Outputs

| Where | What |
|---|---|
| `$HOME\mlvc\job-outputs\checkpoints\<run>\model_epo<N>.ckpt` | Model weights after epoch N (0-based: `model_epo199.ckpt` is the 200th epoch) |
| `$HOME\mlvc\job-outputs\checkpoints\<run>\optimizer_epo<N>.ckpt` | Optimizer state, used to resume |
| `$HOME\mlvc\logs\<run>.txt` | Training log of each run: loss, bpp, PSNR and time every 100 steps |
| `$HOME\mlvc\logs\pipeline.txt`, `prep.txt`, `patch.txt` | Pipeline steps, data preparation, source patches |

To publish selected checkpoints and the full logs as a GitHub release: `powershell -ExecutionPolicy Bypass -File .\lab.ps1 upload`.

### Running a single run by hand

From `$HOME\mlvc\code\video`, with the same settings file the pipeline writes (`$HOME\mlvc\ft.yaml`):

```powershell
uv run --no-sync train_video.py --config configs/train_video-mlvc.yaml `
  --data_mount $HOME\mlvc --checkpoints_mount $HOME\mlvc\job-outputs --save_dir checkpoints/b1 `
  --overrides_file $HOME\mlvc\ft.yaml `
  --overrides "{train.n_epoch: 2, train.dataset.batch_size: 2, model.p_frame.memory_activation: hard_tanh, model.p_frame.gate_activation: hard_sigmoid, seed: 2}"
```

For each following chunk, increase `train.n_epoch` by 2 and set `seed` to `base × 100000 + train.n_epoch` (base 0; 2 for `control_s2`), as the pipeline does. A fixed seed would replay the same samples in every chunk.

### Second fine-tune (part 3)

After the one-time setup and the data preparation of the first fine-tune (the `weekend` command does both; the data is reused):

```powershell
powershell -ExecutionPolicy Bypass -File .\lab3_recipe2.ps1 recipe2
```

It trains the 16-, 32- and 24-frame groups with the 64-frame check after every 2 epochs and uploads each group when it finishes; details in [`03_second_finetune_long_clips/scripts/README.md`](03_second_finetune_long_clips/scripts/README.md). Follow it with `lab3_recipe2.ps1 status` or `Get-Content $HOME\mlvc\logs\chain.txt`.

### Learning-rate check (part 5)

After part 3's setup, with [`05_learning_rate_check/scripts/lab4_final.ps1`](05_learning_rate_check/scripts/) (it contains every command of `lab3_recipe2.ps1`):

```powershell
powershell -ExecutionPolicy Bypass -File .\lab4_final.ps1 final      # about 65 min: 2 runs x 2 epochs, 64-frame checks
```

The results are the last lines of `$HOME\mlvc\logs\chain.txt`; details in [`05_learning_rate_check/scripts/README.md`](05_learning_rate_check/scripts/README.md).

## 3. Test the models (Mac)

Needs the baseline's Mac setup ([`../baseline/REPRODUCE.md`](../baseline/REPRODUCE.md)): MLVC's tools (`mlvc-tools`, with `uv`), the libmlvc command-line tool, the VCD clips and experiment 11's results and inputs. Checkpoints come from this repository's release [`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models).

**Mac tests of the first fine-tune** ([`02_mac_tests_of_first_finetune/`](02_mac_tests_of_first_finetune/)): put `tierb_runs.sh`, `tierb_runner.py`, `tierb_tables.py`, `diag_tierb.sh` and part 1's `patch_input_gate.py` into `~/Downloads/d/tb/`, then

```bash
cd ~/Downloads/d/tb && TB_MODELS="control control_s2 b1 b1_e399 b1gate b2p25 b2p75" TB_UNITS="npu gpu" ./tierb_runs.sh    # about 1.5 h
./diag_tierb.sh                                                                                                         # about 1 min
```

Then, on any computer, rebuild the tables and figures from the raw outputs:

```bash
cd lab_gpu_runs/02_mac_tests_of_first_finetune/scripts
python3 build_tables.py && python3 make_figures.py
```

The long-chain test runs anywhere with PyTorch and MLVC's code:

```bash
python3 chain_stability.py ~/mlvc/code/video ./ckpt v.nv12 64 46 control_epo9,control_s2_epo9,b1_epo9 7
```

**Mac tests of the second fine-tune** ([`04_mac_tests_of_second_finetune/`](04_mac_tests_of_second_finetune/)): needs part 2's converter entry `dmc61sbr_reglu_b1` (run part 2 first, or add the entry as `tierb_runs.sh` does) and experiment 11's scripts in `~/Downloads/d/5/`. Put `p4_runs.sh`, `p4_runner.py` and `p4_tables.py` into `~/Downloads/d/p4/`, then

```bash
bash ~/Downloads/d/p4/p4_runs.sh        # about 3.5 h: downloads, converts and tests the 5 models; resumable
```

Then, on any computer, rebuild the tables and figures from the raw outputs:

```bash
cd lab_gpu_runs/04_mac_tests_of_second_finetune/scripts
python3 analyze_part4.py
```
