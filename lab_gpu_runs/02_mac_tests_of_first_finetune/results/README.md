# Results

Every table here is built by [`../scripts/build_tables.py`](../scripts/) from the Mac's raw outputs in [`../raw_data/mac/`](../raw_data/), and every figure by [`../scripts/make_figures.py`](../scripts/). The analysis is in [`../README.md`](../README.md).

| File | What it holds | Columns |
|---|---|---|
| [`conversion_and_sanity.csv`](conversion_and_sanity.csv) | Every model's conversion and 30-frame sanity check (first evaluation clip, NE, QP 26), final run | `model`, `checkpoint`, `converter_entry`, `frames`, `psnr_y_db`, `kbps`, `bitrate_vs_released`, `sanity_check` (fails if frames are missing or the bitrate is over 2× released MLVC's), `psnr_y_db_in_first_run` (the 7:00 pm run, same bundles), `measured_further` |
| [`quality_ne.csv`](quality_ne.csv) | Quality of released MLVC and the three B1 models on 20 VCD evaluation clips, encoder and decoder on the NE | `model`, `clips`, `kbps_qp<Q>` and `psnr_qp<Q>` (mean over clips, PSNR-Y in dB) for QP 16/24/32/40, `bdrate_vs_released_pct`, `bdrate_vs_released_median_clip_pct`, `bdpsnr_vs_released_db` |
| [`drift.csv`](drift.csv) | Drift per encoder → decoder pair (released MLVC: all six pairs, from experiment 11; B1 models: NE and GPU) | `model`, `pair`, `jobs`, `decode_failures`, `drift_mean_db` (PSNR-Y of the other-processor decode against the encoder's reconstruction; higher = less drift), `drift_worst_frame_db`, `identical_frames_pct`, `psnr_y_of_that_decode_db` |
| [`drift_by_qp.csv`](drift_by_qp.csv) | The same per QP, NE ↔ GPU, released MLVC and the B1 models | `model`, `qp`, `pair`, `clips`, `drift_mean_db`, `drift_worst_frame_db` |
| [`same_processor.csv`](same_processor.csv) | Encoder and decoder on one processor | `model`, `unit`, `jobs`, `psnr_y_mean_db` (over clips and QPs), `bitexact_jobs`, `decode_repeatable_first_clip`, `enc_ms_per_frame`, `dec_ms_per_frame` |
| [`diagnosis_pytorch.csv`](diagnosis_pytorch.csv) | Diagnosis B: checkpoints in PyTorch fp32 without conversion, 12 frames | `model` (`control` and `b1`: epoch 199), `q_index`, `qp`, `frames`, `psnr_y_db`, `estimated_kbps` |
| [`diagnosis_conversion.csv`](diagnosis_conversion.csv) | Diagnosis C: released MLVC re-converted, the control on every processor | `bundle`, `unit`, `frames`, `psnr_y_db`, `first_frame_db`, `last_frame_db`, `kbps` |
| [`rd_curves.png`](rd_curves.png) | Rate–distortion curves of `quality_ne.csv` | — |
| [`chain_32f.png`](chain_32f.png) | Bitrate and PSNR-Y along 32 frames for checkpoints of every epoch | — |
| [`chain_64f_epoch9.png`](chain_64f_epoch9.png) | Bitrate along 64 frames for the epoch-9 checkpoints (clip vtest) | — |
| [`drift_by_qp.png`](drift_by_qp.png) | `drift_by_qp.csv` as a figure | — |

Released MLVC's quality and drift are experiment 11's measurements at 360p ([`../../../baseline/11_correctness_drift_experiment/`](../../../baseline/11_correctness_drift_experiment/)), measured with the same clips, QPs and procedure.
