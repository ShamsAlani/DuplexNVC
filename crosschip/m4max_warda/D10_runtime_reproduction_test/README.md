# D10 runtime reproduction test: R0, the DuplexNVC runtime, on the M4 Max, against this chip's own B\*

**Question.** On the M4 Max, does R0 (the live runtime) running B\* (full MLVC 360p, encoder and decoder on the NE, controller off, A1 off) reproduce the B\* result of the baseline program on the same chip? The same test as D0 on Shams's M4 Pro and D10 on Mohammed's M1.

**Answer.** Yes. R0 and the baseline program were run back to back on 7 Dec with the same protocol.
1. **Energy is the same.** R0 uses **82.2 mJ per frame pair on the NE against 82.4 mJ for B\* (-0.3 %)**, and 82.3 against 83.1 mJ in total (-0.9 %).
2. **Frame rate, late frames and bitrate are the same.** Both send and receive 30.01 fps with 0 % late or dropped frames (median of 5 runs) and carry exactly B\*'s bitrate, 120.457 and 287.085 kbps.
3. **p99 latency is the same:** 27.3 / 27.9 ms for R0 against 26.8 / 27.9 ms for B\* (send / receive).
4. **The bitstream is identical.** R0 and the baseline program encode the same clip at the same QP to files with the same SHA-256, `a3ab4471622647d9…`, the same hash as D0 on the M4 Pro and D10 on the M1.

## Results

| Metric | R0 (median of 5 runs) | B\*, baseline program, same day (median of 5 runs) | R0 / B\* |
|---|---|---|---|
| Frame rate, send (fps) | 30.008 | 30.010 | 1.0 |
| Frame rate, receive (fps) | 30.010 | 30.008 | 1.0 |
| Late or dropped, send (%) | 0.000 | 0.000 | – |
| Late or dropped, receive (%) | 0.000 | 0.000 | – |
| p99 latency, send (ms) | 27.327 | 26.825 | 1.019 |
| p99 latency, receive (ms) | 27.908 | 27.885 | 1.001 |
| Bitrate, send (kbps) | 120.457 | 120.457 | 1.0 |
| Bitrate, receive (kbps) | 287.085 | 287.085 | 1.0 |
| Energy per frame pair, NE (mJ) | 82.192 | 82.409 | 0.997 |
| Energy per frame pair, total (mJ) | 82.322 | 83.071 | 0.991 |

Every number is computed as in the baseline: `analyze_run.py` (first 64 frames of each direction discarded, late-or-dropped rule, p99 of due-to-done) and the energy of experiment 06 (`powermetrics` CPU + GPU + ANE over the steady window, 120 s idle subtracted, per frame pair). Each program has its own 120 s idle measurement taken just before its runs.

### Each run

| Program | Run | Send / receive fps | Late send / receive (%) | p99 send / receive (ms) | NE (mJ) | Total (mJ) |
|---|---|---|---|---|---|---|
| R0 | r0_bstar_r1 | 30.013 / 30.01 | 0.0 / 0.0 | 19.768 / 22.77 | 83.745 | 83.953 |
| R0 | r0_bstar_r2 | 30.007 / 30.01 | 0.0 / 0.0 | 27.708 / 27.908 | 82.072 | 82.205 |
| R0 | r0_bstar_r3 | 30.011 / 30.009 | 0.0 / 0.0 | 27.327 / 28.518 | 82.192 | 82.322 |
| R0 | r0_bstar_r4 | 30.008 / 30.011 | 0.0 / 0.0 | 26.13 / 27.72 | 82.571 | 82.697 |
| R0 | r0_bstar_r5 | 30.007 / 30.01 | 0.0 / 0.058 | 27.41 / 28.023 | 81.898 | 82.017 |
| B* (duplex_bench) | W_r1 | 30.011 / 30.008 | 0.0 / 0.0 | 25.967 / 27.885 | 83.038 | 83.497 |
| B* (duplex_bench) | W_r2 | 30.008 / 30.006 | 0.0 / 0.058 | 27.297 / 28.48 | 82.022 | 82.503 |
| B* (duplex_bench) | W_r3 | 30.012 / 30.01 | 0.0 / 0.0 | 27.439 / 27.75 | 82.382 | 83.048 |
| B* (duplex_bench) | W_r4 | 30.008 / 30.005 | 0.0 / 0.0 | 26.825 / 27.668 | 82.87 | 83.349 |
| B* (duplex_bench) | W_r5 | 30.01 / 30.013 | 0.0 / 0.0 | 26.783 / 28.296 | 82.409 | 83.071 |

R0, every run: sent 1802 frames, received and decoded 1801, decode failures 0, dropped 0, switches 0, decisions 0.

### Bitstream check

| Program | SHA-256 of the encoded clip (full MLVC 360p, NE, QP 26, I-frame period 64) |
|---|---|
| R0 `--mode offline` | `a3ab4471622647d91f09e7751b0fb3b2528ada5f77e04902f4c6cfae078eb5af` |
| Baseline `duplex_bench prepare` | `a3ab4471622647d91f09e7751b0fb3b2528ada5f77e04902f4c6cfae078eb5af` |

## What was run

| Date | Experiments | Duration | What |
|---|---|---|---|
| 1 Dec | Build of R0 | – | R0 built from `controller/R0_DuplexNVC_runtime/code` with libmlvc commit eb5d60a |
| 7 Dec | D10, R0 running B\* | 17 min (1:43–1:59 am) | 120 s idle; five 60 s paced 30 fps runs with `powermetrics` and 60 s rests (file loopback with the baseline's incoming stream, `--a2 off`, `--qp 26`, `--iframe-period 64`); R0 and the baseline program encoding the same clip (SHA-256) |
| 7 Dec | D10, the baseline program's B\* on the same day | 17 min (1:59–2:16 am) | 120 s idle; five 60 s paced 30 fps `duplex_bench duplex` runs with `powermetrics` and 60 s rests (experiment 06 protocol) |

Quiet mode: AC power, Low Power Mode off, Energy Mode automatic, maximum brightness, Wi-Fi and Bluetooth off, no other apps.

## Files

| Path | Contents |
|---|---|
| `results/summary.csv` | The table above |
| `results/runs.csv` | The ten runs (five R0, five B\*) |
| `raw_data/` | R0: `powermetrics` output, frame logs and console log of every run, the idle measurement, `sha.txt` (bitstreams not included) |
| `raw_data_control/` | B\*: `powermetrics` output and frame logs of every run, the idle measurement |
| `out_d10_run.txt`, `out_d10_control.txt` | Printed output of the two runs |
| `scripts/d10_run` | R0 runs and the bitstream check (`bash d10_run`) |
| `scripts/d10_control` | The baseline program's B\* runs (`bash d10_control`) |
| `scripts/d10_sum.py` | The summary, `python3 d10_sum.py raw_data raw_data_control <repo> [out]` |
