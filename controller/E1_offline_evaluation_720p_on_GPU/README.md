# E1 offline evaluation, 720p on GPU: the controller, offline, against fixed B\* and fixed MLVC-S 540p

**Question.** The controller ([`../README.md`](../README.md)) chooses the setting from the content (the seat rule: how many people are in the call and how small the furthest face is) and from the energy state (AC, battery, Low Power Mode). On the 18 Step 8 windows, how much energy and what picture quality does it give, compared with the fixed core baseline B\* (full MLVC 360p, both networks on the Neural Engine) and with the strongest fixed setting, MLVC-S 540p? And how much does each of its two inputs (content, energy state) contribute?

This is the controller **offline**: it decides each window's settings first, each segment is then coded and measured. The controller running inside a call is R0 ([`../R0_DuplexNVC_runtime/`](../R0_DuplexNVC_runtime/)).

**Answer.** MLVC-S 540p with A1 uses 32 % less chip energy than B\* on AC and on battery (52 against 77 mJ per frame pair) and needs 17 % fewer bits for the same face LPIPS; in Low Power Mode the controller uses 28 % less. The GPU encoder of the 720p step (≈ 367–369 mJ per frame pair) cancels the savings, so the next controller (E1b) keeps every network on the NE.

## What was run

- **Where:** MacBook Pro 14-inch M4 Pro, macOS 26.6.2, libmlvc `eb5d60a`. 29 Nov 2026, 6:17 pm – 9:49 pm (+04): check 6:39 pm, energy on battery and in Low Power Mode 6:40–8:14 pm, energy on AC 8:35–9:22 pm, quality 9:22–9:49 pm.
- **Clips:** the 18 Step 8 windows ([`../../controller_data/`](../../controller_data/)): 7 from our recorded call clips (`rc2to1`, `rcbck1`, `rcbck2`, `rcjoin`, `rcleav`, `rclook`, `rcwalk`; masters rebuilt from the recordings with `s8_prep.py`'s settings by `scripts/make_rc_masters.sh`) and 11 stock clips (`ce4peo`, `cejohn`, `cekris`, `px2ent`, `px4ppl`, `px5ppl`, `px7ppl`, `pxcrwd`, `pxdown`, `pxentr`, `pxleav`). Face labels and the poster faces to ignore (`exclude.csv`) from `controller_data/raw_data/`.
- **Settings (30 fps):** B\* = full MLVC 360p, NE–NE; MLVC-S 540p, NE–NE; MLVC-S 540p with A1 (`--qp-i-offset -8`); MLVC-S 720p with the encoder on the GPU and the decoder on the NE, with A1 and A2's bound (`--ltr-period 16 --ltr-recovery-period 2`, because encoder and decoder are on different processors). Nothing at 1080p reaches 30 fps; a face that would need 1080p is counted as "faces needing 1080p".
- **The controller's choices (team decisions, 28–29 Nov):** the seat rule exactly as `controller_data/scripts/participant_rule.py` (checked: identical on all 210 labelled frames of our call clips). Minimum resolution for the furthest face, both rules measured: **rule a**, the furthest face must be at least 64 px tall at the coded resolution (540p if it is ≥ 42.7 px at 360p, 720p if ≥ 32 px); **rule b**, one resolution step per face-size group (≥ 128 px at 360p: 360p, 64–127: 540p, 32–63: 720p, < 32: 1080p). When the last person leaves: MLVC-S 540p. On battery the GPU encoder only for faces under 43 px; in Low Power Mode never the GPU. A1 always on. No hardware HEVC. A change is acted on as soon as it is confirmed (3 labelled frames, as the seat rule).
- **Policies compared:** B\*; MLVC-S 540p; MLVC-S 540p + A1 (= the **energy-only** controller, which ignores the faces); the controller, rules a and b, in each energy state; the **content-only** controller (the AC decisions in every state, ignoring the energy state).
- **Quality:** each segment of a policy's decisions is encoded as its own stream starting with an I-frame (A1's measurement program, `prepare`), decoded on the NE (`mlvc decode`), at QP 16/24/32/40. Metrics as experiment 10: coded PSNR-Y; every 10th frame upscaled (Lanczos) to 1920 × 1080 and compared with the master for display PSNR-Y, face PSNR-Y and face LPIPS on the labelled faces. BD-rate: PCHIP on log bitrate over the overlapping range, from the mean curve of each clip group.
- **Energy:** paced 30 fps duplex calls of 60 s (encoder + decoder at once, as experiment 06), 5 runs of each of B\*, MLVC-S 540p + A1 and MLVC-S 720p (GPU encoder, A1 + A2) per state, in rounds, 60 s rest between runs: on battery, in Low Power Mode on battery, then on AC. Chip energy from the counters (`ioe.c`), the last 49 s of each call minus the block's idle, per frame pair; the whole laptop on battery from the battery's voltage and current (`bat.py`). A policy's energy is the frame-weighted mean of its settings' energy in that state.

