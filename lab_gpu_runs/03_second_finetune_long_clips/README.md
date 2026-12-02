# Part 3: second fine-tune (long training clips, low learning rate, 64-frame checks)

**What:** MLVC fine-tuned again from its released checkpoint, with the two settings that broke the first fine-tune changed: **16-, 32- and 24-frame training clips** instead of 4, and a **learning rate of 5·10⁻⁶ then 1·10⁻⁶** instead of 1·10⁻⁵, for 20 epochs instead of 200. After every 2 epochs every run is checked over **64 frames against released MLVC**, so a run that goes wrong shows up within hours.
**When:** from 28 Nov 2026, 6:59 pm, unattended on the lab PC.
**Runtime:** memory test 12 min; 16-frame group (3 runs) 15.3 h, done 29 Nov, 10:35 am; 32-frame group (2 runs) 20.5 h, done 30 Nov, 7:10 am; 24-frame group (2 runs) 15.4 h, done 30 Nov, 10:37 pm. All runs finished and uploaded by 30 Nov, 10:41 pm.
**Outcome:** with 16-frame clips the control **still breaks**, within the first 2,000 steps, while its training loss stays flat. The longer the clips, the smaller the damage (16 → 24 → 32 frames: +175 % → +48 % → +18 % bitrate on 64-frame chains), but no control is fully stable. **B1 is stable at every check**, and with 32-frame clips it matches the control's quality on 64-frame chains with fewer bits. The Mac tests of these models are [part 4](../04_mac_tests_of_second_finetune/).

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

## Results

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
![Training against the 64-frame check](results/training_vs_chain.png)

- **Its training loss barely moves** (figure above: left and middle against right). On the 16-frame training clips, `r2_control`'s loss goes from 0.1448 (epoch 0) to 0.1429 (epochs 15–19), PSNR from 31.4 to 31.5 dB ([`results/training_per_epoch.csv`](results/training_per_epoch.csv)). The model was already as good as it gets on 16-frame clips, yet its behaviour over 64 frames changed completely in 2,000 steps.
- **The two controls agree closely** (36.02 against 35.96 dB, 340 against 331 kbps, growth 2.51 against 2.47 at the end): the instability is systematic, not bad luck with samples. On the training clips they differ by at most ±0.2 dB per 2 epochs ([`results/training_pairs.csv`](results/training_pairs.csv)).
- **B1 is stable at every check**, its memory at exactly ±1.0, its growth at released MLVC's level (0.62–0.76).
- **Against the control trained on the same samples, B1 wins clearly on long chains:** the same PSNR (36.04 against 36.02 dB) with **72 % fewer bits** (96 against 340 kbps). On the 16-frame training clips it is still behind (−0.84 dB, +3.5 % bits at epochs 18–19), as it was after 20 epochs in part 1: it is still adapting to its new functions at this low learning rate.
- **Against released MLVC, B1 is 2.28 dB lower at 22 % fewer bits** on the 64-frame check. Along released MLVC's own RD curve (QP 24 → 32 on VCD: about 4 dB per factor e of bitrate), 22 % fewer bits are worth about 1 dB, so B1 is roughly 1.3 dB behind at equal rate. This is a rough estimate at one QP. Measured on the Mac on VCD ([part 4](../04_mac_tests_of_second_finetune/)): B1 at 16 frames is 1.65 dB below released MLVC (BD-PSNR) with an I-frame every 64 frames and 0.83 dB with one every 32.

### 2. 32-frame clips: much closer to released MLVC

| Run | After 2 epochs | After 10 epochs | After 20 epochs |
|---|---|---|---|
| `r2_control_f32` | 37.39 dB, 151 kbps, growth 1.20 | 37.37 dB, 147 kbps, growth 1.18 | **37.36 dB, 145 kbps (+18 %), growth 1.15**, `UNSTABLE` |
| `r2_b1_f32` | 35.85 dB, 186 kbps, growth 0.78 | 37.35 dB, 145 kbps, growth 0.74 | **37.39 dB, 138 kbps (+11 %), growth 0.72**, stable |

