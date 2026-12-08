# Three parallel task placement study: raw data

Every run of the three parallel task placement study, as it was written on the Mac under `phase2/x3c/`, packed into one archive split in parts of up to 1.9 GB (`x3c_raw_data.tgz.part_aa`, …). The parts are in the release [`three-parallel-task-study-raw-data`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/three-parallel-task-study-raw-data), because they are too large for the repository; their checksums are in `SHA256SUMS` here. The bitstreams are not included.

Restore it:

```
shasum -a 256 -c SHA256SUMS
cat x3c_raw_data.tgz.part_* | tar xz
```

This gives `x3c/raw_data/` and `x3c/thermal.csv`:

| Path | Contents |
|---|---|
| `raw_data/<setting>/<enc>-<dec>_det<unit>/U_serial_r1..3/`, `U_parallel_r1..3/` | Unpaced runs: `run.txt` (settings), `t.txt` (start, end), `console.log`, `bench_frames.csv` (per frame and direction, experiment 09's columns), `frames.csv` (per frame and task, C1 = the detector), `decisions.csv`, `switches.csv`, `memory.csv` |
| `…/P30_r1..5/`, `…/P15_r1..3/` | Paced runs at 30 fps and, where 30 fps failed, 15 fps: the same files plus `power.txt` (`powermetrics`, 100 ms) and `ioe.csv` (the chip's energy counters, 100 ms) |
| `raw_data/<setting>/idle/` | The 120 s idle before each setting (`power.txt`, `ioe.csv`, `t.txt`) |
| `thermal.csv` | Thermal state and Low Power Mode at 1 Hz through the run |

`npu` in the folder names is the Neural Engine. To rebuild the tables: `python3 ../scripts/x3c_tables.py all x3c`.
