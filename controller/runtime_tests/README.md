# Runtime tests with R0, the DuplexNVC runtime (1 and 3 Dec 2026)

Seven experiments run with R0 ([`../R0_DuplexNVC_runtime/`](../R0_DuplexNVC_runtime/)) in one unattended batch on the MacBook Pro M4 Pro (macOS 26.6.2, on AC, quiet mode): 299 timed calls, **0 decode failures in every run**. They measure the choices the controller leaves open: how the encoder and decoder share the Neural Engine, the controller thread's priority, where and how often faces are detected, which models stay loaded, and the time each task takes on every placement that reaches 30 fps. Two more were run with the final R0 in the night of 3 Dec: the GPU energy check rerun and D8 (A1 inside the live runtime); D11, the end-to-end call of the same night, is in [`../D11_end_to_end_call_test/`](../D11_end_to_end_call_test/).

**Method (every timed run):** paced 30 fps duplex call of 60 s, then 60 s rest. 3 runs per arm (5 for D0), arms interleaved in rounds, first 64 frames of each direction discarded. Each experiment records its own 120 s idle. Energy is measured two ways at once, both above idle, per frame pair:

- `pm_mJ`: the baseline's method (exp 06), powermetrics CPU + GPU + ANE over the steady window.
- `chip_mJ`: E1's method, the chip's energy counters (CPU + GPU + ANE + DRAM) over the last 49 s. The GPU is counted once, from the `GPU Energy` channel (corrected 2 Dec 2026, see the GPU energy check below).

All values below are medians over runs. Measured values only, no targets.

## D0 runtime reproduction test: R0 reproduces B\* ([`D0_runtime_reproduction_test/`](D0_runtime_reproduction_test/))

R0 running B\* (full MLVC 360p, NE–NE, A1 off, file loopback with the baseline's incoming stream), 5 runs, against duplex_bench's B\* in exp 06.

| | R0 | duplex_bench (exp 06) |
|---|---|---|
| Frame rate, send / receive | 30.0 / 30.0 fps | 30.0 / 30.0 |
| Late, send / receive | 0.0 % / 0.0 % | 0.0 % / 0.0 % |
| p99 latency, send / receive | 25.0 / 24.5 ms | 29.3 / 28.9 ms |
| Energy (`pm_mJ`) | 65.0 mJ (65.0–65.1) | 65.3 |
| Energy (`chip_mJ`) | 77.5 mJ | 77.0 (E1, AC) |

The bitstream of R0 (offline) and of duplex_bench (`prepare`) on the same clip and QP is byte-identical (SHA-256 `a3ab4471…eb5af`). R0 adds no measurable overhead, and its p99 is about 4 ms lower.

## GPU energy check: the GPU energy gap ([`GPU_energy_check/`](GPU_energy_check/))

E1 measured the GPU-encoder 720p setting (s720g) at 741 mJ with the chip counters, while exp 09/10 measured 333–339 mJ with powermetrics. Here both methods ran **on the same runs at the same time**: s720g with no flags, A1, and A1 + A2, 3 runs each.

**Cause: the GPU was counted twice.** The chip's counters report the GPU on two channels, `GPU Energy` and `GPU`, and the first version of the table scripts (E1's `e1_tables.py`, this folder's `n1_tables.py`, Step 9's `heana.py`) added both. The scripts now count one channel, `GPU Energy` by default (`GPU_CHANNEL=GPU` counts the other one instead). Counted once, the two methods agree:

| Arm | `pm_mJ` | `chip_mJ` | GPU by powermetrics | `GPU Energy` channel | `GPU` channel | GPU clock / active |
|---|---|---|---|---|---|---|
| no flags | 309.2 | 338.6 | 264.7 | 268.9 | 377.7 | 1558 MHz / 52.1 % |
| A1 | 294.1 | 319.7 | 249.6 | 250.1 | 378.4 | 1558 MHz / 52.1 % |
| A1 + A2 | 389.2 | 420.3 | 344.9 | 350.4 | 377.9 | 1558 MHz / 52.2 % |

(`chip_mJ` counts `GPU Energy`. The first version of this table showed `chip_mJ` 714.1 / 698.2 / 798.1, the sum of both channels.)