## Results

### What the controller did

| | Our call clips | Stock clips | All 18 windows |
|---|---|---|---|
| Frames at 720p (GPU encoder), rule a, AC and battery | 0 % | 36.4 % | 21.4 % |
| Frames at 720p, rule b, AC | 0 % | 44.7 % | 26.3 % |
| Switches, rule a / rule b (AC) | 0 / 0 | 10 / 11 | 10 / 11 |
| Frames whose furthest face would need 1080p (rule a) | 0 % | 24.7 % | 14.5 % |

On our call clips every face is large enough for 540p, so the controller stays on MLVC-S 540p + A1 throughout. In Low Power Mode it never uses the GPU, so it is MLVC-S 540p + A1 everywhere.

### Energy per frame pair (chip, mJ, median of 5 runs, min–max)

| State | B\* | MLVC-S 540p + A1 | MLVC-S 720p, GPU encoder (A1 + A2) |
|---|---|---|---|
| AC | 77.0 (76.7–77.0) | 52.3 (52.3–52.7) | 368.6 (356.0–380.8) |
| Battery | 76.7 (76.3–77.0) | 52.4 (52.4–52.6) | 366.7 (351.1–380.8) |
| Low Power Mode (battery) | 71.7 (71.7–71.8) | 51.9 (51.9–52.0) | 151.9 (150.2–158.4) |

**Correction (2 Dec 2026).** The chip reports the GPU on two channels, `GPU Energy` and `GPU`, and the first version of `e1_tables.py` added both, so the GPU 720p setting was counted twice (741.4 / 738.9 / 366.8 mJ). The table now counts `GPU Energy` only, which matches powermetrics' GPU power (see the GPU energy check in [`../runtime_tests/`](../runtime_tests/)). Counting the `GPU` channel instead gives 441.4 / 439.8 / 281.7 mJ. The NE settings and the whole-laptop (battery) values do not change.

Whole laptop on battery: B\* 137.4, MLVC-S 540p 92.8, MLVC-S 720p (GPU) 972.6 mJ per frame pair (Low Power Mode: 106.7, 73.8, 571.2). Late frames: 0.00 % for B\* and MLVC-S 540p in every state; 0.06 % for the GPU 720p setting (0.12 % sent in Low Power Mode).

### Energy of each policy (frame-weighted over the 18 windows)

| Policy | AC | Battery | Low Power Mode |
|---|---|---|---|
| B\* | 77.0 | 76.7 | 71.7 |
| MLVC-S 540p + A1 (energy-only) | **52.3 (−32 %)** | **52.4 (−32 %)** | **51.9 (−28 %)** |
| Controller, rule a | 120.1 | 119.7 | **51.9 (−28 %)** |
| Controller, rule b | 135.6 | 119.7 | 51.9 (−28 %) |
| Content-only, rule a / b (ignores the energy state) | 120.1 / 135.6 | 119.7 / 135.2 | 73.3 / 78.2 |

### Quality: BD-rate against B\* (negative = fewer bits for the same quality), all 18 windows

| Policy | Display PSNR-Y | Face PSNR-Y | Face LPIPS |
|---|---|---|---|
| MLVC-S 540p | +2.6 % | +16.5 % | −11.8 % |
| MLVC-S 540p + A1 | **−5.1 %** | +17.3 % | **−16.6 %** |
| Controller, rule a (AC, battery) | −0.3 % | +24.1 % | **−17.8 %** |
| Controller, rule b (AC) | −0.6 % | +24.5 % | −17.2 % |

On the stock clips alone, MLVC-S 540p + A1 is −12.7 % (display PSNR-Y) and −16.4 % (face LPIPS) against B\*; on our call clips +9.6 % and −16.5 %. Against fixed MLVC-S 540p, the controller's 720p segments (stock clips, rule a) give −2.5 % display PSNR-Y and −1.7 % face LPIPS at +7.9 % on face PSNR-Y. Per-clip and per-group values: `results/bd.csv`.

