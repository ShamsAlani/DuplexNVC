#!/usr/bin/env python3
"""E1b (Task 3), step 2: E1's quality procedure for the NE-only controllers (decisions from e1b_decide.py).
B*, MLVC-S 540p and 540p + A1 are E1's rows, copied (identical runs); only segments at s720n (MLVC-S 720p NE-NE + A1) are new.
E1's description follows.
E1, step 2: quality and bitrate of the controller against fixed B* and fixed MLVC-S 540p, on the 18 Step 8 windows.

Policies (the controller's ones come from decisions.csv, written by e1_decide.py; identical segment lists are coded once):
  bstar      B* (full MLVC 360p, NE), as released: no A1, I-frame every 64
  s540       MLVC-S 540p (NE), as released
  s540a1     MLVC-S 540p (NE) with A1 (-8 QP on I-frames): what the controller does when it never switches
             (= the energy-only controller, and the controller in Low Power Mode)
  ctl_<rule>_<state>   the controller, rule a or b, energy state ac / battery (lpm = s540a1 or with misses only)
Each segment of a policy is a stream of its own: it starts with a key frame of its model (the switch), from the
frame where the controller's decision was confirmed. Settings: s540 = MLVC-S 540p NE; s720g = MLVC-S 720p, encoder on
the GPU, with A2's bound (LTR recovery every 32). Every stream is decoded on the NE (the other laptop).
Metrics as experiment 10 and A3 (quality_runner.py): coded PSNR-Y on every frame; on every 10th frame the decode
upscaled (Lanczos) to 1920x1080 against the original: display PSNR-Y, face PSNR-Y in every face box, face LPIPS
(faces >= 32 px). Faces printed on posters (exclude.csv) are left out of the face metrics.
usage: e1_quality.py <masters folder> [check]      RESUMABLE (one row per policy x clip x QP in q.csv)
Output: ~/Downloads/duplexnvc-baseline/phase2/e1/ (q.csv, faces.csv, frames/, flog/)
"""
import csv, json, os, shutil, subprocess, sys, time, statistics as st
import numpy as np
import cv2
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
sys.path.insert(0, os.path.join(os.path.dirname(D), "e1"))   # quality_runner.py and data/ are E1's
E1D = os.path.join(os.path.dirname(D), "e1")
import quality_runner as q

SRC = sys.argv[1]
CHECK = len(sys.argv) > 2 and sys.argv[2] == "check"
OUT = f"{q.WORK}/phase2/e1b"; E1 = f"{q.WORK}/phase2/e1"
q.OUT, q.TMP, q.CACHE = OUT, f"{OUT}/tmp", f"{OUT}/cache"
q.MP4 = f"{E1}/m1080"
BENCH = f"{q.WORK}/harness_a1/build/ninja-release/libmlvc_example"
QPS = [26] if CHECK else [16, 24, 32, 40]
A1 = ["--qp-i-offset", "-8"]
L32 = ["--ltr-period", "16", "--ltr-recovery-period", "2"]
SET = {"bstar": ("mlvc_360p", "npu", []), "s540": ("mlvcs_540p", "npu", []),
       "s540a1": ("mlvcs_540p", "npu", A1), "s720g": ("mlvcs_720p", "gpu", A1 + L32), "s720n": ("mlvcs_720p", "npu", A1)}
FIELDS = ["policy", "clip", "qp", "frames", "bytes", "kbps", "psnr_y", "psnr_y_display", "faces", "face_psnr_y",
          "face_lpips", "segments", "frames_s540", "frames_s720g", "miss_frames", "i_frames", "t_s"]
FACE_FIELDS = ["policy", "clip", "qp", "i", "participants", "face_h_display", "face_h_360", "face_psnr_y", "face_lpips"]


