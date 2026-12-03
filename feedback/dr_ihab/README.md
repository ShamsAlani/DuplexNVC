# Feedback from Dr. Ihab: action items

**Meeting:** 17 November 2026, with Dr. Ihab.
**Status updated:** 30 November 2026.

Dr. Ihab made thirteen points. For each one this page gives what he said, what he asked us to do, and how we have addressed it. Quotes are lightly cleaned from the meeting's automatic transcript. Where an item is still open, a placeholder marks what is left.

**Status key:** ✅ addressed · 🟡 partly addressed · ⬜ not yet addressed

| # | Point | Status |
|---|---|---|
| 1 | [One coherent story](#1-one-coherent-story) | 🟡 |
| 2 | [Cross-generation comparison](#2-cross-generation-comparison) | 🟡 |
| 3 | [A reason behind every finding](#3-a-reason-behind-every-finding) | 🟡 |
| 4 | [Characterization first](#4-characterization-first) | ✅ |
| 5 | [A controller that depends on the system](#5-a-controller-that-depends-on-the-system) | 🟡 |
| 6 | [His face example, with numbers](#6-his-face-example-with-numbers) | 🟡 |
| 7 | [The detector's cost counted](#7-the-detectors-cost-counted) | 🟡 |
| 8 | [Clear answers on how resolution works](#8-clear-answers-on-how-resolution-works) | ✅ |
| 9 | [A platform section](#9-a-platform-section) | 🟡 |
| 10 | [Ride the novelty](#10-ride-the-novelty) | ⬜ |
| 11 | [Depth in our heads](#11-depth-in-our-heads) | ⬜ |
| 12 | [One strong paper](#12-one-strong-paper) | 🟡 |
| 13 | [Work with Hanan](#13-work-with-hanan) | ⬜ |

---

## 1. One coherent story

Every experiment answers one question: where and how to run MLVC in a two-way call on a laptop.

**What he said**
- "I want something related."
- "At the end of the day, to have a strong outcome, we need everything to be pushing together."
- "If you want a good grade, the attempts need to come together to give a good final outcome."
- "Craft a good story, a deep story, that is well coherent."

**What he asked us to do**
- He asked whether the GPU/CPU scheduling work and the face-based adaptation were related, or two separate ideas.
- Bring every part together into one outcome; separate attempts only earn credit for effort.

**How we addressed it** 🟡
- The thread is now one system: **DuplexNVC = send pipeline + receive pipeline + controller**, with resource allocation (which processor runs each task, and when) as the main thread (see [Dr. Daoud's feedback](../dr_daoud/README.md)).
- Processor placement is one of the controller's outputs, and the chip, the faces and the energy state are its inputs, so placement and faces are one study ([`controller/`](../../controller/)).
- The baseline measurements give the table of feasible settings; the table differs from chip to chip ([`crosschip/`](../../crosschip/)); the controller reads it ([`controller/E1_offline_evaluation_720p_on_GPU/`](../../controller/E1_offline_evaluation_720p_on_GPU/)).
- The scalability study (resolution as problem size, multi-party calls) was removed so it does not pull the story apart.
- _[To add: team decision on where the Lab GPU Runs (network fine-tuning) and E3 (packet loss) sit in the final paper: main results, discussion or future work.]_

---

## 2. Cross-generation comparison

Several Apple Silicon generations compared, with why newer chips run MLVC better.

**What he said**
- (On the MLVC paper's M3 results being slower than ours on the M4) "That's a finding."
- "Then we get brainy and start explaining why: maybe because the neural engine is the bottleneck, and speeding it up led to that; because of the memory bandwidth; because of the SRAM."
- "I think you have depth in your work that you're not yet realizing."

**What he asked us to do**
- Explain what really makes MLVC more deployable on newer chips.
- Give insights for the community and for the next generations: what an M5 or M6 would need, for example "make sure you do this in your next generations, because we are bottlenecked by the memory".

**How we addressed it** 🟡
- **Chips:** M1 (Mohammed, MacBook Air), M4 Pro (Shams, MacBook Pro 14-inch, the reference), M4 Max (Warda, MacBook Pro 16-inch), and the M3 Pro numbers from the MLVC paper ([`crosschip/`](../../crosschip/)).
- **Speed:** the M4 generation is 1.3–1.5× faster than the M3 Pro and 1.6× faster than the M1 for the same networks.
- **Why, tested:** the M4 Max has twice the M4 Pro's memory bandwidth (546 vs 273 GB/s) but the same Neural Engine, and runs every network on the NE within 2.3 % of the M4 Pro, with the same sharing speedup (S = 1.11) and energy (64.7 vs 65.3 mJ per frame pair). So on the M4, **the Neural Engine itself sets MLVC's speed, not memory bandwidth.** A competing memory load slows the encoder by 4.1 % (M4 Max), 4.4 % (M4 Pro) and 18.8 % (M1): bandwidth mattered on the M1 and stopped mattering on the M4.
- **Where the bigger chip does change the answer:** the M4 Max's 40-core GPU is 1.6–1.75× faster, which turns full MLVC 720p and MLVC-S 1080p (encoder on the GPU, decoder on the NE) from 15 into 30 fps.
- **Decoding across chips:** every M4 Pro frame decodes bit-identically on the M1 and the M4 Max Neural Engines.
- _[To add: the insight for next generations, written as a short list in the paper's discussion (for example, the NE serves two networks by taking turns, S = 1.11 of an ideal 1.99, so a two-way call would gain more from NE concurrency than from memory bandwidth).]_
- _[To add: the generational experiment on the final runtime (one runtime, three chips), from the final plan.]_

---

## 3. A reason behind every finding

What we saw, why, how we tested it, and the crossover points.

**What he said**
- (When we said the placements were hard to tell apart by latency) "That's not a finding. That's something missing."
- "Can you analyze for me why the results became bad when I ran both on the neural engine? Is the neural engine not having capacity for both the encoder and decoder? Is it a memory issue? A compute issue? A bandwidth issue? A footprint? A cache?"
- "Once you have a curve with good crossover points, for example: if available memory bandwidth is below this you do one thing, above it you do another, that's an interesting insight. And then explain why."

**What he asked us to do**
- Do not present results as "we experimented with all of them and highlighted the best combination".
- Find the points where the best choice flips, and explain the mechanism behind each.

**How we addressed it** 🟡
- **Latency reframed with evidence:** every feasible setting keeps its slowest 1 % of frames within 24–31 ms at 30 fps, so the real limit is frame rate, energy and bitrate, not latency (experiment 09).
- **Both networks on the NE:** memory bandwidth is ruled out (experiment 12: +4.4 % under 217 GB/s of competing traffic; the M4 Max with twice the bandwidth gives the same S = 1.11). Each network slows about 1.8×, which points to the two networks taking turns on the NE rather than running side by side.
- **Crossover points found so far:**
  - Keep both networks on the NE while they keep up (3–7× cheaper than any GPU placement); when they stop keeping up (full MLVC 540p, MLVC-S 720p on the M4 Pro), move the **encoder** to the GPU and keep the decoder on the NE (experiment 09).
  - Memory bandwidth: limits the M1 (+18.8 %), not the M4 (+4.1–4.4 %).
  - GPU size: with a 40-core GPU (M4 Max) two more settings reach 30 fps.
  - Chip generation: on the M1, B\* misses 30 fps when the networks share the NE, and taking turns fixes it (0 % late).
  - Energy state: in Low Power Mode a GPU encoder makes 18–20 % of frames late, so the GPU is not used there (Step 6).
- _[To add: the final mechanism for S = 1.11, from the per-task profile and the NE schedule experiment (share, turns, offset by a quarter or half frame).]_
- _[To add: every result in the paper written as observation, hypothesis, test, verdict.]_

---

## 4. Characterization first

The measurements carry the work, and the controller is a light layer on top.

**What he said**
- "To give your project weight, it is going to be the thorough characterization."
- "Adding a little bit of extra things to make the project look a little bit richer... that we're doing something selectively, not a very mechanical characterization."

**What he asked us to do**
- Show that "when I did this, something nice happened": the adaptation must produce a measurable effect.

**How we addressed it** ✅
- About 74 hours of baseline measurement in 12 experiments ([`baseline/`](../../baseline/)), plus the system measurements, the Algorithm Enhancements and the cross-chip study.
- The controller is built on those measurements, and its effect is measured ([E1](../../controller/E1_offline_evaluation_720p_on_GPU/)): **32 % less chip energy than B\*** on AC and on battery (52.3 vs 77.0 mJ per frame pair), **28 % less in Low Power Mode**, no late frames, and **16.6 % fewer bits for the same face LPIPS** (MLVC-S 540p + A1 against B\*).

---

## 5. A controller that depends on the system

Decisions use the chip's compute, memory and GPU, not just the faces.

**What he said**
- "Maybe your decision depends on where things are running."
- "If I'm equipped with a big GPU, then maybe my decision will be different than if I don't have a GPU at all. And then it becomes a system-level selection."
- "It's the face, the available compute, maybe the available memory and bandwidth. Then we make it a deep system-level engineering research project."

**What he asked us to do**
- In the paper, give a holistic view of the system setup and where everything is operating, including the different combinations.

**How we addressed it** 🟡
- The controller reads the **content** (faces), the **energy state** (AC, battery, Low Power Mode), **this chip** and **the other laptop**, and decides resolution, model, placement and schedule ([`controller/README.md`](../../controller/README.md)).
- His example happens in our data: with the M4 Max's big GPU, a GPU encoder reaches 30 fps at full MLVC 720p and MLVC-S 1080p; on the M4 Pro it does not; on the M1 even B\* needs the networks to take turns. The controller keeps one table per chip.
- Across two laptops: decoding on a different processor than the encoder costs 3–20 % bitrate (experiment 11), so both ends agree on a placement, with A2's bound when they differ.
- _[To add: the controller running live inside the C++ call program, and the system-setup figure (which task runs on which processor) in the paper.]_

---

## 6. His face example, with numbers

One close face gives low resolution and energy; many or distant faces need higher resolution.

**What he said**
- "When it detects only a big face close to the camera, the pipeline is configured to operate at a low resolution. The overall quality is acceptable, but the energy is quite low."
- "Versus many faces: we need to raise the resolution to preserve good quality, but the energy is high."

**What he asked us to do**
- Show both scenarios with real numbers: quality and energy.

**How we addressed it** 🟡
- **Data:** 11 stock clips and 6 call clips we recorded; every face-size group is covered (246 faces under 32 px and 236 at 32–63 px at 360p from the stock clips, 129 at ≥ 128 px from our call clips) ([`controller_data/`](../../controller_data/)).
- **Both scenarios, measured (E1):**
  - Our call clips (close, large faces): the controller stays on MLVC-S 540p + A1 throughout, **52.3 mJ per frame pair**, with 16.5 % fewer bits for the same face LPIPS than B\*.
  - Stock group clips (small, distant faces): the controller moves to 720p for 36.4 % of the frames, which with a GPU encoder costs **about 369 mJ per frame pair**; the gain is −2.5 % display PSNR-Y and −1.7 % face LPIPS against staying at 540p.
- What sets the resolution in our rule is the **furthest** participant's face size, not the number of faces: one person far from the camera needs the same resolution as a group.
- _[To add: face quality per face-size group (Step 8, Day 8) as one table: face PSNR-Y and LPIPS for each group at each setting.]_
- _[To add: the same two scenarios with MLVC-S 720p on the NE (about 109 mJ per frame pair, experiment 09), the next controller version (E1b).]_

---

## 7. The detector's cost counted

Detection must cost less energy than it saves.

**What he said**
- "You need to account for the overhead of detecting the faces to begin with."
- "If this is going to be extremely power hungry, then you didn't do anything. I could have just done everything at the highest resolution, regardless, and everybody's happy."
- "You need to show that it is not that power hungry: a lightweight approach that eventually gives a good energy saving."

**What he asked us to do**
- Measure the detector's own time and energy, and show the saving remains after paying for it.

**How we addressed it** 🟡
- **Cost measured inside a live call (Step 7):** Apple Vision face and body detection every 15 frames costs **0.63 ms and +0.75 mJ per frame pair (+1 %)**, with no late frames and no change in the slowest frames ([`system_measurements/step7_scene_analyzer_cost/`](../../system_measurements/step7_scene_analyzer_cost/)).
- **Against his alternative (everything at the highest 30 fps resolution):** MLVC-S 720p with a GPU encoder costs about 369 mJ per frame pair; the controller averages 52.3 mJ on our call clips and 120.1 mJ over all 18 windows (E1). The detector's 0.75 mJ is under 1 % of that saving.
- **Detectors compared:** faces catch 5 of 5 events on our call clips; bodies 4 of 5 with 9 false events, so body detection was dropped and the controller uses faces only.
- _[To add: the detector's cost re-measured as the controller now uses it (faces only, every 10th frame), and on each processor (NE, GPU, CPU, automatic).]_

---

## 8. Clear answers on how resolution works

Trained once, downscaled before encoding, switched at key frames, safe default defined.

**What he said**
- "MLVC is pre-trained, right? Is it pre-trained on a particular resolution or multiple resolutions?"
- "'I think it's the same' is not enough. We need to know, because your work is all about resolution."
- "How will you know how many persons are there? Will you have a separate network that identifies faces and the depth of the farthest face?"
- "Are you allowed to change the resolution?"
- "Do we need to downscale before passing it in, or does MLVC have a content-adaptive downscaler integrated inside?"

**What he asked us to do**
- Know exactly how MLVC deals with resolution, and how the whole pipeline looks from the camera to the encoder.

**How we addressed it** ✅
- **One model:** MLVC is trained once and the same weights run at every resolution; only the compiled Core ML file is made per resolution.
- **No internal downscaler:** we downscale before the encoder, as the MLVC paper does in its tests.
- **Switching:** resolution changes only at a key frame; a forced key frame on a join or leave does not pay (A3), so a change waits for the next key frame.
- **People and distance:** a separate light detector (Apple Vision) runs on the frame at the call resolution every 10th frame; face height stands in for distance (no depth). Every face in our call clips is found at 360p (Step 7).
- **Safe default:** a call starts at **MLVC-S 540p** (both networks on the NE), the cheapest good setting ([`controller/README.md`](../../controller/README.md), rule 5).

---

## 9. A platform section

What the Neural Engine is, with specs for every Mac used.

**What he said**
- "It's important to have a section explaining what this NE is."
- "Say: this NE is a neural processing unit in this model, with the following spec, this amount of memory, and so on, because the title of the paper mentions the device."

**What he asked us to do**
- Explain the Neural Engine to a reader who has never heard of it, with its specifications.

**How we addressed it** 🟡
- A 10-point outline for the section is ready: what the NE is, where it sits on the chip, specs per chip, how work reaches it, exactness, the GPU and CPU instead, shared memory, power measurement, thermals, and a spec table.
- Specs recorded for all three machines: M1 (MacBook Air, 8 GB), M4 Pro (MacBook Pro 14-inch, 24 GB, 273 GB/s), M4 Max (MacBook Pro 16-inch, 16 CPU / 40 GPU / 16 NE cores, 64 GB, 546 GB/s).
- _[To add: the section itself in the final paper.]_

---

## 10. Ride the novelty

The first study of the new MLVC codec in a two-way call.

**What he said**
- "Catch on the fact that it's an appealing new codec that everybody wants to know about, and be the first paper to characterize it."
- "Make insights about where to run it on today's computers, and how that wasn't the case with earlier computers."

**What he asked us to do**
- Frame the work as the first characterization of MLVC for deployment, not as a pipeline that is still incomplete.

**How we addressed it** ⬜
- The MLVC paper itself lists simultaneous encoding and decoding as future work, which is exactly our project.
- _[To add: the paper's introduction states plainly that this is the first characterization of MLVC in a two-way call, across three chip generations.]_

---

## 11. Depth in our heads

Each of us can explain every result without notes.

**What he said**
- "I want the depth in your head."
- "Ask the heck out of it, a thousand questions. Make yourself brainy; don't rely on its brain and stay brainless."
- "Why? Why? If I do this, if I do that, why?"

**What he asked us to do**
- Use the AI, but understand every answer well enough to explain it yourselves.

**How we addressed it** ⬜
- A list of why-questions to rehearse is in the debrief notes.
- _[To add: date of the team rehearsal session, and who answers which part.]_

---

## 12. One strong paper

He prefers one strong paper to two weaker ones; go for the best chance of acceptance.

**What he said**
- "For me, one strong paper is better than two so-so papers. Let's focus on one strong paper."
- "An accepted IEEE Access is better than a rejected IEEE Transactions."
- "PCS, ICIP, IEEE Access: these are decent."
- "Let's finish the project, and then we can discuss."

**What he asked us to do**
- Do not split the work into two papers.
- Choose the venue after the results, aiming for the best chance of acceptance.

**How we addressed it** 🟡
- One paper: the final plan has a single paper backbone covering everything.
- We are not submitting to MMSys (team decision).
- _[To add: the venue, chosen once the results are in.]_

---

## 13. Work with Hanan

One session to check the story and the scope.

**What he said**
- "Reach out to Hanan. He's going to help you put this into a research perspective."
- "He's good in what you're lacking: extracting something meaningful out of all the efforts, and then crafting a decent story around it."

**What he asked us to do**
- Book time with Hanan; he also helps grade the project.

**How we addressed it** ⬜
- _[To add: date of the session with Hanan, and what came out of it. Topics to bring: the story, and whether the Lab GPU Runs belong in scope.]_
