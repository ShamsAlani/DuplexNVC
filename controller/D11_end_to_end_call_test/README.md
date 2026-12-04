# D11 end-to-end call test: the whole system on a scripted call (3–4 Dec 2026)

DuplexNVC against B\*, MLVC-S 540p fixed, energy-only, content-only and the Mac's hardware HEVC, on one scripted call, with the final controller in R0, the DuplexNVC runtime ([`../R0_DuplexNVC_runtime/`](../R0_DuplexNVC_runtime/)). MacBook Pro M4 Pro, macOS 26.6.2, quiet mode, run unattended: AC and Low Power Mode in the night of 3 Dec, battery in the night of 3–4 Dec (log: [`../runtime_tests/logs/out_night.txt`](../runtime_tests/logs/out_night.txt)). **0 decode failures and 0 dropped frames in all 46 R0 calls**, the 30-min call included; the 18 HEVC calls ran to the end. Measured values only, no targets.

**Status:** AC, Low Power Mode and battery are here, with one 30-min DuplexNVC call on battery. The face quality of the live decisions is added when measured.

## The call

- **Content:** E1's 18 Step 8 windows (7 of our call clips, 11 stock clips; 5089 frames, 2 min 50 s) joined in a fixed order, call and stock clips alternating, so people join, leave and walk past, with large and small faces. R0 loops it: one 5-min call is 9002 frames per direction (1.77 passes). Where each window starts: [`raw_data/call_map.csv`](raw_data/call_map.csv).
- **Inputs:** prescaled from the 1080p masters to 360p, 540p and 720p (13 GB; [`../runtime_tests/scripts/night/d11_call.py`](../runtime_tests/scripts/night/d11_call.py)), read from disk as the call runs (`--input-mmap on`).
- **Each run:** self loopback (R0 encodes the call and decodes its own stream, so the laptop does both directions), paced 30 fps, QP 26, I-frame period 64, 5 min, first 64 frames of each direction discarded, 60 s rest after. 3 rounds, the arms in a different order each round, a 120 s idle per block.
- **Battery block:** unplugged at 100 % (the run waits for it), the same 7 arms in 3 rounds, then one 30-min DuplexNVC call; the battery's voltage × current logged every second ([`raw_data/battery/battery.csv`](raw_data/battery/battery.csv)). The battery read 100 % at the start, 83 % before the 30-min call and 78 % after it.
- **Energy** per frame pair at 30 fps, above the block's idle: `pm_mJ` (powermetrics CPU + GPU + ANE, the baseline's method) and `chip_mJ` (the chip's counters: CPU + GPU counted once + ANE + DRAM + video blocks), both over the steady window; `chip_call_mJ` over the whole call after warm-up, and J per minute of call (`chip_call_mJ` × 1800 / 1000). On battery also the **whole laptop** from the battery's voltage × current over the call, above the block's idle (the idle already includes the display at full brightness), in J per minute.

| Arm | What runs |
|---|---|
| B\* | Full MLVC 360p, NE–NE, A1 off |
| MLVC-S 540p | Fixed, NE–NE, A1 off |
| Energy-only | MLVC-S 540p with A1: what the controller sends when only the energy state counts |
| DuplexNVC | The final controller: MLVC-S 540p / 720p NE–NE with A1, Apple Vision on the NE every 10 frames, the seat rule, energy state read from the Mac |
| DuplexNVC, Vision's own unit | The same with `--det-unit auto` (D12's detector-placement row); AC block |
| Content-only | DuplexNVC with the energy state forced to AC (`--energy-state ac`): the content rule alone; Low Power Mode block |
| HEVC 360p / 720p | The Mac's hardware HEVC (VideoToolbox, no B-frames, GOP 64) at Step 9's rates, 287 / 847 kbps: encoding the call and decoding an incoming HEVC stream of the call at the same time |

## Results (median of 3 calls)

**On AC** (charger in):

| Arm | Sent kbps | `pm_mJ` | `chip_mJ` | `chip_call_mJ` | J per min | Late send / receive | p99 send / receive | Switches per min | Sent at 720p |
|---|---|---|---|---|---|---|---|---|---|
| B\* | 139.6 | 64.2 | 76.5 | 76.9 | 138.4 | 0.0 / 0.01 % | 22.0 / 31.3 ms | 0 | 0 % |
| MLVC-S 540p | 283.3 | 45.3 | 52.4 | 52.9 | 95.2 | 0.0 / 0.0 % | 21.5 / 30.5 | 0 | 0 % |
| Energy-only | 299.7 | 45.1 | 52.3 | 52.5 | 94.5 | 0.0 / 0.0 % | 21.2 / 30.5 | 0 | 0 % |
| **DuplexNVC** | 366.1 | 69.5 | 79.8 | 77.5 | 139.5 | 0.0 / 3.3 % | 24.7 / 35.1 | 7.3 | 34.2 % |
| DuplexNVC, Vision's own unit | 366.1 | 69.4 | 79.8 | 77.3 | 139.2 | 0.0 / 1.9 % | 23.5 / 34.2 | 7.3 | 34.2 % |
| HEVC 360p | 294 | 0.7 | 1.6 | 1.7 | 3.1 | – | – | – | – |
| HEVC 720p | 860 | 0.9 | 2.8 | 2.9 | 5.2 | – | – | – | – |

