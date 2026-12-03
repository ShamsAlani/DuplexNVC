# Results and analysis

Built from the complete logs in [`../raw_data/logs/`](../raw_data/logs/) by [`../scripts/analyze_training.py`](../scripts/) (`python3 analyze_training.py`). All runs are finished:

| Runs | Trained | Models (GitHub releases of the lab repository) |
|---|---|---|
| `v1_control`, `v1_b1`: first runs, replayed samples | 20 Nov, 9:21 pm – 21 Nov, 11:40 pm | `models-20261122-1813` (kept for reference only) |
| Queue A: `control`, `b1` | 22 Nov, 6:08 pm – 23 Nov, 8:47 pm | `models-20261123-2054` |
| Queue B+C: `b1gate`, `b2p25`, `b2p75`, `control_s2` | 23 Nov, 8:47 pm – 26 Nov, 2:08 am | `models-20261127-1347` |
| Run 6: `b1` continued to epoch 400 | 26 Nov, 2:08 am – 4:10 pm | `models-20261127-1347` (epochs 300 and 400) |

**Every number here is a training number:** measured on 4-frame training clips, not on the VCD test clips, and silent about drift across processors and about how the models behave over a long chain of frames.

> **Read this first (added after the Mac tests).** The training numbers below are correct, but they missed the most important property of these models. On the Mac, every model with MLVC's unbounded memory (`control`, `control_s2`, `b2p25`, `b2p75`) **breaks after 9–27 frames** of a real video: its memory grows, the bitrate explodes and the quality collapses ([`../../02_mac_tests_of_first_finetune/`](../../02_mac_tests_of_first_finetune/)). Training on 4-frame clips never shows a chain long enough for this to appear, and validation on real videos was off. Only the B1 models stay stable. Read the comparisons below as "how the runs differ on 4-frame clips", not as their quality in use.

## Files

| File | What it holds | Columns |
|---|---|---|
| [`training_cost.csv`](training_cost.csv) | Cost of training on the lab GPU, per queue | `quantity`, `value`, `note` |
| [`training_per_epoch.csv`](training_per_epoch.csv) | Every complete epoch of every run | `run`, `epoch` (from 0), `loss`, `bpp` (latent + hyperprior), `psnr_db`, `s_per_100_steps` — each the mean of the epoch's 10 log lines |
| [`training_summary.csv`](training_summary.csv) | Each run against its control, at the end of training (`span = end`: epochs 160–199) and over the whole run (`all`) | `run`, `compared_with`, `span`, `epochs`, `n_epochs`, `loss`, `bpp`, `psnr_db`, `loss_minus_control`, `loss_diff_sd` (spread of the per-epoch difference), `psnr_minus_control_db`, `bpp_vs_control_pct` |
| [`training_gap_by_block.csv`](training_gap_by_block.csv) | The same comparison in blocks of 20 epochs | `run`, `compared_with`, `epochs`, `control_psnr_db`, `run_psnr_db`, then as above |
| [`training_run6.csv`](training_run6.csv) | B1 over 400 epochs in blocks of 40, against the control's last 40 epochs | `run`, `epochs`, `loss`, `bpp`, `psnr_db`, `psnr_minus_control_end_db`, `bpp_vs_control_end_pct` |
| [`training_parity.csv`](training_parity.csv) | Even against odd epochs, per run | `run`, `epochs`, `even_loss`, `odd_loss`, `odd_minus_even_loss`, `even_psnr_db`, `odd_psnr_db` |
| [`training_curves.png`](training_curves.png) | Loss and PSNR per epoch of every run | — |
| [`training_gap.png`](training_gap.png) | Each architecture change and the second control minus the control, per epoch | — |
| [`training_run6.png`](training_run6.png) | B1 over 400 epochs against the control | — |

![Training curves](training_curves.png)

## Summary

End of training (epochs 160–199) against `control`, from [`training_summary.csv`](training_summary.csv):