- **`GPU Energy` matches powermetrics** within 2 % in every run. `chip_mJ` is 8–10 % above `pm_mJ` because it also counts DRAM (25 mJ).
- **The `GPU` channel stays at 376–382 mJ in all nine runs, while the GPU's work varies:** powermetrics' GPU energy ranges from 244 to 357 mJ between runs, at the same GPU clock (1558–1559 MHz) and the same active time (52.0–52.3 %), and `GPU Energy` follows it in every run. So the `GPU` channel follows clock and active time rather than the work done. Over all 99 runs here with the GPU active (D2, D5 and this check), clock and active time explain 95 % of the `GPU` channel's variation and 91 % of `GPU Energy`'s.
- **Which channel is "right" cannot be settled from the chip alone.** The whole laptop on battery (E1, battery V × I) is not affected by the bug and gives the total: s720g 972.6 mJ per frame pair against 137.4 for B\*. It is larger than the chip total with either channel (366.7 or 439.8 mJ), because it also includes the fabric, the memory controller, power conversion and the fans, so it bounds the GPU's cost rather than isolating it. An external power meter would measure the same whole-laptop total.
- The NE-only 720p step (s720n) is cheaper by either method: 2.8× by powermetrics (110.6 vs 309.2 mJ) and 2.9× by the counters (118.8 vs 338.6), with the same flags (D6, shared).
- **The runs vary more than the arms differ.** Within each arm (these runs use `duplex_bench`, as E1 did), the GPU-encoder runs came out at two levels, about 290–340 and 370–430 mJ per frame pair on the chip, at the same clock and active time. R0's GPU–NE runs in D2 the same night spread as widely (340–452 mJ). With 3 runs per arm, the effect of A1 and A2 on the GPU encoder's energy is therefore not resolved here. Earlier sessions of the same setting stayed within 351–381 mJ (E1 on 29 Nov, Step 9). The rerun of 3 Dec (below) has 5 runs per arm in both programs.

## GPU energy check, rerun on 3 Dec ([`GPU_energy_check_rerun/`](GPU_energy_check_rerun/))

The same setting (s720g: MLVC-S 720p, encoder on the GPU, decoder on the NE) with 5 runs per arm, in both programs side by side: duplex_bench with no flags / A1 / A1 + A2, and R0 with no flags / A1 + A2 (R0 decoding the stored incoming stream, as duplex_bench). 60 s per run, arms in a different order each round, the GPU counted once. Run in the night of 3 Dec (quiet mode, on AC; log [`logs/out_night.txt`](logs/out_night.txt)).

| Arm | Runs | `pm_mJ` median (min–max) | `chip_mJ` median (min–max) | Late send / receive |
|---|---|---|---|---|
| duplex_bench, no flags | 5 | 308.5 (296.1–374.2) | 336.1 (324.0–407.4) | 0.06 / 0.0 % |
| duplex_bench, A1 | 5 | 292.7 (290.7–406.4) | 318.9 (317.7–434.8) | 0.0 / 0.0 % |
| duplex_bench, A1 + A2 | 5 | 356.1 (314.0–414.3) | 391.1 (341.7–440.9) | 0.06 / 0.0 % |
| R0, no flags | 5 | 328.2 (297.7–434.8) | 348.6 (318.9–457.4) | 0.0 / 0.0 % |
| R0, A1 + A2 | 5 | 333.6 (299.5–430.0) | 355.7 (320.6–452.5) | 0.06 / 0.0 % |

- **The spread is in the GPU.** Across the 25 runs the GPU's energy per frame pair ranges from 235 to 371 mJ, at the same GPU clock (1558–1561 MHz) and active time (51.9–52.4 %). powermetrics' GPU and the `GPU Energy` channel agree within 2.5 % in every run.
- **Both programs show it.** The spread within an arm (up to 137 mJ) is larger than the differences between the arms' medians (up to 63 mJ), so the effect of A1 and A2 on this setting's energy is **not resolved** by 5 runs either. Every arm ran at 30 fps with no late received frames (p99 21–26 ms).

## D8 A1-in-the-runtime test: A1 inside the live runtime, 3 Dec ([`D8_A1_in_the_runtime_test/`](D8_A1_in_the_runtime_test/))

Does A1 (−8 QP on I-frames) cost time or energy inside R0, and does R0 produce the same bitstream as the offline A1 experiment? R0, MLVC-S 540p NE–NE, self loopback, A1 on / off, 5 runs of 60 s each, alternating.

