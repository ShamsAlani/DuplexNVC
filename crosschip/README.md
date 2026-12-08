# crosschip/

The cross-chip study: the key baseline measurements repeated on other Apple Silicon chips and compared with the M4 Pro baseline in [`../baseline/`](../baseline/), plus the first two-laptop call program (the real calls are in [`../E2_real_call_test/`](../E2_real_call_test/)).

| Folder | Chip | Owner | Contents |
|---|---|---|---|
| [`m1_mohammed/`](m1_mohammed/) | M1 | Mohammed Alawadhi | Setup, timing, decode drift, contention, energy (Days 1–5), the E2 call (the first call program's loopback test and the M1's side of the real calls), and the D10 runtime reproduction test. Every run, file and table is prefixed `M1_`. Step-by-step guide in its README |
| [`m4max_warda/`](m4max_warda/) | M4 Max | Warda | MacBook Pro 16-inch M4 Max against the M4 Pro, the M3 Pro (paper) and the M1: B\* (timing, sharing, 30 fps call, energy), each network alone on the NE, GPU and CPU at all 7 settings, GPU-encoder 30 fps calls, contention (experiment 12) and decoding across chips |

Each step folder has the baseline's layout: `scripts/`, `raw_data/` (run records and console logs, no video), `results/` (tables) and a README with the question, what was run, the files and the results.

<p align="center"><img src="../figures/fig_NE_time_per_chip.png" width="520" alt="Time of one network on the NE on each chip: M3 Pro (MLVC paper), M4 Pro, M4 Max and M1"></p>

*The time of one network on the NE (mean of encoder and decoder) on each chip. The M4 Pro and the M4 Max are equal at every setting, although the M4 Max has twice the bandwidth. The M1 ran B\*. From the final report (Fig. 14).*

## Status

| Chip | Done | Headline |
|---|---|---|
| M4 Max (MacBook Pro 16-inch, 64 GB) | All M4 Max steps (22 Nov, 27 Nov) | **NE: same as the M4 Pro** despite 2× bandwidth: every network within 2.3 %, S = 1.11, 64.7 vs 65.3 mJ per frame pair, memory load +4.1 % (M4 Pro +4.4 %, M1 +18.8 %); the M4 generation is 1.3–1.5× faster than the M3 Pro and 1.6× faster than the M1. **GPU: 1.6–1.75× faster** (40 vs 20 cores), turning full MLVC 720p and MLVC-S 1080p (encoder GPU, decoder NE) from 15 into **30 fps**. **Decoding identical:** every M4 Pro frame decodes bit-identically on the M4 Max NE; same bitstream when encoding |
| M1 (MacBook Air, 8 GB) | Days 1–5: setup, timing, decode drift, contention, energy (20–22 Nov) | 1.62× slower and 1.86× more energy per frame pair than the M4 Pro; the Neural Engine shares the two networks exactly as poorly (S = 1.11 on both chips) and memory bandwidth explains only 19 % of slowdown; the baseline B\* misses 30 fps on the M1 (4–7 % late sends), but taking turns or a light background load that keeps the clocks up brings it to 0 %; **no cross-chip drift**: both chips encode to identical bitstreams and decode on the NE to identical pictures |
