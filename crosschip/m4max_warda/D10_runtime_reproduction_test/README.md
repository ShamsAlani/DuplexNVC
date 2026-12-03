# D10 runtime reproduction test: R0, the DuplexNVC runtime, on the M4 Max, against this chip's own B\*

**Question.** On the M4 Max, does R0 (the live runtime) running B\* (full MLVC 360p, encoder and decoder on the NE, controller off, A1 off) reproduce the B\* result the baseline program measured on the same chip? The same test as D0 on Shams's M4 Pro.

**Answer.**
1. **Frame rate, late frames and bitrate are the same.** R0 sends 30.012 fps and receives 30.01 fps (B\*: 30.004 / 30.008), with 0 late or dropped frames in all five runs. Both directions carry exactly B\*'s bitrate, 120.457 and 287.085 kbps.
2. **The bitstream is identical.** R0 and the baseline program encode the same clip at the same QP to files with the same SHA-256, `a3ab4471622647d9…`.
3. **p99 latency is 5–9 % lower than B\*** (27.366 / 27.593 ms against 30.2 / 29.2 ms).
4. **Energy per frame pair:** NE 78.622 mJ and total 72.715 mJ for R0; the B\* values on this chip are 62.8 and 64.7 mJ (27 Nov). On Shams's M4 Pro, D0 gave 65.0 mJ for R0.

## Results

| Metric | R0 (median of 5 runs) | B\* on this chip (27 Nov) | R0 / B\* |
|---|---|---|---|
| Frame rate, send (fps) | 30.012 | 30.004 | 1.0 |
| Frame rate, receive (fps) | 30.010 | 30.008 | 1.0 |
| Late or dropped, send (%) | 0.000 | 0.000 | – |
| Late or dropped, receive (%) | 0.000 | 0.000 | – |
| p99 latency, send (ms) | 27.366 | 30.211 | 0.906 |
| p99 latency, receive (ms) | 27.593 | 29.171 | 0.946 |
| Bitrate, send (kbps) | 120.457 | 120.457 | 1.0 |
| Bitrate, receive (kbps) | 287.085 | 287.085 | 1.0 |
| Energy per frame pair, NE (mJ) | 78.622 | 62.773 | 1.252 |
| Energy per frame pair, total (mJ) | 72.715 | 64.675 | 1.124 |

Five runs of 60 s, paced at 30 fps, 1 Dec. Every number is computed as in the baseline: `analyze_run.py` (first 64 frames of each direction discarded, late-or-dropped rule, p99 of due-to-done) and the energy of experiment 06 (`powermetrics` CPU + GPU + ANE over the steady window, 120 s idle subtracted, per frame pair).

### Each run

| Run | Send fps | Receive fps | Late send / receive (%) | p99 send / receive (ms) | NE (mJ) | Total (mJ) |
|---|---|---|---|---|---|---|
| r0_bstar_r1 | 30.012 | 30.01 | 0.288 / 0.288 | 25.313 / 25.067 | 81.334 | 78.928 |
| r0_bstar_r2 | 30.011 | 30.009 | 0.0 / 0.115 | 27.787 / 27.528 | 79.176 | 72.715 |
| r0_bstar_r3 | 30.012 | 30.008 | 0.0 / 0.0 | 27.366 / 27.593 | 78.306 | 72.609 |
| r0_bstar_r4 | 30.013 | 30.01 | 0.0 / 0.0 | 27.045 / 27.855 | 78.246 | 75.872 |
| r0_bstar_r5 | 30.012 | 30.01 | 0.0 / 0.0 | 28.225 / 27.896 | 78.622 | 72.239 |

Frames per run: sent 1802, received and decoded 1801, decode failures 0, dropped 0, switches 0, decisions 0.

### Bitstream check

| Program | SHA-256 of the encoded clip (full MLVC 360p, NE, QP 26, I-frame period 64) |
|---|---|
| R0 `--mode offline` | `a3ab4471622647d91f09e7751b0fb3b2528ada5f77e04902f4c6cfae078eb5af` |
| Baseline `duplex_bench prepare` | `a3ab4471622647d91f09e7751b0fb3b2528ada5f77e04902f4c6cfae078eb5af` |

## What was run

| Date | Experiments | Duration | What |
|---|---|---|---|
| 1 Dec | D10 (R0 against B\*, as D0 on the M4 Pro) | about 25 min | R0 built from `controller/R0_DuplexNVC_runtime/code` with libmlvc commit eb5d60a; 120 s idle; five 60 s paced 30 fps B\* runs with `powermetrics` (file loopback with the baseline's incoming stream, `--a2 off`, `--qp 26`, `--iframe-period 64`); R0 and the baseline program encoding the same clip |

Quiet mode: AC power, Low Power Mode off, Energy Mode automatic, maximum brightness, Wi-Fi and Bluetooth off, no other apps; Wi-Fi was on only while R0 was built.

## Files

| Path | Contents |
|---|---|
| `results/summary.csv` | The table above |
| `results/runs.csv` | The five runs |
| `raw_data/` | `powermetrics` output, frame logs and console log of every run, the idle measurement, `sha.txt` (bitstreams not included) |
| `out_d10_run.txt` | Printed output of the run |
| `scripts/d10_run` | The measurement (run `bash d10_run`) |
| `scripts/d10_sum.py` | The summary, `python3 d10_sum.py <raw_data> <repo> [out]` |
