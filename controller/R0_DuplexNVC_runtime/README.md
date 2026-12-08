# R0 DuplexNVC runtime

One process that runs one end of a full-duplex MLVC call, encoder and decoder at the same time, with the controller inside it. Built on libmlvc from the baseline's `duplex_bench.cpp` (pacing, dropped-frame rule, warm-up, `run.txt`) and the E2 call program (`e2_call.cpp`: UDP transport, the setting carried in every packet, switching). Apple Vision, the power state and scaling are in `platform_mac.mm` (Objective-C++).

**Version:** `code/` is the final controller: the version used for the runs of 3 Dec (GPU energy check rerun, D8, D11 in [`../runtime_tests/`](../runtime_tests/) and [`../D11_end_to_end_call_test/`](../D11_end_to_end_call_test/)). Since the runtime tests of 1 Dec it has:
- the defaults chosen from those experiments (below);
- the timing guard (`--guard on`, below);
- `--hello-tag`: a label (the package version) exchanged with the peer; a mismatch is warned and logged;
- `--input-mmap`: inputs read from disk as the call runs instead of loaded into memory (for the 5-min scripted call of D11, 13 GB at three sizes; `auto` = files over 2 GB);
- `--slow-ms N --slow-setting NAME`: test only, adds N ms after the encode of every frame sent at that setting, to check that the guard fires (logged as task SX).

Decisions, seat rule, switching and peer agreement are unchanged from the 1 Dec version. The self-test below ran on an earlier version with the same decision and seat-rule logic; `./night check` on 3 Dec ran every D11 arm with this version (0 decode failures, 0 dropped).

## The settings chosen (decided 1 Dec 2026): the defaults

