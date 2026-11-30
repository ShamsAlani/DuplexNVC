# E1b: the controller with no GPU (720p step on the Neural Engine)

E1 ([`../E1_offline_controller/`](../E1_offline_controller/)) used MLVC-S 720p with the encoder on the GPU (s720g) as the controller's 720p step. E1b replaces it with **MLVC-S 720p with both networks on the Neural Engine, with A1 (s720n)**, so the controller never uses the GPU. This folder holds E1b's energy measurement (Task 1). E1b's quality on the 18 Step 8 windows (Task 3) will be added here.

## Energy (Task 1, 1 Dec 2026)

**Method:** exactly E1's. Paced 30 fps duplex calls of 60 s with `duplex_bench` (camera stream `cam_720p`, the stored MLVC-S 720p incoming stream, `--enc-cu npu --dec-cu npu --qp-i-offset -8`). There were 5 runs per state, 60 s rest between runs, and a 120 s idle per state. The order was AC, then battery, then Low Power Mode on battery. Chip energy comes from the chip's own counters (CPU + GPU + ANE + DRAM, `ioe`), averaged over the last 49 s of each run, minus idle, per frame pair. Whole-laptop energy comes from the battery (on battery only). MacBook Pro M4 Pro, macOS 26.6.2, quiet mode.

| State | Setting | Chip mJ per frame pair (median; min–max) | Laptop mJ per frame pair | Late sent / received | p99 sent / received |
|---|---|---|---|---|---|
| AC | **s720n** (MLVC-S 720p, NE–NE, A1) | **114.4** (113.9–114.5) | – | 0.92 % / 0.06 % | 33.3 / 32.1 ms |
| Battery | **s720n** | **114.4** (114.0–114.5) | **170.1** | 0.92 % / 0.06 % | 33.3 / 31.9 ms |
| Low Power Mode | **s720n** | **95.8** (95.8–96.0) | **137.3** | 0.06 % / 0.00 % | 30.1 / 29.5 ms |

E1's rows, measured the same way (from [`../E1_offline_controller/`](../E1_offline_controller/)), for comparison:

| State | B\* | s540 (MLVC-S 540p, NE–NE) | s720g (MLVC-S 720p, GPU–NE) |
|---|---|---|---|
| AC, chip | 77.0 | 52.3 | 741.4 |
| Battery, chip / laptop | 76.7 / 137.4 | 52.4 / 92.8 | 738.9 / 972.6 |
| Low Power Mode, chip / laptop | 71.7 / 106.7 | 51.9 / 73.8 | 366.8 / 571.2 |

### What it shows

- **Moving the 720p step from the GPU to the Neural Engine saves most of its energy.** Chip energy is 6.5× lower on AC and on battery (114 vs 741 mJ) and 3.8× lower in Low Power Mode (96 vs 367 mJ). On battery the whole laptop uses 170 mJ per frame pair instead of 973.
- **The 720p step costs more than the lower steps,** with 1.78× the pixels of 540p: 2.2× s540 and 1.5× B\* on the chip. The controller uses it only while the furthest participant needs it.
- **It keeps up at 30 fps.** On AC and battery, 0.92 % of sent frames were late, with the sender's p99 at the 33.3 ms deadline (experiment 09 measured 3.3 % for this setting). In Low Power Mode it used 16 % less energy and 0.06 % of sent frames were late.
- **The battery choice** (allow 720p on battery, or 540p only) is now a trade between these energy numbers and the quality numbers of Task 3.

## Files

| Path | Contents |
|---|---|
| `results/energy.csv` | One row per state and setting: E1's rows plus the three s720n rows (chip mJ median, min, max; laptop mJ; late %; p99) |
| `raw_data/energy/<ac,battery,lpm>/s720n/r1–r5/` | Per run: `frames.csv` and `run.txt` (`duplex_bench`), `t.txt` (start, end, battery %, AC), `ioe.csv.gz` (chip energy counters, 100 ms) |
| `raw_data/energy/<state>/idle/` | The idle recording of each state |
| `raw_data/energy/battery.csv`, `thermal.csv` | Battery power and thermal state through the whole session |
| `raw_data/logs/out_e1b_energy.txt` | The console log |
| `scripts/e1b_energy.sh` | The script. It uses E1's tools (`bat.py`, `ioe`, `e1_tables.py`) from [`../E1_offline_controller/scripts/`](../E1_offline_controller/scripts/) |
