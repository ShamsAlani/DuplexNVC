# Part 3: second fine-tune (long training clips, low learning rate, 64-frame checks)

**What:** MLVC fine-tuned again from its released checkpoint, with the two settings that broke the first fine-tune changed: **16-, 32- and 24-frame training clips** instead of 4, and a **learning rate of 5·10⁻⁶ then 1·10⁻⁶** instead of 1·10⁻⁵, for 20 epochs instead of 200. After every 2 epochs every run is checked over **64 frames against released MLVC**, so a run that goes wrong shows up within hours.
**When:** from 28 Nov 2026, 6:59 pm, unattended on the lab PC.
**Runtime:** memory test 12 min; 16-frame group (3 runs) 15.3 h, done 29 Nov, 10:35 am; 32-frame group (2 runs) ≈ 20.5 h, running, done about Mon 30 Nov, 7 am; 24-frame group (2 runs) ≈ 15.5 h, done about Mon 30 Nov, 11 pm.
**Outcome so far:** with 16-frame clips the control **still breaks**, within the first 2,000 steps, while its training loss stays flat. With 32-frame clips it is much closer to released MLVC. **B1 is stable at every check.**

## Hypotheses and how each is tested

| | Hypothesis | Test | Supports it | Refutes it |
|---|---|---|---|---|
| H1 | The first fine-tune broke MLVC's long-chain behaviour because of its 4-frame clips and high learning rate; with long clips and a low learning rate the control stays close to released MLVC | The 64-frame check of `r2_control` (and `r2_control_f32`, `r2_control_f24`) after every 2 epochs | Growth stays within 1.5× released MLVC's at every check; PSNR and bitrate close to released | The control is `UNSTABLE` from the first checks |
| H1′ | (added after the 16-frame result) The longer the training clips, the more of the long-chain behaviour survives | The same check at 16, 24 and 32 frames, all else equal | Growth and the gap to released fall as the clips get longer | No order by clip length |
| H2 | B1's bounded memory reduces drift between processors, at a small quality cost | Mac tests of B1 against the control trained on the same samples, with the criterion fixed before the first Mac tests | Drift gain larger than the gap between the two controls, BD-PSNR above about −0.2 dB | Otherwise. **Needs a stable control first** |

## Design

| Setting | Part 1 | Part 3 | Why |
|---|---|---|---|
| Frames per training clip | 4 | **16**, then **32**, then **24** | MLVC's last stages train on 8–64 frames; the longest our 8 GB GPU fits was found by a memory test (below) |
| Batch | 2 | 1 | To fit the longer clips |
| Learning rate | 1·10⁻⁵ | **5·10⁻⁶** (epochs 1–10), **1·10⁻⁶** (11–20) | Close to how MLVC's own schedule ends (5·10⁻⁶, 1·10⁻⁶, 5·10⁻⁷) |
| Length | 200 epochs × 1,000 steps | **20 epochs × 1,000 steps** (1,000 samples per epoch) | Stay close to released MLVC: part 1 showed more training moved B1 further from it |
| Runs | 8 | `r2_control`, `r2_b1`, `r2_control_s2` (16 frames); `r2_control_f32`, `r2_b1_f32` (32); `r2_control_f24`, `r2_b1_f24` (24) | Control and B1 share a seed schedule (base 7), so they see the same samples; `r2_control_s2` uses base 8 to measure training noise |
| Check during training | none | **64-frame chain against released MLVC** after every 2 epochs ([`scripts/chain_check.py`](scripts/)) | Catch the part-1 failure within hours |
| Everything else | | Unchanged: 256 × 256 patches at 360p, MLVC's loss and distortion weights, I-frame dropout 0.5, backprop checkpoints, a new seed per 2-epoch chunk | One change at a time |

The effective settings are confirmed in every run's log: MLVC prints its whole configuration at the start of each chunk (`'n_frames': 16`, `'batch_size': 1`, `'learning_rate': 5e-06` then `1e-06`, seeds 700002, 700004, ...).

### The 64-frame check

[`scripts/chain_check.py`](scripts/) takes 4 of the training sequences (evenly spread over the list), scales 64 frames of each to 640 × 360 and codes them as one chain: every frame predicted from the previous one, the first from a grey frame, at q_index 46 (QP 26). It records the mean PSNR-Y and kbps over frames 1–63, and the **growth**: the mean kbps of frames 32–63 divided by that of frames 1–31. A model whose memory runs away needs more and more bits late in the chain, so its growth rises. Released MLVC was measured first, the same way: **38.32 dB, 123 kbps, growth 0.64** (its later frames are cheaper, as the content settles), largest memory value 7.0. A run is marked `UNSTABLE` if its growth is more than 1.5× released MLVC's (above 0.96).