def policies():
    """{policy: {clip: [(start, end, setting key, miss frames)]}} and {alias: policy} for identical controllers"""
    dec = list(csv.DictReader(open(f"{OUT}/decisions.csv")))
    clips = sorted({r["clip"] for r in dec})
    P, alias = {}, {}
    nfr = {c: max(int(r["end"]) for r in dec if r["clip"] == c) + 1 for c in clips}
    for fixed in ("bstar", "s540", "s540a1"):
        P[fixed] = {c: [(0, nfr[c] - 1, fixed, 0)] for c in clips}
    for rule in ("a", "b"):
        for state in ("ac", "battery720", "battery540", "lpm"):
            name = f"ctl_{rule}_{state}"
            segs = {c: [(int(r["start"]), int(r["end"]), "s540a1" if r["key"] == "s540" else r["key"], int(r["miss"]))
                        for r in dec if r["clip"] == c and r["rule"] == rule and r["state"] == state] for c in clips}
            sig = {c: [s[:3] for s in v] for c, v in segs.items()}
            same = next((p for p in P if {c: [s[:3] for s in v] for c, v in P[p].items()} == sig), None)
            if same:
                alias[name] = same
                if same.startswith("ctl_") or same == "s540a1":
                    pass
            else:
                P[name] = segs
    return P, alias, nfr


def stage(clips):
    """display-size masters (1920x1080) named as quality_runner expects: 1080p linked, 720p upscaled losslessly"""
    os.makedirs(q.MP4, exist_ok=True)
    for c in clips:
        dst = f"{q.MP4}/{c}_1920x1080_30.mp4"
        if os.path.islink(dst) and not os.path.exists(dst):
            os.remove(dst)          # a link left from an earlier layout that no longer points anywhere
        if os.path.exists(dst):
            continue
        p1080, p720 = f"{SRC}/{c}_1920x1080_30.mp4", f"{SRC}/{c}_1280x720_30.mp4"
        if os.path.exists(p1080):
            os.symlink(os.path.realpath(p1080), dst)
        elif os.path.exists(p720):
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p720, "-vf", "scale=1920:1080:flags=lanczos",
                                "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-pix_fmt", "yuv420p", dst + ".mp4"],
                               capture_output=True, text=True)
            if r.returncode:
                sys.exit(f"upscale failed for {c}: {r.stderr[-300:]}")
            os.replace(dst + ".mp4", dst)
        else:
            sys.exit(f"MISSING master for {c} in {SRC}")


def encode_segment(key, inp_frames, a, b, qp, wd, flog):
    """encode frames a..b of the input at the segment's setting, decode on the NE; returns (bytes, decoded frames, flog rows)"""
    s, enc, flags = SET[key]
    W, H = q.SIZE[q.res_of(s)]
    os.makedirs(wd, exist_ok=True)
    seg = f"{wd}/seg.nv12"
    inp_frames[a:b + 1].tofile(seg)
    B = q.bundle(s)
    ok1, m1, _ = q.run([BENCH, "prepare", "--input", seg, "--size", f"{W}x{H}", "--qp", str(qp), "--bundles", B,
                        "--iframe-period", "64", "--enc-cu", enc, "--frame-log", flog, "--out-dir", wd] + flags)
    dec = f"{wd}/dec.nv12"
    ok2, m2, _ = q.run([q.MLVC, "decode", "--model-bundles-dir", B, "--compute-unit", "npu",
                        "--input", f"{wd}/incoming.mlvc", "--output", dec]) if ok1 else (False, m1, 0)
    if not (ok1 and ok2 and os.path.exists(dec)):
        raise RuntimeError(f"{key} frames {a}-{b} qp{qp}: {(m1 if not ok1 else m2).strip()[-300:]}")
    byts = os.path.getsize(f"{wd}/incoming.mlvc")
    D_ = np.array(q.nv12_frames(dec, W, H))
    fl = list(csv.DictReader(open(flog))) if os.path.exists(flog) else []
    os.remove(seg); os.remove(dec)
    return byts, D_, fl


