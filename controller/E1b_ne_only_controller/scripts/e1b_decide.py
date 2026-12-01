#!/usr/bin/env python3
"""E1b (Task 3), step 1: E1's decisions with the NE-only settings. Changed from E1 (team decisions, 30 Nov):
  s720n = MLVC-S 720p with both networks on the NE (109 mJ, exp. 09) replaces s720g; no GPU; energy states:
  ac (no limit), battery720 (720p NE allowed), battery540 (540p only), lpm (540p only). A1 always on, no A2 (NE-NE).
E1's description follows.
E1, step 1: the controller's decisions on every Step 8 window (11 stock clips, 7 windows of our call clips).

Reads only the Step 8 face boxes (data/faces/<clip>.json, every 10th master frame), data/meta.json and
data/exclude.csv (faces printed on posters in cejohn and cekris, left out as in Step 8; the seat rule itself would
seat them: a known limitation, controller/README.md).
1. The seat rule (controller/README.md section 1; the same code as controller_data/scripts/participant_rule.py):
   a seat stays taken while a face is within 1 face height of it; each face fills at most one seat; a seat is
   emptied after 2 labelled frames with no face near it; a face near no seat that holds still for 3 labelled frames
   (1 s) creates a seat. Output per labelled frame: participants, furthest participant's face height at 360p.
2. Events: a change of (participants, furthest face-size group) counts when it holds for 3 labelled frames (1 s);
   the controller acts at the labelled frame that confirms it (causal: no look-ahead).
3. The controller (controller/README.md section 2, with the choices of 29 Nov):
   - minimum resolution from the furthest participant, two rules tried side by side:
       rule a ("64 px"): the furthest face must be at least 64 px tall at the coded resolution
                         (face at 360p >= 42.7 px -> 540p is enough; >= 32 px -> 720p; smaller -> 1080p)
       rule b ("one step per group"): >= 128 px -> 360p, 64-127 -> 540p, 32-63 -> 720p, < 32 -> 1080p
   - the cheapest setting that meets 30 fps and is at or above that resolution, among
       s540  = MLVC-S 540p, encoder and decoder on the NE   (43 mJ per frame pair, experiment 10)
       s720g = MLVC-S 720p, encoder on the GPU, decoder NE  (339 mJ; MLVC-S 720p NE-NE misses 30 fps, exp. 09)
     (B* and full MLVC 540p are dominated; nothing at 1080p meets 30 fps: such a frame is a "threshold miss")
   - no participant (start of the call, last person left): s540 (choice 2a)
   - energy state: AC = no limit; battery = GPU encoder only for faces under 43 px (choice 3a);
     Low Power Mode = no GPU encoder (Step 6: 18-20 % of its frames late). Hardware HEVC not used (choice 4a).
   - a decision that does not change the setting changes nothing (no forced key frame, A3); a new setting starts
     a new stream (a key frame of the new model), from the frame where the event is confirmed.
   - always: -8 QP on I-frames (A1); s720g uses A2's bound (LTR recovery every 32), since its encoder runs on the
     GPU and the other laptop decodes on the NE (rule 9).
usage: e1_decide.py <data folder> <out folder>     writes decisions.csv (segments) and seats.csv (per labelled frame)
"""
import csv, json, math, os, sys

STEP = 10
RADIUS, STILL, MISS, HOLD = 1.0, 3, 2, 3
SETTINGS = {"s540": dict(setting="mlvcs_540p", res=540, enc="npu", mj=43),
            "s720n": dict(setting="mlvcs_720p", res=720, enc="npu", mj=109)}
STATES = ["ac", "battery720", "battery540", "lpm"]
RULES = ["a", "b"]


def seat_rule(faces_json, H):
    """per labelled frame: (master frame, participants, furthest face height at 360p or None)"""
    seats, cands, out = [], [], []
    for fr in faces_json["frames"]:
        faces = [(x + w / 2, y + h / 2, h) for x, y, w, h in fr["faces"]]
        pairs = sorted((math.dist(f[:2], s[:2]) / s[2], i, j) for i, f in enumerate(faces) for j, s in enumerate(seats))
        used_f, used_s = set(), set()
        for d, i, j in pairs:
            if d <= RADIUS and i not in used_f and j not in used_s:
                used_f.add(i); used_s.add(j)
        for j, s in enumerate(seats):
            s[3] = 0 if j in used_s else s[3] + 1
        seats = [s for s in seats if s[3] < MISS]
        free = [f for i, f in enumerate(faces) if i not in used_f
                and not any(math.dist(f[:2], s[:2]) <= RADIUS * s[2] for s in seats)]
        new_c = []
        for f in free:
            near = [c for c in cands if math.dist(f[:2], c[:2]) <= RADIUS * c[2]]
            if near:
                c = min(near, key=lambda c: math.dist(f[:2], c[:2])); cands.remove(c)
                n = c[3] + 1
                if n >= STILL:
                    seats.append([f[0], f[1], f[2], 0])
                else:
                    new_c.append([c[0], c[1], c[2], n])
            else:
                new_c.append([f[0], f[1], f[2], 1])
        cands = new_c
        hs = [s[2] * 360 / H for s in seats]
        out.append((fr["frame"] if "frame" in fr else fr["i"] * STEP, len(seats), min(hs) if hs else None))
    return out