- **Doubling the clip length removes most of the damage:** the control ends 0.96 dB below released MLVC (16 frames: 2.30 dB) at +18 % bitrate (16 frames: +175 %), growth 1.15 (16 frames: 2.51). It stays above the `UNSTABLE` line (0.96) at every check, but mildly, and its numbers hardly move after epoch 6: the 32-frame task keeps it where it is.
- **B1 adapts faster with longer clips** and ends with the same PSNR as the control (37.39 against 37.36 dB) at **5 % fewer bits** (138 against 145 kbps), growth at released MLVC's level.
- **On the 32-frame training clips B1 is still about 1 dB behind the control** (−0.96 dB, +4.1 % bits at epochs 18–19, [`results/training_pairs.csv`](results/training_pairs.csv)), yet on 64-frame chains it is level. The control's lead on short chains is spent on the instability of long ones.

### 3. 24-frame clips: in between

| Run | After 2 epochs | After 10 epochs | After 20 epochs |
|---|---|---|---|
| `r2_control_f24` | 36.82 dB, 205 kbps, growth 2.08 | 36.88 dB, 187 kbps, growth 1.85 | **36.86 dB, 183 kbps (+48 %), growth 1.88**, `UNSTABLE` |
| `r2_b1_f24` | 35.72 dB, 176 kbps, growth 0.77 | 36.97 dB, 131 kbps, growth 0.71 | **37.01 dB, 123 kbps (±0 %), growth 0.69**, stable |

As at 32 frames, the control's numbers settle within the first few checks and then stay put (growth 1.84–1.94 from epoch 4 on). B1 overtakes the control on 64-frame chains after about 8 epochs and ends 0.15 dB above it with **33 % fewer bits**, at released MLVC's bitrate. On the 24-frame training clips B1 is still 0.93 dB behind the control (+4.1 % bits at epochs 18–19), as at 16 and 32 frames.

### 4. Clip length against damage

At the end of training (20 epochs), on the 64-frame check against released MLVC (38.32 dB, 123 kbps, growth 0.64):

| Training clips | Control: PSNR | Control: kbps | Control: growth | B1: PSNR | B1: kbps | B1 against the control |
|---|---|---|---|---|---|---|
| 4 frames (part 1) | broke after 9–27 frames ([part 2](../02_mac_tests_of_first_finetune/)) | up to 9× at QP 26 | — | stable | — | — |
| 16 frames | −2.30 dB | +175 % | 2.51 | −2.28 dB | −22 % | same PSNR, **72 % fewer bits** |
| 24 frames | −1.46 dB | +48 % | 1.88 | −1.31 dB | ±0 % | +0.15 dB, **33 % fewer bits** |
| 32 frames | −0.96 dB | +18 % | 1.15 | −0.93 dB | +11 % | +0.03 dB, **5 % fewer bits** |

- **H1′ holds:** every number of the control improves steadily with the clip length. Extrapolating, a control trained on 64-frame clips, as MLVC's last stage is, would match released MLVC; our 8 GB GPU fits at most 32.
- **B1's advantage over the control shrinks as the control becomes stable** (72 % → 33 % → 5 % fewer bits): B1's gain on long chains is its stability, not better compression.
- **The cost of fine-tuning itself, separate from B1,** is about 1 dB on the 64-frame check even at 32 frames: B1 and the control lose about the same against released MLVC. On VCD with an I-frame every 32 frames, inside the control's training length, this cost disappears: the 32-frame control is 0.25 dB above released MLVC run the same way ([part 4](../04_mac_tests_of_second_finetune/)).

## Why the control breaks even with 16-frame clips

What the data shows: the long-chain behaviour changes completely in the first 2,000 steps; the training loss does not change; the damage is smaller with 32-frame clips; B1 never breaks. Our reading:

