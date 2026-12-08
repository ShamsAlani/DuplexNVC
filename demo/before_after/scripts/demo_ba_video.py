#!/usr/bin/env python3
"""Before/after video from two R0 offline runs.

  python3 demo_ba_video.py <before out-dir> <after out-dir> <clip name> <out.mp4>

Each out-dir has decoded/index.csv and decoded/<setting>.nv12 (r0 --mode offline). Every decoded frame is scaled
to 1280x720 (Lanczos) so both sides are shown at the same size, and the two are put side by side:
LEFT = before (B*, full MLVC 360p), RIGHT = after (DuplexNVC, the controller's setting at each frame).
Each side is labelled with its setting, resolution and the bitrate of that stretch; switches are marked for 1 s;
the right side shows the participants the controller counts (decisions.csv). Standard library + ffmpeg only.
"""
import csv, os, subprocess, sys, tempfile
BEFORE, AFTER, NAME, OUT = sys.argv[1:5]
W, H, FPS = 1280, 720, 30
FONT = next((f for f in ('/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/System/Library/Fonts/Supplemental/Arial.ttf',
                         '/System/Library/Fonts/Helvetica.ttc', '/Library/Fonts/Arial.ttf',
                         '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf') if os.path.exists(f)), None)
LABEL = {'bstar': 'full MLVC 360p', 's540': 'MLVC-S 540p', 's720': 'MLVC-S 720p'}

def rows(d):
    r = [x for x in csv.DictReader(open(os.path.join(d, 'decoded', 'index.csv'))) if x['ok'] == '1']
    return sorted(r, key=lambda x: int(x['frame']))

def segments(r):
    seg = []
    for x in r:
        if seg and seg[-1]['setting'] == x['setting'] and int(x['frame']) == seg[-1]['last'] + 1:
            seg[-1]['last'] = int(x['frame']); seg[-1]['n'] += 1; seg[-1]['bytes'] += int(x['bytes'])
        else:
            seg.append(dict(setting=x['setting'], file=x['file'], w=int(x['width']), h=int(x['height']), first=int(x['frame']),
                            last=int(x['frame']), off=int(x['offset_frames']), n=1, bytes=int(x['bytes'])))
    return seg

def frame_geometry(d, r):
    """bytes per frame and stored height of each decoded file (the decoder may pad the height, e.g. 540 -> 544)"""
    geo = {}
    for f in {x['file'] for x in r}:
        n = sum(1 for x in r if x['file'] == f); w = int(next(x['width'] for x in r if x['file'] == f))
        size = os.path.getsize(os.path.join(d, 'decoded', f)); fb = size // n
        geo[f] = (fb, int(fb / 1.5 / w))
    return geo

def build(d, raw_out):
    r = rows(d); seg = segments(r); geo = frame_geometry(d, r)
    with open(raw_out, 'wb') as out, tempfile.TemporaryDirectory() as tmp:
        for s in seg:
            fb, hs = geo[s['file']]
            with open(os.path.join(d, 'decoded', s['file']), 'rb') as f:
                f.seek(s['off'] * fb); data = f.read(s['n'] * fb)
            p = os.path.join(tmp, 'seg.nv12'); open(p, 'wb').write(data)
            vf = f"crop={s['w']}:{s['h']}:0:0,scale={W}:{H}:flags=lanczos"
            out.write(subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'nv12', '-s', f"{s['w']}x{hs}", '-i', p,
                                      '-vf', vf, '-pix_fmt', 'yuv420p', '-f', 'rawvideo', '-'], check=True, capture_output=True).stdout)
    return seg, len(r)

def esc(t): return t.replace('\\', '\\\\').replace("'", "’").replace(':', '\\:').replace('%', '\\%')
def text(t, x, y, a, b, size=30, color='white', box='black@0.55'):
    font = f"fontfile='{FONT}':" if FONT else ''
    return (f"drawtext={font}text='{esc(t)}':x={x}:y={y}:fontsize={size}:fontcolor={color}:box=1:boxcolor={box}:boxborderw=10"
            f":enable='between(n,{a},{b})'")

with tempfile.TemporaryDirectory() as tmp:
    rb, ra = os.path.join(tmp, 'before.yuv'), os.path.join(tmp, 'after.yuv')
    sb, nb = build(BEFORE, rb); sa, na = build(AFTER, ra)
    n = min(nb, na); f0 = min(sb[0]['first'], sa[0]['first'])
    kb = lambda s: s['bytes'] * 8 * FPS / s['n'] / 1000
    L = [text('BEFORE   baseline B*', 24, 20, 0, n, 34)]
    R = [text('AFTER   DuplexNVC', 24, 20, 0, n, 34)]
    for s in sb:
        a, b = s['first'] - f0, s['last'] - f0
        L.append(text(f"{LABEL.get(s['setting'], s['setting'])}  ({s['w']}x{s['h']})   {kb(s):.0f} kbps", 24, H - 66, a, b))
    for i, s in enumerate(sa):
        a, b = s['first'] - f0, s['last'] - f0
        R.append(text(f"{LABEL.get(s['setting'], s['setting'])}  ({s['w']}x{s['h']})   {kb(s):.0f} kbps", 24, H - 66, a, b))
        if i: R.append(text(f"controller switched to {s['h']}p", '(w-text_w)/2', 90, a, min(b, a + FPS - 1), 34, 'yellow'))
    dec = os.path.join(AFTER, 'decisions.csv')
    if os.path.exists(dec):
        d = [x for x in csv.DictReader(open(dec))]
        for j, x in enumerate(d):
            a = int(x['src']) - f0; b = (int(d[j + 1]['src']) - f0 - 1) if j + 1 < len(d) else n
            p = int(x['participants'])
            R.append(text(f"participants counted  {p}", 'w-text_w-24', 20, a, b, 28))
    fg = (f"[0:v]{','.join(L)}[l];[1:v]{','.join(R)}[r];[l][r]hstack=inputs=2,"
          f"drawbox=x={W - 2}:y=0:w=4:h={H}:color=white@0.9:t=fill[v]")
    fs = os.path.join(tmp, 'graph.txt'); open(fs, 'w').write(fg)
    raw = ['-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}', '-r', str(FPS)]
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *raw, '-i', rb, *raw, '-i', ra, '-/filter_complex', fs, '-map', '[v]',
                    '-frames:v', str(n), '-c:v', 'libx264', '-crf', '12', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart', OUT], check=True)
    sw = len(sa) - 1
    print(f"{NAME}: {n} frames -> {OUT}  | before: " + ', '.join(f"{s['setting']} {kb(s):.0f} kbps" for s in sb)
          + f" | after: {sw} switch(es), " + ', '.join(f"{s['setting']} frames {s['first']}-{s['last']} {kb(s):.0f} kbps" for s in sa))