| Run | What changes | PSNR | Bitrate | Loss | Verdict from training |
|---|---|---|---|---|---|
| `control_s2` | Nothing (other seeds) | **+0.01 dB** | +0.19 % | +0.0005 | Training noise: up to ±0.07 dB and ±0.8 % per 20-epoch block |
| `b1` | hard_tanh / hard_sigmoid memory | **−0.06 dB** | +0.24 % | +0.0017 | Small, real cost at 200 epochs; within the noise from epoch 200 on (Run 6) |
| `b1gate` | B1 + separate input gate | **−0.11 dB** | +0.19 % | +0.0016 | No gain over B1; possibly slightly worse |
| `b2p25` | I-frame dropout 0.25 | +0.70 dB | −10.7 % | −0.0186 | Not comparable in training: the task itself is easier |
| `b2p75` | I-frame dropout 0.75 | −0.67 dB | +10.4 % | +0.0181 | Not comparable in training: the task itself is harder |

## Analysis

### 1. What a fine-tune costs

| Quantity | Value |
|---|---|
| Time per training step (2 samples × 4 frames, 256 × 256) | **0.23 s** |
| Time per epoch (1,000 steps), including the restart every 2 epochs | **4.0 min** with 2 or 4 runs taking turns; 4.2 min for one run alone |
| One 200-epoch run (200,000 steps) | **13.2 h** on one RTX 3060 Ti (8 GB) |
| Rounds without a failure | 396 of 396 (v1, Queue A, Queue B+C, Run 6) |
| Total GPU time of the finished runs | ≈ 120 h |
| Data preparation, once | ≈ 8 h |

Changing MLVC's network costs about **13 GPU-hours per variant** on a consumer GPU, after an 8-hour one-time data preparation. The whole study ran unattended on one shared lab PC in a week. A GPU with more memory would allow MLVC's own larger batches and longer sequences, so these numbers are an upper bound.

### 2. Training noise: two identical controls

`control_s2` is the control with a different seed schedule, so it sees different samples. Against `control`:

- **At the end of training they agree within 0.01 dB and 0.2 %** (loss +0.0005).
- **Block by block they wander:** −0.07 to +0.03 dB and −0.8 to +0.8 % bitrate per 20-epoch block ([`training_gap_by_block.csv`](training_gap_by_block.csv)). Per epoch, the loss difference has a spread of 0.0036.

This is the yardstick: a difference between two runs that see different samples is real only if it is clearly larger than about **±0.05 dB** over 40 epochs. Runs that see exactly the same samples as the control (B1) can be compared far more precisely (spread 0.0002).

### 3. Replayed samples: the fix works

| Run | Odd − even epoch loss |
|---|---|
| `v1_control`, `v1_b1` (fixed seed) | **+0.0032**, +0.0022 |
| `control`, `b1`, `b1gate`, `b2p25`, `b2p75`, `control_s2` (a seed per chunk) | −0.0016 to +0.0003 |

The first runs restarted every 2 epochs with the same seed, and MLVC does not save its random state, so every chunk drew the same 2 × 2,000 samples. They memorised them: v1's loss kept falling for 200 epochs (0.1649 → 0.1523), while the new control is flat after about 20 epochs (0.1654 → 0.1628). The v1 models are kept for reference only.

### 4. B1 bounded-memory variant: its cost, and Run 6

![B1 and the input gate against the control](training_gap.png)

B1 replaces the memory's tanh and sigmoid with hard_tanh and hard_sigmoid. Swapping the functions under trained weights first breaks the model (−3.4 dB in the first epoch); training then adapts the weights.

| Epochs | B1 − control: PSNR | Bitrate | Compared with |
|---|---|---|---|
| 0 | −3.40 dB | +7.7 % | the control on the same samples |
| 0–19 | −0.65 dB | +1.10 % | 〃 |
| 40–59 | −0.14 dB | +0.40 % | 〃 |
| 80–99 | −0.10 dB | +0.31 % | 〃 |
| 160–199 | **−0.06 dB** | **+0.24 %** | 〃 (spread 0.0002: a real difference) |
| 200–239 (Run 6) | −0.05 dB | −0.09 % | the control's epochs 160–199 |
| 240–279 | −0.03 dB | +0.03 % | 〃 |
| 280–319 | −0.02 dB | −0.07 % | 〃 |
| 320–359 | −0.02 dB | −0.40 % | 〃 |
| 360–399 | −0.06 dB | −0.74 % | 〃 |

![Run 6](training_run6.png)

