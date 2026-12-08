# Lab GPU Runs: changing the MLVC network

This folder holds DuplexNVC's **network-level** experiments: small changes to MLVC's neural network, made by fine-tuning MLVC on an NVIDIA GPU in the university lab, then tested on the M4 Pro Mac with the baseline's tools. Every other part of this repository uses MLVC as released; this is the only part that retrains it.

**Status (2 Dec 2026):** all five parts are done; the lab work is finished. The first fine-tune (4-frame clips) broke MLVC on long videos; the second (16-, 24- and 32-frame clips) showed that a control is stable for as many frames as its training clips are long, and that B1 is stable at every length; the Mac tests of the second fine-tune answered the main question: **B1 does not reduce drift between processors**; and a last check on the lab PC showed that the controls break because of the size of the weight updates, not because of our setup.

## Why

The baseline found that MLVC **drifts** when encoder and decoder run on different processors: every pairing decodes, but no two processors decode alike, and the difference grows until the next I-frame (worst frames 21–38 dB). Mixing the GPU and the Neural Engine costs 3–7 % in bitrate, the CPU 7–20 % ([`baseline/11_correctness_drift_experiment`](../baseline/11_correctness_drift_experiment/); first seen in [`04_correctness_experiment`](../baseline/04_correctness_experiment/)). Our codec-level mechanisms work around this without touching the network ([`algorithm_enhancements/`](../algorithm_enhancements/)). These runs ask whether **changing the network itself** removes the cause.

The main change tested is **B1 bounded-memory variant**: MLVC's P-frame model keeps a memory from frame to frame, updated as `m = f·m + (1 − f)·s` with sigmoid gates `f` and a new state `s` that is **not bounded** (`memory_activation: identity` in released MLVC). B1 uses `hard_tanh` for the state (memory bounded to ±1) and `hard_sigmoid` for the gates, options that already exist in MLVC's code but that the MLVC paper never trained. The idea: piecewise-linear functions are computed the same way on every processor, and a bounded memory cannot carry a growing difference from frame to frame.

A changed network has to be retrained, which needs a CUDA GPU; the Mac has none. So the work is split: the **lab PC** (RTX 3060 Ti, 8 GB, Windows) trains, the **Mac** converts the models to Core ML and measures quality, drift, speed and energy.

## The five parts, in order

