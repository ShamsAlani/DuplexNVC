# D10 runtime reproduction test on the M1: does the runtime run the same on another chip?

**Question.** Does R0, the live runtime, reproduce the M1's own B\* result from the cross-chip study, so that R0's results hold on other chips?

**What is run.** This is the D0 runtime reproduction test exactly, on the M1. The only differences are this Mac's paths and its own baseline as the comparison.

- **Build.** R0 is built from `controller/R0_DuplexNVC_runtime/code/`, against libmlvc at `eb5d60a`.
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

`d10_tables.py` computes the tables with D0's own code (`controller/runtime_tests/scripts/n1_tables.py`). It was checked on D0's runs from the reference Mac, where it gives the same numbers as D0's `summary.csv`.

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

**Run:** Tue 1 Dec 2026, 10:37–10:52 pm, MacBook Air M1, 8 GB, macOS 27.2.1 (26B131), on AC, quiet mode, libmlvc `eb5d60a`. Every run sent 1,802 and received 1,801 frames, with 0 dropped and 0 decode failures. The thermal state was `nominal` for all 877 logged seconds.

| Run | Frame rate send / receive | Late send / receive | p99 send / receive (ms) | mJ per frame pair |
|---|---|---|---|---|
| 1 | 30.0 / 30.0 | 0.0 / 0.0 % | 30.7 / 28.3 | 120.8 |
| 2 | 30.0 / 30.0 | 0.0 / 0.0 % | 31.3 / 28.8 | 120.8 |
| 3 | 30.0 / 30.0 | 0.0 / 0.0 % | 30.4 / 27.7 | 120.8 |
| 4 | 30.0 / 30.0 | 2.1 / 0.5 % | 34.8 / 32.7 | 121.2 |
| 5 | 30.0 / 30.0 | 5.6 / 0.7 % | 35.9 / 32.9 | 121.3 |

| | R0, B\* (median of 5) | M1's B\* (`duplex_bench`) | Difference |
|---|---|---|---|
| Frame rate, send / receive | 30.01 / 30.00 | 30.01 / 30.00 | −0.01 / +0.02 % |
| Late frames, send / receive | 0.0 / 0.0 % (max 5.6 / 0.7) | 7.14 / 1.32 % | −7.1 / −1.3 points |
| p99, send / receive | 31.3 / 28.8 ms | 37.2 / 33.5 ms | −15.9 / −13.8 % |
| Energy, mJ per frame pair | **120.8** (120.8–121.3) | **121.2** | **−0.3 %** |
| Bitstream SHA-256 (same clip, QP 26) | `a3ab4471…eb5af` | `a3ab4471…eb5af` | Identical; also identical to D0 on the reference Mac |

### What it shows

- **R0 reproduces the M1's B\* energy within 0.3 %**, inside the 1–2 % asked for. The bitstream is byte-identical to `duplex_bench`'s on this Mac and to D0's on the M4 Pro, so R0 codes exactly the same stream on both chips.
- **R0 adds no time.** Its p99 is 4–6 ms lower and it has fewer late frames than `duplex_bench` on Day 2. D0 found the same on the M4 Pro (about 4 ms lower).
- **B\* is still borderline at 30 fps on the M1.** Three runs had no late frames, but runs 4 and 5 had 2.1 % and 5.6 % late sends, above the 1 % limit. This agrees with Day 2: on this chip B\* is not reliably real time, whichever program runs it.

### A first attempt that was set aside

A first run, started one minute after R0 was built, was disturbed by background work. During its 120 s idle recording the Mac drew 625 mW (262 mW on the Neural Engine) against 38 mW on Day 5. Its first two runs dropped 262 and 99 frames. The over-large idle made every run's energy about 20 mJ too low (102.9 mJ). The run was repeated after Spotlight was paused and the Mac had settled. The first attempt is kept on the M1 (`runs/m1_d10_first`) and is not used here.
