# Lab GPU Runs: changing the MLVC network

This folder holds DuplexNVC's **network-level** experiments: small changes to MLVC's neural network, made by fine-tuning MLVC on an NVIDIA GPU in the university lab, then tested on the M4 Pro Mac with the baseline's tools. Every other part of this repository uses MLVC as released; this is the only part that retrains it.

**Status (29 Nov 2026, 6 pm):** the first fine-tune (4-frame training clips) is finished; its Mac tests showed that its models break on long videos. The second fine-tune (16-, 32- and 24-frame clips) has finished its 16-frame group and is training the 32-frame group, with the 24-frame group to follow. **This folder holds the two fine-tunes (parts 1 and 3). The Mac tests (parts 2 and 4) are added with their raw data once the Mac outputs are copied in.**

## Why

The baseline found that MLVC **drifts** when encoder and decoder run on different processors: every pairing decodes, but no two processors decode alike, and the difference grows until the next I-frame (worst frames 21–38 dB). Mixing the GPU and the Neural Engine costs 3–7 % in bitrate, the CPU 7–20 % ([`baseline/11_correctness_drift_experiment`](../baseline/11_correctness_drift_experiment/); first seen in [`04_correctness_experiment`](../baseline/04_correctness_experiment/)). Our codec-level mechanisms work around this without touching the network ([`algorithm_enhancements/`](../algorithm_enhancements/)). These runs ask whether **changing the network itself** removes the cause.

The main change tested is **B1**: MLVC's decoder keeps a memory from frame to frame, updated with tanh and sigmoid functions and **not bounded**. B1 replaces them with `hard_tanh` (memory bounded to ±1) and `hard_sigmoid` (gates), options that already exist in MLVC's code but that the MLVC paper never trained. The idea: piecewise-linear functions are computed the same way on every processor, and a bounded memory cannot carry a growing difference from frame to frame.

A changed network has to be retrained, which needs a CUDA GPU; the Mac has none. So the work is split: the **lab PC** (RTX 3060 Ti, 8 GB, Windows) trains, the **Mac** converts the models to Core ML and measures quality, drift, speed and energy.

## The four parts, in order

| # | Folder | What it is | When | Runtime | Outcome |
|---|---|---|---|---|---|
| 1 | [`01_first_finetune_4frame_clips/`](01_first_finetune_4frame_clips/) | First fine-tune: 8 runs × 200 epochs on **4-frame** training clips at learning rate 1·10⁻⁵ (control, B1, B1 + input gate, I-frame dropout 0.25 / 0.75, a second control), B1 continued to 400 epochs | 19–26 Nov | ≈ 129 GPU-hours (≈ 102 h used, ≈ 27 h set aside), plus 8 h data preparation | All runs finished; training numbers looked fine (B1 −0.06 dB against its control) |
| 2 | Mac tests of the first fine-tune (to be added) | Conversion to Core ML and the baseline's quality and drift tests on the Mac; a diagnosis; long-chain tests in PyTorch | 27–28 Nov | ≈ 1.5 h on the Mac | **Every model with MLVC's unbounded memory breaks on long videos**; B1 stays stable but is well below released MLVC. Cause: the training recipe, not the Mac or the conversion |
| 3 | [`03_second_finetune_long_clips/`](03_second_finetune_long_clips/) | Second fine-tune with the recipe fixed as far as 8 GB allows: **16-, 32- and 24-frame** clips, learning rate 5·10⁻⁶ then 1·10⁻⁶, 20 epochs, and a 64-frame check against released MLVC every 2 epochs | From 28 Nov, 7 pm | 16-frame group 15.3 h (done); 32-frame group ≈ 20.5 h (running, done about Mon 30 Nov, 7 am); 24-frame group ≈ 15.5 h (about Mon 30 Nov, 11 pm) | 16 frames: the control **still breaks** within 2,000 steps; 32 frames: much milder (growth 1.2 against released 0.64, −0.9 dB). **B1 is stable at every length and every epoch** |
| 4 | Mac tests of the second fine-tune, and a backup drift test (to be added) | Quality on VCD and drift of the part-3 models; the epoch-9 checkpoints of part 1 with an I-frame every 32 frames | From 30 Nov | — | — |

## What we have learned so far

