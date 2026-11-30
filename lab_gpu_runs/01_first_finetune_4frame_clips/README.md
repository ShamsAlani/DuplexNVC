# Part 1: first fine-tune (4-frame training clips)

**What:** MLVC fine-tuned from its released PSNR checkpoint on the lab GPU, eight runs of 200 epochs that each change one thing in the network or the training, plus B1 continued to 400 epochs.
**When:** 19–26 Nov 2026, unattended on the university lab PC.
**Runtime:** ≈ 129 GPU-hours (≈ 94 h of training used, ≈ 27 h set aside, ≈ 8 h data preparation).
**Outcome:** all runs finished without a failure. The training numbers looked good, but on the Mac ([part 2](../02_mac_tests_of_first_finetune/)) every model with MLVC's unbounded memory broke on long videos. This recipe is the reason; part 3 fixes it.

## The runs

Every run starts from MLVC's released checkpoint `mlvc-psnr-v1.ckpt`, uses the same data and settings, and changes **one** thing.

| Run | Name | What changes | What we expected, and why |
|---|---|---|---|
| 1 | `control` | Nothing | The reference. Fine-tuning alone changes a model, so each change is compared with a control trained the same way, not with the released model |
| 2 | `b1` | The decoder memory's functions become piecewise-linear: `hard_tanh` for the memory, `hard_sigmoid` for the gates (options already in MLVC's code) | **Less drift.** Smooth functions are computed slightly differently on the NE, GPU and CPU, and the memory carries those differences from frame to frame; straight-line pieces are computed the same way everywhere, and a bounded memory cannot grow a difference |
| 3 | `b1gate` | B1 plus a **separate input gate** ([`scripts/patch_input_gate.py`](scripts/)) | MLVC's memory update has one knob, `m = f·m + (1 − f)·s`. With an input gate, `m = f·m + i·s` as in a standard LSTM: keeping the old state and adding new information are controlled separately |
| 4 | `b2p25` | I-frame dropout 0.25 instead of 0.5 | How often training starts without an I-frame decides how the P-frame model copes without a key frame: recovery after packet loss, long-term references |
| 5 | `b2p75` | I-frame dropout 0.75 | The other side of the same trade-off |
| 7 | `control_s2` | Control with other random seeds | **Training noise.** A change counts only if its effect is larger than the difference between two identical controls |
| 6 | `b1` continued | B1 trained twice as long (epochs 200–399) | Does B1's small quality cost shrink with more training? |

`v1_control` and `v1_b1` are the first runs of 1 and 2. They replayed the same training samples in every 2-epoch chunk (a bug, explained in [`results/`](results/)), so they are kept for reference only and runs 1 and 2 were trained again (Queue A).

## Setup