Limits: 4 sequences from the training set at one QP. It is a fast alarm, not a quality measurement; quality and drift are measured on the VCD clips on the Mac.

### The memory test

Before training, 200 steps at each clip length, longest first ([`raw_data/logs/memtest_*.txt.gz`](raw_data/logs/)):

| Clip length | Fits in 8 GB | Seconds per step | 20-epoch run |
|---|---|---|---|
| 32 frames | yes | 1.73 | ≈ 9.6 h |
| 24 frames | yes | 1.29 | ≈ 7.2 h |
| 16 frames | yes | 0.88 in training (1.16 in the short test) | ≈ 5.1 h |

The time per step grows in proportion to the clip length. All three fit, so all three are trained, shortest first so that complete results arrive soonest.

## Results so far

![64-frame checks](results/chain_checks.png)

All 64-frame checks: [`results/chain_checks.csv`](results/chain_checks.csv) (raw: [`raw_data/logs/chain.txt`](raw_data/logs/)).

### 1. 16-frame clips: the control still breaks, immediately

| Run | After 2 epochs | After 10 epochs | After 20 epochs |
|---|---|---|---|
| released MLVC | 38.32 dB, 123 kbps, growth 0.64 | | |
| `r2_control` | 35.72 dB, 316 kbps, growth **4.01**, `UNSTABLE` | 35.99 dB, 349 kbps, growth 2.53 | **36.02 dB, 340 kbps (+175 %), growth 2.51** |
| `r2_control_s2` | 35.82 dB, 304 kbps, growth 3.33 | 35.97 dB, 336 kbps, growth 2.47 | 35.96 dB, 331 kbps, growth 2.47 |
| `r2_b1` | 35.28 dB, 157 kbps, growth 0.76, stable | 35.98 dB, 99 kbps, growth 0.65 | **36.04 dB, 96 kbps (−22 %), growth 0.62** |

- **H1 is refuted for 16-frame clips.** The control is `UNSTABLE` at every one of its 10 checks, already after the first 2,000 steps, and so is the second control. It is 2.3 dB below released MLVC on the 64-frame chains at almost three times the bitrate.
- **Its training loss barely moves.** On the 16-frame training clips, `r2_control`'s loss goes from 0.1448 (epoch 0) to 0.1429 (epochs 15–19), PSNR from 31.4 to 31.5 dB ([`results/training_per_epoch.csv`](results/training_per_epoch.csv)). The model was already as good as it gets on 16-frame clips, yet its behaviour over 64 frames changed completely in 2,000 steps.
- **The two controls agree closely** (36.02 against 35.96 dB, 340 against 331 kbps, growth 2.51 against 2.47 at the end): the instability is systematic, not bad luck with samples. On the training clips they differ by at most ±0.2 dB per 2 epochs ([`results/training_pairs.csv`](results/training_pairs.csv)).
- **B1 is stable at every check**, its memory at exactly ±1.0, its growth at released MLVC's level (0.62–0.76).
- **Against the control trained on the same samples, B1 wins clearly on long chains:** the same PSNR (36.04 against 36.02 dB) with **72 % fewer bits** (96 against 340 kbps). On the 16-frame training clips it is still behind (−0.84 dB, +3.5 % bits at epochs 18–19), as it was after 20 epochs in part 1: it is still adapting to its new functions at this low learning rate.
- **Against released MLVC, B1 is 2.28 dB lower at 22 % fewer bits** on the 64-frame check. Along released MLVC's own RD curve (QP 24 → 32 on VCD: about 4 dB per factor e of bitrate), 22 % fewer bits are worth about 1 dB, so B1 is roughly 1.3 dB behind at equal rate. This is a rough estimate at one QP; the Mac's BD-rate on VCD will measure it properly.

### 2. 32-frame clips: much closer to released MLVC (running)

| Run | After 2 epochs | After 4 epochs | After 6 epochs |
|---|---|---|---|
| `r2_control_f32` | 37.39 dB, 151 kbps, growth 1.20 | 37.38 dB, 148 kbps, growth 1.20 | **37.35 dB, 144 kbps (+16 %), growth 1.13** |
| `r2_b1_f32` | 35.85 dB, 186 kbps, growth 0.78 | 36.72 dB, 169 kbps, growth 0.78 | 36.93 dB, 152 kbps (+23 %), growth 0.76 |