def group(h):
    return None if h is None else "<32" if h < 32 else "32-63" if h < 64 else "64-127" if h < 128 else ">=128"


def need_res(h, rule):
    """minimum resolution (lines of the coded frame) for the furthest face h (px at 360p)"""
    if h is None:
        return 0
    if rule == "a":
        for r in (360, 540, 720, 1080):
            if h * r / 360 >= 64:
                return r
        return 1080
    return 360 if h >= 128 else 540 if h >= 64 else 720 if h >= 32 else 1080


def choose(h, rule, state):
    """(setting key, threshold miss 0/1)"""
    r = need_res(h, rule)
    allowed = ["s540", "s720n"]
    if state in ("lpm", "battery540"):
        allowed = ["s540"]
    ok = [k for k in allowed if SETTINGS[k]["res"] >= r]
    if ok:
        return min(ok, key=lambda k: SETTINGS[k]["mj"]), 0
    return max(allowed, key=lambda k: SETTINGS[k]["res"]), 1


def confirmed(states):
    """Step 8's rule: a new state counts when it holds for HOLD labelled frames; returns [(confirm frame, state)]"""
    out, cur = [], None
    for k in range(len(states) - HOLD + 1):
        win = [s for _, s in states[k:k + HOLD]]
        if all(w == win[0] for w in win) and win[0] != cur:
            out.append((states[k + HOLD - 1][0], win[0])); cur = win[0]
    return out


def decide(seats, nframes, rule, state):
    """per frame: (setting key, threshold miss); then segments [(start, end, key, miss frames)] of equal setting"""
    st_ = [(f, (n, group(h))) for f, n, h in seats]
    hmap = {f: h for f, n, h in seats}
    per = [("s540", 0)] * nframes                     # until a state is confirmed: the default (rule 5)
    for f, (n, g) in confirmed(st_):
        new = ("s540", 0) if n == 0 else choose(hmap[f], rule, state)
        per[f:] = [new] * (nframes - f)
    seg, start = [], 0
    for i in range(1, nframes + 1):
        if i == nframes or per[i][0] != per[start][0]:
            seg.append((start, i - 1, per[start][0], sum(m for _, m in per[start:i])))
            start = i
    return seg


def main():
    data, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    meta = json.load(open(f"{data}/meta.json"))
    rows, srows = [], []
    excl = {r["clip"]: float(r["min_face_360"]) for r in csv.DictReader(open(f"{data}/exclude.csv"))} \
        if os.path.exists(f"{data}/exclude.csv") else {}
    for c in sorted(meta):
        fj = f"{data}/faces/{c}.json"
        if not os.path.exists(fj):
            continue
        H = meta[c]["master_h"]
        nfr = meta[c].get("frames") or 300
        fjs = json.load(open(fj))
        if c in excl:   # faces printed on a poster (Step 8, exclude.csv): left out, as in Step 8 and Step 7
            for fr in fjs["frames"]:
                fr["faces"] = [b for b in fr["faces"] if b[3] * 360 / H >= excl[c]]
        seats = seat_rule(fjs, H)
        for f, n, h in seats:
            srows.append(dict(clip=c, frame=f, participants=n, furthest_h360=round(h, 1) if h else "", group=group(h) or ""))
        for rule in RULES:
            for state in STATES:
                for i, (a, b, k, miss) in enumerate(decide(seats, nfr, rule, state)):
                    rows.append(dict(clip=c, rule=rule, state=state, seg=i, start=a, end=b, frames=b - a + 1,
                                     key=k, setting=SETTINGS[k]["setting"], enc=SETTINGS[k]["enc"], miss=miss))
    for name, rr in (("decisions.csv", rows), ("seats.csv", srows)):
        with open(f"{out}/{name}", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rr[0])); w.writeheader(); w.writerows(rr)
    # summary
    print(f"{'clip':7} {'rule':4} {'state':8} segments (frames: setting)")
    for c in sorted({r['clip'] for r in rows}):
        for rule in RULES:
            for state in STATES:
                s = [r for r in rows if r["clip"] == c and r["rule"] == rule and r["state"] == state]
                print(f"{c:7} {rule:4} {state:8} " + "  ".join(f"{r['start']}-{r['end']}:{r['key']}{'*' + str(r['miss']) if r['miss'] else ''}" for r in s))
    print("(*n = n frames are threshold misses: the furthest face needs more than any allowed 30 fps setting gives)")


if __name__ == "__main__":
    main()
