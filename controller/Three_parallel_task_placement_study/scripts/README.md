# Three parallel task placement study: scripts

How the three parallel task placement study was run and its tables made, on the MacBook Pro M4 Pro. On the Mac these files sat in `~/Downloads/d/x3c/`, next to the baseline's `settings.sh` and `settings_phase2.sh` in `~/Downloads/d/` (which set `WORK`, the bundles and the clips); the measurements were written to `phase2/x3c/` in the baseline's working folder.

| File | What it does |
|---|---|
| `x3c` | The run. `./x3c check` (about 15 min, with someone there) builds R0 from `src/` with an unpaced mode and a serial mode with the detector inline, checks the camera clips, incoming streams and bundles of the 7 settings, and runs each kind of run for a few seconds. `./x3c` (about 40 h, quiet mode, charger in) runs all 84 combinations; it is resumable (Ctrl-C, then `./x3c` again skips finished runs), and `SETS="mlvcs_540p mlvcs_720p" ./x3c` runs only some settings. `REST=30 ./x3c` shortens the rest after each run to 30 s |
| `x3c_tables.py` | The tables: `python3 x3c_tables.py all <phase2/x3c>` writes `results/combos.csv`, `serial_times.csv`, `parallel_times.csv` and `summary.txt`. It reads `exp09_table_feasible.csv` for experiment 09's values beside each combination |
| `n1_tables.py` | The shared helpers it imports (per-run summary, T per frame pair, both energy methods), the same file as [`../../runtime_tests/scripts/n1_tables.py`](../../runtime_tests/scripts/n1_tables.py) |
| `exp09_table_feasible.csv` | Experiment 09's table of feasible settings (T_turns, T_shared, S, label, energy per placement) |
| `src/` | R0's source as built for this run (`r0.cpp`, `platform_mac.mm`, `platform.h`, `seat_rule.h`, `CMakeLists.txt`), built against the baseline's libmlvc |

**What each run is** (the R0 options are in `x3c`, function `r0x`): file loopback with the setting's camera clip and stored incoming stream, `--controller on --faces vision --det-unit <ne|gpu|cpu> --det-every 10 --guard off --qp 26 --iframe-period 64 --qp-i-offset 0 --a2 off --warmup-frames 64`; serial runs `--fps 0 --ne-sched turns --det-inline on`, parallel runs `--fps 0 --ne-sched shared`, paced runs `--fps 30` (or 15) `--ne-sched offset2` with `powermetrics` (100 ms) and the chip's counters (`ioe`, 100 ms) around the call.

**Output layout on the Mac:** `phase2/x3c/raw_data/<setting>/<enc>-<dec>_det<unit>/U_serial_r1..3`, `U_parallel_r1..3`, `P30_r1..5`, `P15_r1..3`, and `<setting>/idle/`; `phase2/x3c/thermal.csv`; `phase2/x3c/results/`. In the folder names `npu` is the Neural Engine.
