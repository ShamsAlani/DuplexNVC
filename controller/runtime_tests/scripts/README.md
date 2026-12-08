# Overnight batch: the runtime tests of 1 Dec

One command runs every runtime test that needs no one present, at full scope:

    cd ~/Downloads/d/n1 && ./n1_runs

| Order | Part (`TASKS`) | What runs | Runs |
|---|---|---|---|
| 1 | 6 (D0) | R0 running B* (file loopback, A1 off) against duplex_bench's B*; bitstream SHA-256 of R0 offline vs duplex_bench prepare | 5 |
| 2 | 2 (GPU energy check) | s720g (GPU encoder) with no flags, A1, A1 + A2; powermetrics and the chip counters at once, GPU clock and residency | 9 |
| 3 | 8 (D6) | B*, s540, s720 NE x shared / turns / offset4 / offset2 / keepwarm | 45 |
| 4 | 9 (D4) | controller on (one setting, rcjoin, live Vision every 10) x QoS user-interactive / utility / background x B*, s540 | 18 |
| 5 | 10 (D5) | Vision unit ne / gpu / cpu / auto x every 10 / 15 / 30 frames x B*, s540; recall against the Step 8 labels | 72 |
| 6 | 11 (D1 + D7) | self loopback, s540 <-> s720 NE every 150 frames, preload all / ondemand; then the models held with no call | 12 |
| 7 | 7 (D2) | the 23 placements that reach 30 fps in exp 09 x shared / turns | 138 |
| 8 | 3 (E1b) | E1b: decisions and quality of the NE-only controllers on the 18 Step 8 windows | - |

Every run: paced 30 fps, 60 s, 60 s rest, 3 runs per arm (5 for D0), arms interleaved in rounds,
first 64 frames discarded. Each part records its own 120 s idle. Energy is measured two ways at once: the
baseline's (powermetrics CPU + GPU + ANE, as exp 06) and E1's (the chip's energy counters, CPU + GPU + ANE + DRAM).

- Resumable: run `./n1_runs` again; finished runs are skipped. Only some parts: `TASKS="7 3" ./n1_runs`.
- Results: `phase2/<d0|gpugap|d6|d4|d5|d1_d7|d2|e1b>/results/`. Raw data: `.../raw_data/`. Log: `out_n1_runs.txt`.
- Tables again at any time: `python3 n1_tables.py <d0|gpugap|d6|d4|d5|d1d7|d2> ~/Downloads/duplexnvc-baseline/phase2/<folder> [...]`.