def run_policy(name, segs, clip, qp, inputs, O, faces, excl_h, parts, net):
    t0 = time.time()
    nfr = segs[-1][1] + 1
    wd = f"{q.TMP}/{name}_{clip}_qp{qp}"
    shutil.rmtree(wd, ignore_errors=True)
    os.makedirs(f"{OUT}/flog/{name}", exist_ok=True)
    byts, py, disp, fp, fl, frows, nI = 0, {}, {}, [], [], [], 0
    for si, (a, b, key, miss) in enumerate(segs):
        s = SET[key][0]
        W, H = q.SIZE[q.res_of(s)]
        S = inputs[q.res_of(s)]
        flog = f"{OUT}/flog/{name}/{clip}_qp{qp}_seg{si}.csv"
        nb, Dd, flr = encode_segment(key, S, a, b, qp, wd, flog)
        if len(Dd) != b - a + 1:
            raise RuntimeError(f"{key} frames {a}-{b}: {len(Dd)} decoded")
        byts += nb
        nI += sum(r.get("type_actual", r.get("type")) == "0" for r in flr)
        ys = W * H
        for k in range(b - a + 1):
            i = a + k
            py[i] = q.psnr(Dd[k][:ys], S[i][:ys])
            if i % q.STEP or i // q.STEP >= len(O):
                continue
            j = i // q.STEP
            up = cv2.cvtColor(np.asarray(Dd[k]).reshape(H * 3 // 2, W), cv2.COLOR_YUV2RGB_NV12)
            up = cv2.resize(up, (q.DW, q.DH), interpolation=cv2.INTER_LANCZOS4)
            org = cv2.cvtColor(np.asarray(O[j]).reshape(q.DH * 3 // 2, q.DW), cv2.COLOR_YUV2RGB_NV12)
            uy, oy = cv2.cvtColor(up, cv2.COLOR_RGB2GRAY), cv2.cvtColor(org, cv2.COLOR_RGB2GRAY)
            disp[i] = q.psnr(uy, oy)
            for (x, y, w, h) in faces.get(j, []):
                if h * 360 / q.DH < excl_h:      # a face printed on a poster
                    continue
                x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, q.DW), min(y + h, q.DH)
                if x1 - x0 < 8 or y1 - y0 < 8:
                    continue
                p = q.psnr(uy[y0:y1, x0:x1], oy[y0:y1, x0:x1]); fp.append(p)
                lp = ""
                if net is not None and min(x1 - x0, y1 - y0) >= 32:
                    import torch
                    tt = lambda im: torch.from_numpy(im[y0:y1, x0:x1].astype(np.float32) / 127.5 - 1).permute(2, 0, 1)[None]
                    with torch.no_grad():
                        lp = float(net(tt(up), tt(org)))
                    fl.append(lp)
                frows.append(dict(policy=name, clip=clip, qp=qp, i=i, participants=parts.get(i, ""),
                                  face_h_display=y1 - y0, face_h_360=round((y1 - y0) * 360 / q.DH, 1),
                                  face_psnr_y=round(p, 4), face_lpips=round(lp, 5) if lp != "" else ""))
    shutil.rmtree(wd, ignore_errors=True)
    os.makedirs(f"{OUT}/frames/{name}", exist_ok=True)
    with open(f"{OUT}/frames/{name}/{clip}_qp{qp}.csv", "w", newline="") as f:
        w_ = csv.writer(f); w_.writerow(["i", "setting", "psnr_y", "psnr_y_display"])
        key_of = {i: key for a, b, key, _ in segs for i in range(a, b + 1)}
        for i in range(nfr):
            w_.writerow([i, key_of[i], round(py[i], 4), round(disp[i], 4) if i in disp else ""])
    nan = float("nan")
    row = dict(policy=name, clip=clip, qp=qp, frames=nfr, bytes=byts, kbps=round(byts * 8 / 1000 / (nfr / 30), 3),
               psnr_y=round(st.mean(py.values()), 4), psnr_y_display=round(st.mean(disp.values()), 4) if disp else nan,
               faces=len(fp), face_psnr_y=round(st.mean(fp), 4) if fp else nan,
               face_lpips=round(st.mean(fl), 5) if fl else nan, segments=len(segs),
               frames_s540=sum(b - a + 1 for a, b, k, _ in segs if k in ("s540", "s540a1")),
               frames_s720g=sum(b - a + 1 for a, b, k, _ in segs if k in ("s720g", "s720n")),
               miss_frames=sum(m for *_, m in segs), i_frames=nI, t_s=round(time.time() - t0, 1))
    return row, frows


def main():
    for p in (OUT, q.TMP, q.CACHE):
        os.makedirs(p, exist_ok=True)
    P, alias, nfr = policies()
    clips = sorted(nfr)
    if CHECK:
        clips = ["ce4peo"]
    elif os.environ.get("E1_CLIPS"):          # testing only
        clips = os.environ["E1_CLIPS"].split()
    stage(clips)
    excl = {r["clip"]: float(r["min_face_360"]) for r in csv.DictReader(open(f"{E1D}/data/exclude.csv"))}
    parts = {}
    for r in csv.DictReader(open(f"{OUT}/seats.csv")):
        parts.setdefault(r["clip"], {})[int(r["frame"])] = int(r["participants"])
    json.dump(alias, open(f"{OUT}/aliases.json", "w"), indent=1)
    qcsv = f"{OUT}/check.csv" if CHECK else f"{OUT}/q.csv"
    if not CHECK and not os.path.exists(qcsv):   # E1's fixed-setting rows: the same runs, copied
        old = [r for r in csv.DictReader(open(f"{E1}/q.csv")) if r["policy"] in ("bstar", "s540", "s540a1")]
        q.append(qcsv, FIELDS, old)
        q.append(f"{OUT}/faces.csv", FACE_FIELDS, [r for r in csv.DictReader(open(f"{E1}/faces.csv")) if r["policy"] in ("bstar", "s540", "s540a1")])
        for p in ("bstar", "s540", "s540a1"):
            for sub in ("frames", "flog"):
                if os.path.isdir(f"{E1}/{sub}/{p}") and not os.path.exists(f"{OUT}/{sub}/{p}"):
                    shutil.copytree(f"{E1}/{sub}/{p}", f"{OUT}/{sub}/{p}")
        print(f"   copied E1's rows for bstar, s540, s540a1: {len(old)}")
    done = {(r["policy"], r["clip"], int(r["qp"])) for r in csv.DictReader(open(qcsv))} if os.path.exists(qcsv) else set()
    todo = [(c, p, qp) for c in clips for p in P for qp in QPS if (p, c, qp) not in done]
    print(f"{'CHECK' if CHECK else 'FULL'}: {len(clips)} clips x {len(P)} policies ({', '.join(P)}) x QP {QPS}: "
          f"{len(todo)} runs to do; identical controllers: {alias}")
    import lpips
    net = lpips.LPIPS(net="alex", verbose=False)
    t0, n, streak, nfail = time.time(), 0, 0, 0
    for c in clips:
        tc = [x for x in todo if x[0] == c]
        if not tc:
            continue
        print(f"== {c}  {time.strftime('%I:%M %p')}")
        O, faces = q.originals(c)
        inputs = {}
        for res in ("360p", "540p", "720p"):
            path = q.make_input(c, res)
            inputs[res] = np.array(q.nv12_frames(path, *q.SIZE[res]))[:nfr[c]]
            os.remove(path)
        for _, p, qp in tc:
            try:
                row, frows = run_policy(p, P[p][c], c, qp, inputs, O, faces, excl.get(c, 0), parts.get(c, {}), net)
            except Exception as ex:
                print(f"   FAILED {p} {c} qp{qp}: {type(ex).__name__}: {ex}")
                streak += 1; nfail += 1
                if streak >= 8:
                    sys.exit("== 8 failures in a row: stopping")
                continue
            streak = 0; n += 1
            q.append(qcsv, FIELDS, [row]); q.append(f"{OUT}/{'check_' if CHECK else ''}faces.csv", FACE_FIELDS, frows)
            el = time.time() - t0
            print(f"   [{n}/{len(todo)}] {p:<14} qp{qp}  {row['kbps']:7.1f} kbps  disp {row['psnr_y_display']:.2f}  face "
                  f"{row['face_psnr_y']:.2f} / {row['face_lpips']:.3f}  segments {row['segments']}  I {row['i_frames']}  "
                  f"720p {row['frames_s720g']}  miss {row['miss_frames']}  {row['t_s']:.0f} s  left ~{el / n * (len(todo) - n) / 3600:.1f} h")
        del O, inputs
    shutil.rmtree(q.TMP, ignore_errors=True)
    print(f"== {n} runs, {nfail} failed, {(time.time() - t0) / 60:.1f} min")
    if CHECK and nfail:
        sys.exit(1)


if __name__ == "__main__":
    main()
