# The night of 3 Dec (D8, D11, D12, GPU energy check rerun) and the afternoon battery block

Everything runs on the M4 Pro. Commands, from `~/Downloads/d/night`:

| Command | When | Time | What |
|---|---|---|---|
| `./night check` | before the night, with you there | ≈ 15 min | Builds R0 (this version reads long inputs from disk as the call runs), makes the scripted call (E1's 18 windows, 2 min 50 s, looped by R0), the HEVC incoming streams and D12's decisions; checks disk, Low Power Mode switching, and every arm for a few seconds |
| `./night` | the night: quiet mode, charger in | ≈ 7 h | `gap`, `d8`, `d11ac`, `d11lpm`, `d12` (below) |
| `./night battery` | the afternoon, 70 % battery or more | ≈ 2 h 45 | D11 on battery: unplug when it asks; then one 30-min DuplexNVC call |

| Part | Question | Runs |
|---|---|---|
| `gap` | How much energy does the GPU-encoder 720p setting use, and what do A1 and A2 add, with enough runs to see the spread? | s720g, 60 s: duplex_bench no flags / A1 / A1 + A2, R0 no flags / A1 + A2; 5 runs each |
| `d8` | D8: does A1 cost time or energy inside the live runtime, and does R0 with A1 give the same bitstream as the offline A1 experiment? | R0, MLVC-S 540p NE–NE, A1 on / off, 5 × 60 s each; R0 offline and duplex_bench `prepare` with A1 on and off, SHA-256 |
| `d11ac` | D11 on AC: the whole system on a scripted call | 5-min calls, 3 rounds: B\*, MLVC-S 540p, energy-only (540p + A1), DuplexNVC (the controller), DuplexNVC with Vision choosing its own unit (D12's detector-placement row), hardware HEVC 360p (287 kbps) and 720p (847 kbps). Content-only is the same as DuplexNVC on AC, so it runs only in the other blocks |
| `d11lpm` | D11 in Low Power Mode | The script turns Low Power Mode on (on the charger; Step 6 showed the chip energy is the same as on battery) and off again at the end; the same arms with content-only instead of the D12 arm |
| `d12` | D12: what each part of the controller adds | Offline quality (E1's procedure, NE): the controller without A1, and without the seat rule (raw face boxes), 18 windows × QP 16/24/32/40; the full controller's rows are E1b's |
| `battery` | D11 on battery | The `d11lpm` arms on battery (with the whole laptop's energy from the battery), then one 30-min DuplexNVC call |

D12 has no A2 row: the NE-only controller never turns A2 on, so A2 is measured in the E2 real-call test (arms 4 and 5).

Every timed run: paced 30 fps, 60 s rest after it, arms in a different order each round, the first 64 frames of each direction discarded. Energy is recorded by powermetrics and by the chip's counters (the GPU counted once) at the same time, above a 120 s idle of the same block. Resumable: run the same command again and finished runs are skipped. Only some parts: `PARTS="d11ac d12" ./night`.

Output: `phase2/gpugap2`, `phase2/d8`, `phase2/d11`, `phase2/d12`, each with `raw_data/` and `results/`. Log: `out_night.txt`.
