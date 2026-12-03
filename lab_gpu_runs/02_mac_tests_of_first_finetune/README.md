# Part 2: Mac tests of the first fine-tune

**What:** the first fine-tune's models (part 1) converted to Core ML and measured on the M4 Pro Mac with the baseline's procedure: a sanity check, quality on the VCD clips, and drift between the Neural Engine and the GPU. When most models failed, a diagnosis (is it the conversion, the Mac or the weights?) and long-chain tests in PyTorch.
**When:** 27 Nov 2026: conversions 6:58–7:01 pm, the final test 7:35–8:36 pm, the diagnosis 8:57–8:58 pm; long-chain tests 27 and 28 Nov.
**Runtime:** about 3 minutes per conversion (7 models), 20 minutes per model for quality and drift (80 jobs each, 3 models), 1 minute for the diagnosis, a few minutes per long-chain test on a CPU; about 1.5 h in all.
**Outcome:** every model with MLVC's unbounded memory breaks on long videos, already in PyTorch, so the cause is the training recipe; B1 stays stable but costs 1.7 dB against released MLVC; whether B1 reduces drift cannot be judged from these models.

## Plan, and the criterion fixed beforehand

The test was planned before any result: a change to the network **helps** if it reduces drift by more than the difference between the two identical controls (`control` and `control_s2`), at a quality cost on the VCD clips below about 0.2 dB (BD-PSNR against the control). Models tested: the 200-epoch checkpoints of `control`, `control_s2`, `b1`, `b1gate`, `b2p25`, `b2p75`, and B1 at 400 epochs (`b1_e399`).

## Procedure

[`scripts/tierb_runs.sh`](scripts/), per model:

