# Feedback from Dr. Daoud: action items

**Progress presentation:** 25 November 2026. **Office hours:** 26 November 2026. **Written feedback:** Phase 1 and Phase 2 reports.
**Status updated:** 8 December 2026.

For each point: what he said, what he asked us to do, and how we addressed it. The office-hours decisions override the open questions from the presentation.

**Status key:** ✅ addressed

| # | Point | Date | Status |
|---|---|---|---|
| 1 | [Resource allocation is the main focus](#1-resource-allocation-is-the-main-focus) | 26 Nov | ✅ |
| 2 | [One CPU core for the controller](#2-one-cpu-core-for-the-controller) | 26 Nov | ✅ |
| 3 | [Motion rule: is the participant still in the call?](#3-motion-rule-is-the-participant-still-in-the-call) | 26 Nov | ✅ |
| 4 | [Build the controller inside the C++ program](#4-build-the-controller-inside-the-c-program) | 26 Nov | ✅ |
| 5 | [Batching frames](#5-batching-frames) | 25–26 Nov | ✅ |
| 6 | [The controller running in parallel with the call](#6-the-controller-running-in-parallel-with-the-call) | 25 Nov | ✅ |
| 7 | [Curved vs straight-line functions](#7-curved-vs-straight-line-functions) | 25 Nov | ✅ |
| 8 | [Poster faces](#8-poster-faces) | 25–26 Nov | ✅ |
| 9 | [Body detection](#9-body-detection) | 25 Nov | ✅ |
| 10 | [Compare the controller with fixed, content-only and energy-only](#10-compare-the-controller-with-fixed-content-only-and-energy-only) | Phase 1 feedback | ✅ |
| 11 | [A core path, extensions optional](#11-a-core-path-extensions-optional) | Phase 2 feedback | ✅ |
| 12 | [C++ libmlvc program, or a Swift pipeline within 1–2 % of B\*](#12-c-libmlvc-program-or-a-swift-pipeline-within-12--of-b) | Phase 2 feedback | ✅ |
| 13 | [MLVC-S 540p on the NE as the strongest fixed baseline](#13-mlvc-s-540p-on-the-ne-as-the-strongest-fixed-baseline) | Phase 2 feedback | ✅ |
| 14 | [Update the survey and the plan](#14-update-the-survey-and-the-plan) | 26 Nov | ✅ |
| 15 | [The core path](#15-the-core-path) | 26 Nov | ✅ |

---

## 1. Resource allocation is the main focus

**What he said:** He was very interested in the controller. Our main topic is how the tasks of a call are given resources (cores, NE, GPU).

**What he asked us to do:** Make resource allocation the main thread of the project; focus on the current tasks and how resources are allocated to them.

**How we addressed it** ✅
- The final plan (29 Nov) makes resource allocation the main thread, in the terms of the lecture (Topic 3): decompose the call into tasks, draw the task-dependency graph, map each task to a processor, measure.
- **Tasks defined:** send S1–S6 (camera, downscale, pre-process, encoder network, entropy coding, send), receive R1–R5 (receive, entropy decoding, decoder network, upscale, display), controller C1–C7 (face detection, seat rule, energy monitor, deadline monitor, decide, peer agreement, apply the switch at the next key frame).
- **Already measured:** processor for each network (experiment 09), processor for face detection (Step 7), shared resources (NE sharing S = 1.11; memory not the limit, experiment 12), energy as a budget (Step 6, E1), placement across two laptops (experiment 11, A2).
- Choosing processors before the call is static mapping; the controller changing them during the call is dynamic mapping.
- **Task graph:** the final report draws the two pipelines and the controller as one task graph, with the frames of one direction serialized and the two directions independent.
- **Per-task profile:** the D2 per-task timing test measured every send and receive task on the 23 placements that reach 30 fps, with the encoder and decoder in parallel and in turns, and the speedup against its ceiling ([`controller/runtime_tests/`](../../controller/runtime_tests/README.md#d2-per-task-timing-time-per-task-on-every-placement-that-reaches-30-fps-d2_per_task_timing)). The three parallel task placement study measured the serial and parallel time of every placement with the controller's face detector on the NE, GPU or CPU (84 combinations, [`controller/Three_parallel_task_placement_study/`](../../controller/Three_parallel_task_placement_study/)).

## 2. One CPU core for the controller

**What he said:** Give the controller one CPU core, and let the other tasks use the other cores.

**What he asked us to do:** Run the controller on its own core.

**How we addressed it** ✅
- **Checked on macOS:** a program cannot fix a thread to one specific core on Apple Silicon. Threads are steered with priority (QoS) classes: background QoS keeps a thread on the efficiency cores, higher QoS prefers the performance cores. So "one core for the controller" becomes: the controller at a low QoS on an efficiency core, the send and receive threads on the performance cores, verified with `powermetrics` cluster residency.
- The controller thread owning a core is not the same as face detection computing on the CPU: Step 7 found Vision forced onto the CPU 3.4× slower with 5× the extra energy, so Vision keeps its default processors.
- **Measured (D4 controller-priority test, [`controller/runtime_tests/`](../../controller/runtime_tests/README.md#d4-controller-priority-test-the-controller-threads-priority-d4_controller_priority_test)):** the controller thread at user-interactive, utility and background QoS, on B\* and MLVC-S 540p. At user-interactive the decision follows the frame in 8.9–9.3 ms (median), against 19.7–25.8 ms at the lower classes, with no late frames in any arm and energy within 1.3 mJ per frame pair. The final controller runs at user-interactive QoS.

## 3. Motion rule: is the participant still in the call?

**What he said:** When the call starts, the participant's face position is the reference. Small movements around it are fine. A large movement away from it means the person is no longer in the call.

**What he asked us to do:** Implement this rule.

**How we addressed it** ✅
- Implemented as the **seat rule** ([`controller/README.md`](../../controller/README.md), [`controller_data/scripts/participant_rule.py`](../../controller_data/scripts/participant_rule.py)): a seat is a reference position plus the face height there. A face within **1 face height** of the reference is a small movement (still in the call); no face there for **2/3 s** means the person has left; a new face counts once it holds still for **1 s**.
- **Team decisions on his open questions:** "large movement" = more than 1 face height from the reference (seated participants move at most 0.51, a passer-by 2–3 per 1/3 s); the reference stays fixed, and someone who settles elsewhere gets a new seat; with several people, one seat per participant; when someone leaves, the controller re-checks the setting at the next key frame (no forced key frame, A3). Face size is not used as a limit, because a head turn shrinks the box while the person stays.
- **Tested on our call clips:** every join and leave caught (5 of 5), no false event; someone walking past never gets a seat, also when the walk is replayed up to 4× slower ([`controller_data/`](../../controller_data/)).
- It replaces the earlier rule (at least 30 % of the largest face, or 2 s in view), which is kept in the Step 8 results as history.
- Limit to state: a person who turns fully away from the camera is lost by the face detector, so no face rule sees them (stock clips `pxleav`, `pxdown`).

## 4. Build the controller inside the C++ program

**What he asked us to do:** Build the controller (P9) and run it inside the C++ program `duplex_bench`.

**How we addressed it** ✅
- **Offline controller (E1, [`controller/E1_offline_evaluation_720p_on_GPU/`](../../controller/E1_offline_evaluation_720p_on_GPU/)):** on the 18 Step 8 windows, 32 % less chip energy than B\* on AC and battery, 28 % less in Low Power Mode, no late frames.
- **The controller live in C++ (R0, [`controller/R0_DuplexNVC_runtime/`](../../controller/R0_DuplexNVC_runtime/)):** R0 runs one end of a full-duplex call on libmlvc with the controller inside it. It reproduces B\* (D0 runtime reproduction test: the same bitstream bytes, 65.0 against 65.3 mJ per frame pair, no late frames), and switches with both models loaded drop no frame over 11 switches per call (D1 + D7 switching and preloading test).

## 5. Batching frames

**What he said (25 Nov):** Could frames be batched? **(26 Nov):** "Don't focus on that." It was a first thought, and the call is real time; it can come after the controller and resource allocation.

**How we addressed it** ✅
- Answered at the presentation: consecutive frames cannot be batched because each P-frame is predicted from the previous decoded frame; a batch of 15 frames waits 500 ms against a one-way call budget of about 150 ms; one key frame per batch would cost 11–15 P-frames of bits (A3).
- The final report states it in its limitations: batching is impossible within one direction, because each frame is predicted from the previous one, and a batch of 15 frames would wait 500 ms against a one-way call budget of about 150 ms.

## 6. The controller running in parallel with the call

**What he said (25 Nov):** How does the controller run alongside encoding and decoding?

**How we addressed it** ✅
- `duplex_bench` runs the send and receive loops on two threads; the face detector runs beside them. Measured inside a live call (Step 7): 0.63 ms and +1 % energy per frame pair, no late frames, slowest frames unchanged.
- Settings change only at key frames, so the controller never stalls the codec.
- **In R0:** faces are detected on the NE every 10 frames in 8.4–9.0 ms (D5 face-detection placement test), and with the detector on the NE the parallel time per frame pair is within 0.11 ms of experiment 09's at every setting (the three parallel task placement study).

## 7. Curved vs straight-line functions

**What he said (25 Nov):** He asked about curved (sigmoid, tanh) vs straight-line (piecewise-linear) functions in MLVC.

**How we addressed it** ✅
- MLVC's released checkpoint uses curved functions; `hard_tanh` and `hard_sigmoid` are options in its training code.
- Tested in the Lab GPU Runs ([`lab_gpu_runs/`](../../lab_gpu_runs/)): the straight-line version (B1) keeps the model stable at every clip length tried, at no cost in speed, and matches the control's quality with fewer bits on 64-frame chains.
- **Drift:** tested on the Mac with the second fine-tune, the straight-line version stays stable but drifts between the NE and the GPU no less than released MLVC, so it does not reduce drift ([`lab_gpu_runs/`](../../lab_gpu_runs/)).

## 8. Poster faces

**What he said:** An extremely rare case; no more work on it.

**How we addressed it** ✅
- Poster faces are listed in `controller_data/raw_data/exclude.csv` and left out of the scores.
- The final report lists it in its limitations: printed faces were excluded by hand.

## 9. Body detection

**Decided after the presentation:** body detection is dropped; the controller uses face detection only.

**How we addressed it** ✅ On our call clips faces catch 5 of 5 events; bodies 4 of 5 with 9 false events ([`controller_data/`](../../controller_data/)).

## 10. Compare the controller with fixed, content-only and energy-only

**Phase 1 feedback:** by the end of Phase 3, compare the joint content-and-energy controller with fixed MLVC, a content-only controller and an energy-only controller, on the same clips. Extensions only after this core works.

**How we addressed it** ✅
- Offline in E1, all on the same 18 windows: B\*, fixed MLVC-S 540p, energy-only, content-only and the joint controller, on AC, battery and Low Power Mode. In Low Power Mode, following the energy state uses 1.4–1.5× less energy than the same content rule ignoring it.
- **Live, in the D11 end-to-end call test** ([`controller/D11_end_to_end_call_test/`](../../controller/D11_end_to_end_call_test/)): a scripted 5-minute call with the final controller in R0, against B\*, MLVC-S 540p, energy-only, content-only and hardware HEVC, on AC, in Low Power Mode and on battery (with a 30-minute call on battery). In Low Power Mode DuplexNVC uses 27 % less chip energy than B\* (53.9 against 74.2 mJ per frame pair) and content-only 30 % more than DuplexNVC; on battery 29 % less than B\* (54.7 against 77.5 mJ), and 18 % less for the whole laptop (230 against 282 J per minute above idle; content-only 317).

## 11. A core path, extensions optional

**Phase 2 feedback:** mark a core path and list the extensions as optional, so a partial result is still complete.

**How we addressed it** ✅ The final plan (29 Nov) orders the work as a core path (correctness, task profile, resource allocation, controller against the baselines) with the rest optional; the scalability study was removed.

## 12. C++ libmlvc program, or a Swift pipeline within 1–2 % of B\*

**Phase 2 feedback:** keep the C++ libmlvc program for the controller, or show that a Swift pipeline matches B\* within 1–2 %.

**How we addressed it** ✅ The live runtime R0 is C++ on libmlvc, with Apple Vision called through Objective-C++. Checked against B\* (D0 runtime reproduction test): the same frame rate, no late frames, energy within 0.5 % (65.0 against 65.3 mJ per frame pair), a byte-identical bitstream, and a p99 about 4 ms lower.

## 13. MLVC-S 540p on the NE as the strongest fixed baseline

**Phase 2 feedback:** add MLVC-S 540p on the NE as the strongest fixed baseline.

**How we addressed it** ✅ Included in E1 (with and without A1): 52.3 mJ per frame pair against B\*'s 77.0, and 16.6 % fewer bits for the same face LPIPS.

## 14. Update the survey and the plan

**What he asked us to do:** Resource allocation as the main thread, batching set aside, poster faces as a limitation.

**How we addressed it** ✅ The plan was updated on 29 Nov, and the survey ([`parallel_course_submissions/DuplexNVC_Survey.pdf`](../../parallel_course_submissions/DuplexNVC_Survey.pdf), 8 Dec) and the final report follow it: resource allocation is the main thread (the task graph, placement and scheduling), they explain why the frames of one direction cannot be batched, and the final report lists poster faces among its limitations.

## 15. The core path

**From 26 Nov:** what is our core path to Phase 3?

**How we addressed it** ✅ Agreed by the team on 29 Nov and completed: resource map (task graph, D2 per-task timing, the three parallel task placement study) → controller core (seat rule, E1, E1b) → controller in C++ (R0 and its runtime tests) → compared against B\*, MLVC-S 540p, content-only and energy-only (D11).
