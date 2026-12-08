# E6 A2 on all VCD clips — A2's drift bound on every VCD clip, with confidence intervals

**Question.** A2 chose LTR recovery every 32 frames as the drift bound for a decoder on another processor, from the 20 VCD evaluation clips. **Does its cost and its effect on the worst frame hold over the whole VCD set, and how precisely do we know them?** VCD has 160 clips in four groups of 40: `th` (talking head), `th-bb` (blurred background), `th-ob` (other background) and `th-m` (filmed on a phone, portrait).

**Answer.** Yes. Over all 160 clips the bound costs +9.0 % on MLVC-S 540p (per clip +9.2 ± 0.7 %) and +25.1 % on B\* (per clip +26.2 ± 1.7 %), and it holds for every kind of clip in the set.

## What was run

- **Where:** MacBook Pro 14-inch M4 Pro, macOS 26.6.2, libmlvc `eb5d60a`, normal use (quality only). 26 Nov 2026, 10:33 pm – 27 Nov, 5:29 am (+04): **1,920 jobs in 6.9 h** (about 13 s each), the 120 landscape clips; the 40 portrait clips (640 jobs) on 28 Nov.
- **Procedure:** baseline experiment 11's job (`drift_runner.py`), as A2: every clip's 1080p MP4 scaled to the setting's size (Lanczos, 300 frames), encoded with MLVC's default structure (an I-frame every 64 frames, `main`) and with A2's bound (`l32`: `--ltr-period 16 --ltr-recovery-period 2`), at QP 16/24/32/40.
- **Settings:** MLVC-S 540p (the bound's main use) and B\* (full MLVC 360p).
- **Processors:** encoder and decoder on the NE and the GPU (4 pairs). A2's case is a GPU decoder on the other side; the CPU, measured in A2, is left out to fit the whole set into one night.
- **Clips:** all 160. The 120 landscape clips of `th`, `th-bb` and `th-ob` (first run, taken in turn from the groups so that a partial run covers all of them), and the 40 `th-m` clips, which are portrait (1080 × 1920) and were rotated by 90° to the same landscape sizes (`E6_PORTRAIT=rotate`, second run).
- **Measures**, as A2: **cost** = BD-rate (coded PSNR-Y) of NE → NE with the bound against NE → NE with the default structure, both of the mean curve over the clips (how A2 reports it) and per clip (mean with a 95 % confidence interval, and median); **worst frame** = the lowest PSNR-Y of the decode against the decode on the encoder's processor over the two mismatched pairs (NE → GPU, GPU → NE), per clip.
- **Download:** the clips come from VCD's public storage (`scripts/e6_download.sh`); clips on the Mac per group: `th` 40, `th-bb` 40, `th-m` 40, `th-ob` 40. The server cannot resume an interrupted download, so a failed clip is downloaded again from the start.

## Results

Failed runs: 0.

| Setting | Clips | Cost, mean curve (as A2) | Cost per clip: mean ± 95 % CI (median) | Worst frame per clip, default: mean ± CI (worst clip) | Worst frame per clip, LTR every 32: mean ± CI (worst clip) |
|---|---|---|---|---|---|
| MLVC-S 540p, `th` | 40 | +9.5 % | +9.0 ± 1.0 % (+8.8 %) | 44.3 ± 1.9 dB (25.9 dB) | 48.0 ± 1.2 dB (37.9 dB) |
| MLVC-S 540p, `th-bb` | 40 | +10.2 % | +10.1 ± 1.3 % (+9.2 %) | 43.2 ± 2.0 dB (30.1 dB) | 47.3 ± 1.3 dB (37.5 dB) |
| MLVC-S 540p, `th-m` | 40 | +9.2 % | +10.2 ± 1.8 % (+8.3 %) | 42.8 ± 1.8 dB (27.6 dB) | 47.1 ± 0.9 dB (38.9 dB) |
| MLVC-S 540p, `th-ob` | 40 | +7.9 % | +7.5 ± 0.9 % (+7.5 %) | 45.2 ± 2.0 dB (28.4 dB) | 49.1 ± 1.3 dB (37.8 dB) |
| **MLVC-S 540p, all groups** | 160 | **+9.0 %** | +9.2 ± 0.7 % (+8.4 %) | 43.9 ± 0.9 dB (25.9 dB) | 47.9 ± 0.6 dB (37.5 dB) |
| Full MLVC 360p (B\*), `th` | 40 | +31.9 % | +31.6 ± 3.6 % (+31.7 %) | 39.4 ± 1.8 dB (25.8 dB) | 46.5 ± 1.7 dB (31.4 dB) |
| Full MLVC 360p (B\*), `th-bb` | 40 | +20.4 % | +20.8 ± 2.2 % (+19.2 %) | 41.2 ± 1.5 dB (32.5 dB) | 48.8 ± 1.2 dB (39.7 dB) |
| Full MLVC 360p (B\*), `th-m` | 40 | +17.2 % | +19.1 ± 2.9 % (+18.2 %) | 39.5 ± 1.2 dB (31.4 dB) | 47.8 ± 1.0 dB (38.6 dB) |
| Full MLVC 360p (B\*), `th-ob` | 40 | +31.7 % | +33.4 ± 2.9 % (+32.5 %) | 41.6 ± 1.4 dB (31.9 dB) | 48.9 ± 1.2 dB (37.7 dB) |
| **Full MLVC 360p (B\*), all groups** | 160 | **+25.1 %** | +26.2 ± 1.7 % (+25.2 %) | 40.4 ± 0.7 dB (25.8 dB) | 48.0 ± 0.7 dB (31.4 dB) |

On the 20 evaluation clips (A2, all 6 mismatched pairs including the CPU) the bound cost +9.7 % on MLVC-S 540p and +36.9 % on B\*, and raised the worst frame from 21.2 to 38.0 dB and from 28.2 to 36.9 dB.

## Conclusion

On all 160 clips the bound costs **+9.0 % on MLVC-S 540p** (per clip +9.2 ± 0.7 %) and **+25.1 % on B\*** (per clip +26.2 ± 1.7 %). The worst frame per clip rises from 43.9 ± 0.9 dB to 47.9 ± 0.6 dB on MLVC-S 540p and from 40.4 ± 0.7 dB to 48.0 ± 0.7 dB on B\* (mean ± 95 % CI over the clips). The portrait clips filmed on a phone (`th-m`) cost +9.2 % on MLVC-S 540p and +17.2 % on B\*, so the result holds for every kind of clip in the set.

## Files

| Path | Contents |
|---|---|
| `results/e6.csv`, `results/summary_e6.txt`, `results/summary_e6.md` | Cost and worst frame per setting and clip group, and over all groups |
| `results/e6_per_clip.csv` | Cost and worst frame of every clip |
| `raw_data/r.csv` | Per-run rows (setting × structure × clip × QP × encoder × decoder), experiment 11's columns plus the clip group |
| `raw_data/logs/` | Console logs of the runs and of the download |
| `scripts/` | `e6_download.sh` (the clips), `e6_runner.py` (the runs; imports experiment 11's `drift_runner.py`), `e6_runs.sh` (repeats the runner until every job is done, then the analysis), `e6_tables.py` (the analysis) |

## How to run

After the baseline setup ([`baseline/REPRODUCE.md`](../../baseline/REPRODUCE.md) §1–2), with experiment 11's scripts in `~/Downloads/d/5`:

```bash
mkdir -p ~/Downloads/d/e6 && cp <repo>/algorithm_enhancements/E6_A2_on_all_VCD_clips/scripts/* ~/Downloads/d/e6/
chmod +x ~/Downloads/d/e6/*.sh && cd ~/Downloads/d/e6
./e6_download.sh                         # the 160 clips, about 3 GB
E6_PORTRAIT=rotate ./e6_runs.sh          # 2,560 jobs, about 9 h; resumable (Ctrl-C at any time)
```