- **Doubling the clip length cuts most of the damage:** the control is 0.93 dB below released MLVC (16 frames: 2.3 dB), at +16 % bitrate (16 frames: +175 %), with growth 1.13–1.20 (16 frames: 2.5). It is still above the `UNSTABLE` line (0.96), but mildly, and it is slowly improving.
- **This supports H1′:** the longer the training clips, the more of released MLVC's long-chain behaviour survives. The 24-frame group, trained last, gives the middle point.
- **B1 adapts faster than at 16 frames:** −1.39 dB after 6 epochs (16 frames: −2.12 dB) and improving by 0.2–0.9 dB every 2 epochs.

## Why the control breaks even with 16-frame clips

What the data shows: the long-chain behaviour changes completely in the first 2,000 steps; the training loss does not change; the damage is smaller with 32-frame clips; B1 never breaks. Our reading:

1. **The training loss cannot see what breaks.** The loss covers the first 16 frames of a chain; on the 64-frame check the extra bits appear in the second half of the chain (growth 2.5: frames 32–63 need 2.5× the bits of frames 1–31, where released MLVC needs 0.64×). A change that leaves the first 16 frames as good but lets the memory grow slowly is free for the loss. At 32 frames the loss covers half the chain, so much more of the behaviour is constrained.
2. **Every step moves the weights, even when there is nothing to learn.** The model is already at the optimum of the 16-frame task (flat loss), so the gradients are mostly noise. MLVC trains with AdamW, which scales every step to roughly the learning rate per weight regardless of the gradient's size: 2,000 steps at 5·10⁻⁶ can move weights by up to about 0.01 in a direction the 16-frame loss does not care about.
3. **MLVC's long-chain stability sits on a knife edge.** With an unbounded memory (`memory_activation: identity`), whether it stays bounded over 64 frames depends on a balance the network learned in its 64-frame stages. Small random changes are enough to tip it. `hard_tanh` removes the possibility: however the weights move, the memory cannot leave ±1.

Point 1 is supported by the clip-length comparison; points 2 and 3 are our explanation, not yet tested directly. One run would test them: the control trained for 2 epochs at learning rate **0** (the same pipeline, the same check). If it stays stable, the change comes from the weight updates (points 2 and 3); if not, from something else in our pipeline. See next steps.

Other differences from MLVC's last stage that could add to the effect, not tested: MLVC trained it at 540p with 384 × 384 patches and batch 8; we train at 360p with 256 × 256 patches and batch 1 (8 GB).

## What this means

- **For the write-up:** MLVC as released cannot be safely fine-tuned on clips shorter than the I-frame period it is used with. The damage is fast (2,000 steps), invisible in the training loss, and grows as the clips get shorter (4 frames: total collapse; 16: +175 % bitrate on 64 frames; 32: +16 %). A bounded memory (B1) removes this failure mode entirely, at a quality cost we will measure on VCD.
- **For the drift question (H2):** the 32-frame pair (`r2_control_f32`, `r2_b1_f32`) is the best chance of a control stable enough to compare with B1. With an I-frame every 32 frames, the 32-frame control stays inside what it was trained on.

## Next steps

| Step | Where | When |
|---|---|---|
| 32- and 24-frame groups finish and upload themselves | Lab PC | Mon 30 Nov, about 7 am and 11 pm |
| Copy the new models into the release `lab-gpu-models` | Mac (`mirror`) | After each upload |
| Mac tests: sanity, VCD quality (BD-rate against released MLVC and against the control), drift NE/GPU (and CPU) for `r2_b1` (16), `r2_control_f32`, `r2_b1_f32`, with an I-frame every 64 and every 32 frames | Mac | From Mon 30 Nov |
| Learning rate 0 control (2 epochs): does the instability come from the weight updates? | Lab PC, about 30 min | If a lab visit is possible |

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | `lab3_recipe2.ps1` (the lab pipeline with the new `recipe2` command), `chain_check.py` (the 64-frame check), `analyze_recipe2.py` (tables and figure) |
| [`raw_data/`](raw_data/) | Training logs of every run, memory-test logs, the 64-frame checks, the pipeline log, the upload log, a GPU snapshot |
| [`results/`](results/) | Tables and figure built from the logs |
