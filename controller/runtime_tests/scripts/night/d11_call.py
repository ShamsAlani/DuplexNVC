#!/usr/bin/env python3
"""D11: the scripted call. E1's 18 Step 8 windows (7 of our call clips, 11 stock clips) joined into one call, call and
stock clips alternating, so it has people joining, leaving and walking past, large and small faces. Each window is
taken exactly as E1 and E1b took it: the first <frames> frames of its 1920x1080 display master (phase2/e1/m1080),
scaled with Lanczos to 640x360, 960x540 and 1280x720 (NV12). R0 loops the call (5089 frames, 2 min 50 s) for as long
as a run lasts. Also writes call_map.csv (where each window starts in the call) and call_faces.json (the Step 8 face
labels moved to call frame numbers, for checking the live decisions against the labels).
usage: d11_call.py <out folder> <phase2/e1b/decisions.csv> <phase2/e1/m1080> <E1 data folder>
"""
import csv, json, os, subprocess, sys

OUT, DEC, M1080, DATA = sys.argv[1:5]
ORDER = ["rcjoin", "ce4peo", "rclook", "px2ent", "rcbck1", "px4ppl", "rcwalk", "cejohn", "rc2to1",
         "px5ppl", "rcbck2", "cekris", "rcleav", "px7ppl", "pxentr", "pxcrwd", "pxdown", "pxleav"]
SIZES = {"640x360": (640, 360), "960x540": (960, 540), "1280x720": (1280, 720)}

nfr = {}
for r in csv.DictReader(open(DEC)):
    nfr[r["clip"]] = max(nfr.get(r["clip"], 0), int(r["end"]) + 1)
missing = [c for c in ORDER if c not in nfr or not os.path.exists(f"{M1080}/{c}_1920x1080_30.mp4")]
if missing:
    sys.exit(f"MISSING windows or masters: {missing}")
os.makedirs(OUT, exist_ok=True)
total = sum(nfr[c] for c in ORDER)
for tag, (w, h) in SIZES.items():
    dst = f"{OUT}/call_{tag}.nv12"
    fb = w * h * 3 // 2
    if os.path.exists(dst) and os.path.getsize(dst) == total * fb:
        print(f"   {tag}: ready ({total} frames)")
        continue
    part = dst + ".part"
    with open(part, "wb") as f:
        for c in ORDER:
            r = subprocess.run(["ffmpeg", "-v", "error", "-i", f"{M1080}/{c}_1920x1080_30.mp4", "-frames:v", str(nfr[c]),
                                "-vf", f"scale={w}:{h}:flags=lanczos", "-pix_fmt", "nv12", "-f", "rawvideo", "-"],
                               capture_output=True)
            if r.returncode or len(r.stdout) != nfr[c] * fb:
                sys.exit(f"ffmpeg FAILED for {c} {tag}: got {len(r.stdout) // fb} of {nfr[c]} frames. {r.stderr.decode()[-300:]}")
            f.write(r.stdout)
    os.replace(part, dst)
    print(f"   {tag}: {total} frames, {os.path.getsize(dst) / 1e9:.2f} GB")

# where each window starts, and the face labels in call frame numbers
meta = json.load(open(f"{DATA}/meta.json"))
start, rows, faces = 0, [], {}
for c in ORDER:
    rows.append(dict(clip=c, call_start=start, frames=nfr[c], seconds=round(nfr[c] / 30, 2)))
    fj = f"{DATA}/faces/{c}.json"
    if os.path.exists(fj):
        H = meta[c]["master_h"]
        for fr in json.load(open(fj))["frames"]:
            i = fr["frame"] if "frame" in fr else fr["i"] * 10
            if i < nfr[c]:
                faces[start + i] = [[round(b[3] * 360 / H, 1)] + list(b) for b in fr["faces"]]   # [h at 360p, x, y, w, h (master)]
    start += nfr[c]
with open(f"{OUT}/call_map.csv", "w", newline="") as f:
    w_ = csv.DictWriter(f, fieldnames=list(rows[0])); w_.writeheader(); w_.writerows(rows)
json.dump({"frames": total, "order": ORDER, "faces_h360_and_box": faces}, open(f"{OUT}/call_faces.json", "w"))
print(f"   call: {len(ORDER)} windows, {total} frames ({total / 30:.1f} s); map and face labels written")
