# Raw data

Everything here was recorded on the M4 Pro Mac on 1 Dec 2026 by [`../scripts/p4_runs.sh`](../scripts/) and copied from `~/Downloads/duplexnvc-baseline/phase2/p4/` without changes. The encoded and decoded videos and the Core ML model caches were not kept (gigabytes; they can be regenerated).

| Path | What it records |
|---|---|
| [`mac/out_p4.txt`](mac/out_p4.txt) | The console log of the whole run: pre-flight, downloads, conversions, sanity checks, every job, the analysis after each model, start and end times |
| `mac/<model>/r.csv` | One row per job (20 clips × 4 QPs × 4 encoder–decoder pairs × 2 structures = 640 rows per model), same columns as experiment 11's `r.csv` (below) |
| `mac/<model>/frames/<setting>/<structure>/<clip>_qp<QP>.csv` | Per frame of each clip and QP: PSNR-Y of every decode against the source (`psnr_y_<enc>_<dec>`) and drift of every decode against the decode on the encoder's processor (`drift_<enc>_<dec>`, 100 = identical) |
| `mac/<model>/cfg/*.txt` | The `mlvc` tool's output for the first encode of each structure: library version, Mac, processor, bundle, I-frame period |
| `mac/logs/convert_<model>.log` | MLVC's converter output for each model |
| `mac/sanity/<model>.mlvc` | The 30-frame sanity-check bitstream of each model and of released MLVC |
| `mac/as_written_on_the_mac/` | `summary.txt`, `quality.csv`, `drift.csv` as `p4_tables.py` wrote them on the Mac, for comparison with [`../results/`](../results/) |

Models: `r2_control_f32_e19`, `r2_b1_f32_e19` (32-frame clips), `r2_control_e19`, `r2_control_s2_e19`, `r2_b1_e19` (16-frame clips), all after 20 epochs (`_e19`: epoch 19 counted from 0). Setting names in the files: `p4<model without underscores>_360p`. Structures: `main` (I-frame every 64), `i32` (every 32).

## `r.csv` columns

| Column | Meaning |
|---|---|
| `setting`, `variant`, `clip`, `qp` | Model, structure, clip (first 6 characters of its id in `split.json`), QP |
| `enc`, `dec` | Encoder and decoder processor (`npu` = Neural Engine, `gpu`) |
| `enc_ok`, `dec_ok` | 1 if the encode or decode finished |
| `frames`, `src_frames` | Decoded frames, source frames (300) |
| `bytes`, `kbps` | Bitstream size, bitrate at 30 fps |
| `psnr_y`, `psnr_yuv` | Decode against the source, mean over frames (dB) |
| `drift_db`, `drift_min_db` | Decode against the decode on the encoder's processor: dB of the mean squared difference over the clip, and the worst frame (100 = identical) |
| `identical_frames`, `bitexact` | Frames identical to that decode; 1 if all are |
| `det` | For the 16 jobs of the first clip with an I-frame every 64 (4 QPs × 4 pairs), the decode was repeated on the same processor: 1 if both decodes are identical, blank if not repeated |
| `same_as_4b` | Not used here (experiment 11's check against an earlier experiment) |
| `t_enc_s`, `t_dec_s` | Wall time of the encode and the decode (s) |
