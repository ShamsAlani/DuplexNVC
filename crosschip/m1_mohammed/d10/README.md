# D10 on the M1: does the runtime run the same on another chip? (Task 14)

**Question.** Does R0, the live runtime, reproduce the M1's own B\* result from the cross-chip study, so that R0's results hold on other chips?

**What is run.** This is Task 6 (D0) exactly, on the M1. The only differences are this Mac's paths and its own baseline as the comparison.

- **Build.** R0 is built from `controller/R0_live_runtime/code/`, against libmlvc at `eb5d60a`.
- **Idle.** 120 s of idle is recorded first.
- **Runs.** 5 runs of 60 s, each followed by 60 s of rest. Every run uses the same settings:
  - R0 in loopback, with B\* fixed: full MLVC 360p NE–NE, QP 26, an I-frame every 64 frames;
  - the baseline's stored incoming stream;
  - controller off, A1 off;
  - paced at 30 fps, with 64 warm-up frames.
- **Energy.** Energy uses the baseline's method: `powermetrics` (`cpu_power`, `gpu_power`) every 100 ms, idle subtracted, per frame pair.
- **Bitstream check.** One clip is encoded at QP 26 twice: by R0 (offline) and by `duplex_bench` (`prepare`). The SHA-256 of the two bitstreams is compared.

**Compared with:**

- **Timing:** Day 2's paced B\* run (`../02_m1_timing/results/M1_duplex30.csv`): 30.01 / 30.00 fps, 7.14 % / 1.32 % late, p99 37.18 / 33.47 ms (send / receive).
- **Energy:** Day 5 (`../05_m1_energy/`): 121.2 mJ per frame pair.
- **Bitstream:** D0's bitstream hash on the reference Mac (`a3ab4471…eb5af`). NE–NE bitstreams are byte-identical across chips (Day 3), so the M1's hash should equal it.

## How to run

| Script (in `~/Downloads/dm1`) | What it does | Time | Conditions |
|---|---|---|---|
| `m1_r0_build` | Builds R0 into `~/Downloads/duplexnvc-m1/phase2/r0/build/r0` | 5–10 min the first time | Wi-Fi on (CMake downloads Boost once) |
| `m1_quiet` | Quiet mode, as for Day 2 and Day 5 | 1 min | – |
| `m1_d10` | Idle, the 5 runs, the bitstream check, the tables, then a copy into the clone | about 15 min | Quiet mode, charger in, Low Power Mode off, lid open, password once. Resumable |
| `m1_unquiet` | Restores normal settings | 1 min | – |

`d10_tables.py` computes the tables with D0's own code (`controller/runtime_experiments/scripts/n1_tables.py`). It was checked on D0's runs from the reference Mac, where it gives the same numbers as D0's `summary.csv`.

## Files

| Path | Contents |
|---|---|
| `raw_data/M1_d10_r<n>/` | Per run: `run.txt`, `t.txt`, `console.log`, `decisions.csv`, `switches.csv`, `memory.csv`, `frames.csv.gz`, `bench_frames.csv.gz`, `power.txt.gz` |
| `raw_data/idle/` | The 120 s idle recording |
| `raw_data/sha.txt`, `raw_data/sha_r0/`, `raw_data/sha_db/` | The bitstream check (the bitstreams themselves are not copied) |
| `results/runs.csv`, `results/summary.csv` | Per run, and the median over runs with the M1's B\* row |
| `results/d10_comparison.csv` | One row: R0 against the M1's B\* (difference in %; late frames as a difference in points) and the three hashes |
| `raw_data/logs/` | `out_m1_r0_build.txt`, `out_m1_d10.txt` |

## Results

Not yet run.
