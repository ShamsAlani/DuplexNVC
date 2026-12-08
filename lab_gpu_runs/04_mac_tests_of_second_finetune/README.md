# Part 4: Mac tests of the second fine-tune

**What:** the second fine-tune's models (part 3, 20 epochs) converted to Core ML and measured on the M4 Pro Mac with the same procedure as part 2: a sanity check, quality on the VCD clips, and drift between the Neural Engine (NE) and the GPU, this time with **two I-frame periods**: every 64 frames (the baseline's default, B\*) and every 32 frames.
**When:** 1 Dec 2026, 6:05–9:23 pm, unattended.
**Runtime:** 3 h 18 min in all: checkpoints and conversions 4 min (about 1 min per model), sanity checks under 1 min, then 39 min per model for quality and drift (160 jobs: 80 per I-frame period), 5 models.
**Outcome:** **B1 does not reduce drift.** With an I-frame every 32 frames, the 32-frame control is as good as released MLVC run the same way, in quality (BD-PSNR +0.25 dB) and in drift (55.2 against 54.9 dB), and B1 drifts about 2 dB *more* than it at 1 dB lower quality. With an I-frame every 64 frames, past the 32 frames the control was trained on, the control's drift collapses and B1 limits that, but B1 still drifts more than released MLVC. **Drift stays at released MLVC's level exactly as far into the chain as the training clips were long, then grows fast.** No lab model beats released MLVC with its default I-frame every 64 frames.

## Plan, and the criterion fixed beforehand

The same criterion as part 2, fixed before any result: B1 **helps** if its drift gain over the control trained on the same samples is larger than the difference between the two identical 16-frame controls (`r2_control`, `r2_control_s2`, which differ only in their samples), at a quality cost on the VCD clips above −0.2 dB (BD-PSNR against the control).

| Model (part 3, after 20 epochs) | Why it is tested |
|---|---|
| `r2_control_f32`, `r2_b1_f32` (32-frame clips) | **The main comparison:** both within about 1 dB of released MLVC on part 3's 64-frame check, trained on the same samples, the control only mildly unstable |
| `r2_b1` (16-frame clips) | B1 against a clearly unstable control |
| `r2_control`, `r2_control_s2` (16-frame clips) | The noise: two controls that differ only in the training samples |

The 24-frame pair was not tested: it lies between the other two in every part-3 number, and the time went to the second I-frame period instead.

**Why two I-frame periods:** part 3 found that the controls stay stable up to about the clip length they were trained on. With an I-frame every 64 frames (as released MLVC is used in the baseline), the 32-frame control runs 32 frames past what it was trained on; with an I-frame every 32 frames it stays inside. Testing both separates "B1 reduces drift" from "B1 stops a model that runs past its training".

## Procedure

[`scripts/p4_runs.sh`](scripts/), per model, as part 2:

1. **Checkpoint** `<run>_epo19.ckpt` from this repository's release [`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models).
2. **Conversion** to a Core ML bundle at 640 × 368 with MLVC's converter, exactly as baseline experiment 08 (`dmc61sbr_reglu`; B1: `dmc61sbr_reglu_b1`, added to the converter by part 2).
3. **Sanity check:** 30 frames of the first evaluation clip, NE, QP 26; fails if frames are missing or the bitrate is more than twice released MLVC's.
4. **Quality and drift:** baseline experiment 11's job ([`drift_runner.py`](../../baseline/11_correctness_drift_experiment/scripts/)) with the model's bundle ([`scripts/p4_runner.py`](scripts/)): 20 VCD evaluation clips × QP 16/24/32/40, 300 frames, encoder and decoder on the NE and the GPU (4 pairs), structure `main` (I-frame every 64) and `i32` (I-frame every 32, the same as experiment 11's A2 bound). Quality: PSNR-Y of the NE → NE decode against the source. Drift: PSNR-Y of the decode on the other processor against the encoder's own reconstruction, per job the dB of the mean squared difference over the 300 frames (higher = less drift).
5. **Analysis** after each model ([`scripts/p4_tables.py`](scripts/) on the Mac; [`scripts/analyze_part4.py`](scripts/) rebuilds everything from this folder).

Released MLVC is not run again: its numbers are experiment 11's (`mlvc_360p`, same clips, QPs, structures and Mac).

The run went through in one go: every conversion succeeded, every model passed the sanity check, **0 decode failures in 3,200 encoder–decoder pairs** (640 per model), and every repeated decode was identical to the first (16 per model) ([`raw_data/mac/out_p4.txt`](raw_data/mac/out_p4.txt)).

## Results

Every number below is in [`results/`](results/), built by [`scripts/analyze_part4.py`](scripts/) from [`raw_data/mac/`](raw_data/mac/); they are the same as the Mac printed ([`raw_data/mac/as_written_on_the_mac/`](raw_data/mac/as_written_on_the_mac/)).

### 1. Sanity check

| Model | PSNR-Y (dB) | kbps | Against released's bitrate |
|---|---|---|---|
| released MLVC | 39.49 | 262.3 | reference |
| `r2_control_f32` | 38.99 | 220.9 | 0.84× |
| `r2_b1_f32` | 38.09 | 230.0 | 0.88× |
| `r2_control` | 37.40 | 254.3 | 0.97× |
| `r2_control_s2` | 37.32 | 245.8 | 0.94× |
| `r2_b1` | 36.86 | 171.0 | 0.65× |

All pass. After part 1, every control failed this check at 8–9× released MLVC's bitrate; after part 3 none does (30 frames are within every model's stable range).