- **At 200 epochs B1 costs 0.06 dB at +0.24 % bitrate,** about a 1 % rate penalty, and the difference is real: both runs saw the same samples and B1 is worse in every one of the last 40 epochs.
- **With twice the training the cost falls into the noise.** From epoch 200 on, B1 is within 0.02–0.06 dB of the control's end and uses 0.1–0.7 % fewer bits. These later blocks are compared with the control's last 40 epochs (the control was not trained further), so the ±0.05 dB yardstick applies: B1 at 400 epochs is not measurably worse than the control at 200.
- **The PSNR gap follows the same curve in v1 and Queue A** (−0.071 against −0.058 dB at 200 epochs), so it does not depend on how samples were drawn.

**Meaning.** B1's price is small and shrinks with training: about 1 % in rate at 200 epochs, nothing measurable at 400. Drift costs 3–7 % in bitrate when the GPU and the Neural Engine are mixed, and 7–20 % with the CPU ([`baseline/11_correctness_drift_experiment`](../../../baseline/11_correctness_drift_experiment/)). If B1 removes a good part of that drift on the Mac, it is clearly worth it; the B1 checkpoints at epochs 200 and 400 are the ones to test.

### 5. The input gate (`b1gate`)

`b1gate` adds a separate input gate to B1: the memory update becomes `m = f·m + i·s` instead of `m = f·m + (1 − f)·s`. It starts exactly equal to B1 (the new gate begins as `1 − f`).

- **End of training: −0.11 dB and +0.19 % against the control,** with the same loss as B1 (+0.0016 against +0.0017).
- **It sees different samples from the control and B1.** Its extra channels consume random numbers when the model is built, so its random sequence shifts; its comparison is therefore as noisy as `control_s2`'s (per-epoch spread 0.0024).
- **Over the last 100 epochs it stays 0.09–0.12 dB below the control in every 20-epoch block,** outside the −0.07 to +0.03 dB range of the second control, and about 0.05 dB below B1.

**Meaning.** The input gate brings **no gain** over B1 in training and may cost a little more. Whether it does anything for drift is a Mac question, but it is not the candidate to start with.

### 6. I-frame dropout (`b2p25`, `b2p75`)

I-frame dropout decides how often a training sequence starts without an I-frame (MLVC: half the time). Starting without one is harder, so changing the dropout changes **the training task itself**: with 0.25 the average sample is easier (+0.70 dB, −10.7 % bits, lower loss), with 0.75 harder (−0.67 dB, +10.4 %). The two runs are almost exactly symmetric around the control, which is what that explains. They are left out of the difference figure for this reason.

**Meaning.** Training numbers cannot judge B2. The test is on the VCD clips with the normal I-frame structure, and especially recovery when a key frame is missing or lost; the 200-epoch checkpoints of both runs are in the release.

## What happened next

The plan at the end of training was to test `control_epo199` against `b1_epo199` and `b1_epo399` on the Mac, under the success criterion fixed beforehand (a change helps if it reduces drift by more than the control-to-control difference, at a VCD quality cost below about 0.2 dB). That test, [`../../02_mac_tests_of_first_finetune/`](../../02_mac_tests_of_first_finetune/), found that the controls could not be measured at all, because they break on long chains, and traced the cause to this recipe's 4-frame clips and high learning rate. The second fine-tune, [`../../03_second_finetune_long_clips/`](../../03_second_finetune_long_clips/), changes exactly those two things; its Mac tests ([`../../04_mac_tests_of_second_finetune/`](../../04_mac_tests_of_second_finetune/)) answered the drift question (B1 does not reduce drift), and the learning-rate check ([`../../05_learning_rate_check/`](../../05_learning_rate_check/)) confirmed that the breakdown comes from the weight updates.

What still holds from this analysis:
- **The cost of a fine-tune** (section 1) and **the size of training noise** (section 2) are properties of the pipeline, not of the recipe.
- **The replayed-samples bug and its fix** (section 3) apply to any training restarted in chunks with MLVC's code.
- **B1's small cost on 4-frame clips** (section 4) is real, but it measures the wrong thing: on the Mac, B1 at epoch 199 is 1.66 dB below released MLVC (BD-PSNR on VCD), and B1 at epoch 399 2.56 dB, so more training on this recipe moves the model further from released MLVC, not closer.
- **The input gate** (section 5) also lost on the Mac (−4.41 dB BD-PSNR against released MLVC; on the NE 1.8 dB worse than on the GPU, with a decode that is not repeatable) and is not pursued.
- **I-frame dropout** (section 6): both B2 models break on long chains like the control, so they could not be judged.