| Arm | `pm_mJ` median (min–max) | `chip_mJ` | Late send / receive | p99 send / receive |
|---|---|---|---|---|
| A1 on | 45.0 (44.7–45.0) | 52.4 | 0.0 / 0.0 % | 21.1 / 30.3 ms |
| A1 off | 44.9 (44.7–45.0) | 52.3 | 0.0 / 0.0 % | 20.6 / 30.3 ms |

- A1 adds 0.1 mJ per frame pair (within the runs' spread) and 0.5 ms to the send p99, with no late frames.
- **Same bitstream as offline:** on the same clip and QP, R0 (offline mode) and duplex_bench (`prepare`) give byte-identical bitstreams with A1 on (SHA-256 `3a40e996…3e105c`) and with A1 off (`35d7fcb6…a9da130`) ([`D8_A1_in_the_runtime_test/raw_data/sha.txt`](D8_A1_in_the_runtime_test/raw_data/sha.txt)).

## D6 NE-scheduling test: how the encoder and decoder share the Neural Engine ([`D6_NE_scheduling_test/`](D6_NE_scheduling_test/))

`--ne-sched`: shared (both whenever ready), turns (one at a time), offset4 / offset2 (the receiving side starts a quarter / half of a frame period after the sending side: 8.3 / 16.7 ms at 30 fps), keepwarm (dummy work to keep the NE clocked). 3 settings × 5 schedules × 3 runs, NE–NE, A1 off.

| Setting | Schedule | Late send / receive | p99 send / receive | `pm_mJ` | `chip_mJ` |
|---|---|---|---|---|---|
| B\* | shared | 0.0 / 0.0 % | 30.7 / 30.2 ms | 66.6 | 79.2 |
| | turns | 0.0 / 0.1 % | 22.4 / 32.3 | 66.8 | 79.4 |
| | offset4 | 0.0 / 0.0 % | 23.7 / 22.2 | 65.0 | 77.7 |
| | **offset2** | 0.0 / 0.0 % | **21.4 / 21.9** | **64.1** | **76.9** |
| | keepwarm | 0.0 / 0.0 % | 25.8 / 25.3 | 111.1 | 159.8 |
| MLVC-S 540p | shared | 0.0 / 0.0 % | 26.5 / 25.6 | 45.9 | 53.4 |
| | turns | 0.0 / 0.0 % | 18.7 / 27.8 | 45.5 | 53.0 |
| | offset4 | 0.0 / 0.0 % | 26.5 / 19.5 | 45.5 | 53.0 |
| | **offset2** | 0.0 / 0.0 % | **20.5 / 20.8** | **45.4** | **52.9** |
| | keepwarm | 0.0 / 0.0 % | 22.5 / 23.3 | 97.5 | 142.2 |
| MLVC-S 720p | shared | 4.2 / 0.6 % | 34.1 / 32.9 | 110.6 | 118.8 |
| | turns | 0.0 / 1.4 % | 22.3 / 33.8 | 111.8 | 120.0 |
| | offset4 | 0.6 / 0.0 % | 27.4 / 26.9 | 110.6 | 118.8 |
| | **offset2** | **0.0 / 0.0 %** | **22.4 / 22.4** | 111.1 | 119.4 |
| | keepwarm | 0.1 / 0.0 % | 32.5 / 32.1 | 150.0 | 196.6 |

![D6 NE-scheduling test: p99 time per frame of the slower direction under five schedules](../../figures/fig_D6_NE_schedule.png)

*The p99 of the slower direction (the larger of send and receive) per schedule, from [`D6_NE_scheduling_test/results/summary.csv`](D6_NE_scheduling_test/results/summary.csv).*

offset2 has no late frames on any setting, the lowest p99 on all three (5–12 ms below shared), and energy within ±0.6 mJ of shared (2.3 mJ lower on B\*). keepwarm costs 40–80 mJ more on every setting.

## D4 controller-priority test: the controller thread's priority ([`D4_controller_priority_test/`](D4_controller_priority_test/))

Controller on (one setting, so no switches), live Apple Vision every 10 frames on the call clip `rcjoin`, thread QoS user-interactive / utility / background, B\* and MLVC-S 540p, 3 runs.

| Setting | QoS | Detection, median | Frame → decision, median / p99 | `chip_mJ` (CPU part) | Late send / receive |
|---|---|---|---|---|---|
| B\* | user-interactive | 8.5 ms | 8.9 / 14.9 ms | 80.9 (3.0) | 0.0 / 0.0 % |
| | utility | 22.1 | 22.5 / 29.8 | 81.1 (3.1) | 0.0 / 0.0 % |
| | background | 25.2 | 25.8 / 32.6 | 79.8 (2.7) | 0.0 / 0.0 % |
| MLVC-S 540p | user-interactive | 8.9 | 9.3 / 16.0 | 54.9 (3.3) | 0.0 / 0.0 % |
| | utility | 19.2 | 19.7 / 28.8 | 55.0 (3.4) | 0.0 / 0.0 % |
| | background | 23.2 | 23.8 / 30.9 | 54.1 (2.9) | 0.0 / 0.0 % |

User-interactive makes decisions 2.5–3× faster. Background saves 0.8–1.1 mJ per frame pair. The call itself is unaffected by any of the three.

## D5 face-detection placement test: where and how often faces are detected ([`D5_face_detection_placement_test/`](D5_face_detection_placement_test/))

Vision's compute unit (NE, GPU, CPU, auto) × every 10 / 15 / 30 frames × B\* and MLVC-S 540p, on `rcjoin`, 3 runs. Recall is against the Step 8 labels (IoU ≥ 0.5, frames where a detection and a label coincide).

| Setting | Unit | Detection median / p99 | `chip_mJ` every 10 / 15 / 30 | Recall |
|---|---|---|---|---|
| B\* | NE | 8.4 / 14.2 ms | 81.0 / 80.3 / 79.8 | 100 % |
| | auto | 8.3 / 14.2 | 81.1 / 80.4 / 79.8 | 100 % |
| | GPU | 18.3 / 23.9 | 82.3 / 81.3 / 80.4 | 100 % |
| | CPU | 26.4 / 35.0 | 84.6 / 82.3 / 80.5 | 100 % |
| MLVC-S 540p | NE | 9.0 / 15.1 | 54.8 / 54.6 / 53.9 | 100 % |
| | auto | 8.9 / 17.6 | 55.0 / 54.5 / 53.8 | 100 % |
| | GPU | 19.4 / 25.9 | 56.0 / 55.2 / 54.3 | 100 % |
| | CPU | 27.6 / 36.1 | 62.0 / 59.0 / 56.2 | 100 % |

- The NE (and auto, which measures the same) is the fastest and cheapest unit.
- Detecting every 10 frames instead of every 30 costs 0.9–1.3 mJ (about 2 %) on the NE, and every unit kept the call at 0 % late.
- `rcjoin`'s faces are large, so 100 % recall here shows that the unit and interval lose no faces on this clip; it is not a small-face test.

## D1 + D7 switching and preloading test: switching and keeping models loaded ([`D1_D7_switching_and_preloading_test/`](D1_D7_switching_and_preloading_test/))

Self loopback (R0 encodes and decodes its own stream), a plan switching MLVC-S 540p ↔ 720p (NE–NE, A1) every 150 frames (11 switches per run). Two policies: `--preload all` (both models loaded) and `--preload ondemand` (load at the switch, unload the old one). 3 runs each. Then each policy holding its models with no call (D7).

| | all | ondemand |
|---|---|---|
| Dropped frames per run | 0 | 2–3 |
| Late sent frames near switches (±15 frames) | 0.0 % | 3.2 % |
| Worst sent frame at a switch | 27.7 ms | 126.7 ms |
| Model loads per run (median / max) | 0 | 11 (36.6 / 110.8 ms) |
| Peak memory during the call | 1478 MB | 1468 MB |
| Memory with no call (D7) | 1431 MB | 1372 MB |
| Power of holding the models, no call (D7) | not measurable (−0.4 mW) | not measurable (−0.6 mW) |
| `chip_mJ` during the call | 86.4 | 87.3 |

Received frames were late on 13–17 % of all frames in both policies. Per frame, this is entirely in the 720p segments (0.0 % in the 540p ones), with or without a switch nearby. In self loopback the received latency counts the encode and the decode of the same frame, and these runs used the shared NE schedule, which is the one D6 shows late on 720p. So this is not a cost of switching. The decoded frames around every switch are kept for a quality-dip check; they are not in the repo (about 2 GB).

## D2 per-task timing: time per task on every placement that reaches 30 fps ([`D2_per_task_timing/`](D2_per_task_timing/))

The 23 placements that reached 30 fps in exp 09, each with the encoder and decoder in parallel (shared) and in turns, 3 runs. All 23 run at 30 fps in R0 with ≤ 0.1 % late frames.

- `results/per_task.csv` holds the median and p99 of every task (S1–S6 send, R1–R5 receive) per placement and schedule.
- `results/placements.csv` holds, per placement:
  - t_enc and t_dec (encode = S3 + S4 + S5, decode = R2 + R3 + R4) in each schedule;
  - T_turns = t_enc + t_dec;
  - T_shared = the longer of the two pipelines when shared;
  - S = T_turns / T_shared, and the ceiling (t_enc + t_dec) / max(t_enc, t_dec);
  - exp 09's S and energy alongside.

| Placement | t_enc / t_dec shared (ms) | S | ceiling | exp 09 S | `pm_mJ` | exp 09 mJ |
|---|---|---|---|---|---|---|
| MLVC 360p NE–NE (B\*) | 12.2 / 13.1 | 1.4 | 1.9 | 1.1 | 67.0 | 65.3 |
| MLVC-S 540p NE–NE | 10.9 / 11.6 | 1.5 | 1.9 | 1.1 | 46.7 | 45.0 |
| MLVC 360p GPU–NE | 14.9 / 10.7 | 1.8 | 1.7 | 1.4 | 207.2 | 253.4 |
| MLVC-S 540p GPU–NE | 12.1 / 9.3 | 1.9 | 1.8 | 1.4 | 196.8 | 126.4 |
| MLVC-S 720p GPU–NE | 18.3 / 14.7 | 1.5 | 1.8 | 1.5 | 400.0 | 333.4 |
| MLVC 360p CPU–CPU | 26.8 / 27.4 | 1.5 | 2.0 | 1.5 | 249.7 | 246.5 |
| MLVC-S 720p GPU–GPU | 30.3 / 30.3 | 1.1 | 2.0 | 1.1 | 833.2 | 835.1 |

The other 16 placements are in `placements.csv`.

- **Energy:** NE and CPU placements match exp 09 within a few percent. Placements that use the GPU differ more from run to run, as the GPU energy check above shows for powermetrics.
- **S:** measured S ranges from 1.1 to 1.9. Here S is measured inside one paced call from per-task times, and exp 09 measured it differently. The NE–NE placements show 1.4–1.5, against exp 09's 1.1.

## Files

| Path | Contents |
|---|---|
| `<experiment>/results/` | `runs.csv` (one row per run, both energy methods, timing), `summary.csv` (median per arm); D1 + D7 and D2 have their own tables, listed above |
| `<experiment>/raw_data/<run>/` | `run.txt`, `t.txt` (start, end), `console.log`, `bench_frames.csv.gz` (per frame and direction, duplex_bench's columns), `frames.csv.gz` (per frame and task: start, end, unit), `decisions.csv`, `switches.csv`, `memory.csv` |
| `<experiment>/raw_data/idle/` | That experiment's 120 s idle |
| `energy_traces/` | Every run's `power.txt` (powermetrics, 100 ms) and `ioe.csv` (chip counters, 100 ms), packed per experiment in 45 MB parts. Restore one experiment with `cat d2_energy_traces.tgz.part_* \| tar xz`. Inside, the folders use the batch's short names: `d0`, `gpugap`, `d6`, `d4`, `d5`, `d1_d7`, `d2`, then `raw_data/<run>/` as here |
| `scripts/n1_runs` | The batch (order, arms, rounds, both energy methods) |
| `scripts/n1_tables.py` | Every table here. It reads `phase2/<experiment>/`; gunzip the `.csv.gz` files first |
| `logs/out_n1_runs.txt` | The console log of the whole batch |
| `logs/thermal.csv` | Thermal state through the batch |
| `scripts/night/` | The night of 3 Dec (GPU energy check rerun, D8, D11, D12) and the battery block: `night` (the runs), `night_tables.py` (the tables of the GPU energy check rerun, D8 and D11), `d11_call.py` (the scripted call), `night_bat.py` (battery logger), `d12_*.py` (D12). On the Mac they ran from one folder that also held `n1_tables.py` (`../n1_tables.py` here) and E1b's `e1b_decide.py` |
| `logs/out_night.txt` | The console log of the night of 3 Dec (its check, then every run) and of the battery block that followed (3–4 Dec) |
| `energy_traces/gpugap2_*`, `energy_traces/d8_*` | The traces of the GPU energy check rerun and D8 (inside: `gpugap2/raw_data/<run>/`, `d8/raw_data/<run>/`)  |