**In Low Power Mode** (switched on by the script, on the charger; Step 6 measured the same chip energy on AC and on battery):

| Arm | Sent kbps | `pm_mJ` | `chip_mJ` | `chip_call_mJ` | J per min | Late send / receive | p99 send / receive | Switches per min | Sent at 720p |
|---|---|---|---|---|---|---|---|---|---|
| B\* | 139.6 | 61.5 | 73.9 | 74.2 | 133.5 | 0.0 / 0.01 % | 21.6 / 30.7 ms | 0 | 0 % |
| MLVC-S 540p | 283.3 | 45.3 | 52.2 | 52.7 | 94.8 | 0.0 / 0.0 % | 21.5 / 30.5 | 0 | 0 % |
| Energy-only | 299.7 | 45.1 | 52.1 | 52.4 | 94.2 | 0.0 / 0.0 % | 21.2 / 30.5 | 0 | 0 % |
| **DuplexNVC** | 299.7 | 46.5 | 53.7 | 53.9 | 97.0 | 0.0 / 0.01 % | 21.5 / 30.4 | 0 | 0 % |
| Content-only | 366.1 | 62.5 | 71.5 | 70.1 | 126.2 | 0.0 / 4.8 % | 22.5 / 35.1 | 7.3 | 34.2 % |
| HEVC 360p | 294 | 0.8 | 1.6 | 1.7 | 3.1 | – | – | – | – |
| HEVC 720p | 860 | 1.0 | 2.8 | 2.8 | 5.0 | – | – | – | – |

**On battery** (unplugged; whole laptop from the battery, above the idle):

| Arm | Sent kbps | `pm_mJ` | `chip_mJ` | `chip_call_mJ` | J per min | Whole laptop, J per min | Late send / receive | p99 send / receive | Switches per min | Sent at 720p |
|---|---|---|---|---|---|---|---|---|---|---|
| B\* | 139.6 | 64.5 | 76.7 | 77.5 | 139.5 | 282.4 | 0.0 / 0.03 % | 21.8 / 31.0 ms | 0 | 0 % |
| MLVC-S 540p | 283.3 | 45.9 | 52.8 | 53.5 | 96.3 | 218.0 | 0.0 / 0.0 % | 21.4 / 30.3 | 0 | 0 % |
| Energy-only | 299.7 | 45.6 | 53.0 | 53.0 | 95.5 | 225.7 | 0.0 / 0.0 % | 20.7 / 30.2 | 0 | 0 % |
| **DuplexNVC** | 299.7 | 47.1 | 54.6 | 54.7 | 98.4 | 230.3 | 0.0 / 0.01 % | 21.3 / 30.3 | 0 | 0 % |
| Content-only | 366.1 | 69.9 | 80.1 | 77.9 | 140.1 | 316.8 | 0.01 / 2.6 % | 24.3 / 34.8 | 7.3 | 34.2 % |
| HEVC 360p | 294 | 0.9 | 1.9 | 2.0 | 3.6 | 104.3 | – | – | – | – |
| HEVC 720p | 860 | 1.2 | 3.0 | 3.2 | 5.7 | 109.6 | – | – | – | – |
| **DuplexNVC, 30-min call** (1 call, 54,002 frames each way) | 323.0 | 47.2 | 54.7 | 54.8 | 98.6 | 237.0 | 0.0 / 0.01 % | 21.3 / 30.3 | 0 | 0 % |

The whole-laptop values vary more between calls than the chip's (MLVC-S 540p 210.5–234.9, DuplexNVC 214.6–231.7, energy-only 216.4–228.3 J per min; every call in [`results/runs_battery.csv`](results/runs_battery.csv)).

The decision delay (frame → decision) was 8.8–9.2 ms and detection 8.3–8.8 ms (median) in every controller arm.