| | |
|---|---|
| GPU | NVIDIA GeForce RTX 3060 Ti, 8 GB, driver 560.94 (CUDA 12.6) |
| Computer | University lab PC, Windows, PowerShell 5.1, no administrator rights |
| Code | [microsoft/mlvc](https://github.com/microsoft/mlvc) `main`, downloaded 19 Nov 2026 (commit `f597bf7`) |
| Python / PyTorch | Python 3.12.16, PyTorch 2.10.0+cu128, installed by `uv` 0.13.9 from MLVC's `pyproject.toml` |
| ffmpeg | Portable build N-129130 (19 Nov 2026), installed by the script |
| Starting weights | P-frame model `mlvc-psnr-v1.ckpt`; I-frame model DMCI-6.0 |
| Training data | OpenVidHD part 10 (10,710 videos) with MLVC's own list of 64-frame training sequences: the **5,411** sequences of that list that are in part 10, all extracted |

## Training settings (all runs)

| Setting | Value | Why we chose it | In hindsight |
|---|---|---|---|
| Training patches | 256 × 256 pixels, **4 frames** per sequence, batch 2 | Fits the 8 GB GPU (MLVC was trained on 32 GB GPUs) | **The main cause of the failure.** MLVC's last training stages use 8 to 64 frames; 4-frame clips never show the model a long chain, so nothing in training keeps the memory stable over a 64-frame I-frame period |
| Resolution | Content rescaled to 360p | Our core setting | MLVC's last stage trained at 540p, 384 × 384 patches |
| Learning rate | **1·10⁻⁵**, constant | Close to the end of MLVC's own schedule, we thought | MLVC's schedule ends at 1·10⁻⁶ and 5·10⁻⁷: ours was 10–20× higher, for 200,000 steps |
| Loss | MLVC's rate–distortion loss (`total_rdc_psnr`), cascaded over frames, distortion weights [0.52, 1.33, 0.83] | MLVC's own late-stage settings | — |
| I-frame dropout | 0.5 (runs 4–5: 0.25 / 0.75) | MLVC's value | — |
| Length | 200 epochs of 1,000 steps (2,000 samples) per run; a checkpoint every epoch | About 13 hours per run | More training moved B1 further from released MLVC |
| Memory and speed | Backprop checkpoints on; `torch.compile` and `flat_parameters` off | Compiling is unreliable on Windows, and MLVC's flat parameters require it | — |
| Validation during training | **Off** | The VCD test clips downloaded too slowly in the lab; every model was to be tested on the Mac instead | **Why the failure was found a week late.** Part 3 checks every 2 epochs |
| Scheduling | The runs of a queue take turns, 2 epochs each; every chunk is a new process that resumes from the last checkpoint | All runs of a queue are equally far along, and a crash loses at most one epoch | Worked: 396 of 396 rounds without a failure |
| Random seed | Different for every chunk: `seed = base × 100000 + last epoch of the chunk` | MLVC does not save its random state, so a fixed seed replays the same samples in every chunk (v1). Runs of a queue share the schedule, so they see the same samples and can be compared pair by pair; `control_s2` uses another base | Worked (results, section 3) |

## Problems met while setting up, and their fixes

| Problem | Cause | Fix |
|---|---|---|
| Downloads at 100–300 kB/s (the VCD test clips would have taken 43 h) | One slow connection to the storage server | Large files downloaded over 32 connections; VCD not downloaded in the lab |
| Every training start failed within a second | MLVC's `flat_parameters` requires `torch.compile`, which we turn off | `flat_parameters` off |
| Training failed on a missing frame | Frame extraction had failed, but MLVC builds its dataset list from the CSV, not from the files on disk | Only fully extracted sequences are kept; the pipeline stops if there are none |
| Extraction failed (`WinError 2`) | ffmpeg not installed on the lab PC | Portable ffmpeg installed by the script |
| Extraction failed (ffmpeg "option not found") | Current ffmpeg builds removed `-vsync` | MLVC's call changed to `-fps_mode passthrough` |
| First runs saw only ≈ 4,000 different samples | Fixed seed, a restart every 2 epochs, and MLVC not saving its random state | A seed per chunk; control and B1 trained again |
| A restart wrote its settings to `' 0\ft.yaml'` | A loop variable `$r` overwrote `$R` (PowerShell variables ignore case) | Renamed |

## Timeline and runtime

Lab PC time (+04), from [`raw_data/logs/pipeline.txt`](raw_data/logs/):

| Step | When | Time | Status |
|---|---|---|---|
| First pipeline start | 19 Nov, 8:32–9:22 pm | 0.8 h | Data downloaded and unpacked (kept); every training start failed (`flat_parameters`), fixed |
| Fixing the frame extraction | 20 Nov, 1:09–1:30 pm | 0.35 h | ffmpeg missing, then an option removed from ffmpeg; fixed |
| Frame extraction, 5,411 sequences | 20 Nov, 1:30–9:21 pm | 7.9 h | Done, used by every run |
| First control and B1 runs (`v1_control`, `v1_b1`) | 20 Nov, 9:21 pm – 21 Nov, 11:40 pm | 26.3 h | Set aside: replayed samples |
| Restart with the fix | 22 Nov, 6:02–6:04 pm | 2 min | Script error, fixed |
| **Queue A:** `control`, `b1` | 22 Nov, 6:08 pm – 23 Nov, 8:47 pm | 26.7 h | Done |
| **Queue B+C:** `b1gate`, `b2p25`, `b2p75`, `control_s2` | 23 Nov, 8:47 pm – 26 Nov, 2:08 am | 53.3 h | Done |
| **Run 6:** `b1` to 400 epochs | 26 Nov, 2:08 am – 4:10 pm | 14.0 h | Done |

Total ≈ 129 GPU-hours: ≈ 102 h in the results (the three queues and data preparation), ≈ 27 h set aside (almost all of it the v1 runs). Not counted: the lab visits to set the PC up.

## Results

Full analysis with tables and figures: [`results/README.md`](results/README.md). In short, on 4-frame training clips, at the end of training, against the control trained the same way:

| Question | Answer from training |
|---|---|
| Cost of a fine-tune | **0.23 s per step, 13.2 h per 200-epoch run**; 396 of 396 rounds without a failure |
| Training noise (`control_s2`) | Two identical controls agree within **0.01 dB**; per 20-epoch block they wander by up to ±0.07 dB and ±0.8 % bitrate |
| Replayed-samples fix | Works: the fixed even/odd gap of v1 (0.003 in loss) is gone in every later run |
| B1 | **−0.06 dB at +0.24 % bitrate** after 200 epochs; within the noise from epoch 200 to 400 (Run 6) |
| B1 + input gate | −0.11 dB: no gain over B1 |
| I-frame dropout 0.25 / 0.75 | ±0.7 dB, ∓10.6 % bits: the dropout changes the training task itself, so training cannot judge it |

**What these numbers did not show.** All of them come from 4-frame training clips. On real videos on the Mac (part 2), the controls and the B2 models break after 9–27 frames, and B1, although stable, is 1.66 dB below released MLVC ([`../02_mac_tests_of_first_finetune/`](../02_mac_tests_of_first_finetune/)). Training on 4-frame clips could not show either.

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | `lab.ps1` (the whole lab pipeline as it ran for this part), `patch_input_gate.py` (the input-gate change to MLVC), `analyze_training.py` (tables and figures from the logs) |
| [`raw_data/`](raw_data/) | The complete training logs of all eight runs, the pipeline log, data preparation and patch logs |
| [`results/`](results/) | Tables and figures built from the logs, and the analysis |
