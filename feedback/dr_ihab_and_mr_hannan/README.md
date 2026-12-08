# Feedback from Dr. Ihab and Mr. Hannan: action items

**Feedback from:** Dr. Ihab (17 November 2026) and Mr. Hannan, who collaborated with us on the research perspective of the project.
**Status updated:** 8 December 2026.

For each point this page gives the feedback and what we did about it, with the results and the folder in this repository that holds them.

**Status key:** ✅ addressed

| # | Point | From | Status |
|---|---|---|---|
| 1 | [One coherent story](#1-one-coherent-story) | Dr. Ihab | ✅ |
| 2 | [Cross-generation comparison](#2-cross-generation-comparison) | Dr. Ihab | ✅ |
| 3 | [A reason behind every finding](#3-a-reason-behind-every-finding) | Dr. Ihab | ✅ |
| 4 | [Characterization first](#4-characterization-first) | Dr. Ihab | ✅ |
| 5 | [A controller that depends on the system](#5-a-controller-that-depends-on-the-system) | Dr. Ihab | ✅ |
| 6 | [The face example, with numbers](#6-the-face-example-with-numbers) | Dr. Ihab | ✅ |
| 7 | [The detector's cost counted](#7-the-detectors-cost-counted) | Dr. Ihab | ✅ |
| 8 | [Clear answers on how resolution works](#8-clear-answers-on-how-resolution-works) | Dr. Ihab | ✅ |
| 9 | [A platform section](#9-a-platform-section) | Dr. Ihab | ✅ |
| 10 | [Ride the novelty](#10-ride-the-novelty) | Dr. Ihab | ✅ |
| 11 | [Rate–distortion–energy comparison and more than one device](#11-ratedistortionenergy-comparison-and-more-than-one-device) | Mr. Hannan | ✅ |

---

## 1. One coherent story

Every experiment answers one question: where and how to run MLVC in a two-way call on a laptop.

**Feedback**
- The GPU/CPU scheduling work and the face-based adaptation should not read as two separate ideas.
- All parts of the project should push toward one outcome, told as one deep, coherent story.

**What we did** ✅
- **One question, one method:** the final report asks one question throughout and follows one method: the baseline (released MLVC as a two-way call), four research questions and five hypotheses drawn from it, one controlled modification at a time, a quantitative experiment for each, and an analysis that says whether each modification improves on the baseline.
- **The five hypotheses:** scheduling and placement (H1), drift (H2), key frames and long-term references (H3), chip generations (H4), and an energy- and content-aware controller (H5).
- **One system:** DuplexNVC = send pipeline + receive pipeline + controller, with resource allocation (which processor runs each task, and when) as the main thread (see [Dr. Daoud's feedback](../dr_daoud/README.md)). Placement and faces are one study: the controller's inputs are the peer's decoder, the energy state, the faces and this chip ([`controller/`](../../controller/)).
- **Where the Lab GPU Runs and E3 sit:** both are main results. The network fine-tuning with bounded memory is the third remedy tested under H2 (drift), reported as a modification that does not improve on the baseline: it stays stable but drifts no less, which shows that drift has to be handled outside the network. E3 (recovering from a lost frame with a long-term reference) is tested under H3 and improves on the baseline.
- The scalability study (resolution as problem size, multi-party calls) was removed so it does not pull the story apart.

---

## 2. Cross-generation comparison

Several Apple Silicon generations compared, with why newer chips run MLVC better.

**Feedback**
- Our M4 being faster than the MLVC paper's M3 Pro is itself a finding.
- Explain why: whether the Neural Engine, memory bandwidth or on-chip memory is the bottleneck.
- Turn this into insights for the community and for future chip generations.

**What we did** ✅
- **Chips:** M1 (MacBook Air), M4 Pro (MacBook Pro 14-inch, the reference), M4 Max (MacBook Pro 16-inch), and the M3 Pro numbers from the MLVC paper ([`crosschip/`](../../crosschip/)).
- **Speed:** the M4 generation takes 0.66–0.76 of the M3 Pro's time and the M1 1.6× the M4 Pro's time for the same networks.
- **Why, tested:** the M4 Max has twice the M4 Pro's memory bandwidth (546 vs 273 GB/s) but the same Neural Engine, and runs every network on the NE within 2.3 % of the M4 Pro, with the same sharing speedup (S = 1.11) and energy (64.7 vs 65.3 mJ per frame pair). So on the M4, **the Neural Engine itself sets MLVC's speed, not memory bandwidth.** A competing memory load slows the encoder by 4.1 % (M4 Max), 4.4 % (M4 Pro) and 18.8 % (M1): bandwidth mattered on the M1 and stopped mattering on the M4.
- **Where the bigger chip does change the answer:** the M4 Max's 40-core GPU is 1.6–1.75× faster, which turns full MLVC 720p and MLVC-S 1080p (encoder on the GPU, decoder on the NE) from 15 into 30 fps.
- **Decoding across chips:** every M4 Pro frame decodes bit-identically on the M1 and the M4 Max Neural Engines.
- **One runtime, three chips:** DuplexNVC encodes the baseline's bitstream byte for byte on the M1, the M4 Pro and the M4 Max, and the M1 held MLVC-S 720p at 30 fps in the real M1–M4 Pro calls.
- **Insights for the next generations** (final report, Discussion, "Lessons for future chips"; also the closing slide of the presentation):
  - A two-way call would gain more from an NE that runs two models at once than from more bandwidth: the ceiling is S = 1.99 and today's NE reaches 1.11.
  - Clock policy matters for paced, real-time inference: clocks that drop between frames cost more latency than a slower NE, and keeping them up costs 40–80 mJ per frame pair.
  - NE decoding is already bit-identical across chips of one vendor, so the remaining drift is between processor types, which argues for one exact arithmetic across the NE and the GPU.
  - A larger GPU is the only path to 720p–1080p two-way calls with full MLVC, at 13–18× the baseline's energy.

---

## 3. A reason behind every finding

What we saw, why, how we tested it, and the crossover points.

**Feedback**
- Results that cannot be told apart are a gap, not a finding.
- Explain why both networks on the Neural Engine perform as they do: capacity, memory, compute, bandwidth, footprint or cache.
- Find the crossover points where the best choice flips (for example, a bandwidth threshold), and explain the mechanism behind each, rather than reporting only the best combination.

**What we did** ✅
- **Latency reframed with evidence:** every feasible setting keeps its slowest 1 % of frames within 24–31 ms at 30 fps, so the real limit is frame rate, energy and bitrate, not latency (experiment 09).
- **Why both networks on the NE give only S = 1.11:** three explanations were tested in the baseline.
  - Switching cost: taking turns costs 11.81 ms against 11.80 ms for the two networks run alone, so switching is free.
  - Memory bandwidth: +4.4 % under 217 GB/s of competing traffic (experiment 12), and the M4 Max with twice the bandwidth gives the same S = 1.11.
  - Interleaving: two equal networks taking turns predict a slowdown of about 2 per network (measured 1.8) and an S that does not move with the size of the work; S stays at 1.08–1.15 while the work grows 9.6-fold. **The NE serves the two networks almost one after the other.**
- **The fix that follows from the mechanism (D6 and the three parallel task placement study):** starting the decoder half a frame period after the encoder removes every late frame and lowers the slowest frames by 5–12 ms at no energy cost, and brings three more settings to 30 fps on the NE alone, also with the controller's face detection running.
- **Crossover points** (final report, Discussion, with a decision table):
  - Keep both networks on the NE, staggered by half a period, while they keep up (3–7× cheaper than any GPU placement); beyond that, move the **encoder** to the GPU and keep the decoder on the NE.
  - Bitrate: below about 120 kbps full MLVC at 360p (B\*) is best; above it MLVC-S 540p; 720p overtakes 540p from about 140 kbps.
  - Faces: the furthest participant's face dropping below 64 px at the coded resolution raises the resolution.
  - Memory bandwidth: limits the M1 (+18.8 %), not the M4 (+4.1–4.4 %).
  - GPU size: with a 40-core GPU (M4 Max) two more settings reach 30 fps.
  - The peer: when the other laptop decodes on a different kind of processor, drift appears; encode on the peer's decoder processor or switch on A2.
  - Energy state: in Low Power Mode a GPU encoder makes 18–20 % of frames late, so the GPU is not used there.
- **Every result as observation, explanations, test and verdict:** each analysis section of the final report states what was seen, the competing explanations, the test that separates them, and a verdict on the hypothesis.

---

## 4. Characterization first

The measurements carry the work, and the controller is a light layer on top.

**Feedback**
- The project's weight comes from a thorough characterization.
- The adaptation added on top must produce a measurable effect.

**What we did** ✅
- About 74 hours of baseline measurement in 12 experiments ([`baseline/`](../../baseline/)), plus the system measurements, the Algorithm Enhancements and the cross-chip study: about 430 hours of machine time in all.
- The controller is built on those measurements, and its effect is measured:
  - **Offline** (E1b, 18 multi-person windows): MLVC-S 540p + A1 uses **32 % less chip energy than B\*** (52.3 vs 77.0 mJ per frame pair) with 16.6 % fewer bits for the same face LPIPS; the full controller, which also raises the resolution for small faces, uses 15 % less on AC.
  - **Live** (D11, 5-minute calls in the DuplexNVC runtime, median of 3): **27 % less chip energy than B\* in Low Power Mode and 29 % less on battery**, and 18 % less whole-laptop energy on battery (230 vs 282 J per minute).

---

## 5. A controller that depends on the system

Decisions use the chip's compute, memory and GPU, not just the faces.

**Feedback**
- The decision should depend on where things run and what the system has: a laptop with a large GPU may decide differently from one without.
- Inputs should include the available compute, memory and bandwidth as well as the faces, making it system-level research.
- The paper should give a holistic view of the system setup and the placement combinations.

**What we did** ✅
- **What the controller reads and decides** ([`controller/README.md`](../../controller/README.md)):
  - **The other laptop:** at call start each side sends its chip and where its decoder runs (peer agreement); A2's drift bound is switched on for a stream whose encoder runs on a different kind of processor than the peer's decoder.
  - **The energy state** (AC, battery, Low Power Mode) caps the resolution.
  - **The content:** the furthest participant's face sets the lowest resolution that codes it well.
  - **This chip:** a timing guard drops the setting when the chip cannot sustain it (median send or receive time over 30 frames above 33.3 ms).
  - The schedule and placement follow from the measurements: both networks on the NE, the decoder half a frame period later.
- **The large-GPU example happens in our data:** with the M4 Max's big GPU, a GPU encoder reaches 30 fps at full MLVC 720p and MLVC-S 1080p; on the M4 Pro it does not; on the M1 even B\* is borderline when the networks share the NE. The decision table in the final report gives the choice per chip.
- **Across two laptops:** decoding on a different processor than the encoder costs 3–20 % bitrate (experiment 11), so both ends agree on a placement, with A2's bound when they differ.
- **Live, in the C++ call program:** the controller runs inside the DuplexNVC runtime (D11 in three energy states; real calls between an M1 and an M4 Pro over the internet).
- **System setup in the paper:** a figure of the chip (which processors share one memory), a task graph of the call (which task runs where, and which can run in parallel), and the time and speedup of every encoder/decoder placement.

---

## 6. The face example, with numbers

One close face gives low resolution and energy; many or distant faces need higher resolution.

**Feedback**
- One large face close to the camera: low resolution, acceptable quality, low energy.
- Many faces: higher resolution to keep quality, at higher energy.
- Show both scenarios with measured quality and energy.

**What we did** ✅
- **Data:** 11 stock clips and 6 call clips we recorded; every face-size group is covered (246 faces under 32 px and 236 at 32–63 px at 360p from the stock clips, 129 at ≥ 128 px from our call clips) ([`controller_data/`](../../controller_data/)).
- **Both scenarios, measured** (E1b, 720p step on the NE, chip energy on AC; a table in the final report's controller analysis). BD-rate is against B\* (77.0 mJ), negative is better:

  | Content | Setting used | Energy (mJ per frame pair) | Display PSNR-Y | Face LPIPS |
  |---|---|---|---|---|
  | 1–2 close faces (our 7 call windows) | MLVC-S 540p on every frame | 52.3 (−32 % vs B\*) | +9.6 % (−0.08 dB at equal bitrate) | −16.5 % |
  | Groups and small faces (11 stock windows), 540p only | MLVC-S 540p | 52.3 | −12.7 % | −16.4 % |
  | Groups and small faces, controller | 720p on 36 % of frames | 74.9 (+43 % vs 540p) | −15.6 % | −23.9 % |

- One close face: low resolution, low energy, and a picture close to the baseline's. Small faces: higher resolution and higher energy, for 2.9 points of BD-rate in display PSNR-Y and 7.5 points in face LPIPS over staying at 540p.
- Running the 720p step on the NE is what makes the second scenario affordable: with it on the GPU (E1) the same rule used 1.8–2.1× the energy and lost most of the quality gain, so that design was dropped.
- What sets the resolution in our rule is the **furthest** participant's face size, not the number of faces: one person far from the camera needs the same resolution as a group.

---

## 7. The detector's cost counted

Detection must cost less energy than it saves.

**Feedback**
- Account for the overhead of detecting faces; if it is power-hungry, running everything at the highest resolution would be the simpler answer.
- Show that detection is lightweight and that the saving remains after paying for it.

**What we did** ✅
- **Cost measured inside a live call (Step 7):** Apple Vision face and body detection every 15 frames costs **0.63 ms and +0.75 mJ per frame pair (+1 %)**, with no late frames and no change in the slowest frames ([`system_measurements/step7_scene_analyzer_cost/`](../../system_measurements/step7_scene_analyzer_cost/)).
- **As the controller uses it (D5):** inside the runtime the NE is the fastest and cheapest unit for detection (8.4 ms median per detection, against 18.3 ms on the GPU and 26.4 ms on the CPU), detecting every 10 frames instead of 30 costs about 1 mJ (2 %), and every unit kept the call at 0 % late frames.
- **Against the saving:** the detector costs 0.75 mJ per frame pair against a saving of 8–11 mJ over B\*, so it pays for itself about ten times.
- **Against the alternative (everything at the highest resolution that holds 30 fps on the NE):** MLVC-S 720p costs 109 mJ per frame pair; the controller averages 52.3 mJ on our call clips and 65.6 mJ over all 18 windows.
- **Detectors compared:** faces catch 5 of 5 events on our call clips; bodies 4 of 5 with 9 false events, so body detection was dropped and the controller uses faces only.

---

## 8. Clear answers on how resolution works

Trained once, downscaled before encoding, switched at key frames, safe default defined.

**Feedback**
- Know exactly how MLVC handles resolution: whether it is trained for one or several resolutions, and whether it downscales internally.
- Explain how the number of people and their distance are found, whether resolution can be changed during a call, and how the pipeline looks from camera to encoder.

**What we did** ✅
- **One model:** MLVC is trained once and the same weights run at every resolution; only the compiled Core ML file is made per resolution.
- **No internal downscaler:** we downscale before the encoder (Lanczos), as the MLVC paper does in its tests.
- **Switching:** a new setting starts at the next frame, which is coded as an I-frame, with the new model already loaded. Keeping both models loaded gives no dropped frame (worst frame 27.7 ms) against 2–3 dropped frames (126.7 ms) when the model is loaded at the switch, for about 60 MB. A forced key frame on a join or leave without a setting change does not pay (A3).
- **People and distance:** a separate light detector (Apple Vision) runs on the encoder's own frame every 10th frame; face height stands in for distance (no depth). Every face in our call clips is found at 360p (Step 7).
- **Safe default:** a call starts at **MLVC-S 540p** (both networks on the NE), the cheapest good setting ([`controller/README.md`](../../controller/README.md), rule 5).

---

## 9. A platform section

What the Neural Engine is, with specs for every Mac used.

**Feedback**
- The paper needs a section explaining the Neural Engine to a reader who has never heard of it, with the specifications of each device, since the title names the device.

**What we did** ✅
- **The section is in the final report** ("Apple Silicon and the Neural Engine"): what the NE is (Apple's fixed-function neural processing unit for 16-bit networks), how work reaches it (only through Core ML, whose compute-unit setting never excludes the CPU, so we trace where every operation runs), how it shares one memory with the CPU and the GPU, and the media engine that today's calls use.
- **A chip figure and a spec table** for the M1, the published M3 Pro, the M4 Pro and the M4 Max: CPU, GPU and NE cores, peak NE TOPS, memory, bandwidth and macOS version.
- Specs recorded: M1 (MacBook Air, 8 GB, 68 GB/s), M4 Pro (MacBook Pro 14-inch, 24 GB, 273 GB/s), M4 Max (MacBook Pro 16-inch, 16 CPU / 40 GPU / 16 NE cores, 64 GB, 546 GB/s).

---

## 10. Ride the novelty

The first study of the new MLVC codec in a two-way call.

**Feedback**
- Frame the work as the first characterization of a new codec that the community wants to understand.
- Give insights on where to run it on today's computers and how that differs from earlier ones.

**What we did** ✅
- The abstract and the introduction state that this is the first full-duplex study of MLVC, and the first contribution is the first full-duplex characterization of a learned video codec on a laptop, across three chips and the published M3 Pro.
- The introduction quotes MLVC's own authors: simultaneous encoding and decoding on one device "remains challenging", and power is "likely to become the next optimization frontier". That is exactly our project.

---

## 11. Rate–distortion–energy comparison and more than one device

Mr. Hannan collaborated with us on putting the work into a research perspective. His feedback had three parts.

### 11a. A fair rate–distortion–energy comparison

**Feedback**
- The most interesting result so far is that MLVC-S at 540p uses less energy than full MLVC at 360p.
- PSNR measured at 360p cannot be compared directly with PSNR measured at 540p to decide which gives the better displayed video; the comparison has to be fair.

**What we did** ✅
- **Every setting is scored at the displayed size.** Experiment 10 decodes each setting and upscales it to the display (1920×1080, Lanczos) and measures it against the 1080p original, so 360p, 540p and 720p are compared on the same displayed picture ([`baseline/10_quality_per_setting_experiment/`](../../baseline/10_quality_per_setting_experiment/)).
- **Three metrics:** display PSNR-Y (the whole picture), face PSNR-Y and face LPIPS (inside the faces, on the same face boxes for every setting).
- **Same method as the baseline:** quality at equal bitrate and BD-rate with PCHIP on log bitrate, only where the curves overlap, with no extrapolation. The analysis reproduces experiment 10's 46 BD-rates and 90 equal-bitrate values with zero difference.

### 11b. Full RD–energy curves: a large network at low resolution, or a small network at high resolution?

**Feedback**
- Full rate–distortion–energy curves are needed to answer: at the same bitrate and energy budget, is a large network at low resolution or a small network at higher resolution better?

**What we did** ✅
- **The RDE rate–distortion–energy analysis** answers exactly this question ([`controller/RDE_rate_distortion_energy_analysis/`](../../controller/RDE_rate_distortion_energy_analysis/)).
  - **Curves:** 9 settings (full MLVC and MLVC-S, 360p to 1080p, NE and GPU placements) × 5 QPs × 20 clips, quality at the displayed size, energy per frame pair measured at every QP.
  - **Outputs:** RD curves labelled with energy, quality at 170–1000 kbps, BD-rates against B\* and against MLVC-S 540p, the crossing points, and the quality–energy front.
- **The answer, at the same bitrate and energy budget:**

  | Budget | Better choice | Evidence |
  |---|---|---|
  | About 45–65 mJ, below about 120 kbps | Large network at low resolution (full MLVC 360p, B\*) | B\* better on all three metrics up to the crossing (119 kbps display PSNR-Y, 103 kbps face LPIPS) |
  | About 45–65 mJ, about 120–230 kbps | Small network at higher resolution (MLVC-S 540p), except face PSNR-Y | +0.5 dB display PSNR-Y at 170 kbps at **32 % less energy** (43 vs 63 mJ) |
  | About 45–65 mJ, above about 230 kbps | MLVC-S 540p on all three metrics | +1.24 dB display PSNR-Y at 287 kbps; B\* stops at 384 kbps |
  | About 110 mJ | MLVC-S 720p on the NE, above about 110–140 kbps | −14.8 % BD-rate (display PSNR-Y) and −13.4 % (face LPIPS) against MLVC-S 540p, for 2.5× its energy |
  | Any budget | Never a network on the GPU | 3–6× the energy of MLVC-S 720p on the NE for no better quality |

- **Over the whole range:** MLVC-S 540p needs 4.3 % fewer bits than B\* for the same display PSNR-Y and 11.8 % fewer for the same face LPIPS; B\* keeps the advantage on face PSNR-Y (−13.6 %). The report gives this trade-off, not a single winner.
- **The controller on the same curves:** on the 18 multi-person windows the E1b controller uses 15 % less energy than B\* (65.6 vs 77.0 mJ) and needs 4–6 % fewer bits for display PSNR-Y and 22 % fewer for face LPIPS.

### 11c. More than one device

**Feedback**
- The baseline experiments are well done and the measurements will be useful.
- A publication should show the results on more than one device.

**What we did** ✅
- **Three of our own Macs, three chips, two generations,** plus the published M3 Pro ([`crosschip/`](../../crosschip/)):

  | Mac | Chip | Role |
  |---|---|---|
  | MacBook Pro 14-inch | M4 Pro | the reference: the baseline and every system measurement |
  | MacBook Pro 16-inch | M4 Max | same NE, 2× the bandwidth, 40-core GPU |
  | MacBook Air | M1 | an older generation, 1.6× slower |
  | (MLVC paper) | M3 Pro | the published numbers |

- **The same experiments on each chip:** timing, energy, placement, contention and decoding (experiments 03, 04, 06, 09 and 12), and the DuplexNVC runtime against the chip's own baseline (D0 on the M4 Pro, D10 on the M4 Max and the M1). The runtime reproduces each chip's B\* (energy within 0.3 % on the M4 Max and the M1) and encodes the same bitstream byte for byte on all three.
- **Real calls between two different laptops** (E2, over the internet): M1 ↔ M4 Pro and M4 Max ↔ M4 Pro, with the controller running live on both ends ([`E2_real_call_test/`](../../E2_real_call_test/)).
- **What changes across devices is reported, not hidden:** the M4 Max's GPU brings two more settings to 30 fps; memory contention slows the M1 by 18.8 % against 4.1–4.4 % on the M4; and the controller's timing guard drops a setting a chip cannot sustain.
