# Before/after demo: the whole system on our clips

A side-by-side video of what the other person sees: **left, the baseline B\*** (full MLVC 360p for the whole call); **right, DuplexNVC** (the controller watching the faces and choosing MLVC-S 540p or 720p, switching as people join, leave or sit further away). Every decoded frame is scaled to 1280×720 so both sides are shown at the same size. Each side is labelled with its setting, resolution and bitrate; the right side shows the participants the controller counts and marks every switch for 1 s.

| Clip | What happens | What it shows |
|---|---|---|
| `rcjoin` | our recording: one person talking, a second sits down next to her at 7.5 s | the picture at 360p against 540p on a real call (at arm's length the controller stays at 540p, as in E1b) |
| `rcwalk` | our recording: someone walks past behind her | the controller is not fooled: the passer-by is not counted |
| `px7ppl` | stock clip, a 7-person meeting | the controller switching between 540p and 720p |

## How to run (M4 Pro)

1. Charger in. R0 built (`controller/R0_DuplexNVC_runtime/scripts/r0_build`).
2. The Step 8 masters of the three clips (`rcjoin_1280x720_30.mp4`, ...) in `~/Downloads` or `$WORK/phase2/e1/masters/` (Drive: Step 8 master videos).
3. `bash demo/before_after/scripts/demo_ba` (about 10 min for the three clips; `DEMO_CLIPS="rcjoin" bash ...` for one).

Output: `~/Downloads/demo_before_after/<clip>_before_after.mp4` and `~/Downloads/demo_before_after.zip` (videos, decisions, switches, frame index).

## How it works

- **Before:** `r0 --mode offline --fixed bstar --qp-i-offset 0 --a2 off`, full MLVC 360p NE–NE, QP 26, I-frame period 64.
- **After:** `r0 --mode offline --controller on --ctl-settings s540,s720 --faces vision --det-every 10 --energy-state ac`, MLVC-S 540p / 720p NE–NE, QP 26, I-frame period 64, A1 on (the R0 defaults).
- Offline mode encodes and decodes every frame in one unpaced pass, with the controller inline, so the video shows the picture and the controller's decisions; timing is measured in the runtime tests, not here.
- `demo_ba_video.py` rebuilds each side in frame order from `decoded/index.csv`, scales with Lanczos and encodes the side-by-side video with x264 at CRF 12 (near-lossless, so the codecs' differences are what shows).

## Running it on macOS

- The labels need an `ffmpeg` with the `drawtext` filter. Homebrew's `ffmpeg` does not have it, so install `ffmpeg-full` and put it first on `PATH` in the Terminal window that runs the demo:

  ```
  brew install ffmpeg-full
  export PATH="$(brew --prefix ffmpeg-full)/bin:$PATH"
  ```

- The clip list is read from `DEMO_CLIPS` (default `rcjoin rcwalk px7ppl`), because `baseline/common/scripts/settings.sh` already uses `CLIPS` for the libmlvc test clips. To run one clip: `DEMO_CLIPS="rcjoin" bash demo/before_after/scripts/demo_ba`.
- `demo_ba_video.py` passes the filter graph to ffmpeg with `-/filter_complex`, because ffmpeg 8 removed `-filter_complex_script`.

## Results (8 Dec 2026, MacBook Pro M4 Pro)

Each video in [`results/`](results/) is 2560×720: on the left the baseline B\* (full MLVC at 360p, 640×360) for the whole call, on the right DuplexNVC, whose controller picks MLVC-S 540p (960×540) or 720p (1280×720) from who is in the call; both halves are shown at 1280×720. The labels give the setting and bitrate, and the top-right label on the right half the number of participants counted. Each clip is a 10 s window, 300 frames at 30 fps, coded and decoded in R0's offline mode (every frame, no real-time pacing). On both sides of every clip all 300 frames were encoded and decoded, with 0 dropped and 0 decode failures, and every switch starts with an I-frame. Both sides use the same quantiser, so the side that sends more pixels sends more bits.

| Clip | Baseline B\* | DuplexNVC | What it shows |
|---|---|---|---|
| `rcjoin` | 94 kbps | 540p for all 300 frames, no switch, 238 kbps | A second person sits down and joins the call. Her face is first detected at 5.0 s and counted as a participant at 5.7 s. Both faces are large, so 540p is enough and the setting does not switch |
| `rcwalk` | 92 kbps | 540p for all 300 frames, no switch, 224 kbps | Someone walks past behind the speaker. The face is detected from 4.0 to 5.7 s, but the count stays at 1, because the seat rule counts only a face that stays in view |
| `px7ppl` | 177 kbps | 540p for frames 0–39 (487 kbps), 720p for frames 40–179 (611 kbps), 540p for frames 180–299 (341 kbps); 2 switches | A stock clip of seven people with small faces. At 1.3 s the faces are about 26 px tall at 360p and the controller moves to 720p, its highest setting. At 6.0 s the count dips to 1 and it returns to 540p. Afterwards the count varies (2, 2, 3, 3, 2, 3, 3, 2, 1) and never holds for three detections in a row, so the last 4 s stay at 540p, as the hold rule requires |

The final slides use `rcjoin` and `rcwalk`. [`results/logs/`](results/logs/) holds, for each clip, the controller's decisions (`decisions.csv`, `switches.csv`), the run summary (`run.txt`) and the frame index of each side (`index_before.csv`, `index_after.csv`).