### 2. Quality on the VCD clips (NE → NE)

![RD curves](results/rd_curves.png)

BD-rate and BD-PSNR against released MLVC, and B1 against its control ([`results/quality.csv`](results/quality.csv)):

| Model | I-frame every 64: BD-rate | BD-PSNR | I-frame every 32: BD-rate | BD-PSNR |
|---|---|---|---|---|
| `r2_control_f32` | +48.7 % | −1.64 dB | **−5.8 %** | **+0.25 dB** |
| `r2_b1_f32` | +31.1 % | −1.12 dB | +20.4 % | −0.82 dB |
| ↳ B1 against its control | −13.7 % | +0.52 dB | +26.3 % | **−1.02 dB** |
| `r2_control` | +468.9 % | −8.00 dB | +85.0 % | −2.80 dB |
| `r2_control_s2` | +451.9 % | −7.78 dB | +80.1 % | −2.66 dB |
| `r2_b1` | +47.7 % | −1.65 dB | +20.2 % | −0.83 dB |
| ↳ B1 against its control | −77.6 % | +6.78 dB | −43.5 % | +2.04 dB |

Each structure is compared with released MLVC run the same way. An I-frame every 32 frames costs released MLVC itself **+51.4 % BD-rate (−1.69 dB)** against its default of every 64, so against released MLVC's default the 32-frame control with an I-frame every 32 is at +42.7 % (−1.48 dB) and B1 at +84.3 % (−2.44 dB) ([`results/quality.csv`](results/quality.csv), `*_vs_released_iframe64`).

- **With an I-frame every 32 frames, the 32-frame control is slightly better than released MLVC with the same structure** (5.8 % fewer bits at the same quality): fine-tuning at the length it is used with costs nothing and gains a little.
- **With an I-frame every 64 frames, the same model loses 1.6 dB**: everything it loses is in frames 32–63 (section 4).
- **B1 costs about 0.8 dB against released MLVC in both structures,** at 16 and at 32 frames: this is B1's own price after 20 epochs (part 3: still about 1 dB behind its control on the training clips). It is not sensitive to the I-frame period, because B1 does not break past its training length.

### 3. Drift between the NE and the GPU

![Drift](results/drift.png)

Mean drift in dB, higher = less drift; in brackets the worst single frame of 80 jobs ([`results/drift.csv`](results/drift.csv); per QP: [`results/drift_by_qp.csv`](results/drift_by_qp.csv)):