- **On AC, DuplexNVC uses about B\*'s energy** (77.5 against 76.9 mJ per frame pair over the call) and 47 % more than MLVC-S 540p (52.9), sending 720p on 34.2 % of frames.
- **In Low Power Mode it stays at 540p** (0 switches) and uses 53.9 mJ, 27 % less than B\* in Low Power Mode (74.2). Content-only, which ignores the energy state, uses 70.1 (30 % more than DuplexNVC).
- **Vision choosing its own unit** made the same decisions and used the same energy as Vision on the NE (77.3 against 77.5 mJ; detection 8.66 against 8.59 ms).
- **A1 inside the call:** energy-only (540p with A1) and MLVC-S 540p (A1 off) use the same energy (52.5 against 52.9); A1 sends 6 % more bits at the same QP (299.7 against 283.3 kbps).
- **Hardware HEVC** uses 1.7 and 2.9 mJ per frame pair on the media engines (3.1 and 5.2 J per minute of call), at 294 and 860 kbps.
- **On battery DuplexNVC also stays at 540p** (0 switches) and uses 54.7 mJ per frame pair, 29 % less chip energy than B\* (77.5). For the whole laptop it uses 230 J per minute above idle against B\*'s 282 (18 % less) and content-only's 317 (27 % less).
- **The controller's cost on battery:** DuplexNVC against energy-only (both 540p with A1, same bitrate) is +1.7 mJ per frame pair (+3.1 %) on the chip, as in Low Power Mode (+1.5 mJ, +2.9 %); for the whole laptop 230 against 226 J per minute, within the calls' spread.
- **The whole laptop above idle uses more than the chip counters report:** 2.2–2.4× the chip's J per minute for the learned codecs, and about 100 J per minute for hardware HEVC, whose chip share is 4–6 J. These measurements do not say where the rest goes (the HEVC arms also read the raw call from disk and run ffmpeg).
- **The 30-min call** gave the same chip energy as the 5-min calls (54.8 against 54.7 mJ per frame pair) with no late frames, no switches and nothing dropped over 54,002 frames each way.

## The live decisions differ from E1b's offline ones

Over one pass of the call, the live controller sends 720p on **34.0 %** of frames with **22 switches**; E1b's offline decisions on the same windows (rule a, AC, the Step 8 face labels) send 720p on **21.4 %** with **10 switches**. The live decisions were identical in all 9 calls of the live controller (DuplexNVC, Vision's own unit and content-only, 3 calls each). Per window ([`results/windows_live_vs_offline.csv`](results/windows_live_vs_offline.csv), frames sent at 720p in the first pass):

| Window | Frames | Offline 720p | Offline switches | Live 720p | Live switches | Live starts at |
|---|---|---|---|---|---|---|
| `rcjoin` | 300 | 0 | 0 | 0 | 0 | 540p |
| `ce4peo` | 300 | 260 | 1 | 259 | 1 | 540p |
| `rclook` | 300 | 0 | 0 | 41 | 1 | 720p |
| `px2ent` | 300 | 60 | 1 | 40 | 2 | 540p |
| `rcbck1` | 300 | 0 | 0 | 0 | 0 | 540p |
| `px4ppl` | 300 | 130 | 1 | 129 | 1 | 540p |
| `rcwalk` | 300 | 0 | 0 | 41 | 1 | 720p |
| `cejohn` | 300 | 0 | 0 | 239 | 1 | 540p |
| `rc2to1` | 300 | 0 | 0 | 41 | 1 | 720p |
| `px5ppl` | 300 | 260 | 1 | 259 | 1 | 540p |
| `rcbck2` | 294 | 0 | 0 | 41 | 1 | 720p |
| `cekris` | 300 | 0 | 0 | 203 | 3 | 540p |
| `rcleav` | 300 | 0 | 0 | 37 | 1 | 720p |
| `px7ppl` | 300 | 230 | 3 | 203 | 3 | 540p |
| `pxentr` | 300 | 120 | 1 | 130 | 2 | 720p |
| `pxcrwd` | 265 | 30 | 2 | 67 | 3 | 720p |
| `pxdown` | 182 | 0 | 0 | 0 | 0 | 540p |
| `pxleav` | 148 | 0 | 0 | 0 | 0 | 540p |

- **Windows joined into one call:** offline, every window starts at 540p; in the call, 7 windows start at 720p, carried over from the window before. In 5 of them (our call clips `rclook`, `rcwalk`, `rc2to1`, `rcbck2`, `rcleav`), where offline never uses 720p, the live controller returns to 540p after 37–41 frames.
- **Live Vision against the labels:** in two stock windows, `cejohn` and `cekris`, live Vision chose 720p for 239 and 203 frames, where the offline decisions from the Step 8 labels chose none.