| # | Folder | What it is | When | Runtime | Outcome |
|---|---|---|---|---|---|
| 1 | [`01_first_finetune_4frame_clips/`](01_first_finetune_4frame_clips/) | First fine-tune: 8 runs × 200 epochs on **4-frame** training clips at learning rate 1·10⁻⁵ (control, B1, B1 + input gate, I-frame dropout 0.25 / 0.75, a second control), B1 continued to 400 epochs | 19–26 Nov | ≈ 129 GPU-hours (≈ 102 h used, ≈ 27 h set aside), plus 8 h data preparation | All runs finished; training numbers looked fine (B1 −0.06 dB against its control) |
| 2 | [`02_mac_tests_of_first_finetune/`](02_mac_tests_of_first_finetune/) | Conversion to Core ML and the baseline's quality and drift tests on the Mac; a diagnosis; long-chain tests in PyTorch | 27–28 Nov | ≈ 1.5 h on the Mac | **Every model with MLVC's unbounded memory breaks on long videos** (bitrate up to 9× released MLVC's). B1 stays stable but is 1.66 dB below released MLVC (BD-PSNR on VCD) and drifts more. Cause: the training recipe, not the Mac or the conversion |
| 3 | [`03_second_finetune_long_clips/`](03_second_finetune_long_clips/) | Second fine-tune with the recipe fixed as far as 8 GB allows: **16-, 32- and 24-frame** clips, learning rate 5·10⁻⁶ then 1·10⁻⁶, 20 epochs, and a 64-frame check against released MLVC every 2 epochs | 28 Nov, 7 pm – 30 Nov, 10:41 pm | 16-frame group 15.3 h; 32-frame group 20.5 h; 24-frame group 15.4 h | The control **still breaks** on 64-frame chains, less the longer the clips (+175 % / +48 % / +18 % bitrate at 16 / 24 / 32 frames). **B1 is stable at every length and every epoch**, and at 32 frames level with the control at 5 % fewer bits |
| 4 | [`04_mac_tests_of_second_finetune/`](04_mac_tests_of_second_finetune/) | Conversion, sanity, quality on VCD and NE/GPU drift of the 32-frame pair and the 16-frame group, with an I-frame every 64 and every 32 frames; drift along the chain | 1 Dec, 6:05–9:23 pm | 3 h 18 min on the Mac | **B1 does not reduce drift.** With an I-frame every 32 the 32-frame control equals released MLVC (BD-PSNR +0.25 dB, drift 55.2 against 54.9 dB) and B1 drifts 2 dB more. Each control drifts like released MLVC for exactly as many frames as its clips were long, then breaks away; B1 keeps released MLVC's rate |
| 5 | [`05_learning_rate_check/`](05_learning_rate_check/) | The 16-frame control trained 2 epochs on part 3's samples with learning rate **0** and **5·10⁻⁷**, then the 64-frame check | 2 Dec, 3:54–4:59 pm | 64 min | Learning rate 0: **identical to released MLVC**, so our setup changes nothing. 5·10⁻⁷: **stable** (growth 0.57) where 5·10⁻⁶ broke on the same samples (growth 4.01). The instability is learned, and depends on the step size as well as the clip length |

## What we learned

1. **Fine-tuning MLVC is cheap to run but easy to get wrong.** One 200-epoch run costs 13 GPU-hours on a consumer GPU; a 20-epoch run with 16-frame clips 5 h. But the training loss on short clips says nothing about how the model behaves over a 64-frame I-frame period, which is what a real call uses.
2. **MLVC's long-chain stability is fragile.** MLVC's own last training stages use 8- to 64-frame clips and end at a learning rate of 5·10⁻⁷. Our first recipe (4-frame clips, 1·10⁻⁵) broke it: on the Mac, the memory of every control grew without limit on long chains, so the bitrate exploded (2,357 kbps against released MLVC's 262 kbps at QP 26) and the quality collapsed, the later the epoch, the earlier in the chain (part 2). With 16-frame clips and a 2× lower learning rate (5·10⁻⁶) it still breaks, within the first 2,000 steps, **while the training loss stays flat** (0.145 → 0.143): the training objective does not protect what it cannot see. With 5·10⁻⁷, MLVC's own last learning rate, the same 2,000 steps on the same samples leave it stable, with about the same training loss; with learning rate 0 it is identical to released MLVC, so the breakdown is learned, not caused by our setup (part 5). **The longer the training clips, the more of the released behaviour survives:** on 64-frame chains the control is +175 %, +48 % and +18 % above released MLVC's bitrate after 16-, 24- and 32-frame clips (part 3). On the Mac the boundary is exact: each control drifts like released MLVC up to frame 16 or 32, its training length, and breaks away after it (part 4). Our 8 GB GPU fits at most 32; MLVC's last stage used 64. **So the controls break when the steps are large and the clips are short**; a full fine-tune at 5·10⁻⁷ was not run in the time we had.
3. **B1's bounded memory makes MLVC robust to this.** Every B1 model, at every epoch, clip length and learning rate we tried, keeps its memory at ±1 and its bitrate flat along 64 frames, like released MLVC. On 64-frame chains B1 reaches the control's quality with **72 %, 33 % and 5 % fewer bits** after 16-, 24- and 32-frame clips: its advantage is stability, so it shrinks as the control becomes stable. It costs nothing in speed on the NE or the GPU (part 2). This is a reportable result on its own: a property of MLVC's design (an unbounded recurrent memory) that matters as soon as anyone fine-tunes it. It was measured at learning rates of 5·10⁻⁶ and above; at 5·10⁻⁷ the control may not need it (part 5).
4. **Fine-tuning at the right length costs nothing; B1 costs about 0.8 dB.** After the 4-frame fine-tune B1 was 1.66 dB below released MLVC on VCD (BD-PSNR), 2.56 dB after twice the training. After the 32-frame fine-tune, with an I-frame every 32 frames, the control is 0.25 dB *above* released MLVC run the same way and B1 0.82 dB below; B1 at 16 frames is the same (−0.83 dB). With an I-frame every 64 frames the control loses 1.64 dB, all of it past frame 32 (part 4).
5. **The input gate is not worth pursuing:** 4.4 dB below released MLVC on VCD, and on the NE 1.8 dB worse than on the GPU with a decode that is not repeatable, because `f + i` can exceed 1 and the memory is no longer bounded (part 2).
6. **B1 does not reduce drift between processors** (of the remedies for drift tested under H2, changing the network does not help). In the only fair setting, the 32-frame pair with an I-frame every 32 frames where the control is stable over the whole chain, B1 drifts 2.0–2.3 dB *more* than its control (noise 0.5–0.6 dB) at 1 dB lower quality, and the control drifts as little as released MLVC. Every setting where B1 drifts less than its control is one where the control has run past its training length; against released MLVC B1 drifts more everywhere (part 4). Drift between the NE and the GPU is a property of the processors, present from the first P-frame; the piecewise-linear functions do not remove it. B1 is a **stability** fix, not a drift fix.
7. **No lab model is a better codec than released MLVC.** Matching its 64-frame behaviour needs 64-frame training clips. With an I-frame every 32 frames, the length our GPU can train, released MLVC itself costs 51 % in bitrate against its default of 64, and the best lab model with it still costs 43 %. For DuplexNVC, released MLVC stays the network, and drift is controlled at the codec level (the A2 drift bounds and the choice of where to decode), as the baseline concluded.

## Every figure

| Part | Figure | What it shows |
|---|---|---|
| 1 | [`training_curves.png`](01_first_finetune_4frame_clips/results/training_curves.png) | Loss, bits and PSNR on the 4-frame training clips over 200 epochs, every run |
| 1 | [`training_gap.png`](01_first_finetune_4frame_clips/results/training_gap.png) | Each change against the control trained on the same samples |
| 1 | [`training_run6.png`](01_first_finetune_4frame_clips/results/training_run6.png) | B1 continued from 200 to 400 epochs |
| 2 | [`rd_curves.png`](02_mac_tests_of_first_finetune/results/rd_curves.png) | Quality on VCD on the Mac: every model against released MLVC |
| 2 | [`drift_by_qp.png`](02_mac_tests_of_first_finetune/results/drift_by_qp.png) | Drift between processors per QP, first fine-tune |
| 2 | [`chain_32f.png`](02_mac_tests_of_first_finetune/results/chain_32f.png), [`chain_64f_epoch9.png`](02_mac_tests_of_first_finetune/results/chain_64f_epoch9.png) | Long-chain tests in PyTorch: the controls' bitrate runs away, B1's does not |
| 3 | [`chain_checks.png`](03_second_finetune_long_clips/results/chain_checks.png) | The 64-frame check after every 2 epochs, every run, against released MLVC |
| 3 | [`training_vs_chain.png`](03_second_finetune_long_clips/results/training_vs_chain.png) | The training numbers stay flat while the long-chain behaviour breaks or holds |
| 4 | [`rd_curves.png`](04_mac_tests_of_second_finetune/results/rd_curves.png) | Quality on VCD, I-frame every 64 and every 32 |
| 4 | [`drift.png`](04_mac_tests_of_second_finetune/results/drift.png) | Drift between the NE and the GPU per model, both I-frame periods |
| 4 | [`drift_by_qp.png`](04_mac_tests_of_second_finetune/results/drift_by_qp.png) | The same per QP |
| 4 | [`drift_along_chain.png`](04_mac_tests_of_second_finetune/results/drift_along_chain.png) | Drift per frame after the I-frame: each control breaks away at its training length |
| 5 | [`lr_check.png`](05_learning_rate_check/results/lr_check.png) | The 64-frame check after 2 epochs at learning rate 0, 5·10⁻⁷ and 5·10⁻⁶ |
| 5 | [`training_loss.png`](05_learning_rate_check/results/training_loss.png) | The three runs' training numbers, step by step |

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
| 3 | `r2_control_f24`, `r2_b1_f24` (24-frame clips) | 1, 3, 5, 9, 13, 19 | first published on the lab repository's release `models-20261130-2238` |

## Folder contents

Each part has the same layout as the baseline's experiments, with a README in every folder:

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
| 3: second fine-tune, 24-frame group | Lab PC | 15.4 h |
| 4: Mac tests of the second fine-tune (5 conversions, sanity checks, 800 jobs of 4 encoder–decoder pairs) | Mac | 3.3 h |
| 5: learning-rate check (2 runs × 2 epochs, 64-frame checks) | Lab PC | 1.1 h |
| **Total lab GPU time** | | **≈ 182 h** |
| **Total Mac time** | | **≈ 4.8 h** |