| Model | I-frame every 64: NE → GPU | GPU → NE | I-frame every 32: NE → GPU | GPU → NE |
|---|---|---|---|---|
| released MLVC | **51.4** (30.0) | **51.3** (29.7) | 54.9 (39.3) | 54.9 (40.1) |
| `r2_control_f32` | 34.7 (11.4) | 36.9 (18.0) | **55.2** (40.1) | **55.2** (38.0) |
| `r2_b1_f32` | 47.3 (23.5) | 47.6 (22.1) | 52.9 (27.9) | 53.2 (32.8) |
| `r2_control` | 25.3 (7.8) | 27.4 (7.6) | 40.0 (16.3) | 43.9 (16.8) |
| `r2_control_s2` | 26.4 (8.0) | 28.5 (7.8) | 40.5 (16.5) | 44.5 (17.3) |
| `r2_b1` | 42.9 (19.8) | 44.0 (19.7) | 52.8 (25.2) | 53.3 (32.3) |

![Drift per QP](results/drift_by_qp.png)

- **The ranking holds at every QP.** With an I-frame every 32 frames, the 32-frame control drifts as little as released MLVC or less at all four QPs (NE → GPU: 55.7 / 55.8 / 55.2 / 54.1 dB against 55.5 / 55.6 / 54.3 / 54.0 dB at QP 16 / 24 / 32 / 40), and B1 is 1.5–3 dB below both at every QP. With an I-frame every 64 frames the control's drift gets worse as the QP rises (36.5 dB at QP 16, 31.3 dB at QP 40, NE → GPU): coarser coding gives the runaway memory more to amplify. B1 and released MLVC are almost flat across QPs.
- **The two directions differ only where a model runs past its training length** (by 2–4 dB, GPU → NE drifting less; 16-frame control with an I-frame every 32: 40.0 against 43.9 dB). For released MLVC, the 32-frame control with an I-frame every 32 and the 32-frame B1 they agree within 0.4 dB ([`results/drift.csv`](results/drift.csv)).

### 4. Drift along the chain

![Drift along the chain](results/drift_along_chain.png)

