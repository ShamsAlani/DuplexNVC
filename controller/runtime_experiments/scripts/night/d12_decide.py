#!/usr/bin/env python3
"""D12 (ablation), decisions without the seat rule: E1b's controller (e1b_decide.py) with the seat rule replaced by
the raw face boxes of each labelled frame (participants = the number of faces, furthest = the smallest face). Everything
else is unchanged: the same face labels, poster faces left out, the 3-labelled-frame hold before an event counts,
rule a / b, the same settings and energy states.
usage: d12_decide.py <E1 data folder> <out folder>     writes decisions.csv and seats.csv as e1b_decide.py does
"""
import os, sys
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import e1b_decide as E


def faces_only(faces_json, H):
    """per labelled frame: (master frame, participants = faces, smallest face height at 360p or None)"""
    out = []
    for fr in faces_json["frames"]:
        hs = [h * 360 / H for x, y, w, h in fr["faces"]]
        out.append((fr["frame"] if "frame" in fr else fr["i"] * E.STEP, len(hs), min(hs) if hs else None))
    return out


E.seat_rule = faces_only
if __name__ == "__main__":
    E.main()