1. **Model:** the checkpoint from this repository's release [`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models).
2. **Conversion** to a Core ML bundle at 640 × 368 with MLVC's own converter, exactly as baseline experiment 08: `convert.py bundle --model-version <entry> --weights-path <ckpt> --weights-version psnr_v1 --model-input-sizes 640x368 --mlvc-version v0.1 --model-type coreml --target-device apple`. The converter knows released MLVC as `dmc61sbr_reglu`; for B1 the script adds `dmc61sbr_reglu_b1` (same model with `memory_activation: hard_tanh`, `gate_activation: hard_sigmoid`) and `dmc61sbr_reglu_b1gate` (also `input_gate: true`).
3. **Sanity check:** 30 frames of the first evaluation clip, encoder and decoder on the NE, QP 26. A model fails if frames are missing or its bitrate is more than twice released MLVC's (a fine-tuned model may sit at another rate for the same QP, so its PSNR at one QP is no test; a first version that required PSNR within 1.5 dB was dropped for that reason).
4. **Quality and drift** for every model that passes: baseline experiment 11's job ([`../../baseline/11_correctness_drift_experiment`](../../baseline/11_correctness_drift_experiment/)) with the model's bundle: 20 VCD evaluation clips × QP 16/24/32/40, 300 frames, I-frame every 64 frames, encoder and decoder on the NE and the GPU (a quick screen of 4 pairs; the CPU was left for later). Quality: PSNR-Y of the NE→NE decode against the source. Drift: PSNR-Y of a decode on another processor against the encoder's own reconstruction.
5. **Analysis** ([`scripts/tierb_tables.py`](scripts/)): BD-rate and BD-PSNR against released MLVC (experiment 11's results at 360p) and against the control, drift per pair, and the decision.

### How the run went

From the Mac's console log ([`raw_data/mac/out_tierb_runs.txt`](raw_data/mac/out_tierb_runs.txt)):

| When | What happened |
|---|---|
| 26 Nov, 8:34 and 10:33 pm | Two starts before the checkpoints were reachable (the first could not list the releases: an SSL certificate error in Python; the second found no checkpoints). Only released MLVC passed through the sanity check; nothing else ran |
| 27 Nov, 6:56 pm | Checkpoints downloaded from the shared repository's release; six conversions. The `b1gate` conversion was stopped by hand and `b1_e399` was looked up under a wrong file name (a script bug, fixed) |
| 27 Nov, 7:00 pm | `b1_e399` and `b1gate` converted. Sanity check, first version (PSNR within 1.5 dB of released MLVC): **every** fine-tuned model failed, B1 included. That version was wrong for fine-tuned models, which may sit at another rate for the same QP, so it was replaced |
| 27 Nov, 7:35–8:36 pm | Sanity check, final version; quality and drift of the three models that pass, 20 minutes each; analysis |
| 27 Nov, 8:57–8:58 pm | Diagnosis ([`raw_data/mac/out_diag_tierb.txt`](raw_data/mac/out_diag_tierb.txt)) |

## Results

Every table below is built by [`scripts/build_tables.py`](scripts/) from the Mac's raw outputs in [`raw_data/mac/`](raw_data/).

### 1. Conversion and sanity check

All seven models converted without an error (35 MB bundles, the same size as released MLVC's; converter logs in [`raw_data/mac/logs/`](raw_data/)). [`results/conversion_and_sanity.csv`](results/conversion_and_sanity.csv):

| Model | PSNR-Y (dB) | kbps | Sanity check |
|---|---|---|---|
| released MLVC | 39.49 | 262.3 | reference |
| `control` | 30.84 | **2,357.4** | **fails** (9.0× released's bitrate) |
| `control_s2` | 30.98 | 2,138.4 | fails (8.2×) |
| `b2p25` | 30.92 | 2,133.4 | fails (8.1×) |
| `b2p75` | 31.17 | 2,243.0 | fails (8.6×) |
| `b1` | 34.12 | 92.1 | passes |
| `b1_e399` | 34.06 | 92.6 | passes |
| `b1gate` | 33.47 (33.71 in the 7:00 pm run, same bundle) | 94.0 | passes |

**The four models with MLVC's unbounded memory fail; the three with B1's bounded memory pass.** No other property separates the two groups. The B1 models sit at about a third of released MLVC's bitrate for the same QP. `b1gate` gave a different PSNR in two runs of the same bundle and clip: its decoding on the NE is not repeatable (section 6).

### 2. Diagnosis: the conversion, the Mac, or the weights?

Before reading anything into the failures, three explanations were tested ([`scripts/diag_tierb.sh`](scripts/)):

| Test | Result | Rules out |
|---|---|---|
| A. Converter output for `control` and `b1` | Each checkpoint loaded (`Loaded psnr_v1 weights from ...`), encoder and decoder saved, bundle archived; only the usual warnings | A failed or partial conversion |
| B. The same checkpoints in **PyTorch fp32, no conversion**, 12 frames of the sanity clip ([`results/diagnosis_pytorch.csv`](results/diagnosis_pytorch.csv)) | QP 26: released 39.19 dB / 509 kbps, **control 32.98 dB / 927 kbps**, B1 33.63 dB / 130 kbps | Core ML, the NE, fp16: the control is already broken in PyTorch |
| C. **Released weights converted again** with the identical command, then the sanity check; the control's bundle on the NE, GPU and CPU ([`results/diagnosis_conversion.csv`](results/diagnosis_conversion.csv)) | Re-converted released MLVC is **identical** to the bundle used since the baseline (39.49 dB, 262.3 kbps, same first and last frame). The control fails on all three processors (30.84 / 30.92 / 30.94 dB, 2,349–2,399 kbps) | Our conversion command, one processor's arithmetic |

The largest activation anywhere in the network stays below 80, far from float16's limit (65,504), so it is not an overflow on the NE either. **Conclusion: the conversion and the Mac are correct; the fine-tuned weights are the problem.**

### 3. What goes wrong: the memory runs away on long chains

![32-frame chain](results/chain_32f.png)

To see how the control fails, checkpoints of every epoch were run in PyTorch over 32 frames, each frame predicted from the previous one, at QP 26 ([`scripts/chain_stability.py`](scripts/), raw output in [`raw_data/chain_32f_27nov.txt`](raw_data/chain_32f_27nov.txt)):

| Checkpoint | Frame where the bitrate starts to climb | Bitrate at frame 30 | Largest memory value at the end |
|---|---|---|---|
| `control` epoch 9 | none within 32 frames | 13 kbps | 5.5 |
| `control` epoch 24 | ≈ 27 | 135 kbps | 5.5 |
| `control` epoch 49 | ≈ 18 | 789 kbps | 6.3 |
| `control` epoch 99 | ≈ 12 | 2,114 kbps | 8.4 |
| `control` epoch 149 | ≈ 9 | 4,856 kbps | 8.4 |
| `control` epoch 199 | ≈ 6–9 | 5,293 kbps | 8.9 |
| `control_s2`, `b2p75` epoch 199 | ≈ 6–9 | 3,767 / 5,981 kbps | 8.8 |
| `b1` epochs 24, 199, 399 | **never** | 16–20 kbps | **1.0** |

The longer the training, the earlier in the chain the control breaks. After 9 epochs it still looked stable over 32 frames, so the 28 Nov test ran the epoch-9 checkpoints over **64 frames** on two other clips ([`raw_data/chain_64f_epoch9_28nov.txt`](raw_data/chain_64f_epoch9_28nov.txt)):

![64-frame chain, epoch 9](results/chain_64f_epoch9.png)

| Clip | Model | Mean PSNR-Y, frames 1–63 | Mean kbps | Largest memory value |
|---|---|---|---|---|
| vtest | `control_epo9` | 31.14 dB | 196 | 8.4 |
| vtest | `control_s2_epo9` | 31.02 dB | 201 | 8.2 |
| vtest | `b1_epo9` | 30.57 dB | **100** | **1.0** |
| vtest | `b1gate_epo9` | 30.35 dB | 102 | 2.2 |
| Megamind | `control_epo9` | 38.73 dB | 106 | 5.7 |
| Megamind | `b1_epo9` | 37.19 dB | **65** | **1.0** |

Even at epoch 9 both controls start to climb after about frame 40 (to 600–700 kbps per frame on vtest), within the 64-frame I-frame period a call uses. B1 stays flat. **No checkpoint of the unbounded-memory runs is usable over a full I-frame period.**

**Why it happens.** MLVC's P-frame model keeps a memory (the feature it passes from frame to frame) updated as `m = f·m + (1 − f)·s`. In released MLVC the new state `s` goes through `memory_activation: identity` (MLVC's training configuration), so the memory is **not bounded**. Whether it stays small over 64 frames is a learned property, not a guaranteed one. MLVC's own training ends with stages on 8-, 16-, 24-, 32-, 48- and finally **64-frame** clips at learning rates down to 5·10⁻⁷ (MLVC's `configs/train_video-mlvc.yaml`); those stages are what teach the network to keep the memory in check over a full I-frame period. Our fine-tune trained on 4-frame clips at 1·10⁻⁵ for 200,000 steps: the loss only sees 4 frames, so nothing in it penalises a memory that grows slowly over 30 frames, and every step is free to undo what the long-clip stages taught. With B1, `hard_tanh` clips the memory to ±1, so it cannot run away however the weights move.

### 4. Quality of the B1 bounded-memory variant models on the VCD clips

![RD curves](results/rd_curves.png)

Encoder and decoder on the NE, mean over the 20 evaluation clips ([`results/quality_ne.csv`](results/quality_ne.csv)):

| Model | QP 16 | QP 24 | QP 32 | QP 40 | BD-rate vs released | BD-PSNR vs released |
|---|---|---|---|---|---|---|
| released MLVC | 384 kbps, 41.05 dB | 206 kbps, 39.31 dB | 93 kbps, 36.12 dB | 40 kbps, 32.00 dB | — | — |
| `b1` (200 epochs) | 170 kbps, 36.94 dB | 89 kbps, 34.34 dB | 40 kbps, 30.20 dB | 18 kbps, 25.76 dB | **+43.2 %** (median clip +38.0 %) | **−1.66 dB** |
| `b1_e399` (400 epochs) | 169 kbps, 36.19 dB | 93 kbps, 33.70 dB | 43 kbps, 29.64 dB | 20 kbps, 25.41 dB | +71.4 % (+52.0 %) | −2.56 dB |
| `b1gate` | 179 kbps, 33.15 dB | 94 kbps, 31.71 dB | 41 kbps, 28.78 dB | 19 kbps, 25.26 dB | +208 % (+153 %) | −4.41 dB |

- **B1 works at a lower rate for the same QP** (about half the bits) and a much lower PSNR; the BD numbers compare the curves where they overlap (≈ 40–170 kbps).
- **More training on this recipe makes B1 worse, not better** (−1.66 → −2.56 dB from epoch 199 to 399), although its training loss improved slightly (part 1, Run 6). The training loss on 4-frame clips and quality on 300-frame videos move in opposite directions: the model is fitting the short-clip task at the expense of long-chain quality.
- **The input gate is clearly worse** (−4.4 dB), and its decoding on the NE is not repeatable (section 6). It is not pursued.
- **How much of B1's cost is B1 and how much the recipe cannot be told:** the control, which would separate them, cannot be measured.

### 5. Drift between the NE and the GPU

PSNR-Y of the decode on the other processor against the encoder's own reconstruction; higher means less drift ([`results/drift.csv`](results/drift.csv)):

| Pair | released MLVC | `b1` | `b1_e399` | `b1gate` |
|---|---|---|---|---|
| NE → GPU | **51.42** (worst frame 30.00) | 40.91 (16.76) | 40.00 (15.99) | 33.92 (19.75) |
| GPU → NE | **51.29** (29.70) | 40.68 (17.03) | 39.93 (14.79) | 34.26 (18.70) |

No decode failed on any pair. **The B1 models drift more than released MLVC, by about 10 dB.**

![Drift per QP](results/drift_by_qp.png)

Per QP ([`results/drift_by_qp.csv`](results/drift_by_qp.csv)) the picture differs between the models:

| QP | released MLVC, NE → GPU | `b1` | `b1_e399` | `b1gate` |
|---|---|---|---|---|
| 16 | 52.2 dB | 35.4 dB | 36.5 dB | 32.7 dB |
| 24 | 51.7 dB | 36.2 dB | 37.2 dB | 33.3 dB |
| 32 | 51.2 dB | 44.6 dB | 41.5 dB | 34.4 dB |
| 40 | 50.6 dB | 47.5 dB | 44.8 dB | 35.3 dB |

- **Released MLVC's drift hardly depends on the QP** (50.6–52.2 dB).
- **B1's drift is worst at high quality** (QP 16–24: about 35–37 dB) and approaches released MLVC at low quality (QP 40: 47.5 dB). At high quality the decoder reproduces fine detail, where small arithmetic differences between the processors matter most.
- **More training makes B1's drift worse at QP 32–40** (`b1_e399` against `b1`), as it made its quality worse.

This does not show that B1 increases drift: the fine-tuning itself may do that (a model whose weights moved far from released MLVC's may be more sensitive to each processor's arithmetic), and the control that would separate the two failed the sanity check.

### 6. The same processor at both ends: quality, repeatability and speed

Encoder and decoder on one processor ([`results/same_processor.csv`](results/same_processor.csv); released MLVC from experiment 11, same clips and procedure):

| Model | PSNR-Y, NE | PSNR-Y, GPU | Decode repeatable (NE / GPU) | Encode + decode per frame, NE | GPU |
|---|---|---|---|---|---|
| released MLVC | 37.12 dB | 37.10 dB | yes / yes | 6.7 + 7.0 ms | 14.6 + 17.7 ms |
| `b1` | 31.81 dB | 31.78 dB | yes / yes | 7.1 + 6.8 ms | 15.2 + 15.1 ms |
| `b1_e399` | 31.23 dB | 31.22 dB | yes / yes | 7.2 + 6.7 ms | 15.1 + 15.3 ms |
| `b1gate` | **29.73 dB** | **31.56 dB** | **no** / yes | 7.2 + 6.8 ms | 15.3 + 15.4 ms |

(PSNR-Y here is the mean over clips and QPs, so it is lower than at any single good QP.) Every same-processor decode reproduced the encoder's reconstruction exactly (80 of 80 jobs per model and processor).

- **B1 costs nothing in speed:** hard_tanh and hard_sigmoid run as fast as the original functions on both processors.
- **B1 behaves the same on the NE and the GPU** (31.81 against 31.78 dB), like released MLVC.
- **The input gate does not.** `b1gate` is **1.8 dB worse on the NE than on the GPU**, and decoding the same stream twice on the NE gave two different results. With an input gate the update is `m = f·m + i·s`, and `f + i` can exceed 1, so the memory is no longer bounded to ±1 (its largest value reached 2.2 in the chain test, section 3); a likely reason is that larger values are less exact in the NE's 16-bit arithmetic, so the result depends on the order in which the NE adds them up. We did not test this further.

### 7. Decision against the criterion

The decision as printed by the analysis, with released MLVC as the reference because no control could be measured, and therefore without a noise estimate:

| Model | Drift gain NE→GPU / GPU→NE | BD-PSNR | Verdict |
|---|---|---|---|
| `b1` | −10.51 / −10.61 dB | −1.66 dB | cost too high |
| `b1_e399` | −11.42 / −11.36 dB | −2.56 dB | cost too high |
| `b1gate` | −17.50 / −17.03 dB | −4.41 dB | cost too high |

(The decision as printed in [`raw_data/mac/summary.txt`](raw_data/mac/summary.txt).)

**The criterion fixed beforehand cannot be applied**, because it needs a stable control. The honest reading: this round of models cannot answer whether B1 reduces drift.

## What this part established

1. **A real finding about MLVC:** fine-tuning on short clips destabilises MLVC's unbounded memory on long videos, and the damage grows with training. B1's bounded memory prevents it at every epoch tested.
2. **The cause is the recipe, not the Mac:** shown three ways (PyTorch without conversion, released weights through the same conversion, every processor).
3. **The lesson for any fine-tune of MLVC:** validate on long chains against released MLVC during training. Training loss on short clips cannot see this failure.
4. **What it led to:** the second fine-tune with long clips and a lower learning rate, checked against released MLVC on 64-frame chains every 2 epochs ([`../03_second_finetune_long_clips/`](../03_second_finetune_long_clips/)), and a backup drift test with the epoch-9 checkpoints and an I-frame every 32 frames, prepared in case the second fine-tune failed. It was not needed and not run: the second fine-tune gave stable controls, tested on the Mac in [`../04_mac_tests_of_second_finetune/`](../04_mac_tests_of_second_finetune/).

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | The Mac test (`tierb_runs.sh`, `tierb_runner.py`, `tierb_tables.py`), the diagnosis (`diag_tierb.sh`), the long-chain test (`chain_stability.py`), the tables (`build_tables.py`) and the figures (`make_figures.py`) |
| [`raw_data/`](raw_data/) | The Mac's own outputs (analysis, per-job CSVs, console and converter logs, converter settings) and the long-chain test outputs |
| [`results/`](results/) | Tables and figures of every result above, built from `raw_data/` |
