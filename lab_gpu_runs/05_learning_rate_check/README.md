# Part 5: learning-rate check (why the 16-frame control breaks)

**What:** two short fine-tunes of the 16-frame control from part 3, on exactly the same training samples, differing only in the learning rate: **0** and **5·10⁻⁷**. Each gets part 3's 64-frame check against released MLVC after 2 epochs, the point at which part 3's control (learning rate 5·10⁻⁶) had already broken.
**When:** 2 Dec 2026, 3:54–4:59 pm, on the lab PC, unattended.
**Runtime:** 64 min: 31 min per run (2 epochs of 1,000 steps at about 0.88 s per step, then the 64-frame check), plus the upload of the logs.
**Outcome:** with learning rate 0 the model is **identical to released MLVC** in every number, so our training setup changes nothing by itself. With 5·10⁻⁷ it **stays stable** (growth 0.57, against 4.01 at 5·10⁻⁶ on the same samples). **The instability of part 3 comes from the size of the weight updates**, not from the pipeline and not from the 16-frame clips alone, and the training loss cannot tell the stable run from the broken one.

## Why this test

Part 3's 16-frame control broke within its first 2 epochs (growth 4.01 at the first check) and never recovered. Two explanations remained open, and either would weaken parts 3 and 4:

| Question | If yes | Test |
|---|---|---|
| Does our training setup break MLVC by itself (data loading, the settings file, saving and reloading the checkpoint, the check)? | The instability is a bug of ours, not something the network learned | Train with learning rate **0**: every step runs, but no weight can change |
| Does even the gentlest fine-tuning on 16-frame clips break it? | The clip length alone is the cause, whatever the learning rate | Train with **5·10⁻⁷**, the lowest learning rate MLVC itself used (the end of its own training) |

## Procedure

[`scripts/lab4_final.ps1`](scripts/) `final`, which is part 3's [`lab3_recipe2.ps1`](../03_second_finetune_long_clips/scripts/) with one more command:

1. Writes part 3's settings for 16-frame clips (`ft2.yaml`: batch 1, 1,000 samples per epoch, 256 × 256 patches, I-frame dropout 0.5).
2. Trains `r2_control_lr0` (learning rate 0) and then `r2_control_lr5e7` (learning rate 5·10⁻⁷) from released MLVC for 2 epochs, with the **same seed as part 3's `r2_control` for its first 2 epochs (700002)**, so all three runs see the same samples in the same order. The only difference between the three is the learning rate.
3. Runs part 3's 64-frame check ([`chain_check.py`](../03_second_finetune_long_clips/scripts/)) on each checkpoint after epoch 2: 4 training sequences, 64 frames each as one chain at QP 26; mean PSNR-Y and kbps, and the **growth** (kbps of frames 32–63 over frames 1–31; `UNSTABLE` above 1.5× released MLVC's 0.64).
4. Pushes the logs to the lab repository after each run.

The checkpoints were not uploaded: the learning-rate-0 model is released MLVC's weights, and both are 2-epoch diagnostics, not models to use.

## Results

![Learning-rate check](results/lr_check.png)

[`results/lr_check.csv`](results/lr_check.csv), built by [`scripts/analyze_lr_check.py`](scripts/) from [`raw_data/logs/`](raw_data/logs/):

| 16-frame control after 2 epochs, same samples | PSNR-Y | kbps | Growth | Largest memory value | Verdict | Training loss, 2nd epoch |
|---|---|---|---|---|---|---|
| released MLVC (no fine-tuning) | 38.32 dB | 123 | 0.64 | 7.0 | reference | — |
| learning rate **0** | 38.32 dB (±0.00) | 123 (±0 %) | 0.64 | 7.0 | stable, **identical** | 0.158 |
| learning rate **5·10⁻⁷** | 37.45 dB (−0.87) | 94 (−24 %) | **0.57** | 6.9 | **stable** | 0.147 |
| learning rate **5·10⁻⁶** (part 3's `r2_control`) | 35.72 dB (−2.59) | 316 (+156 %) | **4.01** | 7.1 | `UNSTABLE` | 0.145 |

![Training numbers of the three runs](results/training_loss.png)

Training loss, bits per pixel and PSNR on the training clips per epoch: [`results/training_loss.csv`](results/training_loss.csv). The three curves rise and fall together, step for step: they were trained on the same samples in the same order, as intended. Both fine-tuned runs move from released MLVC (learning rate 0) to fewer bits per pixel and a lower loss on the training patches, almost identically; the run that breaks on long chains is only 0.002 below the stable one.

1. **Learning rate 0 reproduces released MLVC to the last digit.** 2,000 training steps ran, every sample was loaded and coded, the checkpoint was saved and reloaded into the check, and nothing changed. So the training setup, the settings and the check are sound: whatever breaks the controls is learned.
2. **At 5·10⁻⁷ the same 2,000 steps on the same samples leave the model stable.** Its bitrate falls along the chain like released MLVC's (growth 0.57), its memory stays at released MLVC's size (6.9), and it moves to a lower-rate point (−24 % bits, −0.87 dB at the same QP). With one QP this cannot be turned into a BD number; it is not a breakdown.
3. **At 5·10⁻⁶ (10× larger steps), the same samples break it** (+156 % bits, growth 4.01). So in the 16-frame case it is the size of the updates that pushes the unbounded memory past what it can recover from.
4. **The training loss does not see any of this.** The broken run has the *lowest* training loss of the three (0.145, against 0.147 for the stable run), as in part 3: on 16-frame clips the loss rewards what the network does in frames 1–15 and never sees frame 32.

## What this means for the earlier parts

- **The instability depends on both the clip length and the learning rate.** Part 3 showed that at 5·10⁻⁶, longer clips break the control less (+175 % / +48 % / +18 % at 16 / 24 / 32 frames). This part shows that at 16 frames, a 10× lower learning rate does not break it in the first 2,000 steps. MLVC's own training used 5·10⁻⁷ only with long clips at the very end, which is consistent with both.
- **This changes how to fine-tune MLVC, not the answer about drift.** Part 4's drift result was measured against controls that were stable over their chain (the 32-frame control with an I-frame every 32 frames), and there B1 did not drift less. A control that stays stable because of a low learning rate is the same situation: B1's advantage is stability, and a low learning rate is another way to get it.
- **B1's stability advantage was measured at 5·10⁻⁶ and above.** At 5·10⁻⁷ the control may not need B1 at all.

**Limits:** 2 epochs only. Part 3's control was already broken at its first check (epoch 2), so 2 epochs are enough to see the difference, but whether 5·10⁻⁷ stays stable over 20 epochs, and what it does to quality on VCD and to drift on the Mac, was not tested: the lab time ended here. One seed, 4 sequences, one QP. A full 20-epoch fine-tune at 5·10⁻⁷ on 16-frame clips (about 5 h on the lab PC), with part 4's Mac tests, is the next step if this work continues.

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | `lab4_final.ps1` (the lab pipeline with the `final` command), `analyze_lr_check.py` (tables and figure) |
| [`raw_data/`](raw_data/) | The two training logs, the 64-frame check results and the pipeline log, as the lab PC wrote them |
| [`results/`](results/) | `lr_check.csv`, `training_loss.csv`, `lr_check.png`, `training_loss.png` |
