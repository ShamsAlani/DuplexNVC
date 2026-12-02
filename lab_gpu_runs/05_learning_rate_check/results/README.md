# Results

Built by [`../scripts/analyze_lr_check.py`](../scripts/) from [`../raw_data/logs/`](../raw_data/logs/). The analysis is in [`../README.md`](../README.md).

| File | What it holds | Columns |
|---|---|---|
| [`lr_check.csv`](lr_check.csv) | The 64-frame check after 2 epochs, per learning rate, with released MLVC as the reference | `run`, `learning_rate`, `epochs`, `psnr_db`, `psnr_vs_released_db`, `kbps`, `kbps_vs_released_pct`, `growth` (kbps of frames 32–63 / 1–31), `max_abs_memory`, `verdict` (`UNSTABLE` if growth > 1.5 × released's 0.64), `train_loss_2nd_epoch` |
| [`training_loss.csv`](training_loss.csv) | Training numbers per run and epoch, means over the epoch's 100-step lines | `run`, `learning_rate`, `epoch`, `steps`, `loss`, `bpp`, `psnr_db` (on the 16-frame training patches) |
| [`lr_check.png`](lr_check.png) | Growth, kbps and PSNR-Y of the four models on the 64-frame chains | — |
| [`training_loss.png`](training_loss.png) | Training loss and PSNR on the training patches, every 100 steps, for the three runs | — |
