# Lab GPU Runs: changing the MLVC network

This folder holds DuplexNVC's **network-level** experiments: small changes to MLVC's neural network, made by fine-tuning MLVC on an NVIDIA GPU in the university lab, then tested on the M4 Pro Mac with the baseline's tools. Every other part of this repository uses MLVC as released; this is the only part that retrains it.

**Status (30 Nov 2026, 7:30 pm):** the first fine-tune (4-frame training clips) and its Mac tests are done: its models break on long videos. The second fine-tune (16-, 24- and 32-frame clips) has finished its 16- and 32-frame groups; the 24-frame group finishes tonight. The Mac tests of the second fine-tune come next.

## Why

The baseline found that MLVC **drifts** when encoder and decoder run on different processors: every pairing decodes, but no two processors decode alike, and the difference grows until the next I-frame (worst frames 21–38 dB). Mixing the GPU and the Neural Engine costs 3–7 % in bitrate, the CPU 7–20 % ([`baseline/11_correctness_drift_experiment`](../baseline/11_correctness_drift_experiment/); first seen in [`04_correctness_experiment`](../baseline/04_correctness_experiment/)). Our codec-level mechanisms work around this without touching the network ([`algorithm_enhancements/`](../algorithm_enhancements/)). These runs ask whether **changing the network itself** removes the cause.

The main change tested is **B1**: MLVC's P-frame model keeps a memory from frame to frame, updated as `m = f·m + (1 − f)·s` with sigmoid gates `f` and a new state `s` that is **not bounded** (`memory_activation: identity` in released MLVC). B1 uses `hard_tanh` for the state (memory bounded to ±1) and `hard_sigmoid` for the gates, options that already exist in MLVC's code but that the MLVC paper never trained. The idea: piecewise-linear functions are computed the same way on every processor, and a bounded memory cannot carry a growing difference from frame to frame.

A changed network has to be retrained, which needs a CUDA GPU; the Mac has none. So the work is split: the **lab PC** (RTX 3060 Ti, 8 GB, Windows) trains, the **Mac** converts the models to Core ML and measures quality, drift, speed and energy.

## The four parts, in order

