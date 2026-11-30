# Raw data

| File or folder | What it is | Recorded |
|---|---|---|
| [`mac/out_tierb_runs.txt`](mac/out_tierb_runs.txt) | Console log of every start of `tierb_runs.sh` (26 Nov, 8:34 and 10:33 pm; 27 Nov, 6:56, 7:00 and 7:35 pm): checkpoints, conversions, sanity checks, every quality and drift job, the analysis | 26–27 Nov, Mac |
| [`mac/out_diag_tierb.txt`](mac/out_diag_tierb.txt) | Console log of the diagnosis (`diag_tierb.sh`) | 27 Nov, 8:57–8:58 pm, Mac |
| [`mac/summary.txt`](mac/summary.txt), [`mac/quality.csv`](mac/quality.csv), [`mac/drift.csv`](mac/drift.csv) | The analysis as written by `tierb_tables.py` after the last model | 27 Nov, 8:36 pm, Mac |
| [`mac/runs/`](mac/runs/) `<model>_ne_gpu.csv` | One row per clip, QP and encoder → decoder pair (20 × 4 × 4 = 320 rows per model), with experiment 11's columns (below) | 27 Nov, Mac |
| [`mac/logs/`](mac/logs/) `convert_<model>.log.gz` | Output of MLVC's converter for every model, and for released MLVC converted again (`relconv`); `patch_input_gate.log`: the input-gate patch applied to the converter's copy of MLVC | 27 Nov, Mac |
| [`mac/model_configs.yaml`](mac/model_configs.yaml) | The converter's model list after the test, with the two entries it added at the end (`dmc61sbr_reglu_b1`, `dmc61sbr_reglu_b1gate`) | 27 Nov, Mac |
| [`chain_32f_27nov.txt`](chain_32f_27nov.txt) | 32-frame chain test of checkpoints at epochs 9–199 of the control, the second control, B2 (0.75) and B1 (24, 199, 399): PSNR-Y / kbps of every 3rd frame and the memory's largest value | 27 Nov, PyTorch on a CPU |
| [`chain_64f_epoch9_28nov.txt`](chain_64f_epoch9_28nov.txt) | 64-frame chain test of the epoch-9 checkpoints (`control`, `control_s2`, `b1`, `b1gate`) on two clips, with the exact command | 28 Nov, PyTorch on a CPU |

The Mac files are copied unchanged, so they keep the Mac's paths and the working name the scripts printed ("Tier B").

## Columns of `mac/runs/<model>_ne_gpu.csv`

The same as baseline experiment 11's `r.csv`: `setting` (`tb<model>_360p`), `variant`, `clip` (first 6 characters of the VCD clip name), `qp`, `enc` and `dec` (processor: `npu` = Neural Engine, `gpu`), `enc_ok`, `dec_ok`, `frames`, `src_frames`, `bytes`, `kbps`, `psnr_y` and `psnr_yuv` (decode against the source, dB), `drift_db` and `drift_min_db` (decode against the encoder's own reconstruction: mean and worst frame; 100 = identical), `identical_frames`, `bitexact`, `det` (first clip only: 1 if decoding the stream a second time on that decoder gave the same result), `same_as_4b` (empty here), `t_enc_s` and `t_dec_s` (seconds for the whole clip).

## The two chain tests

The 27 Nov clip is a 640 × 360 test clip; the 28 Nov clips are the public OpenCV sample videos `vtest.avi` (pedestrians filmed by a fixed camera, 768 × 576) and `Megamind.avi` (a film clip), scaled to 640 × 360 with ffmpeg's Lanczos filter, so anyone can repeat the test. All checkpoints are from this repository's release `lab-gpu-models`.

**Not stored:** bitstreams and decoded video (gigabytes; every number derived from them is in the CSVs), and the Core ML bundles (35 MB each; rebuilt by `tierb_runs.sh` from the checkpoints).