1. **Fine-tuning MLVC is cheap to run but easy to get wrong.** One 200-epoch run costs 13 GPU-hours on a consumer GPU; a 20-epoch run with 16-frame clips 5 h. But the training loss on short clips says nothing about how the model behaves over a 64-frame I-frame period, which is what a real call uses.
2. **MLVC's long-chain stability is fragile.** MLVC's own last training stages use 8- to 64-frame clips and end at a learning rate of 5·10⁻⁷. Our first recipe (4-frame clips, 1·10⁻⁵) broke it: on the Mac, the decoder memory of every control grew without limit on long chains, so the bitrate exploded and the quality collapsed, the later the epoch, the earlier in the chain (part 2, to be added). With 16-frame clips and a 10× lower learning rate it still breaks, within the first 2,000 steps, **while the training loss stays flat** (0.145 → 0.143): the training objective does not protect what it cannot see. With 32-frame clips the damage is much smaller (part 3). The longer the training clips, the more of the released behaviour survives.
3. **B1's bounded memory makes MLVC robust to this.** Every B1 model, at every epoch, clip length and learning rate we tried, keeps its memory at ±1 and its bitrate flat along 64 frames, like released MLVC. On 64-frame chains after the 16-frame fine-tune, B1 reaches the same PSNR as the control trained the same way with **72 % fewer bits** (96 against 340 kbps). This is a reportable result on its own: a property of MLVC's design (an unbounded recurrent memory) that matters as soon as anyone fine-tunes it.
4. **B1 has a quality cost against released MLVC that we cannot yet separate from the recipe.** After the 16-frame fine-tune it is 2.3 dB below released MLVC at 22 % fewer bits on the 64-frame check, at one QP (the first fine-tune's B1 was also well below released MLVC on the VCD clips, part 2). Without a stable control trained the same way, we cannot tell how much of this is B1 and how much the fine-tuning.
5. **Whether B1 reduces drift is still open.** It needs a control that is stable over the I-frame period and trained on the same samples; the 32-frame pair of part 3 is the best candidate, measured on the Mac in part 4.

## Models

All checkpoints are model weights only (a PyTorch state dict of MLVC's P-frame model, 18.3 M parameters, about 73 MB), loadable into MLVC's `DMC-6.1sb` / converter model `dmc61sbr_reglu` (B1: with `memory_activation: hard_tanh`, `gate_activation: hard_sigmoid`; `b1gate` also `input_gate: true` after [`patch_input_gate.py`](01_first_finetune_4frame_clips/scripts/patch_input_gate.py)). `<run>_epo<N>.ckpt` is the model after epoch N, counted from 0 (`epo199` = 200 epochs). They are kept in one release of this repository, **[`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models)**; download any file as `https://github.com/ShamsAlani/DuplexNVC/releases/download/lab-gpu-models/<file>`.

| Part | Runs | Epochs on the release | Also |
|---|---|---|---|
| 1, set aside | `v1_control`, `v1_b1` | 9, 24, 49, 99, 149, 199 | `v1_logs_full.zip` |
| 1 | `control`, `b1` | 9, 24, 49, 99, 149, 199; `b1` also 299, 399 | `logs_full.zip` (all part-1 logs) |
| 1 | `b1gate`, `b2p75`, `control_s2` | 9, 24, 49, 99, 149, 199 | |
| 1 | `b2p25` | 9, 24, 49, 99, 199 | |
| 3 | `r2_control`, `r2_b1`, `r2_control_s2` (16-frame clips) | 1, 3, 5, 9, 13, 19 | first published on the lab repository's release `models-20261129-1036` |
| 3 | `r2_control_f32`, `r2_b1_f32`, `r2_control_f24`, `r2_b1_f24` | 1, 3, 5, 9, 13, 19 | added when their training finishes |

## Folder contents

Each part has the same layout as the baseline's experiments, with a README in every folder (parts 2 and 4 follow when their Mac outputs are added):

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
| 3: memory test of the clip lengths | Lab PC | 0.2 h |
| 3: second fine-tune, 16-frame group | Lab PC | 15.3 h |
| 3: second fine-tune, 32- and 24-frame groups | Lab PC | ≈ 36 h (running) |
| **Total lab GPU time** | | **≈ 181 h** when part 3 finishes |