| Setting | Chosen (default) | What was measured |
|---|---|---|
| How the encoder and decoder share the NE | `--ne-sched offset2` (the receiving side starts half a frame period, 16.7 ms, after the sending side) | D6 NE-scheduling test: the only schedule with no late frames on any setting; the lowest p99 on every setting (21.4 / 20.5 / 22.4 ms for B\* / 540p / 720p, against 30.7 / 26.5 / 34.1 with shared); energy within ±0.6 mJ of shared (2.3 mJ lower on B\*) |
| The controller thread's priority | `--ctl-qos user-interactive` | D4 controller-priority test: detection 8.5–8.9 ms and frame → decision 9 ms, against 23–26 ms at background priority; background saves 0.8–1.1 mJ per frame pair; the call is unaffected at any priority |
| Where faces are detected | `--det-unit ne` | D5 face-detection placement test: the NE is the fastest (8.4–9.0 ms) and the cheapest; auto measured the same (it picks the NE); GPU 18–19 ms with 1.2–1.3 mJ more, CPU 26–28 ms with 3.6–7.2 mJ more |
| How often faces are detected | `--det-every 10` (3 times a second) | D5: every 30 frames saves 0.9–1.3 mJ (about 2 %) but notices a change 3× later (1 s instead of 0.33 s); recall 100 % on `rcjoin` either way |
| Which models stay loaded | `--preload all` | D1 + D7 switching and preloading test: 0 dropped frames over 11 switches per call, worst frame at a switch 27.7 ms; loading at each switch dropped 2–3 frames per call (worst 126.7 ms) to save 59 MB; holding the models costs no measurable power |
| Highest resolution on battery | `--battery-max 540` | E1b offline controller evaluation: on our call recordings (arm's length) the controller never needed 720p; with 540p only the whole laptop uses 92.8 mJ per frame pair on battery against 137.4 for B\* (109.4 with 720p allowed) |
| Highest resolution in Low Power Mode | `--lpm-max 540` | E1b |
| Adapting to the chip | `--guard on` | Below |

## The timing guard

The controller adapts to the faces and the power state; the guard makes it also adapt to what the chip can sustain (MLVC-S 720p does not fit in a frame period on the M1, which is 1.62× slower):

- At every decision it takes the median time of this side's send pipeline (S1–S6) and of its receive pipeline (R1–R5) over the last 30 frames (1 s).
- If either median exceeds the frame deadline (33.3 ms), that setting is dropped for the rest of the call and the controller steps down one setting.
- Each event is logged with both medians in `decisions.csv` and `run.txt` (`guard_events`, `guard_log`).

It uses no new threshold: the deadline is the one that defines a late frame, and the window is the controller's 1 s. Tested with a simulated codec whose 720p encode takes 36 ms: the guard dropped 720p after 30 frames and dropped frames fell from 16 to 5; with the 720p encode at 24 ms it never triggered. In the E2 real calls with the real codec it never fired (0 guard events); the slowed-setting test (`--slow-ms 25 --slow-setting s720`) was not run in a real call.

**Folders:** `code/` (the source: `r0.cpp`, `platform_mac.mm`, `platform.h`, `seat_rule.h`, `CMakeLists.txt`), `scripts/` (build and self-test), `raw_data/selftest/` (the self-test's runs), `raw_data/logs/`.

## Self-test (1 Dec 2026, MacBook Pro M4 Pro, macOS 26.6.2, on AC)

| Test | Result |
|---|---|
| Controller off: B\*, 60 s loopback with the baseline's stored incoming stream (A1 off) | Sent 1732 frames, 0.12 % late, p99 22.3 ms; received 1737, 0.46 % late, p99 21.9 ms; 0 decode failures; 5 dropped; peak memory 309 MB |
| Controller on: MLVC-S 540p / 720p, both networks on the NE, live Apple Vision on `px7ppl` (7 people), 60 s | Sent 1737 frames, 0.00 % late, p99 17.9 ms; received 1737, 0.17 % late, p99 29.3 ms; 12 switches; 0 decode failures; peak memory 617 MB. Detection median 10.7 ms (unit auto) |
| Decisions against E1's rule (offline, faces from the Step 8 labels) on `px7ppl`, `ce4peo`, `rcwalk` | 300 frames each, 0 differ from E1's rule; seat rule identical on 30 of 30 labelled frames each |

Median time per task, controller off (ms): S4 encoder network 9.39, R3 decoder network 13.71, R2 entropy decoding 0.41, S5 entropy coding 0.45; every other task under 0.4. With the controller on, C1 (Vision) 10.70, every other controller task under 0.4.

Log: [`raw_data/logs/out_r0_selftest.txt`](raw_data/logs/out_r0_selftest.txt).

## What runs

![Two frames of a call as R0 runs them: send tasks S1–S6, receive tasks R1–R5 and controller tasks C1–C7](../../figures/fig_task_dependency_two_frames.png)

*Two frames of a call as R0 runs them, with the reference chains, the data the controller reads and the switch at the next key frame. From the final report (Fig. 3).*

| Part | Tasks | Notes |
|---|---|---|
| Send pipeline | S1 read the next camera frame of a recorded clip (in memory, or mapped from disk with `--input-mmap`), paced at 30 fps · S2 downscale to the current setting's size (vImage, Lanczos) or take the prescaled frame · S3 pre-process · S4 encoder network · S5 entropy coding · S6 send (UDP, or the local receive pipeline) | Frames the encoder cannot start on time are dropped, as in `duplex_bench` |
| Receive pipeline | R1 receive and reassemble · R2 entropy decoding · R3 decoder network · R4 post-process · R5 "display": FNV-1a 64 hash of the decoded Y plane, and the frame itself with `--save-frames all` | A stored incoming stream is decoded on its own 30 fps schedule, as `duplex_bench`'s duplex mode |
| Controller thread | C1 Apple Vision face detection on every 10th frame, reading S2's frame · C2 the seat rule (`controller_data/scripts/participant_rule.py`, ported line for line) · C3 energy state (AC/battery, Low Power Mode) · C4 deadline monitor (late frames since the last labelled frame) · C5 decision · C6 peer agreement · C7 switch | Runs at the QoS class `--ctl-qos` |
| Switching | The new setting takes effect at the next frame: its encoder starts with an I-frame; the setting is in the packet header, so the receiver switches decoder at the same frame | Models kept loaded by `--preload` |
| Peer agreement | At call start each side sends its chip and where each setting's decoder runs; a side whose encoder is on a different kind of processor than the peer's decoder turns on A2 (`--ltr-period 16 --ltr-recovery-period 2`) for its outgoing stream | `--a2 off` forces it off (E2's "no agreement" arm) |
| Always on | A1, −8 QP on I-frames | `--qp-i-offset 0` for runs compared with the baseline |

S3–S5 and R2–R4 are libmlvc's own stage timers (pre-process, inference, scale decoder, entropy coding) placed end to end from the start of `Encode()`/`Decode()`; the start and end of each call are exact.

**Decision (C5), the E1b table:** the setting with the lowest resolution at or above what the furthest participant needs (rule a: the face at least 64 px tall at the coded resolution; rule b: one step per face-size group), among the controller's settings that are allowed in the energy state (`--battery-max`, `--lpm-max`, highest resolution allowed). Nobody in view: the default setting. A change counts when it holds for 3 labelled frames (1 s), as the seat rule.

## Options used by the runtime tests

| Task | Option |
|---|---|
| D0, D10 runtime reproduction test | `--mode loopback --loop-source file --incoming <B* incoming.aus> --fixed bstar --qp-i-offset 0` |
| D2 per-task timing | any fixed setting; `--ne-sched shared` or `turns` |
| D6 NE-scheduling test | `--ne-sched shared / turns / offset4 / offset2 / keepwarm` (`--keepwarm "threads,duty %,MB"`) |
| D4 controller-priority test | `--ctl-qos user-interactive / utility / background` |
| D5 face-detection placement test | `--det-unit ne / gpu / cpu / auto`, `--det-every 10 / 15 / 30` |
| D1 + D7 switching and preloading test | `--plan "0:s540,90:s720,..."` (switches at fixed frames), `--preload all / neighbors / ondemand` |
| E2 real-call test | `--mode network --peer <IP> --start-at <epoch>`; `--a2 auto` or `off`; `--hello-tag <package version>`; the guard test `--slow-ms 25 --slow-setting s720` |
| D11 end-to-end call test | `--input-mmap on` with the call's prescaled inputs; `--energy-state ac` for content-only |
| Quality runs | `--mode offline`: one unpaced pass, decodes every frame (`decoded/<setting>.nv12`, `decoded/index.csv`) |

`r0 --help` lists every option.

## Output (in `--out-dir`)

| File | Contents |
|---|---|
| `frames.csv` | One row per frame and task: slot, clip frame, direction (S/R/C), task (S1–S6, R1–R5, C1–C7, LOAD/UNLOAD), start and end in µs from the call's start, processor, setting, QP, bytes, note (frame type, hash, switch) |
| `bench_frames.csv` | `duplex_bench`'s per-frame columns (plus setting and QP), so the baseline's `analyze_run.py` reads an R0 run |
| `decisions.csv` | Every labelled frame: faces, participants, furthest face at 360p, size group, power state, late frames, whether a change was confirmed, the resolution needed, the decision, the slot where it took effect, detection time and unit |
| `switches.csv`, `memory.csv` | Every switch (slot, from, to); resident memory every 0.5 s |
| `run.txt` | Every option, machine, macOS build, power state, resolved compute units, load times, A2 per setting, counters |
| `outgoing.aus/.mlvc`, `received.aus/.mlvc`, `clock.csv` | Bitstreams; round trip and clock offset (network) |

## Scripts

`scripts/r0_build` builds R0 into `phase2/r0/build/` (CMake + Ninja, the baseline's libmlvc). `scripts/r0_selftest` (about 8 minutes) runs a 60 s loopback call with the controller off (B\*, the baseline's stored incoming stream) and one with it on (MLVC-S 540p/720p NE–NE, live Vision on `px7ppl`), and checks the controller's decisions against E1's rule on three Step 8 clips.
