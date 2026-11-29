#!/usr/bin/env python3
"""Does the seat rule stay correct when the person walking past is slower? (rcwalk replayed slower)

usage: python3 slow_passer.py [controller_data folder]      (default: one level up from this script)

Takes the passer-by's face positions in rcwalk (raw_data/faces/rcwalk.json: labelled frames 12, 13, 14 and 17;
frames 15-16 are hidden behind the participant's head), replays the walk 1x to 4x slower by linear interpolation
between them (the seated participant stays as recorded, the passer-by stays hidden over the same stretch of the
frame), and runs the seat rule of participant_rule.py on every labelled frame (every 1/3 s).
Output: results/seat_rule_slow_passer.csv and the table printed.
"""
import csv, importlib.util, json, os, sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], D]
src = open(f"{D}/scripts/participant_rule.py").read().split("\nmethods = {")[0]   # the rule's definitions only
pr = {"__name__": "participant_rule", "__file__": f"{D}/scripts/participant_rule.py"}
exec(src, pr)

d = json.load(open(f"{D}/raw_data/faces/rcwalk.json"))
frames = {fr["i"]: fr["faces"] for fr in d["frames"]}
n = len(frames)
seated = {i: [b for b in fs if b[3] > 150] for i, fs in frames.items()}           # the participant (face > 150 px)
walk = {i: [b for b in fs if b[3] <= 150][0] for i, fs in frames.items() if any(b[3] <= 150 for b in fs)}
ts = sorted(walk)
P = {t: (walk[t][0] + walk[t][2] / 2, walk[t][1] + walk[t][3] / 2, walk[t][3]) for t in ts}
head_x = sum(b[0] + b[2] / 2 for i in seated for b in seated[i]) / sum(len(v) for v in seated.values())
hidden = 170   # px: the passer-by is hidden while their centre is this close to the participant's head (frames 15-16)


def passer_at(t):
    if t < ts[0] or t > ts[-1]:
        return None
    for a, b in zip(ts, ts[1:]):
        if a <= t <= b:
            f = (t - a) / (b - a)
            x, y, h = (P[a][k] + f * (P[b][k] - P[a][k]) for k in range(3))
            return None if abs(x - head_x) < hidden else [x - h / 2, y - h / 2, h, h]


def faces_json(k):   # the same clip, k times slower, labelled every 1/3 s
    out, j = [], 0
    while j / k <= n - 1:
        t = j / k
        fs = list(seated[min(round(t), n - 1)])
        p = passer_at(t)
        if p: fs.append(p)
        out.append({"i": j, "faces": fs}); j += 1
    return out


step = (P[ts[-1]][0] - P[ts[0]][0]) / (ts[-1] - ts[0])                       # px per labelled frame, as recorded
face = sum(P[t][2] for t in ts) / len(ts)
cross_s = abs(P[ts[-1]][0] - P[ts[0]][0]) / abs(step) / 3                    # seconds for the recorded stretch
rows = []
for k in (1, 1.5, 2, 3, 4):
    tmp = f"{D}/raw_data/faces/_slow.json"
    json.dump({"frames": faces_json(k)}, open(tmp, "w"))
    pr["meta"]["_slow"] = pr["meta"]["rcwalk"]
    counts = [(f, c) for f, c, _, _ in pr["seat_rule"]("_slow")]
    os.remove(tmp)
    ev = pr["fu"].events(counts)
    rows.append(dict(slower_by=k, passer_by_moves_face_heights_per_third_s=round(abs(step) / face / k, 2),
                     seconds_for_the_recorded_stretch=round(cross_s * k, 1),
                     participants_counted=max(c for _, c in counts), events=len(ev)))
with open(f"{D}/results/seat_rule_slow_passer.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("slower by | passer-by moves (face heights per 1/3 s) | seconds for the recorded stretch | participants | events")
for r in rows:
    print(f"   x{r['slower_by']:<4}  | {r['passer_by_moves_face_heights_per_third_s']:>5} | {r['seconds_for_the_recorded_stretch']:>5} s"
          f" | {r['participants_counted']} | {r['events']}")
