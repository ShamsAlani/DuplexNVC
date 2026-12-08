# E2 real-call test: M4 Max side (Warda), 2 Dec 2026

Real call between Shams's MacBook Pro M4 Pro and Warda's MacBook Pro 16-inch M4 Max (Mac16,5, 64 GB, macOS 26.3) over ZeroTier, running R0 (the final controller). Design, arms and file layout: in the package's own README, installed on each laptop by `install_e2.sh`; [`../package/`](../package/) keeps the first version of the package.

**This folder:** `E2_results_max_02Dec_0152.zip`, the M4 Max end of the run (start 1:12 am +04, end 1:52 am). The bitstreams (`outgoing.*`, `received.*`) are not in the zip; they stay on the M4 Max in `phase2/e2/calls`.

Unzipped: `e2/results/e2_calls.csv` (one row per call), `e2/results/e2_by_arm.csv` (median of 3 calls), `e2/pre_checks.txt`, `e2/out_e2_calls.txt`, and `e2/calls/<call>/` with per-frame, per-task, controller, clock and power logs.

## Run

- 120 s idle, a 10 s test call, then 15 calls of 60 s at 30 fps (5 arms x 3 rounds, order changes each round). All 15 calls completed; the setup check passed.
- The M4 Max sends clip `ce4peo`. Peer chip reported by the hello exchange: Apple M4 Pro.
- Charger in, Low Power Mode off, clock set automatically (offset 0.04 s to time.apple.com).

## Results (M4 Max side, median of 3 calls per arm)

| Arm | recv late | lost | kbps out / in | energy (mJ, two methods) |
|---|---|---|---|---|
| bstar | 0.00 % | 0 | 120 / 120 | 50.8 / 62.5 |
| s540a1 | 8.46 % | 1 | 428 / 368 | 48.5 / 55.5 |
| controller | 0.52 % | 1 | 592 / 528 | 96.7 / 106.2 |
| s720g_a2on | no frames decoded | 0 | 596 / - | 24.6 / 26.2 |
| s720g_a2off | no frames decoded | 7 | 596 / - | 35.2 / 37.3 |

- **bstar, s540a1, controller:** 0 decode failures in all 9 calls. The controller switched 540p to 720p once per call and stayed at 720p; the timing guard never fired (guard events 0).
- **s720g_a2on and s720g_a2off (Pro encodes 720p on the GPU, Max decodes on the NE):** in all 6 calls the M4 Max decoded 0 frames (about 1,800 decoder failures per call, 0 frames received). This happened with A2 on and off, so these two arms give no valid Max-side receive result, and their energy figures (decode never ran) are not comparable to the other arms. The cause: the M4 Max listed one setting while the M4 Pro listed two and sent these frames with setting index 1, which did not exist on the M4 Max. The later M1 session matched settings by name and decoded these arms.

## Caveats

- **Late-frame spikes are probably network, not codec.** Wi-Fi was 2.4 GHz, 802.11n, channel 6, 72 Mbps, -56 dBm. Calls c02 and c08 (s540a1) had recv p99 of about 400 ms, c14 (controller) 723 ms, and c12 (bstar) an RTT p99 of 204 ms; the same arms in other rounds were clean.
- The ZeroTier peers path (DIRECT or RELAY) is empty in the log; the RTT of about 40 ms does not settle it.
