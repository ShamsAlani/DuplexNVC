# Scripts

| Script | Runs on | When | Purpose |
|---|---|---|---|
| [`tierb_runs.sh`](tierb_runs.sh) | Mac | 27 Nov, 7:35 pm | The whole test per model: find or download the checkpoint, convert it to Core ML, sanity check, quality and drift, analysis |
| [`tierb_runner.py`](tierb_runner.py) | Mac (called by `tierb_runs.sh`) | — | Runs baseline experiment 11's job (`drift_runner.py`) with a fine-tuned model's bundle |
| [`tierb_tables.py`](tierb_tables.py) | Mac or any computer | After each model | BD-rate, BD-PSNR, drift per pair and the decision against the criterion |
| [`diag_tierb.sh`](diag_tierb.sh) | Mac | 27 Nov, 8:57 pm | The diagnosis: converter output, PyTorch without conversion, released weights through the same conversion |
| [`chain_stability.py`](chain_stability.py) | Any computer with PyTorch | 27 and 28 Nov | Runs checkpoints over a long chain of frames and prints bitrate, PSNR and the memory's largest value |
| [`build_tables.py`](build_tables.py) | Any computer | After the tests | Every table in [`../results/`](../results/) from the Mac's raw outputs in [`../raw_data/mac/`](../raw_data/) |
| [`make_figures.py`](make_figures.py) | Any computer | After `build_tables.py` | The four figures in [`../results/`](../results/) |

The `tierb_*` file names are the names the scripts ran under and are kept, so they match the logs (only the first comment line of three scripts was reworded); they use the baseline's settings file (`settings.sh`: `$WORK` = `~/Downloads/duplexnvc-baseline`, `$PY`, `$MLVC` = the libmlvc command-line tool) and folders, see [`../../../baseline/REPRODUCE.md`](../../../baseline/REPRODUCE.md).

## `tierb_runs.sh`

```bash
cd ~/Downloads/d/tb && TB_MODELS="control control_s2 b1 b1_e399 b1gate b2p25 b2p75" TB_UNITS="npu gpu" ./tierb_runs.sh
```

`TB_MODELS` lists the models: `<run>` is its epoch-199 checkpoint, `<run>_e<N>` epoch N (so `b1_e399` is B1 after 400 epochs). `TB_UNITS="npu gpu"` is the quick screen (4 encoder/decoder pairs instead of 9, about a third of the time); its results go to `phase2/tierb/<model>_ne_gpu/`. Steps:

1. **Models:** uses `tierb/ckpt/<run>_epo<N>.ckpt`, or a copy in `~/Downloads`, or downloads it from this repository's release `lab-gpu-models`; stops before anything else if one is missing.
2. **Conversion** (`convert.py bundle ... --model-input-sizes 640x368 ... --model-type coreml --target-device apple`), exactly as baseline experiment 08. Adds two entries to the converter's `model_configs.yaml` once (a backup of the file is kept): `dmc61sbr_reglu_b1` and `dmc61sbr_reglu_b1gate`; for `b1gate` it applies [`../../01_first_finetune_4frame_clips/scripts/patch_input_gate.py`](../../01_first_finetune_4frame_clips/scripts/) to the converter's copy of MLVC. A bundle is reconverted only if its checkpoint or entry changed.
3. **Sanity check:** 30 frames of the first evaluation clip, NE, QP 26; a model fails if frames are missing or its bitrate is more than twice released MLVC's.
4. **Quality and drift** with `tierb_runner.py`, two passes per model (the second picks up anything the first missed); resumable.
5. **Analysis** with `tierb_tables.py` after each model and at the end.

Output: `phase2/tierb/` (per-model `r.csv`, `results/quality.csv`, `drift.csv`, `summary.txt`, converter logs), console log `out_tierb_runs.txt`.

## `tierb_runner.py`

Imports experiment 11's `drift_runner.py` and points it at one model's bundle, its own output folder and the processors in `TB_UNITS`, with experiment 11's 360p inputs (`phase2/5/in`). Per model: 20 VCD evaluation clips × QP 16/24/32/40 × every encoder/decoder pair, 300 frames, I-frame every 64 frames.

## `tierb_tables.py`

Released MLVC's numbers come from experiment 11 (`phase2/5/r.csv`, setting `mlvc_360p`): same clips, QPs and procedure. BD-rate and BD-PSNR use PCHIP interpolation on the mean RD curve over clips (and per clip for the median). Drift per pair: mean and worst-frame PSNR-Y of the other-processor decode against the encoder's own reconstruction. The decision applies the criterion fixed before the test, with the control as the reference, or released MLVC if no control was measured (then without a noise estimate).

## `diag_tierb.sh`

About 10 minutes, no network:
- **A.** Lines of the converter logs of `control` and `b1` that mention loading, warnings or errors.
- **B.** `control_epo199`, `b1_epo199` and released MLVC in PyTorch fp32 (MLVC's own model class, strict loading), 12 frames of the sanity clip at q_index 46 (QP 26) and 63 (QP 18).
- **C.** Released weights converted again with the same command as the lab models, then the sanity check on that bundle, on released MLVC's own bundle, on the control's bundle on the NE, GPU and CPU, and on B1's; then the bundle manifests side by side.

## `chain_stability.py`

```bash
python3 chain_stability.py <mlvc>/video <checkpoint folder> <clip.nv12> <frames> <q_index> <run1,run2,...> [every k-th frame]
```

Every frame is predicted from the previous decoded frame (the first from a grey frame), as in a real P-frame chain without I-frames, so it isolates the P-frame model's long-chain behaviour. Prints PSNR-Y and estimated kbps of every k-th frame, the means over frames 1 to N−1 and the largest absolute value of the memory. Works on CPU (about 0.5 s per frame) or GPU.

## `build_tables.py` and `make_figures.py`

```bash
python3 build_tables.py      # reads ../raw_data/mac, and baseline experiment 11's raw_data/r.csv for released MLVC
python3 make_figures.py      # reads ../results and ../raw_data/chain_*.txt
```

`build_tables.py` takes the sanity checks from the final run in `out_tierb_runs.txt` (27 Nov, 7:35 pm; the first version's PSNR from the 7:00 pm run), the quality and drift tables from the Mac's `quality.csv` and `drift.csv`, drift per QP and same-processor quality, repeatability and timing from the per-job files in `runs/` (and experiment 11's `r.csv` for released MLVC), and the diagnosis from `out_diag_tierb.txt`.
