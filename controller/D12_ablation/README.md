# D12 ablation: what each part of the controller adds (3 Dec 2026)

The controller with one part removed at a time: A1, the seat rule, and the detector placement. A2 is measured in E2 (its arms 4–5 and the two arms where the peer decodes on its GPU), because the NE-only controller never turns A2 on. Measured values only, no targets.

| Part removed | How | Where |
|---|---|---|
| A1 (−8 QP on I-frames) | The full controller's decisions, encoded with MLVC-S 540p and 720p as released (no A1) | Here, offline quality |
| The seat rule | Decisions from the raw face boxes instead of the seat rule's participants (`d12_decide.py`; rule a, AC) | Here, offline quality |
| The detector placement (Vision on the NE) | Vision choosing its own unit (`--det-unit auto`) in the live call | D11 ([`../D11_end_to_end_call_test/`](../D11_end_to_end_call_test/)) |
| A1's time and energy in the live runtime | A1 on / off in R0 | D8 ([`../runtime_tests/`](../runtime_tests/)) |

**Method (offline quality):** E1b's procedure ([`../E1b_offline_controller_evaluation/`](../E1b_offline_controller_evaluation/)): the NE-only controller (rule a, on AC) on E1's 18 Step 8 windows (7 of our call clips, 11 stock clips), QP 16 / 24 / 32 / 40; every segment a stream of its own, encoded with duplex_bench `prepare` and decoded on the NE; display PSNR-Y, face PSNR-Y and face LPIPS against the 1080p masters (exp 10 metrics). The full controller's rows and the fixed settings' rows are E1b's (identical runs). 144 encodes, 0 failed. Run in the night of 3 Dec on the MacBook Pro M4 Pro (log: [`../runtime_tests/logs/out_night.txt`](../runtime_tests/logs/out_night.txt)).

## Results

BD-rate (E1's method: the mean rate–quality curve over the clips): the bits the variant needs for the same quality as the reference. Negative = fewer bits than the reference.

| Variant | Against | Clips | Display PSNR-Y | Face PSNR-Y | Face LPIPS |
|---|---|---|---|---|---|
| Without A1 | the full controller | our call clips (7) | +0.8 % | +0.5 % | +5.1 % |
| | | stock clips (11) | +3.6 % | −2.4 % | +0.2 % |
| | | all (18) | +2.7 % | −1.5 % | +1.6 % |
| Without the seat rule | the full controller | our call clips (7) | 0.0 % | 0.0 % | 0.0 % |
| | | stock clips (11) | −3.7 % | −4.3 % | −4.0 % |
| | | all (18) | −2.6 % | −3.0 % | −3.1 % |
| Without A1 | B\* | all | +5.4 % | +20.8 % | −14.8 % |
| Without the seat rule | B\* | all | −6.6 % | +16.1 % | −23.4 % |
| The full controller | B\* | all | −4.2 % | +19.8 % | −21.5 % |
| Without A1 | MLVC-S 540p + A1 | all | +1.4 % | −0.4 % | −3.9 % |
| Without the seat rule | MLVC-S 540p + A1 | all | −4.4 % | −2.2 % | −9.2 % |
| The full controller | MLVC-S 540p + A1 | all | −2.0 % | +0.8 % | −6.4 % |

Every pair and clip group: [`results/bd.csv`](results/bd.csv).

| Decisions (AC, all 18 windows) | Switches | Frames at 720p | Chip energy per frame pair |
|---|---|---|---|
| The full controller (E1b) | 10 | 21.4 % | 65.6 mJ |
| Without the seat rule | 8 | 24.1 % | 67.3 mJ |

The chip energy here is the frame-weighted mean of each setting's measured energy on AC (E1b's `energy.csv`), not a live measurement.

- **Without A1:** on all 18 windows the controller needs 2.7 % more bits for the same display PSNR-Y and 1.6 % more for the same face LPIPS, and 1.5 % fewer for the same face PSNR-Y. On our call clips face LPIPS needs 5.1 % more bits.
- **Without the seat rule:** on our call clips the decisions are the same as with it (identical results). On 8 of the 11 stock windows they differ: 2 fewer switches and 720p on 24.1 % of frames instead of 21.4 %, with 3.7–4.3 % fewer bits for the same quality on the stock clips and 1.7 mJ more per frame pair.
- **Detector placement (from D11):** Vision choosing its own unit made the same decisions in the live call as Vision on the NE, with the same energy (77.3 against 77.5 mJ per frame pair) and detection time (8.66 against 8.59 ms).

## Files

| Path | Contents |
|---|---|
| `results/summary.txt` | The tables above as printed |
| `results/bd.csv` | BD-rate and BD-quality of every variant against every reference, per clip group |
| `results/decisions_summary.csv` | Switches, 720p frames and chip energy per variant |
| `raw_data/q.csv` | One row per variant × clip × QP: bits, display and face metrics, segments, frames per setting |
| `raw_data/decisions.csv`, `decisions.txt` | The decisions without the seat rule (every rule and energy state; rule a on AC is used here) |
| `raw_data/seats.csv` | Per labelled frame, without the seat rule: participants (= the number of faces) and the smallest face at 360p |
| `raw_data/faces.csv` | Per variant, clip, QP and labelled frame: each face's height, face PSNR-Y and face LPIPS |
| `raw_data/flog/`, `raw_data/frames/` | Per variant, clip and QP: the encoder's frame log per segment (type, QP, bytes) and PSNR-Y per frame |
| `raw_data/aliases.json` | Setting-name aliases of the quality runner (empty here) |

The scripts: [`../runtime_tests/scripts/night/`](../runtime_tests/scripts/night/) (`d12_decide.py`, `d12_quality.py`, `d12_tables.py`; run by `./night` as its part `d12`).
