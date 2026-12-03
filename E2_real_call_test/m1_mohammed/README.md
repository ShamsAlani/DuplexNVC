# E2 real-call test: M1 side, 2 Dec 2026

This is a real call between the MacBook Pro M4 Pro and the MacBook Air M1 over ZeroTier, running R0, the final controller with the timing guard.

- **M1:** MacBookAir10,1, 8 GB, macOS 27.2.1 (26B131).
- **Package:** `e2-3dec`.
- **Design, arms and file layout:** see the E2 README installed by `install_e2.sh`.

**This folder** holds `E2_results_m1_20261202_1800.zip`, the M1's end of the run (start 18:00 +04, end 18:40).

- **Bitstreams:** `outgoing.*` and `received.*` are not in the zip. They stay on the M1 in `phase2/e2/sessions/20261202_1800/calls`, for the drift analysis (Task 13).
- **Unzipped:**
  - `results/e2_calls.csv`: one row per call;
  - `results/e2_by_arm.csv`: the median of the 3 calls per arm;
  - `pre_checks.txt` and `out_e2_calls.txt`;
  - `calls/<call>/`: per-frame, per-task, controller, clock and power logs.

## Run

- **Sequence:** 120 s idle, a 10 s test call, then 15 calls of 60 s at 30 fps. That is 5 arms × 3 rounds, with the order changing each round.
- **Completion:** all 15 calls completed, and the setup check passed.
- **Clip:** the M1 sends `ce4peo`.
- **Arms 4 and 5:** the M4 Pro encodes MLVC-S 720p on its GPU and the M1 decodes it on the NE. The M1 sends MLVC-S 540p NE–NE.
- **Conditions:** charger in, Low Power Mode off, Wi-Fi, ZeroTier direct path, AirDrop's Wi-Fi link (`awdl0`) off. Ping to the peer was about 20 ms at 10 pings per second.
- **Round trip:** 16–17.5 ms in every call.

## Results (M1 side, median of 3 calls per arm)

| Arm | Send late | Recv late | e2e p50 / p99 (ms) | Lost | kbps out / in | Energy (mJ per frame pair, powermetrics) |
|---|---|---|---|---|---|---|
| bstar | 0.35 % | 0.17 % | 17.6 / 32.3 | 0 | 120 / 120 | 110.9 |
| s540a1 | 0.17 % | 0.00 % | 14.9 / 23.5 | 0 | 428 / 368 | 75.3 |
| controller | 0.35 % | 0.86 % | 19.2 / 32.3 | 0 | 592 / 528 | 178.2 |
| s720g_a2on | 0.23 % | 0.86 % | 20.8 / 32.1 | 0 | 428 / 656 | 131.5 |
| s720g_a2off | 0.12 % | 12.95 % | 21.7 / 1108.1 | 3 | 428 / 544 | 131.7 |

### What it shows

**Arms 4 and 5 decoded on the M1.**

- **Frames:** every call received 1,735–1,737 frames.
- **Decode failures:**
  - 0 in all three A2-on calls;
  - 13 in one A2-off call (c13, which also lost 3 frames).
- **A2's cost in bits:** with A2 on, the M4 Pro's 720p stream arrived at 656 kbps against 544 kbps with A2 off (+21 %).
- **Comparison with the M4 Max session:** these arms decoded 0 frames there with package `e2-1dec`.

**The controller ran 720p on the M1 for the whole call.**

- In each controller call it switched once, from 540p to 720p, and 100 % of the M1's sent frames were 720p after that.
- The timing guard never fired (0 guard events).
- Send late was 0.3–0.7 %, so in this call the M1 sustained MLVC-S 720p NE–NE + A1 at 30 fps.

**B\* ran at 30 fps on the M1 in the call:** 0.35 % late sends (median), in line with D10 (`crosschip/m1_mohammed/D10_runtime_reproduction_test/`).

**Energy by powermetrics** (per frame pair above idle):

| Arm | mJ |
|---|---|
| MLVC-S 540p + A1 | 75 |
| B\* | 111 |
| Arms 4–5 | 131–132 |
| Controller (mostly 720p) | 178 |

## Caveats

- **Receive-side spikes in three calls.**
  - The calls:

    | Call | Arm | Recv late | p99 |
    |---|---|---|---|
    | c01 | bstar | 10.9 % | 825 ms |
    | c07 | s720g_a2off | 13.0 % | 1108 ms |
    | c13 | s720g_a2off | 15.4 % | 1281 ms |
  - The same arms in other rounds were clean.
  - The round trip stayed at 16–17.5 ms throughout, so the cause is not established from the M1's logs alone. The M4 Pro's results zip is needed.
  - Two of the three spikes are in the A2-off arm. This is worth checking in Task 13, together with the drift.
- **The chip energy counters are not valid on the M1.** The second energy method (`chip_mJ`, from the chip counters) gives negative values here (−4 to −10 mJ per frame pair). Only the powermetrics column is used.
- **The console title says "M4 Max".** The tables script prints "M4 Max" for every role other than the M4 Pro. The data are the M1's.