Mean of the per-frame drift (dB) over the 20 clips and 4 QPs, NE → GPU, I-frame every 64, by position after the I-frame ([`results/drift_along_chain.csv`](results/drift_along_chain.csv); released MLVC from experiment 11's [`results/drift.csv`](../../baseline/11_correctness_drift_experiment/results/)):

| Model | frame 0 | 1–15 | 16–31 | 32–47 | 48–63 |
|---|---|---|---|---|---|
| released MLVC | 59.0 | 56.5 | 53.1 | 49.4 | 46.3 |
| `r2_control_f32` (32-frame clips) | 59.6 | 57.4 | 54.2 | **43.5** | **30.0** |
| `r2_b1_f32` | 56.8 | 55.0 | 52.5 | 49.1 | 45.2 |
| `r2_control` (16-frame clips) | 59.4 | 57.1 | **41.0** | 26.9 | 20.6 |
| `r2_control_s2` | 59.2 | 57.0 | **41.2** | 27.8 | 21.7 |
| `r2_b1` | 57.3 | 55.6 | 52.8 | 47.8 | 40.7 |

This is the clearest result of the lab runs:

- **Each control drifts like released MLVC, or slightly less, for exactly as many frames as its training clips were long, and then breaks away.** The 16-frame controls drop at frame 16–17; the 32-frame control at frame 32–33. Within its training length the 32-frame control drifts 0.6–1.1 dB *less* than released MLVC.
- **B1 follows released MLVC's curve,** at 32 frames over the whole chain (0.3–2.2 dB below it), at 16 frames up to frame 31, then it falls behind more slowly than its control (40.7 against 46.3 dB at frames 48–63). It starts 2–3 dB below the control (frame 0: 56.8 against 59.6 dB) and stays below it as long as the control is stable.
- So the drift between processors is not caused by the fine-tuning or removed by B1: it is MLVC's normal drift (experiment 11) as long as the model runs within the chain length it was trained for. **Past that length, an unbounded memory turns the small processor differences into fast-growing ones; a bounded memory (B1) keeps them at released MLVC's rate.**

### 5. Decision

The criterion fixed beforehand ([`results/decision.csv`](results/decision.csv)); noise = |`r2_control_s2` − `r2_control`|:

| Structure | Pair | Drift gain of B1 over its control | Noise | BD-PSNR against the control | B1 helps? |
|---|---|---|---|---|---|
| I-frame every 32 | 32f, NE → GPU | **−2.31 dB** (B1 drifts more) | 0.48 dB | −1.02 dB | **no** |
| I-frame every 32 | 32f, GPU → NE | **−2.00 dB** (B1 drifts more) | 0.63 dB | −1.02 dB | **no** |
| I-frame every 64 | 32f, NE → GPU | +12.53 dB | 1.05 dB | +0.52 dB | yes, against an unstable control |
| I-frame every 64 | 32f, GPU → NE | +10.73 dB | 1.05 dB | +0.52 dB | yes, against an unstable control |
| both | 16f, both pairs | +9.4 to +17.6 dB | 0.48–1.05 dB | +2.0 / +6.8 dB | yes, against an unstable control |

- **The fair test is the 32-frame pair with an I-frame every 32 frames:** the only setting where the control is stable over the whole chain. There B1 fails both parts of the criterion: it drifts more and costs 1 dB.
- Every "yes" compares B1 with a control that has run past its training length (sections 3–4). The gain measures the control's breakdown, not a property that would help released MLVC: against released MLVC, B1 drifts more in every setting (I-frame every 64: 47.3 against 51.4 dB; every 32: 52.9 against 54.9 dB).
- The noise is small (0.5–1 dB) next to every effect: the two 16-frame controls agree within 1 dB in quality and drift, so the effects are systematic.

The Mac's own printout labelled the two −2 dB gains "within noise" because its script only tested for gains above the noise; `analyze_part4.py` reports gains below minus the noise as "B1 drifts more". The numbers are the same.

## What this means

1. **L2 (set out in part 3) is refuted:** B1's bounded memory does not reduce the drift between processors. Where the control is stable, B1 drifts about 2 dB more, and against released MLVC it drifts more in every setting. The piecewise-linear functions do not make the NE and the GPU compute more alike; the processors still differ from frame 0.
2. **B1 is a stability fix, not a drift fix.** It removes the failure of fine-tuning MLVC on clips shorter than the I-frame period (parts 2 and 3) and keeps the drift at released MLVC's rate past the training length.
3. **The I-frame period must not exceed the training clip length.** A model fine-tuned on N-frame clips is as good as released MLVC with an I-frame every N frames, and breaks with a longer period. Our 8 GB GPU fits N ≤ 32, and an I-frame every 32 frames costs about 51 % in bitrate against every 64 (released MLVC: −1.69 dB BD-PSNR; the A2 bound `i32`, [`algorithm_enhancements/A2_drift_bounds/`](../../algorithm_enhancements/A2_drift_bounds/)). So none of the lab models is a better codec than released MLVC with its default structure: the closest are B1 at 32 frames with an I-frame every 64 (+31 % BD-rate, 4 dB more drift) and the 32-frame control with an I-frame every 32 (+43 % BD-rate, 3.8 dB less drift).
4. **For DuplexNVC, released MLVC stays the network to use,** and drift stays a matter for the codec level: the A2 drift bounds and choosing where to decode, as the baseline concluded. Fine-tuning MLVC to match its released long-chain behaviour would need 64-frame training clips, more GPU memory than the lab has.
5. **What the lab runs add to the write-up:** MLVC's drift between processors is a property of the processors, not of the unbounded memory; fine-tuning MLVC on clips shorter than its I-frame period breaks its long chains in 2,000 steps without any sign in the training loss; and a bounded memory makes MLVC robust to that, at about 0.8 dB.

**Limits:** 20 VCD clips (single person, little motion), 4 QPs, one M4 Pro, the NE and the GPU only (the CPU, which drifts most in experiment 11, was not tested), one checkpoint per run (epoch 20). The noise is measured on the 16-frame controls only; the 32-frame pair has no second seed.

## Folder contents

| Folder | Contents |
|---|---|
| [`scripts/`](scripts/) | `p4_runs.sh` (the Mac pipeline), `p4_runner.py` (experiment 11's job per model and structure), `p4_tables.py` (the analysis printed on the Mac), `analyze_part4.py` (all tables and figures from this folder) |
| [`raw_data/`](raw_data/) | What the Mac recorded: one result row per job, per-frame PSNR and drift of every job, encoder logs, conversion logs, the sanity bitstreams, the console log |
| [`results/`](results/) | Tables, figures and the summary |
