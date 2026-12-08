# DuplexNVC

**Full-duplex learned video coding on a laptop chip.**

In a video call, every laptop does two jobs at once: it **encodes** its own camera and **decodes** the video of the other person, and it must finish both within **33.3 ms per frame** at 30 fps. Learned video codecs such as MLVC now run in real time on a laptop's Neural Engine, but every published speed was measured for the encoder *or* the decoder alone, on one processor, and none reports energy. DuplexNVC studies what it costs to run **both directions of a call on one Apple Silicon chip at the same time**, and how to place and schedule them across the **CPU, GPU and Neural Engine (NE)**.

**Team:** Shams Al-Ani, Warda Ul Hasan, Mohammed Alawadhi — American University of Sharjah.

**Reports:** [Video course submissions](video_course_submissions/) · [Parallel course submissions](parallel_course_submissions/) · [Demo videos](demo/) · [How to reproduce](REPRODUCE.md)

---

## What this repository contains

| Folder | Contents |
|---|---|
| [`baseline/`](baseline/) | The Phase 2 **baseline**, in twelve experiments (01–09 are in our submitted Phase 2 baseline report; 10–12 followed it): smoke tests, Phase 1 check, timing of the core baseline B\*, correctness, quality, energy, processor, model conversion, placement, quality and energy per setting, correctness and drift of every encoder/decoder pair, and contention. Each experiment folder has its scripts, raw data, results and a README with what it shows and what we concluded |
| [`system_measurements/`](system_measurements/) | **Our measurements after the baseline report** (MLVC as released): energy on battery and in Low Power Mode (Step 6), the scene analyzer's cost (Step 7) and the on-device HEVC anchor (Step 9), each with its README |
| [`algorithm_enhancements/`](algorithm_enhancements/) | **Algorithm Enhancements: our changes to how MLVC codes the video**, no retraining, no decoder change: A1 (more bits for key frames, with E4), A2 (drift bounds for a decoder on another processor, the basis of peer-agreed placement), A3 (a forced key frame when people join or leave), A0 (a check that libmlvc's per-frame controls do what is asked), E3 and A4 (recovery from packet loss; content-adaptive long-term references) and E6 A2 on all VCD clips. Each mechanism has its own folder and README |
| [`lab_gpu_runs/`](lab_gpu_runs/) | **Lab GPU Runs: changes to the MLVC network**, fine-tuned on a lab GPU and tested on the Mac, in the first fine-tune on 4-frame clips (control, piecewise-linear memory B1, B1 + input gate, I-frame dropout B2, a second control), its Mac tests and diagnosis, a second fine-tune on 16-, 24- and 32-frame clips with a 64-frame check against released MLVC every 2 epochs, its Mac tests (quality and NE/GPU drift with an I-frame every 64 and every 32 frames), and a learning-rate check. Pipelines, complete training logs, cost, results and analysis, each folder with its own README; models in the release [`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models) |
| [`controller_data/`](controller_data/) | **Step 8: controller data.** 11 stock multi-person clips (HEVC Class E, Pexels) and 6 video-call clips we recorded ourselves (people joining, leaving, stepping away, looking away, someone walking past), face labels and face-size groups, real events annotated manually, and a comparison of Apple Vision's face and body detectors (and their combinations) as scene-change triggers, on stock and call clips separately. Scripts, raw data, results, a video wall of the call clips and a README |
| [`detection_recall/`](detection_recall/) | **Step 7: detection recall.** The smallest face the scene analyzer's face detector (Apple Vision) finds when it runs on the camera frame at the call resolution (360p, 540p, 720p) instead of the full-size original, by face size, on the Step 8 stock clips and our recorded call clips. Scripts, raw data, results, check images and a README |
| [`controller/`](controller/) | **The participant rule and the controller's behaviour.** Which faces count as people in the call (the seat rule: a face counts once it has settled in one place, so someone walking past never does) and how resolution, model, placement and schedule follow the participants and the energy state, each rule with the measurement it comes from. The seat rule is tested on our call clips in [`controller_data/`](controller_data/). Then the controller itself: run offline (E1, and E1b with every network on the NE), rate, distortion and energy together (RDE), drift-aware placement (D9a), **R0, the final controller inside a live full-duplex runtime**, its runtime tests (D0–D8), experiment 09's placement study repeated with the controller running (the three parallel task placement study), the whole system on a scripted call (D11) and what each part adds (D12) |
| [`crosschip/`](crosschip/) | **Cross-chip study.** The baseline's key measurements repeated on other Apple Silicon chips and set beside the M4 Pro and the MLVC paper's M3 Pro: Mohammed's M1 (timing, decode drift, contention, energy, and the E2 call program) and Warda's M4 Max (timing, energy, each network on the NE, GPU and CPU at all 7 settings, GPU-encoder 30 fps calls, contention and decoding across chips). One folder and README per chip |
| [`E2_real_call_test/`](E2_real_call_test/) | **E2 real-call test.** A real call between two laptops over the internet: the call package, and each laptop's side of the sessions |
| [`video_course_submissions/`](video_course_submissions/) | **Video coding course submissions**: the survey, presentation 1 (PowerPoint), the final report (PDF) and the final slides (PowerPoint, with the demo videos) |
| [`parallel_course_submissions/`](parallel_course_submissions/) | **Parallel computing course submissions**: the literature review, the survey, the Phase 2 baseline report, the final report (PDF) and the final slides (PowerPoint, with the demo videos) |
| [`demo/`](demo/) | Demo videos: MLVC-S encoding and decoding a talking-head clip, original and decoded side by side; and the before/after demo, the baseline B\* against DuplexNVC on recorded calls ([`demo/before_after/`](demo/before_after/)), including the two videos shown in the final slides |
| [`REPRODUCE.md`](REPRODUCE.md) | How to rerun everything and rebuild every result |

The baseline took about **74 hours** of measurement (≈ 5.3 h for the core baseline B\*, ≈ 24 h for the processor, model conversion and placement experiments, including one run of 21.4 hours, ≈ 10.7 h for quality and energy at every setting and QP, ≈ 33 h for correctness and drift of every encoder/decoder pair together with the A2 drift bounds, and ≈ 1 h for contention), every timed run in the same fixed **quiet mode** (below). The system measurements after it took about 6.6 hours, the other Algorithm Enhancements about 3 hours; runs that were set aside and repeated are described in each experiment's README.

## Key results

### Core baseline B\* (full MLVC, 360p, encoder and decoder on the NE, 30 fps)

| Question | Answer |
|---|---|
| Real time? | **Yes**: 30.01 fps both ways, 0 % late or dropped (5 × 60 s) |
| Margin | Slowest 1 % of frames finish at **29.3 / 28.9 ms** of 33.3 ms |
| Does the NE run both networks in parallel? | **Barely**: sharing is only **1.11×** faster than taking turns (ideal 1.99); each network runs 1.8× slower |
| Energy | **65.3 mJ per frame pair** (≈ 2 W), 97 % on the NE; GPU idle |
| Correctness | No failures; NE decoding is deterministic; GPU/CPU decoding drifts within each I-frame period (worst 38.5 dB) |
| Compression | **−31 %** bits vs Intel hardware HEVC for equal luma PSNR (−41 % YUV) |
| Quality limit | Upscaling 360p to a 1080p screen costs **4–6 dB**, more than the coding itself |

### Placement experiment (7 settings × every encoder/decoder placement)

| Setting | Best placement (encoder–decoder) | Frame rate | p99 (ms) | Energy (mJ / pair) |
|---|---|---|---|---|
| Full MLVC 360p | NE–NE (= B\*) | 30 fps | 29.3 / 28.9 | 65.3 |
| Full MLVC 540p | **GPU–NE** (NE–NE fails: 6 % late) | 30 fps | 31.1 / 25.4 | 635.1 |
| Full MLVC 720p | NE–NE | 15 fps only | — | 404.8 |
| Full MLVC 1080p | none | infeasible | — | — |
| MLVC-S 540p | **NE–NE** (most efficient setting measured) | 30 fps | 26.9 / 26.1 | **45.0** |
| MLVC-S 720p | GPU–NE (NE–NE fails: 3.3 % late) | 30 fps | 25.8 / 24.3 | 333.4 |
| MLVC-S 1080p | NE–NE | 15 fps only | — | 291.6 |

- **23 of 38** combinations meet 30 fps, 9 only 15 fps, 6 neither.
- **No CPU fallback:** every operation of every network runs on the processor it is given.
- **Keep both networks on the NE while they keep up** — it is 3–7× cheaper than any placement using the GPU. When they stop keeping up, move the **encoder** to the GPU and keep the **decoder** on the NE (a decoder off the NE drifts).
- At 30 fps every feasible setting keeps its slowest frames within 24–31 ms: **higher quality is paid for in frame rate, energy or bitrate, not latency.**

### Quality per setting and energy vs quality (7 settings × 5 QPs, 20 evaluation clips)

| Setting | Label | Energy (mJ / pair) | Display PSNR-Y at 287 kbps | Face LPIPS at 287 kbps |
|---|---|---|---|---|
| Full MLVC 360p (B\*) | 30 fps | 63 | 34.25 dB | 0.233 |
| **MLVC-S 540p, NE–NE** | 30 fps | **43** | 35.50 dB | 0.202 |
| MLVC-S 720p, GPU–NE | 30 fps | 339 | 35.98 dB | 0.192 |
| Full MLVC 540p, GPU–NE | 30 fps | 667 | 35.98 dB | 0.190 |
| MLVC-S 1080p, NE–NE | 15 fps only | 291 | 35.76 dB | 0.202 |
| Full MLVC 720p, NE–NE | 15 fps only | 404 | 36.84 dB | 0.179 |
| Full MLVC 1080p, NE–NE | infeasible | 1554 | 36.69 dB | 0.190 |

Energy at 287 kbps from experiment 10 (re-measured at five QPs; B\* 63 mJ, 3 % below the 65.3 mJ of experiment 06).

- **Energy does not depend on the bitrate:** on the NE it changes by 1–2 % from QP 16 to QP 40, so each setting's energy is fixed by its model, size and placement.
- **MLVC-S 540p beats B\*** at screen size from about 120 kbps up (+0.5 dB at B\*'s 170 kbps, +1.25 dB at 287 kbps; better face LPIPS) **with 32 % less energy**; below about 120 kbps B\* is better ([RDE analysis](controller/RDE_rate_distortion_energy_analysis/)).
- **Full MLVC 540p is not worth its energy:** 14–15× MLVC-S 540p for +0.4–0.6 dB; MLVC-S 720p (encoder on the GPU) matches it at half the energy.
- The 30 fps energy–quality front is **MLVC-S 540p (NE–NE)** and **MLVC-S 720p (GPU–NE)**. Moving the encoder to the GPU costs about 4 % in bitrate (encoder–decoder drift).

### Correctness and drift of every encoder → decoder pair (7 settings, 20 clips, 4 QPs; experiment 11)

- **Correct and deterministic everywhere** (19,908 pairs, no failure), **but no two processors decode alike**: drift grows until the next I-frame (worst frames 21–38 dB).
- **No mismatched pair stays within 1 BD-rate point** (the cost below which a placement could ignore drift): +3–7 % bitrate when GPU and NE are mixed, +7–20 % with the CPU; worse at higher resolution and on moving multi-person clips (about twice the cost).

### Contention: memory load against the Neural Engine (B\*, 0–75 % memory load; experiment 12)

- **Memory bandwidth does not limit the NE:** with 217 GB/s of competing traffic the encoder slows by only 4.4 % (the same test on an M1: 18.8 %; on an M4 Max, 4.1 % at 337 GB/s).
- **A background memory load makes paced calls faster:** 12.6 → 7.4 ms per frame. In the idle gaps of a paced call the chip lowers its clocks; keeping memory busy keeps them up. Keeping the NE busy on purpose costs 40–80 mJ more per frame pair; starting the decoder half a frame period after the encoder removes the late frames at no energy cost (D6 NE-scheduling test, [`controller/runtime_tests/`](controller/runtime_tests/)).

### On-device HEVC anchor (Step 9, [`system_measurements/`](system_measurements/))

- **The Mac's real-time hardware HEVC needs +69 % more bits than B\*** (coded PSNR-Y) and more than twice full MLVC 720p's; only on face LPIPS does it match MLVC-S 720p.
- **But it costs almost nothing to run:** a two-way call on the Mac's video blocks takes 1.6 mJ per frame pair at 360p and 2.6 mJ at 720p (50–80 mW), against 76.7 mJ for B\* (48×), 52.5 mJ for MLVC-S 540p (33×) and 366 mJ for MLVC-S 720p with its GPU encoder (138×), all measured with the chip's own energy counters.

### Energy on battery and in Low Power Mode, and the scene analyzer's cost (Steps 6 and 7, [`system_measurements/`](system_measurements/))

- **On battery the chip spends the same energy as on AC,** at high and low charge (B\* 76.8 mJ per frame pair). **Low Power Mode** saves 6.6 % for B\* with no late frames, but makes 18–20 % of a GPU encoder's frames late (MLVC-S 720p).
- **A B\* call lasts about 10 hours on battery** (the whole laptop draws 7.8 W at maximum brightness, 1.5× the chip's share); MLVC-S 720p with its GPU encoder about 1.7 hours. No thermal drift in a 60-minute call.
- **The scene analyzer fits inside the call:** Vision face and body detection every 15 frames costs 0.63 ms and +0.75 mJ (+1 %) per frame pair, with no late frames; pinning it to the CPU is slower and dearer.

### Algorithm Enhancements ([`algorithm_enhancements/`](algorithm_enhancements/))

- **A2, drift bounds:** LTR recovery bounds drift as well as an I-frame for far fewer bits: every 32 frames, MLVC-S pays +8.7–9.7 % (an I-frame every 32: +31–44 %) and the worst frame rises from 21–28 dB to 36–38 dB, at every resolution from 540p to 1080p. This is the bound a sender uses when the other laptop decodes on a different processor (peer agreement).
- **A1, key-frame bits:** **−8 on the I-frame is the best offset**: −1.2 % (B\*) and −2.6 % (MLVC-S 540p) on coded PSNR, about −6 % on face LPIPS. A lower QP on LTR frames never helps. **E4:** inside A2's bound the I-frame offset wins back about a fifth of the bound's cost (+9.7 % → +7.7 %).
- **A3, forced key frames:** a key frame forced when people join or leave **does not pay** in MLVC: it costs 11–15 P-frames' worth of bits and the picture after the event is no better (+1.6 % with a perfect trigger, +29 % with a frame-difference trigger). Scene events should change the setting, not force key frames.
- **E3, loss recovery:** answering a loss report with a frame predicted from a long-term reference gives the quality of a forced I-frame (+3–5 dB over waiting for the next I-frame at 1 % packet loss, +10–11 dB at 5 %) for 36–53 % of its extra bits. **A4:** marking those references when the content settles instead of every 16 frames changes nothing (< 0.2 dB).
- **E6, A2 on all VCD clips:** on all 160 clips A2's bound (LTR recovery every 32 frames) costs **+9.0 % on MLVC-S 540p** (per clip +9.2 ± 0.7 %, 95 % CI) and **+25.1 % on B\*** (20 evaluation clips: +9.7 % and +36.9 %); the worst frame per clip rises from 43.9 ± 0.9 to 47.9 ± 0.6 dB on MLVC-S 540p.
- **A0, libmlvc check:** forced key frames, external LTR marking and recovery, and a different QP on every frame **do exactly what is asked on every frame**, and the decoder sees the same structure on the NE and the GPU. One rule to design around: recovering from an older LTR invalidates every newer one.

### E1 offline evaluation, 720p on GPU: the controller, offline ([`controller/E1_offline_evaluation_720p_on_GPU/`](controller/E1_offline_evaluation_720p_on_GPU/))

- **Energy saved:** MLVC-S 540p with A1 uses **32 % less chip energy than B\*** on AC and on battery (52 against 77 mJ per frame pair), and the controller in Low Power Mode **28 % less** (52 against 72), with no late frames.
- **Better perceived quality:** against B\*, MLVC-S 540p with A1 needs 17 % fewer bits for the same face LPIPS and 5 % fewer for the same display PSNR-Y; B\* keeps a higher face PSNR-Y at equal bitrate (a trade-off between pixel accuracy and visible detail).
- **The energy state matters:** in Low Power Mode, following it uses 1.4–1.5× less energy than the same content rule ignoring it. **The GPU encoder is not worth it:** MLVC-S 720p with the encoder on the GPU costs ≈ 367–369 mJ per frame pair on the chip (7× MLVC-S 540p) and cancels the savings, so the next controller keeps every network on the NE.

### E1b offline controller evaluation, RDE rate–distortion–energy analysis and D9(a) drift-aware placement analysis ([`controller/`](controller/))

- **E1b, the 720p step on the NE:** the controller uses **65.6 mJ per frame pair on AC, 15 % less chip energy than B\*** (77.0) and 45 % less than E1 with the GPU encoder (120.1), with better display PSNR-Y and face LPIPS than B\* for fewer bits (BD-rate −4.2 % and −21.5 %); face PSNR-Y needs 19.8 % more bits. On our call clips it never needed 720p. With 540p only on battery, the whole laptop uses 32 % less than with B\* (92.8 against 137.4 mJ).
- **RDE:** MLVC-S 540p beats B\* on most of the bitrate range at 32 % less energy (43 against 63 mJ per frame pair, experiment 10); B\* stays better only at low bitrates and on face PSNR-Y. Settings with a network on the GPU never pay off.
- **D9(a):** counting drift changes the placement whenever the two laptops would decode on different processors. Bounding the drift with A2 costs +11 % bits on MLVC-S 540p and +38 % on B\*; encoding on the processor the other laptop decodes on removes it for +81 and +188 mJ per frame pair. When both decode on the NE, nothing changes.

### R0 DuplexNVC runtime: the final controller, live, and its runtime tests ([`controller/R0_DuplexNVC_runtime/`](controller/R0_DuplexNVC_runtime/), [`controller/runtime_tests/`](controller/runtime_tests/))

- **R0 runs one end of a full-duplex call with the controller inside it.** It reproduces B\* (D0 runtime reproduction test): the same bitstream bytes, 65.0 against 65.3 mJ per frame pair, a p99 about 4 ms lower than `duplex_bench`.
- **The settings chosen from the runtime tests (1 Dec) are its defaults:** the receiving side starts half a frame period after the sending side on the NE (D6 NE-scheduling test: no late frames on any setting), a user-interactive controller thread (D4 controller-priority test: frame → decision in 9 ms), faces detected on the NE every 10 frames (D5 face-detection placement test: 8.4–9.0 ms), all models kept loaded (D1 + D7 switching and preloading test: 0 dropped frames over 11 switches per call), 540p only on battery and in Low Power Mode, and a timing guard that drops a setting the chip cannot sustain.
- **GPU energy check: the GPU was counted twice in the chip-counter tables** (two channels for the same GPU); corrected on 2 Dec, the GPU-encoder 720p step costs ≈ 367–369 mJ per frame pair, not 741. With 5 runs per arm (3 Dec), its GPU energy varies from 235 to 371 mJ between runs at the same clock and active time, so the effect of A1 and A2 on it is not resolved.
- **D8 A1-in-the-runtime test:** +0.1 mJ per frame pair and +0.5 ms send p99, no late frames, and the same bitstream as the offline A1 experiment.

### Three parallel task placement study: the placement study with the controller running ([`controller/Three_parallel_task_placement_study/`](controller/Three_parallel_task_placement_study/))

Experiment 09's protocol repeated in R0 with the face detector running beside the encoder and decoder: 7 settings × 4 encoder–decoder placements × the detector on the NE, GPU or CPU (84 combinations, 40.9 h).

- **Experiment 09's characterization holds:** with the detector on the NE, the parallel time on NE–NE is within 0.11 ms of experiment 09's at every setting, the detector changes no feasibility label, and the fastest serial program is still both networks and the detector on the NE (the detector adds 0.6–2.6 ms to it).
- **The half-period NE schedule brings three more settings to 30 fps on NE–NE:** MLVC-S 720p, full MLVC 540p and MLVC-S 1080p, which experiment 09's schedule left at 15 fps.
- **The NE is also the cheapest detector unit:** on NE–NE at 30 fps the GPU detector costs 1.2–2.9 mJ more per frame pair and the CPU detector 5.6–8.0 mJ more.

### D11 end-to-end call test: the whole system on a scripted call ([`controller/D11_end_to_end_call_test/`](controller/D11_end_to_end_call_test/))

A 5-min scripted call (E1's 18 windows: people joining, leaving, walking past), 3 calls per arm, chip energy per frame pair over the call:

| | B\* | MLVC-S 540p | **DuplexNVC** | Content-only | HEVC 360p / 720p |
|---|---|---|---|---|---|
| AC | 76.9 mJ (138 J/min) | 52.9 (95) | **77.5 (140)** | (= DuplexNVC) | 1.7 / 2.9 (3.1 / 5.2) |
| Low Power Mode | 74.2 (134) | 52.7 (95) | **53.9 (97)** | 70.1 (126) | 1.7 / 2.8 (3.1 / 5.0) |
| Battery | 77.5 (140) | 53.5 (96) | **54.7 (98)** | 77.9 (140) | 2.0 / 3.2 (3.6 / 5.7) |
| Battery, whole laptop above idle | 282 J/min | 218 | **230** | 317 | 104 / 110 |

- **On AC, DuplexNVC uses about B\*'s energy**, sending 720p on 34 % of frames; **in Low Power Mode it stays at 540p and uses 27 % less than B\*** (content-only, which ignores the energy state, uses 30 % more than DuplexNVC). 0 dropped frames and 0 decode failures in every R0 call.
- **The live decisions use 720p more than E1b's offline ones** (34.0 % against 21.4 % of frames, 22 against 10 switches per pass): in the joined call, windows start with the previous window's 720p, and live Vision chose 720p in two stock windows where the Step 8 labels did not.
- **In the calls that switch, the late frames are received 720p frames only:** 4.4–6.8 % of them on AC with the input in memory (11.0–12.8 % in Low Power Mode); no 540p frame was late (the fixed settings: at most 0.1 % late).
- **On battery DuplexNVC stays at 540p:** 29 % less chip energy than B\*, and 18 % less for the whole laptop (230 against 282 J per minute above idle; content-only 317). A 30-min call on battery gave the same energy (54.8 mJ per frame pair) with no late frames over 54,002 frames each way.
- The face quality of the live decisions is estimated from E1b's offline replay of the same rule ([`controller/E1b_offline_controller_evaluation/`](controller/E1b_offline_controller_evaluation/)).

### D12 ablation: what each part of the controller adds ([`controller/D12_ablation/`](controller/D12_ablation/))

- **Without A1:** +2.7 % bits for the same display PSNR-Y and +1.6 % for the same face LPIPS (+5.1 % on our call clips), −1.5 % for face PSNR-Y, all 18 windows.
- **Without the seat rule:** the same decisions on our call clips; on the stock clips 3.7–4.3 % fewer bits for the same quality, with 720p on 24.1 % instead of 21.4 % of frames and 1.7 mJ more per frame pair.
- **Vision choosing its own unit** made the same decisions with the same energy as Vision on the NE (D11).

### Lab GPU Runs: changes to the MLVC network

| Question | Answer |
|---|---|
| What does a fine-tune of MLVC cost? | **0.23 s per step, ≈ 13 h for 200 epochs** of 4-frame clips on one RTX 3060 Ti (8 GB); **5.1 h, 7.7 h and 10.3 h for 20 epochs** of 16-, 24- and 32-frame clips |
| Can MLVC be fine-tuned on short clips? | **Not safely at learning rates of 5·10⁻⁶ or more.** After the 4-frame fine-tune every control broke on real videos on the Mac (bitrate up to 9× released MLVC's), already in PyTorch, so not a Mac or conversion issue. With 16-, 24- and 32-frame clips the damage on 64-frame chains falls to +175 %, +48 % and +18 % bitrate, while the training loss stays flat throughout. On the Mac, each control drifts like released MLVC for exactly as many frames as its training clips were long, then breaks away. The breakdown is learned: with learning rate 0 the model is identical to released MLVC, and with 5·10⁻⁷ the same 16-frame samples leave it stable for the 2 epochs tested |
| What does B1 (bounded memory: hard_tanh / hard_sigmoid) do? | **Keeps the model stable at every epoch and clip length tried**, at no cost in speed. On 64-frame chains it matches the control's quality with 72 %, 33 % and 5 % fewer bits (16-, 24-, 32-frame clips). On VCD it costs about 0.8 dB against released MLVC |
| Does B1 reduce drift between the NE and the GPU? | **No.** With an I-frame every 32 frames the 32-frame control matches released MLVC in quality (BD-PSNR +0.25 dB) and drift (55.2 against 54.9 dB), and B1 drifts 2 dB more at 1 dB lower quality. B1 only helps where the control runs past its training length (I-frame every 64), and even there it drifts more than released MLVC (47.3 against 51.4 dB). Drift is a property of the processors; B1 is a stability fix, not a drift fix |
| Is a lab model better than released MLVC? | **No.** Matching released MLVC's 64-frame behaviour needs 64-frame training clips, more than 8 GB allows; an I-frame every 32 frames (the length we can train) costs released MLVC itself 51 % in bitrate against its default of 64, and the best lab model with it still costs 43 %. Released MLVC stays the network, and drift stays a matter for the codec level (A2, placement) |

![Drift between the NE and the GPU along the chain after an I-frame: each fine-tuned control follows released MLVC for as many frames as its training clips were long (16 or 32), then breaks away; B1 keeps close to released MLVC's rate](lab_gpu_runs/04_mac_tests_of_second_finetune/results/drift_along_chain.png)

Details, with every result, figure and analysis in five parts (first fine-tune, its Mac tests, second fine-tune, its Mac tests, learning-rate check): [`lab_gpu_runs/`](lab_gpu_runs/).

### Step 8: controller data (multi-person clips and our own call clips)

![Our recorded call clips with the face detector: green = a face counted as a participant; "not a participant" = someone walking past, not counted](controller_data/showcase/call_clips_wall.webp)

| Question | Answer |
|---|---|
| Data | **11 stock clips**: 3 HEVC Class E (seated, controls) and 8 Pexels (people entering, walking away, groups of 5 and 7, a crowd). **6 call clips we recorded** (MacBook camera at call distance; 7 windows of 10 s): someone leaves, one of two leaves, steps away and comes back, someone joins, looks away (stays), someone walks past behind. 885 faces labelled with Apple Vision on every 10th frame |
| Face sizes | Every group is covered: the stock clips give the **small faces** (246 under 32 px, 236 at 32–63 px at 360p), our call clips the **large ones** (129 at ≥ 128 px, none in the stock clips) |
| Faces as a people count | On the stock clips face detection measures **visible faces, not people present**: about half the people in group scenes, plus faces printed on a poster (68, excluded) |
| Detectors on the stock clips | Faces 3 of 10 real events caught (8 not real), bodies 4 of 10 (9), **max of the two 4 of 10 (7)** |
| **Detectors on our call clips** | **Faces 5 of 5 caught, 0.2–1.8 s after the event starts, 2 not real**; bodies 4 of 5 (9 not real: bodies of people close to the camera are cut off by the frame and flicker). Looking away causes no false event (the face is still found in profile); on the stock clips head turns caused 5 of the 7 false face events |
| Someone walking past (rare in calls) | The only false face events in calls. A first **participant rule** (a face counts if it is at least 30 % of the largest face, or has stayed in view for 2 s) removed both and changed nothing else; the final controller uses the seat rule instead ([`controller/`](controller/)) |
| What it means for the controller | In a call: count people with faces plus the seat rule, a change must last 1 s; faces also give face size (the resolution rule). Bodies and a frame-difference trigger only as backup for film-like scenes (faces turned away, crowds) |

Details: [`controller_data/`](controller_data/).

### Step 7: detection recall (smallest face the scene analyzer detects)

| Question | Answer |
|---|---|
| Method | The Step 8 frames scaled down with Lanczos to 360p, 540p and 720p (as the encoder input is made), Apple Vision face detection on each, compared with the same detector on the full-size originals: 560 faces in the 11 stock clips and 257 in our 7 call-clip windows, poster faces left out, match at IoU ≥ 0.5 |
| **On our call clips** | **Every face is found at 360p (257 of 257)**, including faces in profile (looking away) and the person walking past; the only miss in 771 tests is that passer-by's 28 px face once at 720p. The large faces of a call (≥ 128 px at 360p, none in the stock clips) are all found |
| Does detecting at the call resolution lose faces? | **No.** On the stock clips, at 360p the detector finds **98.4 %** of the faces it finds at full size (98.0 % at 540p, 97.7 % at 720p). Re-running at the original's own size finds 96.9 %, so the few misses are small, hard faces near the detector's limit, not a loss from scaling down |
| Smallest face | **Every face of 32 px or more at 360p is found** (96 px at 1080p; one 37 px face missed at 720p). Below 32 px about 1 in 20 is missed. The smallest face in the clips, 14 px at 360p, is still found, so the limit lies below that |
| Hard cases | A crowd (small faces in profile, masked or blurred): 74–85 %. Poster faces are found at every resolution, so a call needs Step 8's size rule or the body detector to ignore them |
| What it means for the controller | The scene analyzer can run on the frame the encoder already has, with no full-size copy. Face-size decisions are reliable from 32 px at 360p, and Step 8's 1 s persistence rule absorbs the occasional missed small face |

Details: [`detection_recall/`](detection_recall/).

### Cross-chip study: M1, M3 Pro, M4 Pro and M4 Max

| Question | Answer |
|---|---|
| Does a newer Neural Engine run MLVC faster? | **Yes.** B\*'s networks take about 9.6 ms on the M1, 7.9 ms on the M3 Pro (MLVC paper) and 5.9 ms on the M4: the M1 is 1.62× and the M3 Pro 1.34× slower than the M4. On the M1, B\* misses 30 fps (7.1 % late sends); taking turns, or a light background load that keeps the clocks up, brings it to 0 % |
| Does a bigger chip of the same generation? | **Not on the NE.** The M4 Max, with 2× the M4 Pro's memory bandwidth and GPU cores, runs every network within 2.3 % of the M4 Pro at all 7 settings, with the same sharing, the same 30 fps margin and the same energy (64.7 vs 65.3 mJ per frame pair) |
| Is the poor sharing a property of the chip? | **No, of the NE design:** S = 1.11 of an ideal 1.99 on the M1, the M4 Pro and the M4 Max alike |
| Does memory limit the NE? | **Only on the M1.** At 75 % memory load the encoder slows by 18.8 % on the M1 (46 GB/s), 4.4 % on the M4 Pro (217 GB/s) and 4.1 % on the M4 Max (337 GB/s) |
| Where does the bigger chip matter? | **On the GPU.** The M4 Max's GPU (40 cores against 20) runs every network 1.6–1.75× faster, so full MLVC 720p and MLVC-S 1080p with the encoder on the GPU become **30 fps calls** (15 fps only on the M4 Pro), at 869–1,146 mJ per frame pair (13–18× B\*). The CPU is the same on both |
| Energy per frame pair (B\*) | M1 **121.2 mJ** (1.86×), M4 Pro **65.3 mJ**, M4 Max **64.7 mJ** |
| Does a call between two chips drift? | **No, when both decode on the NE.** The M1 and the M4 Max decode every M4 Pro frame bit-identically, and all three encoders produce byte-identical bitstreams. GPU and CPU decoding drift the same way on every chip (worst frame 38.5 dB) |
| What it means for the controller | One table of NE times per chip generation; the GPU's size only for GPU placements; the other laptop's chip is not a drift input for NE–NE placements |

Details: [`crosschip/`](crosschip/) ([`m1_mohammed/`](crosschip/m1_mohammed/), [`m4max_warda/`](crosschip/m4max_warda/)).

## Platform

| | |
|---|---|
| Device | MacBook Pro 14-inch, Apple M4 Pro, 24 GB unified memory |
| OS | macOS 26.6 (build 25G83) |
| Codec | `libmlvc` 0.1.0, commit `eb5d60a`, Core ML back end |
| Models | Full MLVC `dmc61sbr_reglu` and MLVC-S `dmc61sbr_mini_reglu`, public PSNR weights, converted to Core ML fp16 with `mlvc-tools` |
| Measurement program | `duplex_bench`, C++17 on `libmlvc` (alone, turns and duplex modes; unpaced or paced; per-frame timestamps) |
| Power | `powermetrics` (`cpu_power`, `gpu_power`; NE included), idle subtracted |
| Analysis | Python 3 (NumPy, OpenCV, `lpips`), Swift (Core ML `MLComputePlan`, Vision) |
| Steps 7 and 8 (face and body detection) | MacBook Pro 13-inch, Apple M1, macOS 15.5 (face and body detection do not depend on the chip; every label and every Step 7 detection from the same Mac) |
| Cross-chip study | MacBook Air, Apple M1, 8 GB, macOS 27.2.1 (Mohammed); MacBook Pro 16-inch, Apple M4 Max (16-core CPU, 40-core GPU, 16-core NE), 64 GB, macOS 26.3 (Warda). Same `libmlvc` commit and the same full MLVC Core ML bundle size on every chip; the M4 Max ran the M4 Pro's own bundles and bitstreams |
| Data | VCD video-conferencing dataset, scenario `s1`; Step 8: HEVC Class E (Xiph, public domain) and Pexels multi-person clips, and 6 video-call clips we recorded with a MacBook camera (everyone in them agreed) |

## Quiet mode

Every timed and energy run used the same state:

- AC power connected, Low Power Mode off;
- Wi-Fi and Bluetooth off (on only between experiments to copy data);
- screen brightness fixed at maximum, automatic brightness and True Tone off;
- `caffeinate -dims` on, no other apps open;
- 60 s rest after every 60 s run; modes interleaved in rounds;
- first 64 frames of each direction discarded as warm-up; medians over repeated runs;
- placement experiment: thermal state and Low Power Mode logged once per second.

## Repository layout

```
DuplexNVC/
├── README.md                          this file
├── REPRODUCE.md                       how to rerun everything and rebuild every result
├── baseline/
│   ├── README.md                      overview of the twelve baseline experiments and headline results
│   ├── REPRODUCE.md                   setup, run order, conditions, expected values
│   ├── common/                        measurement program, analysis tools, shared scripts, rebuild scripts
│   ├── 01_smoke_test_experiment/      does the pipeline work?
│   ├── 02_phase1_check_experiment/    does the new program reproduce Phase 1?
│   ├── 03_timing_experiment/          the core baseline B*: speed, sharing the NE, real time at 30 fps
│   ├── 04_correctness_experiment/     decoding correctness and drift across processors
│   ├── 05_quality_experiment/         BD-rate, rate–distortion, display and face quality
│   ├── 06_energy_experiment/          energy of B* per frame pair
│   ├── 07_processor_experiment/       placement trace; each network alone on NE, GPU, CPU
│   ├── 08_model_conversion_experiment/ full MLVC and MLVC-S at 540p/720p/1080p
│   ├── 09_placement_experiment/       every setting × placement, table of feasible settings
│   ├── 10_quality_per_setting_experiment/ quality of all 7 settings, energy at every QP, energy–quality Pareto
│   ├── 11_correctness_drift_experiment/ all 9 encoder→decoder pairs, drift, multi-person
│   └── 12_contention_experiment/       memory load vs the NE: is bandwidth the limit? why are paced calls slow?
├── system_measurements/               our measurements after the baseline report (MLVC as released)
│   ├── README.md                      overview, headline results, how to run, problems met
│   ├── step6_battery_lowpower/        Step 6: battery, Low Power Mode, 30- and 60-min calls
│   ├── step7_scene_analyzer_cost/     Step 7: cost of face and body detection inside the call
│   └── step9_hevc_anchor/             Step 9: the Mac's real-time hardware HEVC at MLVC's bitrates
├── algorithm_enhancements/                  Algorithm Enhancements: how MLVC codes the video, A0–A4, E3, E6
│   ├── README.md                      what they are, every enhancement and its answer, how to run
│   ├── A0_libmlvc_check/              A0: do forced key frames, external LTRs and per-frame QP do what is asked?
│   ├── A1_keyframe_qp/                A1: more bits for key frames; E4: A1 inside A2's bound, on MLVC-S
│   ├── A2_drift_bounds/               A2: I-frame period vs LTR recovery as drift bounds (ran in baseline 11)
│   ├── A3_forced_keyframe/            A3: a forced key frame when people join or leave
│   ├── E3_A4_loss_recovery/           E3: recovery from packet loss; A4: content-adaptive long-term references
│   └── E6_A2_on_all_VCD_clips/              E6: A2's bound on all VCD clips, with confidence intervals
├── lab_gpu_runs/                      changes to the MLVC network, trained on a lab GPU
│   ├── README.md                      why, the parts, what we learned, models, runtime
│   ├── REPRODUCE.md                   how to rerun the training and rebuild the results
│   ├── 01_first_finetune_4frame_clips/  8 runs x 200 epochs: lab.ps1, patch_input_gate.py, analyze_training.py, complete logs, results
│   ├── 02_mac_tests_of_first_finetune/  conversion, sanity, VCD quality, drift, diagnosis, long-chain tests: scripts, Mac outputs, results
│   ├── 03_second_finetune_long_clips/   16/32/24-frame clips, 64-frame check every 2 epochs: lab3_recipe2.ps1, chain_check.py, logs, results
│   ├── 04_mac_tests_of_second_finetune/ VCD quality and NE/GPU drift, I-frame every 64 and 32: p4_runs.sh, analyze_part4.py, Mac outputs, results
│   └── 05_learning_rate_check/          16-frame control at learning rate 0 and 5e-7, 2 epochs, 64-frame check: lab4_final.ps1, logs, results
├── controller_data/                   Step 8: multi-person clips, face and body labels, events, detector comparison
│   ├── README.md                      stock clips and our call clips: method, results, participant rule, conclusion
│   ├── scripts/                       s8_setup, s8_prep.py, s8_table.py, bodybox.swift, s8_bodies.py, s8_fusion.py,
│   │                                  rc_sheets.py, s8_rc_add, s8_calls.py, s8_wall.py
│   ├── raw_data/                      clip list, face boxes, real events, poster rule
│   ├── results/                       dataset table, face-size groups, events, faces vs bodies, fusion, calls vs stock, participant rule
│   └── showcase/                      video wall of our call clips (animated WebP)
├── controller/                        the participant rule (seat rule) and the controller's behaviour, with their sources
│   ├── E1_offline_evaluation_720p_on_GPU/  E1 offline evaluation, 720p on GPU: against B* and MLVC-S 540p (energy, quality)
│   ├── E1b_offline_controller_evaluation/        E1b offline controller evaluation: the 720p step on the NE (energy, decisions, quality)
│   ├── RDE_rate_distortion_energy_analysis/    RDE rate–distortion–energy analysis: no new runs
│   ├── D9a_drift_aware_placement_analysis/     D9(a) drift-aware placement analysis: does counting drift change the placement?
│   ├── R0_DuplexNVC_runtime/                    R0 DuplexNVC runtime: the final controller inside a live full-duplex runtime (code, self-test)
│   ├── runtime_tests/                 the runtime tests with R0:
│   │   ├── D0_runtime_reproduction_test/           D0 runtime reproduction test: R0 reproduces B*
│   │   ├── D1_D7_switching_and_preloading_test/ D1 + D7 switching and preloading test
│   │   ├── D2_per_task_timing/        D2 per-task timing: every placement that reaches 30 fps
│   │   ├── D4_controller_priority_test/    D4 controller-priority test
│   │   ├── D5_face_detection_placement_test/ D5 face-detection placement test
│   │   ├── D6_NE_scheduling_test/          D6 NE-scheduling test
│   │   ├── D8_A1_in_the_runtime_test/                D8 A1-in-the-runtime test
│   │   ├── GPU_energy_check/          GPU energy check: the GPU counted twice, explained
│   │   └── GPU_energy_check_rerun/    GPU energy check, rerun with 5 runs per arm
│   ├── Three_parallel_task_placement_study/ Three parallel task placement study: experiment 09's placement study with the face detector running (84 combinations)
│   ├── D11_end_to_end_call_test/           D11 end-to-end call test: the whole system on a scripted 5-min call (AC, Low Power Mode, battery)
│   └── D12_ablation/                  D12 ablation: without A1, without the seat rule, with Vision's own unit
├── detection_recall/                  Step 7: smallest face the scene analyzer detects, by face size and call resolution
│   ├── README.md                      method, results, conclusion
│   ├── scripts/                       s7_recall.py, s7_run
│   ├── raw_data/                      face boxes at 360p/540p/720p/1080p, machine
│   └── results/                       recall by size, recall curve, smallest face, per clip, extra boxes, check images
├── crosschip/                         cross-chip study: the baseline's key measurements on other chips
│   ├── README.md                      chips, owners, status and headline per chip
│   ├── m1_mohammed/                   M1: setup, timing, decode drift, contention, energy, E2 call program, D10 runtime reproduction test
│   └── m4max_warda/                   M4 Max: timing, energy, NE/GPU/CPU per setting, GPU 30 fps calls, contention, decoding, D10
├── E2_real_call_test/                      E2 real-call test: a real call between two laptops
│   ├── package/                       the call package (programs, scripts) and its README
│   ├── m4max_warda/                   the M4 Max side of the first sessions (2 Dec)
│   └── m1_mohammed/                   the M1 side of the first sessions (2 Dec)
├── video_course_submissions/          video coding course: survey, presentation 1, final report, final slides (PowerPoint)
├── parallel_course_submissions/       parallel computing course: literature review, survey, Phase 2 baseline report, final report, final slides
└── demo/                              demo videos
    ├── DuplexNVC_demo_someone_joins.mp4       the two demo videos in the final slides: someone joins,
    ├── DuplexNVC_demo_someone_walks_past.mp4  and someone walks past (B* left, DuplexNVC right)
    ├── demo.mov                       MLVC-S encoding and decoding on the M4 Pro
    └── before_after/                  B* against DuplexNVC on two recorded calls: scripts, videos, the controller's decisions
```

Each experiment folder holds `scripts/`, `raw_data/`, `results/` and a README. The scripts have descriptive names (for example `quiet_mode_on.sh`, `placement_runs.sh`); during the runs they had short names (`p`, `all`), which the console logs in `raw_data/` still carry. Every folder's README has its old → new table, and the full list is in [`baseline/common/scripts/README.md`](baseline/common/scripts/README.md#old-and-new-script-names).

**Folders renamed on 4 Dec 2026** so that each name carries both the label and what it is (the labels R0, D0–D12, E1–E6 and B1 stay in the text, next to their descriptive names). Console logs and `run.txt` files in `raw_data/` keep the old paths.

| Before | Now |
|---|---|
| `controller/R0_live_runtime/` | `controller/R0_DuplexNVC_runtime/` |
| `controller/runtime_experiments/` | `controller/runtime_tests/` |
| `…/d0_r0_reproduces_bstar/`, `d1_d7_switching_and_preload/`, `d2_time_per_task/`, `d4_controller_priority/`, `d5_face_detection/`, `d6_ne_scheduling/`, `d8_a1_live/` | `…/D0_runtime_reproduction_test/`, `D1_D7_switching_and_preloading_test/`, `D2_per_task_timing/`, `D4_controller_priority_test/`, `D5_face_detection_placement_test/`, `D6_NE_scheduling_test/`, `D8_A1_in_the_runtime_test/` |
| `…/gpu_energy_gap/`, `gpu_energy_gap_rerun/` | `…/GPU_energy_check/`, `GPU_energy_check_rerun/` |
| `controller/E1_offline_controller/` | `controller/E1_offline_evaluation_720p_on_GPU/` |
| `controller/E1b_ne_only_controller/` | `controller/E1b_offline_controller_evaluation/` |
| `crosschip/e2_real_call/` | `E2_real_call_test/package/` |
| `e2/m4max_warda/`, `e2/m1_mohammed/` | `E2_real_call_test/m4max_warda/`, `E2_real_call_test/m1_mohammed/` |
| `crosschip/*/d10/` | `crosschip/*/D10_runtime_reproduction_test/` |
| `algorithm_enhancements/E6_all_vcd_clips/` | `algorithm_enhancements/E6_A2_on_all_VCD_clips/` |
| `controller/RDE_rate_distortion_energy/`, `controller/D9a_drift_aware_placement/`, `controller/D11_end_to_end_call/` | `controller/RDE_rate_distortion_energy_analysis/`, `controller/D9a_drift_aware_placement_analysis/`, `controller/D11_end_to_end_call_test/` |

## Reproducing

Full guide: [`baseline/REPRODUCE.md`](baseline/REPRODUCE.md) (summary in [`REPRODUCE.md`](REPRODUCE.md)). Setup takes a few hours of downloads and builds; the twelve baseline experiments take about 74 hours, the longest being the resumable 21.4-hour placement experiment. Without a Mac, every table and figure can be rebuilt from the raw data with the three scripts in [`baseline/common/analysis/`](baseline/common/analysis/). Lab GPU Runs (Windows PC with an NVIDIA GPU) and their analysis: [`lab_gpu_runs/REPRODUCE.md`](lab_gpu_runs/REPRODUCE.md).

## What was done

The baseline is complete (twelve experiments). After it, energy on battery and in Low Power Mode (Step 6), the scene analyzer's cost (Step 7) and the HEVC anchor's quality and energy (Step 9) were measured ([`system_measurements/`](system_measurements/)), and of our Algorithm Enhancements, A0 (libmlvc's per-frame controls checked), A1 with E4, A2, A3, E3 with A4, and E6 on all 160 VCD clips ([`algorithm_enhancements/`](algorithm_enhancements/)). The cross-chip study ran on the M1 and the M4 Max ([`crosschip/`](crosschip/)): the NE generation sets MLVC's speed, a bigger chip of the same generation changes only what the GPU can do, and calls between chips do not drift on the NE. The Lab GPU Runs ([`lab_gpu_runs/`](lab_gpu_runs/)) showed that a bounded memory (B1) keeps a fine-tuned MLVC stable but does not reduce drift between processors. The multi-person data (Step 8, [`controller_data/`](controller_data/)) and the detector's recall at the call resolution (Step 7, [`detection_recall/`](detection_recall/)) were collected and measured.

DuplexNVC's controller was built and measured ([`controller/`](controller/)): offline (E1, E1b), with rate, distortion and energy together (RDE) and drift-aware placement (D9a), as the final controller in a live full-duplex runtime (R0) with its runtime tests (D0–D8), in experiment 09's placement study with the controller running (the three parallel task placement study), on a scripted call on AC, in Low Power Mode and on battery against B\*, MLVC-S 540p, energy-only, content-only and hardware HEVC (D11), and part by part (D12).
