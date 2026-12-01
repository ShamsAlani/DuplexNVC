# Scripts

| Script | Runs on | When | Purpose |
|---|---|---|---|
| [`p4_runs.sh`](p4_runs.sh) | Mac (M4 Pro) | 1 Dec, 6:05–9:23 pm | The whole test: checkpoints, conversion, sanity check, quality and drift, analysis |
| [`p4_runner.py`](p4_runner.py) | Mac (called by `p4_runs.sh`) | Once per model | Baseline experiment 11's job on one model, both I-frame periods |
| [`p4_tables.py`](p4_tables.py) | Mac (called by `p4_runs.sh`) | After each model | The analysis printed on the Mac (`raw_data/mac/out_p4.txt`, `raw_data/mac/as_written_on_the_mac/`) |
| [`analyze_part4.py`](analyze_part4.py) | Any computer | Any time | Every table and figure in [`../results/`](../results/) from [`../raw_data/mac/`](../raw_data/mac/) |

## `p4_runs.sh`

```bash
# in the baseline's folder layout (see ../../../baseline/common/scripts/README.md), next to experiment 11's scripts in d/5:
mkdir -p ~/Downloads/d/p4 && cp p4_runs.sh p4_runner.py p4_tables.py ~/Downloads/d/p4/
bash ~/Downloads/d/p4/p4_runs.sh                       # about 3.5 h; charger in, Wi-Fi on for the downloads
P4_MODELS="r2_b1_f24_e19 r2_control_f24_e19" bash ~/Downloads/d/p4/p4_runs.sh   # other models: <run>_e<epoch>
```

It needs the baseline's setup on the Mac: `settings.sh` (paths), the `mlvc` command-line tool, the MLVC tools with their converter (`mlvc-tools/video`), released MLVC's bundle, experiment 11's inputs (`phase2/5/in`, the 20 evaluation clips as 300-frame NV12 at 360p), its results (`phase2/5/r.csv`) and its scripts (`d/5/drift_runner.py`), and the converter entry `dmc61sbr_reglu_b1`, which part 2's [`tierb_runs.sh`](../../02_mac_tests_of_first_finetune/scripts/) adds. A pre-flight check lists anything missing and stops before running anything.

Steps, each skipped if already done, so a second run continues where the first stopped:

1. **Checkpoints:** `<run>_epo19.ckpt` from `~/Downloads`, else downloaded from the releases of this repository (`lab-gpu-models`) or the lab repository, checked against the size on the release.
2. **Conversion:** MLVC's `convert.py bundle` at 640 × 368, `dmc61sbr_reglu` (B1: `dmc61sbr_reglu_b1`); log in `phase2/p4/logs/convert_<model>.log`, bundle in `bundles/tb_<model>/`.
3. **Sanity check:** 30 frames of the first evaluation clip, NE, QP 26, I-frame every 64; PSNR-Y and kbps of released MLVC and of each model. A model fails if it does not decode 30 frames or its bitrate is more than twice released MLVC's.
4. **Quality and drift** of each model that passes: `p4_runner.py` twice per model (the second pass only redoes jobs that failed; 0 here), under `caffeinate` so the Mac does not sleep.
5. **Analysis** after each model: `p4_tables.py`.

## `p4_runner.py`

Imports experiment 11's [`drift_runner.py`](../../../baseline/11_correctness_drift_experiment/scripts/) and changes only what part 4 needs: the bundle (the model's), the processors (NE and GPU), the second structure (`i32`, an I-frame every 32 frames) and the output folder (`phase2/p4/<model>/`). Everything else is experiment 11's job: for each clip and QP, encode on each processor, decode the bitstream on each processor, compare every decode with the source (quality) and with the decode on the encoder's processor (drift), and write one row per encoder–decoder pair to `r.csv` and the per-frame values to `frames/`.

## `p4_tables.py`

Means over the 20 clips per QP, BD-rate and BD-PSNR (PCHIP, as experiment 11) against released MLVC (experiment 11's `mlvc_360p` rows, same structure) and against the control, drift per pair, and the decision against the criterion. Its decision line calls any gain that is not above the noise "within noise"; `analyze_part4.py` distinguishes gains below minus the noise ("B1 drifts more").

## `analyze_part4.py`

```bash
python3 analyze_part4.py
```

Python 3.9+, numpy, scipy, matplotlib. Reads [`../raw_data/mac/`](../raw_data/mac/) and experiment 11's [`raw_data/r.csv`](../../../baseline/11_correctness_drift_experiment/raw_data/) and [`results/drift.csv`](../../../baseline/11_correctness_drift_experiment/results/) for released MLVC. Reproduces `p4_tables.py`'s numbers exactly and adds the sanity table, drift per QP, drift along the chain (per frame position after the I-frame, from the per-frame files), the comparison of the `i32` structure with released MLVC's default structure, and the three figures. Output: [`../results/`](../results/README.md).
