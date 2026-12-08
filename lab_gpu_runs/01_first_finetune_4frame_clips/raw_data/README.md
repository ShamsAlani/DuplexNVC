# Raw data

Everything here was recorded on the lab PC by [`../scripts/lab.ps1`](../scripts/) and MLVC's own scripts. Nothing is edited by hand; logs are only converted from Windows' UTF-16 to UTF-8 and compressed.

| Folder | Contents |
|---|---|
| [`logs/`](logs/) | Pipeline, data-preparation and training logs |
| [`ft.yaml`](ft.yaml) | The settings file `lab.ps1` wrote for every part-1 run (4-frame clips, 2,000 samples per epoch, learning rate 1·10⁻⁵, I-frame dropout 0.5), passed to MLVC's `train_video.py` with `--overrides_file`; the run-specific changes (B1's activations, the seed per chunk) were added on the command line |

**What is not here, and why.** Model checkpoints (about 73 MB each, one per epoch and run) are too large for a repository; epochs 10, 25, 50, 100, 150 and 200 of every run (and 300, 400 of B1) are published as GitHub releases of the lab repository by `lab.ps1 upload`: `models-20261122-1813` (v1), `models-20261123-2054` (Queue A: control, B1), `models-20261127-1347` (Queue B+C and Run 6, with the complete logs as `logs_full.zip`). All of these files are also in this repository's release [`lab-gpu-models`](https://github.com/ShamsAlani/DuplexNVC/releases/tag/lab-gpu-models), under the same names. The training logs here are **complete** (every epoch from 0), compressed with gzip; [`logs/README.md`](logs/README.md) explains each file.

**When it was recorded.**

| Period | What happened |
|---|---|
| 19 Nov 2026, 8:32–9:22 pm | First pipeline start: data downloaded and unzipped; training failed in every round (setting incompatible with Windows, fixed) |
| 20 Nov 2026, 1:09–1:30 pm | Three short restarts while fixing the data preparation (missing ffmpeg, removed ffmpeg option) |
| 20 Nov 2026, 1:30–9:21 pm | Frame extraction of the 5,411 training sequences |
| 20 Nov 2026, 9:21 pm – 21 Nov 2026, 11:40 pm | First control and B1 runs (`v1_control`, `v1_b1`), 200 epochs each |
| 22 Nov 2026, 6:02–6:04 pm | Restart stopped by a script error (fixed) |
| 22 Nov 2026, 6:08 pm – 23 Nov 2026, 8:47 pm | Queue A: `control`, `b1`, 200 epochs each, a seed per chunk |
| 23 Nov 2026, 8:47 pm – 26 Nov 2026, 2:08 am | Queue B+C: `b1gate`, `b2p25`, `b2p75`, `control_s2`, 200 epochs each |
| 26 Nov 2026, 2:08 am – 4:10 pm | Run 6: `b1` continued from epoch 200 to 400; `ALL DONE` at 4:10 pm |