1. **The training loss cannot see what breaks.** The loss covers the first 16 frames of a chain; on the 64-frame check the extra bits appear in the second half of the chain (growth 2.5: frames 32–63 need 2.5× the bits of frames 1–31, where released MLVC needs 0.64×). A change that leaves the first 16 frames as good but lets the memory grow slowly is free for the loss. At 32 frames the loss covers half the chain, so much more of the behaviour is constrained.
2. **Every step moves the weights, even when there is nothing to learn.** The model is already at the optimum of the 16-frame task (flat loss), so the gradients are mostly noise. MLVC trains with AdamW, which scales every step to roughly the learning rate per weight regardless of the gradient's size: 2,000 steps at 5·10⁻⁶ can move weights by up to about 0.01 in a direction the 16-frame loss does not care about.
3. **MLVC's long-chain stability sits on a knife edge.** With an unbounded memory (`memory_activation: identity`), whether it stays bounded over 64 frames depends on a balance the network learned in its 64-frame stages. Small random changes are enough to tip it. `hard_tanh` removes the possibility: however the weights move, the memory cannot leave ±1.

Point 1 is supported by the clip-length comparison. Points 2 and 3 were tested afterwards ([part 5](../05_learning_rate_check/)): the control trained for 2 epochs on the same samples at learning rate **0** is identical to released MLVC (38.32 dB, 123 kbps, growth 0.64), so nothing in our pipeline causes the breakdown, the weight updates do. At **5·10⁻⁷**, 10× smaller steps, the same 2,000 steps leave it stable (growth 0.57), with about the same training loss as the broken run. This supports point 2: the size of the steps, not only the clip length, decides whether the memory tips over.

Other differences from MLVC's last stage that could add to the effect, not tested: MLVC trained it at 540p with 384 × 384 patches and batch 8; we train at 360p with 256 × 256 patches and batch 1 (8 GB).

## What this means

- **For the write-up:** MLVC as released cannot be safely fine-tuned on clips shorter than the I-frame period it is used with, at least not at learning rates of 5·10⁻⁶ or more (at 5·10⁻⁷ the first 2,000 steps are safe, [part 5](../05_learning_rate_check/)). The damage is fast (2,000 steps), invisible in the training loss, and grows as the clips get shorter (4 frames: total collapse; 16: +175 % bitrate on 64 frames; 24: +48 %; 32: +18 %). A bounded memory (B1) removes this failure mode entirely; with 32-frame clips B1 and the control end level on 64-frame chains.
- **For the drift question (H2):** the 32-frame pair (`r2_control_f32`, `r2_b1_f32`) is the closest to a fair comparison: both within about 1 dB of released MLVC, trained on the same samples, the control only mildly unstable. With an I-frame every 32 frames the control stays inside the chain length it was trained on. These are the models to test on the Mac.

**What the Mac tests found ([part 4](../04_mac_tests_of_second_finetune/)):** with an I-frame every 32 frames, the 32-frame control is as good as released MLVC on VCD (BD-PSNR +0.25 dB) and drifts no more (55.2 against 54.9 dB), and B1 drifts about 2 dB more than it. With an I-frame every 64 frames, past what the control was trained on, the control drifts much more and B1 limits that. So the 64-frame check's verdicts carry over to the Mac: what makes the difference is stability over the chain, and B1 only helps where the control is unstable.

## What followed

| Step | Where | When | Status |
|---|---|---|---|
| 24-frame group finishes and uploads itself | Lab PC | 30 Nov, 10:41 pm | Done (`models-20261130-2238`) |
| Copy every lab model into the release `lab-gpu-models` | Mac (`mirror`) | 1 Dec | Done |
| Mac tests of the 16- and 32-frame models with an I-frame every 64 and every 32 frames | Mac | 1 Dec | Done: [part 4](../04_mac_tests_of_second_finetune/) |
| Learning rate 0 and 5·10⁻⁷ controls (2 epochs each): does the instability come from the weight updates? | Lab PC, 64 min | 2 Dec | Done: [part 5](../05_learning_rate_check/). Learning rate 0 is identical to released MLVC; 5·10⁻⁷ stays stable on the same samples that broke `r2_control` |

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | `lab3_recipe2.ps1` (the lab pipeline with the new `recipe2` command), `chain_check.py` (the 64-frame check), `analyze_recipe2.py` (tables and figure) |
| [`raw_data/`](raw_data/) | Training logs of every run, memory-test logs, the 64-frame checks, the pipeline log, the upload log, a GPU snapshot |
| [`results/`](results/) | Tables and figure built from the logs |