On frames with three or more participants, the controller's face PSNR-Y at equal bitrate is 0.45 dB below B\* (rules a and b).

## Conclusion

1. **Energy saved.** MLVC-S 540p + A1 uses **32 % less chip energy than B\*** on AC and on battery (52 against 77 mJ per frame pair), and the controller in Low Power Mode **28 % less** (52 against 72), with no late frames. The whole laptop on battery: 93 against 137 mJ per frame pair.
2. **Better perceived quality at the same time.** Against B\*, MLVC-S 540p + A1 needs 17 % fewer bits for the same face LPIPS and 5 % fewer for the same display PSNR-Y. The trade-off: at equal bitrate B\* keeps a higher face PSNR-Y (BD-rate +17 %); the larger network at 360p preserves pixel accuracy, the smaller one at 540p the detail people see.
3. **Following the energy state matters.** In Low Power Mode, the controller that follows the energy state uses 1.4–1.5× less energy than the same content rule ignoring it (52 against 73–78 mJ), and has no late frames.
4. **The GPU encoder is not worth it for the controller.** Moving to MLVC-S 720p with the encoder on the GPU gives the sharpest faces in group scenes, but at ≈ 367–369 mJ per frame pair (7× MLVC-S 540p; 10.5× on the whole laptop on battery, 973 against 93 mJ) it cancels the savings, and its quality gain per bit over 540p is small (−1.7 % face LPIPS). The next version of the controller (E1b) keeps every network on the NE, where MLVC-S 720p costs about 109 mJ per frame pair (experiment 09).
5. **Rules a and b behave almost the same;** rule b uses 720p on two more stock clips (`cekris`, part of `px7ppl`) for more energy and no clear quality gain.
6. **Resolved:** the GPU 720p setting first measured 741 mJ here against 333–339 mJ in experiments 09 and 10. The GPU had been counted twice (see the correction under the energy table); counted once it is 368.6 mJ.

## Files

| Path | Contents |
|---|---|
| `results/summary.txt` | The analysis as printed (decisions, energy, BD-rates, energy of every policy) |
| `results/energy.csv`, `results/bd.csv`, `results/policy.csv`, `results/decisions_summary.csv` | Energy per setting and state; BD-rate per policy, reference, group and metric; energy per policy and state; what the controller did |
| `raw_data/decisions.csv`, `raw_data/decisions.txt`, `raw_data/seats.csv`, `raw_data/aliases.json` | The controller's decisions per clip, rule and state (segments, setting, frames needing 1080p); participants and furthest face per labelled frame; policies that are identical to another |
| `raw_data/q.csv`, `raw_data/faces.csv`, `raw_data/check.csv` | Quality per policy, clip and QP; per face; the check run (QP 26, `ce4peo`) |
| `raw_data/frames/`, `raw_data/flog/` | Per-frame quality of every run; per-frame encoder log of every segment |
| `raw_data/energy/` | Every energy run: `frames.csv`, `run.txt` and the counters, per state, setting and round; the idle of each block; `battery.csv`, `thermal.csv` |
| `raw_data/logs/out_e1_runs.txt` | Console log of the whole run |
| `scripts/` | `e1_decide.py` (seat rule and decisions), `e1_quality.py` (segment coding and metrics; uses experiment 10's `quality_runner.py`), `e1_tables.py` (analysis), `e1_runs.sh` (the whole run), `bat.py`, `ioe.c` (energy), `make_rc_masters.sh` (the 7 call-clip masters from our recordings) |

## How to run

After the baseline setup ([`baseline/REPRODUCE.md`](../../baseline/REPRODUCE.md)), with the Step 8 masters under `~/Downloads`:

```bash
mkdir -p ~/Downloads/d/e1/data && cp <repo>/controller/E1_offline_evaluation_720p_on_GPU/scripts/* ~/Downloads/d/e1/
cp <repo>/baseline/10_quality_per_setting_experiment/scripts/quality_runner.py ~/Downloads/d/e1/
cp <repo>/algorithm_enhancements/A1_keyframe_qp/scripts/duplex_bench.cpp ~/Downloads/d/e1/
cp -R <repo>/controller_data/raw_data/{faces,meta.json,exclude.csv} ~/Downloads/d/e1/data/
cd ~/Downloads/d/e1 && ./make_rc_masters.sh   # only if the call-clip masters are missing
./e1_runs.sh          # quiet mode first; unplug and plug the charger when asked; resumable
```