Energy and quality from E1b's offline decisions therefore describe a different mix of settings than the live call (E1b: 65.6 mJ per frame pair at 21.4 % 720p).

## Late frames

In the calls where the controller switches (DuplexNVC and Vision's own unit on AC, content-only in Low Power Mode and on battery), every late received frame is a 720p frame: 0 of the 5877 received 540p frames per call were late ([`results/late_frames.csv`](results/late_frames.csv)). One sent frame was late, in one call. The fixed arms and DuplexNVC in Low Power Mode and on battery had at most 0.1 % late received frames.

| Block | Arm | Late received 720p frames, first pass / second pass (per call) | S1 p90 at 720p, first / second pass |
|---|---|---|---|
| AC | DuplexNVC | 13.0 / 5.1 %, 5.9 / 5.7 %, 16.6 / 6.1 % | 2.25 / 0.17, 0.20 / 0.27, 2.26 / 0.17 ms |
| AC | Vision's own unit | 6.6 / 6.5 %, 5.6 / 4.4 %, 4.7 / 6.8 % | 0.20–0.21 / 0.29–0.30 ms |
| Low Power Mode | Content-only | 16.0 / 11.4 %, 12.8 / 11.0 %, 19.6 / 10.5 % | 1.90 / 0.32, 0.20 / 0.33, 2.16 / 0.20 ms |
| Battery | Content-only | 23.5 / 3.9 %, 4.8 / 4.8 %, 10.0 / 4.5 % | 2.30 / 0.01, 0.22 / 0.29, 2.16 / 0.29 ms |

- In the calls where the first pass read the 720p input from disk for the first time (S1 p90 about 2 ms in that pass, 0.2 ms after), the first pass had 10.0–23.5 % of its 720p frames late, against 3.9–11.4 % in the second pass.
- Where the input was already in memory in both passes, 4.4–6.8 % of 720p frames were late on AC, 4.8 % on battery and 11.0–12.8 % in Low Power Mode, in both passes. They are spread over all frame positions, not only near switches or detections.
- For comparison, MLVC-S 720p NE–NE with the same NE schedule had no late frames in D6 (60 s calls, controller off, A1 off; [`../runtime_tests/`](../runtime_tests/)).

## Not yet here

- **Face PSNR / LPIPS at matched bitrate for the live decisions.** E1b's BD-rates ([`../E1b_offline_controller_evaluation/`](../E1b_offline_controller_evaluation/)) are for its offline decisions; the live decisions above (logged in each run's `decisions.csv` and `switches.csv`) are replayed with E1's quality procedure and added here.

## Files

| Path | Contents |
|---|---|
| `results/summary.csv` | Median per arm and block (both energy methods, timing, switches, decision delay) |
| `results/runs_ac.csv`, `runs_lpm.csv`, `runs_battery.csv` | One row per call (the 30-min call is `long30min` in `runs_battery.csv`) |
| `results/windows_live_vs_offline.csv` | Per call and window: 720p frames and switches, live (first pass) and offline |
| `results/late_frames.csv` | Per call: late received frames by setting and by pass, S1's p90 at 540p and 720p by pass |
| `raw_data/<block>/<arm>_r<n>/` | `run.txt`, `t.txt` (start, end, power state, Low Power Mode), `console.log`, `bench_frames.csv.gz`, `frames.csv.gz` (per frame and task), `decisions.csv`, `switches.csv`, `memory.csv`; HEVC arms: `run.txt`, `t.txt`, `enc.log`, `dec.log`, `console.log`. The bitstreams are not in the repo |
| `raw_data/<block>/idle/` | The block's 120 s idle |
| `raw_data/battery/long30min/` | The 30-min call |
| `raw_data/battery/battery.csv` | The battery logger through the battery block: %, mV, mA, W, charging, temperature, every second |
| `raw_data/call_map.csv` | Where each window starts in the call |
| `energy_traces/` | Every call's `power.txt` and `ioe.csv` (100 ms), in 45 MB parts: `cat d11_energy_traces.tgz.part_* \| tar xz` gives `d11/raw_data/<block>/<arm>_r<n>/` (AC, Low Power Mode); `cat d11battery_energy_traces.tgz.part_* \| tar xz` the battery block |
| `scripts/d11_windows_late.py` | The two breakdowns above, from `raw_data/` and E1b's decisions |

The runs and tables: [`../runtime_tests/scripts/night/`](../runtime_tests/scripts/night/) (`./night check`, then `PARTS="d11ac d11lpm" ./night`, and `./night battery`; `night_tables.py d11 <phase2/d11>`).