| # | Folder | What it is | When | Runtime | Outcome |
|---|---|---|---|---|---|
| 1 | [`01_first_finetune_4frame_clips/`](01_first_finetune_4frame_clips/) | First fine-tune: 8 runs × 200 epochs on **4-frame** training clips at learning rate 1·10⁻⁵ (control, B1, B1 + input gate, I-frame dropout 0.25 / 0.75, a second control), B1 continued to 400 epochs | 19–26 Nov | ≈ 129 GPU-hours (≈ 102 h used, ≈ 27 h set aside), plus 8 h data preparation | All runs finished; training numbers looked fine (B1 −0.06 dB against its control) |
| 2 | [`02_mac_tests_of_first_finetune/`](02_mac_tests_of_first_finetune/) | Conversion to Core ML and the baseline's quality and drift tests on the Mac; a diagnosis; long-chain tests in PyTorch | 27–28 Nov | ≈ 1.5 h on the Mac | **Every model with MLVC's unbounded memory breaks on long videos** (bitrate up to 9× released MLVC's). B1 stays stable but is 1.66 dB below released MLVC (BD-PSNR on VCD) and drifts more. Cause: the training recipe, not the Mac or the conversion |
| 3 | [`03_second_finetune_long_clips/`](03_second_finetune_long_clips/) | Second fine-tune with the recipe fixed as far as 8 GB allows: **16-, 32- and 24-frame** clips, learning rate 5·10⁻⁶ then 1·10⁻⁶, 20 epochs, and a 64-frame check against released MLVC every 2 epochs | 28 Nov, 7 pm – 30 Nov, about 10:40 pm | 16-frame group 15.3 h; 32-frame group 20.5 h; 24-frame group ≈ 15.4 h | The control **still breaks**, less the longer the clips (+175 % / +49 % / +18 % bitrate on 64 frames at 16 / 24 / 32 frames). **B1 is stable at every length and every epoch**, and at 32 frames level with the control at 5 % fewer bits |
| 4 | Mac tests of the second fine-tune (to be added) | Quality on VCD and drift of the part-3 models, above all the 32-frame pair; a backup drift test with the epoch-9 checkpoints of part 1 and an I-frame every 32 frames is prepared | Next | — | — |

## What we have learned so far

1. **Fine-tuning MLVC is cheap to run but easy to get wrong.** One 200-epoch run costs 13 GPU-hours on a consumer GPU; a 20-epoch run with 16-frame clips 5 h. But the training loss on short clips says nothing about how the model behaves over a 64-frame I-frame period, which is what a real call uses.
2. **MLVC's long-chain stability is fragile.** MLVC's own last training stages use 8- to 64-frame clips and end at a learning rate of 5·10⁻⁷. Our first recipe (4-frame clips, 1·10⁻⁵) broke it: on the Mac, the memory of every control grew without limit on long chains, so the bitrate exploded (2,357 kbps against released MLVC's 262 kbps at QP 26) and the quality collapsed, the later the epoch, the earlier in the chain (part 2). With 16-frame clips and a 10× lower learning rate it still breaks, within the first 2,000 steps, **while the training loss stays flat** (0.145 → 0.143): the training objective does not protect what it cannot see. **The longer the training clips, the more of the released behaviour survives:** on 64-frame chains the control is +175 %, +49 % and +18 % above released MLVC's bitrate after 16-, 24- and 32-frame clips (part 3). Our 8 GB GPU fits at most 32; MLVC's last stage used 64.
3. **B1's bounded memory makes MLVC robust to this.** Every B1 model, at every epoch, clip length and learning rate we tried, keeps its memory at ±1 and its bitrate flat along 64 frames, like released MLVC. On 64-frame chains B1 reaches the control's quality with **72 %, 30 % and 5 % fewer bits** after 16-, 24- and 32-frame clips: its advantage is stability, so it shrinks as the control becomes stable. It costs nothing in speed on the NE or the GPU (part 2). This is a reportable result on its own: a property of MLVC's design (an unbounded recurrent memory) that matters as soon as anyone fine-tunes it.
4. **Fine-tuning costs quality against released MLVC, B1 or not.** After the 4-frame fine-tune B1 was 1.66 dB below released MLVC on VCD (BD-PSNR), 2.56 dB after twice the training. After the 32-frame fine-tune B1 and the control are both about 0.95 dB below released MLVC on the 64-frame check. So most of B1's quality cost comes from fine-tuning on our 8 GB GPU, not from B1.
5. **The input gate is not worth pursuing:** 4.4 dB below released MLVC on VCD, and on the NE 1.8 dB worse than on the GPU with a decode that is not repeatable, because `f + i` can exceed 1 and the memory is no longer bounded (part 2).
6. **Whether B1 reduces drift is still open.** In part 2, B1 drifted about 10 dB more than released MLVC (worst at high quality), but no control could be measured, so B1 and the fine-tuning cannot be separated. The 32-frame pair of part 3, both within about 1 dB of released MLVC and trained on the same samples, is the comparison to make on the Mac (part 4).

## Models

All checkpoints are model weights only (a PyTorch state dict of MLVC's P-frame model, 18.3 M parameters, about 73 MB), loadable into MLVC's `DMC-6.1sb` / converter model `dmc61sbr_reglu` (B1: with `memory_activation: hard_tanh`, `gate_activation: hard_sigmoid`; `b1gate` also `input_gate: true` after [`patch_input_gate.py`](01_first_finetune_4frame_clips/scripts/patch_input_gate.py)). `<run>_epo<N>.ckpt` is the model after epoch N, counted from 0 (`epo199` = 200 epochs). They are kept in one release of this repository, **[`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models)**; download any file as `https://github.com/ShamsAlani/DuplexNVC/releases/download/lab-gpu-models/<file>`.

| Part | Runs | Epochs on the release | Also |
|---|---|---|---|
| 1, set aside | `v1_control`, `v1_b1` | 9, 24, 49, 99, 149, 199 | `v1_logs_full.zip` |
| 1 | `control`, `b1` | 9, 24, 49, 99, 149, 199; `b1` also 299, 399 | `logs_full.zip` (all part-1 logs) |
| 1 | `b1gate`, `b2p75`, `control_s2` | 9, 24, 49, 99, 149, 199 | |
| 1 | `b2p25` | 9, 24, 49, 99, 199 | |
| 3 | `r2_control`, `r2_b1`, `r2_control_s2` (16-frame clips) | 1, 3, 5, 9, 13, 19 | first published on the lab repository's release `models-20261129-1036` |
| 3 | `r2_control_f32`, `r2_b1_f32` (32-frame clips) | 1, 3, 5, 9, 13, 19 | first published on the lab repository's release `models-20261130-0710` |
| 3 | `r2_control_f24`, `r2_b1_f24` (24-frame clips) | 1, 3, 5, 9, 13, 19 | added when their training finishes |

## Folder contents

Each part has the same layout as the baseline's experiments, with a README in every folder (part 4 follows with its Mac tests):

| Folder | Holds |
|---|---|
| `scripts/` | Every script that produced the data or the results, with what it does, why, when and how to run it |
| `raw_data/` | What the lab PC or the Mac recorded, unedited (training logs compressed with gzip) |
| `results/` | Tables and figures built from the raw data by the scripts, and the analysis |

[`REPRODUCE.md`](REPRODUCE.md) says how to rerun everything and rebuild every table and figure.

## Total runtime

| Part | Machine | Time |
|---|---|---|
| Data preparation (once): download 50 GB, extract 5,411 training sequences | Lab PC | 8.3 h |
| 1: first fine-tune, used (Queue A, Queue B+C, Run 6) | Lab PC | 94.0 h |
| 1: first fine-tune, set aside (v1 runs, a failed first start, restarts) | Lab PC | 27.5 h |
| 2: Mac tests of the first fine-tune (conversions, sanity checks, quality and drift, diagnosis) | Mac | ≈ 1.5 h |
| 3: memory test of the clip lengths | Lab PC | 0.2 h |
| 3: second fine-tune, 16-frame group | Lab PC | 15.3 h |
| 3: second fine-tune, 32-frame group | Lab PC | 20.5 h |
| 3: second fine-tune, 24-frame group | Lab PC | ≈ 15.4 h (finishing) |
| **Total lab GPU time** | | **≈ 181 h** |
