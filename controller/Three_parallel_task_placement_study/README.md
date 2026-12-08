# Three parallel task placement study: experiment 09's placement study with the controller running (4–5 Dec 2026)

**Question.** Experiment 09 ([`../../baseline/09_placement_experiment/`](../../baseline/09_placement_experiment/)) measured every encoder–decoder placement with the two networks alone. In DuplexNVC a third task runs at the same time: the controller, whose face detector (Apple Vision) is itself a network and by default runs on the Neural Engine (NE). Do experiment 09's speedups, feasibility labels and placement conclusions still hold once the detector shares the chip, and does DuplexNVC's NE schedule (the receiving side half a frame period after the sending side, `offset2`, from the [D6 NE-scheduling test](../runtime_tests/README.md#d6-ne-scheduling-test-how-the-encoder-and-decoder-share-the-neural-engine-d6_ne_scheduling_test)) change the labels?

**Short answer.** Yes, they hold. With the detector on the NE, the parallel time per frame pair on NE–NE is within 0.11 ms of experiment 09's at every setting, and the detector changed no feasibility label. The fastest serial program at every setting is still both networks and the detector on the NE. The NE schedule does change the labels: with `offset2`, **MLVC-S 720p, full MLVC 540p and MLVC-S 1080p reach 30 fps on NE–NE**, where experiment 09's schedule gave them 15 fps only. On NE–NE at 30 fps the NE is also the cheapest unit for the detector.

## Method

Run in R0, the DuplexNVC runtime ([`../R0_DuplexNVC_runtime/`](../R0_DuplexNVC_runtime/)), on the MacBook Pro M4 Pro (macOS 26.6.2), on AC, in quiet mode (Wi-Fi and Bluetooth off, maximum brightness, no other apps), with experiment 09's protocol:

- **84 combinations:** 7 settings (full MLVC 360p = B\*, 540p, 720p, 1080p; MLVC-S 540p, 720p, 1080p) × encoder–decoder NE–NE, NE–GPU, GPU–NE, GPU–GPU × the face detector on the NE, the GPU or the CPU, on every 10th frame (DuplexNVC's interval). The CPU placements of the codec are left out.
- **Per combination:**
  - **unpaced, 3 rounds of** a *serial* run (one thread: encode frame k, run the detector on it if it is a 10th frame, decode frame k) and a *parallel* run (encoder, decoder and controller each in its own thread, at once), 60 s each;
  - **30 fps:** 5 paced calls of 60 s with `powermetrics` and the chip's energy counters, with the `offset2` schedule;
  - **15 fps:** 3 paced calls of 60 s where more than 1 % of frames were late or dropped in either direction at 30 fps;
  - 60 s rest after every run, a 120 s idle before each setting.
- **As in experiment 09:** QP 26, an I-frame every 64 frames, A1 off, the setting's camera clip and stored incoming stream, the first 64 frames of each direction discarded, the settings in experiment 09's batch order. The controller has one setting, so it detects and decides but never switches; the timing guard is off.
- **T per frame pair** is experiment 09's: the slower direction's mean interval between finished frames, median over the 3 rounds. **S = T_serial / T_parallel.** The best serial program is chosen afterwards from the measured serial times (`results/serial_times.csv`).
- **Energy per frame pair at 30 fps, both methods:** `chip` = the chip's energy counters (CPU + GPU + ANE + DRAM, the GPU counted once, from the `GPU Energy` channel); `pm` = `powermetrics` (CPU + GPU + ANE).

**Effort.** One run of all 84 combinations, Fri 4 Dec 5:29 am to Sat 5 Dec 10:21 pm (2,451 min, 40.9 h), after a 15-minute check (Fri 4 Dec 5:21 am). No run was set aside.

## Results

### Unpaced: serial and parallel time with the detector (ms per frame pair) and S

Detector on the NE (every 10 frames), T_serial / T_parallel and S:

| Encoder–decoder | B\* (MLVC 360p) | MLVC-S 540p | MLVC-S 720p | MLVC 540p | MLVC-S 1080p | MLVC 720p | MLVC 1080p |
|---|---|---|---|---|---|---|---|
| NE–NE | 12.40 / 10.74, 1.15 | 10.67 / 8.62, 1.24 | 18.30 / 15.18, 1.21 | 24.80 / 21.72, 1.14 | 39.07 / 32.97, 1.18 | 46.03 / 41.43, 1.11 | 96.35 / 87.31, 1.10 |
| NE–GPU | 20.20 / 14.61, 1.38 | 17.03 / 12.65, 1.35 | 27.59 / 20.64, 1.34 | 39.68 / 29.71, 1.34 | 57.87 / 42.36, 1.37 | 67.67 / 46.44, 1.46 | 157.49 / 103.33, 1.52 |
| GPU–NE | 20.42 / 14.37, 1.42 | 16.81 / 10.97, 1.53 | 27.08 / 17.85, 1.52 | 39.22 / 27.04, 1.45 | 56.16 / 37.08, 1.51 | 66.97 / 45.05, 1.49 | 155.06 / 99.16, 1.56 |
| GPU–GPU | 27.18 / 21.73, 1.25 | 22.01 / 17.52, 1.26 | 35.84 / 30.65, 1.17 | 53.06 / 46.12, 1.15 | 74.58 / 66.63, 1.12 | 89.06 / 80.81, 1.10 | 194.20 / 182.91, 1.06 |

Without the detector, experiment 09 (T_turns / T_shared, S):

| Encoder–decoder | B\* (MLVC 360p) | MLVC-S 540p | MLVC-S 720p | MLVC 540p | MLVC-S 1080p | MLVC 720p | MLVC 1080p |
|---|---|---|---|---|---|---|---|
| NE–NE | 11.81 / 10.68, 1.11 | 9.79 / 8.53, 1.15 | 16.87 / 15.08, 1.12 | 23.79 / 21.66, 1.10 | 36.52 / 32.88, 1.11 | 44.63 / 41.33, 1.08 | 94.04 / 87.20, 1.08 |
| NE–GPU | 19.65 / 14.44, 1.36 | 16.09 / 11.98, 1.34 | 26.26 / 19.47, 1.35 | 38.65 / 28.03, 1.38 | 55.41 / 39.18, 1.41 | 66.32 / 45.86, 1.45 | 147.13 / 100.28, 1.47 |
| GPU–NE | 19.80 / 14.61, 1.36 | 15.84 / 11.57, 1.37 | 25.69 / 17.17, 1.50 | 38.27 / 27.61, 1.39 | 53.61 / 36.63, 1.46 | 65.62 / 45.11, 1.45 | 148.91 / 98.03, 1.52 |
| GPU–GPU | 26.51 / 22.20, 1.19 | 21.02 / 17.23, 1.22 | 34.00 / 29.84, 1.14 | 52.18 / 46.15, 1.13 | 72.01 / 65.97, 1.09 | 86.79 / 80.92, 1.07 | 190.15 / 181.39, 1.05 |

The same tables with the detector on the GPU and on the CPU are in `results/summary.txt`.

- **The parallel runtime is unchanged by the detector on the NE:** on NE–NE its time is within 0.06–0.11 ms of experiment 09's shared time at every setting (MLVC-S 540p: 8.62 against 8.53 ms).
- **The detector adds 0.59–2.55 ms to the best serial program** (NE–NE, detector on the NE, against experiment 09's taking turns): B\* 11.81 → 12.40, MLVC-S 540p 9.79 → 10.67, MLVC-S 720p 16.87 → 18.30, MLVC 540p 23.79 → 24.80, MLVC-S 1080p 36.52 → 39.07, MLVC 720p 44.63 → 46.03, MLVC 1080p 94.04 → 96.35 ms.
- **The fastest serial program is still both networks and the detector on the NE** at every setting: no other placement or detector unit has a lower serial time.
- **S on NE–NE is 1.10–1.24 with the detector on the NE and 1.12–1.38 with it on the CPU,** which overlaps with the NE better than a second NE task does. Placements that split the networks across the NE and the GPU reach up to 1.69 (MLVC-S 540p GPU–NE, detector on the CPU), because two different processors really run at once; their absolute times are still higher than NE–NE.
- **Detection time:** about 4 ms when run inline on the NE (serial runs); 7.0–7.9 ms on the NE during NE–NE calls at 30 fps; 10–64 ms on the GPU and 15–32 ms on the CPU, depending on what else runs there (per combination in `results/combos.csv`).

### Paced 30 fps calls with `offset2`: labels and energy

Feasibility labels (experiment 09's rule: 30 fps if at most 1 % of frames are late or dropped in each direction), the same for all three detector units:

| Encoder–decoder | B\* | MLVC-S 540p | MLVC-S 720p | MLVC 540p | MLVC-S 1080p | MLVC 720p | MLVC 1080p |
|---|---|---|---|---|---|---|---|
| NE–NE | 30 fps | 30 fps | **30 fps** (exp 09: 15 fps only) | **30 fps** (exp 09: 15 fps only) | **30 fps** (exp 09: 15 fps only) | 15 fps only | infeasible |
| NE–GPU | 30 fps | 30 fps | 30 fps | 30 fps | 15 fps only | 15 fps only | infeasible |
| GPU–NE | 30 fps | 30 fps | 30 fps | 30 fps | 15 fps only | 15 fps only | infeasible |
| GPU–GPU | 30 fps | 30 fps | 30 fps | 15 fps only | infeasible | infeasible | infeasible |

Every label equals experiment 09's except the three marked, all on NE–NE: the half-period offset, not the detector, changes them. Full MLVC 540p at 30 fps no longer needs a GPU encoder (experiment 09: 635 mJ per frame pair, `pm`); NE–NE runs it at 187.7 mJ (`pm`; 210.9 `chip`, detector on the NE).

Energy per frame pair on NE–NE at 30 fps (`chip` / `pm`, mJ), by detector unit:

| Setting | Detector on the NE | on the GPU | on the CPU |
|---|---|---|---|
| B\* (MLVC 360p) | 78.1 / 65.4 | 79.3 / 66.4 | 83.7 / 70.3 |
| MLVC-S 540p | 54.1 / 46.5 | 55.4 / 47.6 | 61.1 / 52.5 |
| MLVC-S 720p | 120.4 / 112.2 | 121.7 / 113.2 | 126.4 / 117.1 |
| MLVC 540p | 210.9 / 187.7 | 212.4 / 189.0 | 216.9 / 193.2 |
| MLVC-S 1080p | 325.6 / 296.8 | 328.5 / 299.3 | 333.6 / 304.3 |

- **The NE is the cheapest detector unit** on every NE–NE setting: the GPU detector costs 1.2–2.9 mJ more per frame pair and the CPU detector 5.6–8.0 mJ more (`chip`).
- No late frames (at most 0.0 %) in any of these calls.
- Every placement with a network on the GPU costs more than NE–NE at the same setting (MLVC-S 540p: 117.7–443.8 mJ with a GPU network, against 54.1–61.1 on NE–NE); all 84 combinations are in `results/combos.csv` and `results/summary.txt`.

## Conclusions

1. **Experiment 09's characterization holds with the controller running.** The detector on the NE leaves the parallel runtime unchanged (within 0.11 ms), adds 0.6–2.6 ms to the best serial program, and changes no feasibility label.
2. **The placement rule stands:** both networks and the detector on the NE, staggered by half a frame period; a network moves to the GPU only when the NE cannot keep up, at a large jump in energy.
3. **The NE schedule matters more than the detector:** with `offset2`, three more settings reach 30 fps on the NE alone (MLVC-S 720p, MLVC 540p, MLVC-S 1080p).

## Files

| Path | Contents |
|---|---|
| `results/combos.csv` | One row per combination: T_serial, T_parallel, S, the detector's time and the unit Vision used, the 30 fps result (frame rate, late or dropped, p99, kbps), the 15 fps result, energy per frame pair at 30 fps (both methods), the label, and experiment 09's T_turns, T_shared, S and label for the same placement |
| `results/serial_times.csv`, `results/parallel_times.csv` | T_serial and T_parallel of every combination |
| `results/summary.txt` | The tables above for each detector unit, experiment 09's table beside them, and every 30 fps result |
| `raw_data/` | Every run's records, packed in parts (see [`raw_data/README.md`](raw_data/README.md)) |
| `logs/out_x3c.txt` | The console log: the check, then every combination |
| `logs/thermal.csv` | Thermal state through the run |
| `scripts/` | The run (`x3c`), the tables (`x3c_tables.py` with `n1_tables.py`), experiment 09's table it reads, and R0's source as built for this run (see [`scripts/README.md`](scripts/README.md)) |

The scripts, the log and the raw-data archive keep the file names they were run with (`x3c`, `x3c_tables.py`, `out_x3c.txt`, `x3c_raw_data.tgz`, and `phase2/x3c/` on the Mac).
