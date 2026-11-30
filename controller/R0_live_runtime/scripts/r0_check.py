#!/usr/bin/env python3
"""R0 self-test checks. usage: r0_check.py decisions <e1 data dir> <e1_decide.py> <run dir> <clip> <rule> <state>
                              r0_check.py run <run dir> [controller]
decisions: R0's per-frame settings (offline, faces from the Step 8 labels) against the same rule computed by E1's
e1_decide.py functions with the NE-only settings of E1b (s540 = 540p, s720 = 720p; Low Power Mode max 540p).
run: the files of a live run, decode failures, late frames per direction after the warm-up, switches, detection."""
import csv, importlib.util, json, os, statistics as st, sys

def decisions(data, e1py, run, clip, rule, state):
    spec = importlib.util.spec_from_file_location("e1", e1py); e1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(e1)
    meta = json.load(open(f"{data}/meta.json")); H = meta[clip]["master_h"]; n = meta[clip].get("frames") or 300
    excl = {r["clip"]: float(r["min_face_360"]) for r in csv.DictReader(open(f"{data}/exclude.csv"))}
    fj = json.load(open(f"{data}/faces/{clip}.json"))
    if clip in excl:
        for fr in fj["frames"]: fr["faces"] = [b for b in fr["faces"] if b[3] * 360 / H >= excl[clip]]
    seats = e1.seat_rule(fj, H)
    RES = {"s540": 540, "s720": 720}
    mx = 540 if state == "lpm" else 720 if state == "battery" else 10**6
    def choose(h):
        r = e1.need_res(h, rule); allowed = [k for k in ("s540", "s720") if RES[k] <= mx] or ["s540"]
        ok = [k for k in allowed if RES[k] >= r]; return ok[0] if ok else allowed[-1]
    st_ = [(f, (p, e1.group(h))) for f, p, h in seats]; hmap = {f: h for f, p, h in seats}
    exp = ["s540"] * n
    for f, (p, g) in e1.confirmed(st_):
        exp[f:] = [("s540" if p == 0 else choose(hmap[f]))] * (n - f)
    idx = list(csv.DictReader(open(f"{run}/decoded/index.csv")))
    got = [r["setting"] for r in idx]
    diff = sum(1 for a, b in zip(got, exp) if a != b) + abs(len(got) - len(exp))
    dec = list(csv.DictReader(open(f"{run}/decisions.csv")))
    sd = sum(1 for d, s in zip(dec, seats) if int(d["participants"]) != s[1])
    fails = sum(1 for r in idx if r["ok"] != "1")
    sw = sum(1 for i in range(1, len(got)) if got[i] != got[i - 1])
    ok = diff == 0 and sd == 0 and fails == 0 and len(dec) == len(seats)
    print(f"   {'PASS' if ok else 'FAIL'} decisions {clip} (rule {rule}, {state}): {len(got)} frames, {diff} differ from E1's rule; "
          f"seat rule {len(seats) - sd} of {len(seats)} labelled frames identical; {sw} switches; decode failures {fails}")
    return ok

def run(d, controller):
    need = ["frames.csv", "bench_frames.csv", "run.txt", "memory.csv", "outgoing.aus"] + (["decisions.csv", "switches.csv"] if controller else [])
    miss = [f for f in need if not os.path.exists(f"{d}/{f}") or os.path.getsize(f"{d}/{f}") == 0]
    kv = dict(l.strip().split("=", 1) for l in open(f"{d}/run.txt") if "=" in l)
    B = list(csv.DictReader(open(f"{d}/bench_frames.csv")))
    out = []
    for dr, name in (("E", "send"), ("D", "receive")):
        x = [r for r in B if r["dir"] == dr and r["warmup"] == "0"]
        if x:
            lat = sorted(float(r["latency_ms"]) for r in x)
            out.append(f"{name} {len(x)} frames, late {100 * sum(int(r['late']) for r in x) / len(x):.2f} %, p99 {lat[int(0.99 * (len(lat) - 1))]:.1f} ms")
    tasks = {}
    for r in csv.DictReader(open(f"{d}/frames.csv")):
        tasks.setdefault(r["task"], []).append(int(r["dur_us"]) / 1000)
    tl = "  ".join(f"{t} {st.median(v):.2f}" for t, v in sorted(tasks.items()) if t[0] in "SRC")
    fails = int(kv.get("decoder_failures", "0"))
    ok = not miss and fails == 0 and len(B) > 0
    print(f"   {'PASS' if ok else 'FAIL'} {os.path.basename(d)}: {'; '.join(out)}; decode failures {fails}; dropped {kv.get('encoder_dropped')};"
          f" switches {kv.get('switches')}; peak memory {float(kv.get('peak_resident_mb', 0)):.0f} MB" + (f"; MISSING {miss}" if miss else ""))
    print(f"        median ms per task: {tl}")
    if controller:
        D = list(csv.DictReader(open(f"{d}/decisions.csv")))
        if D:
            det = [float(r["detect_ms"]) for r in D]; faces = [int(r["faces"]) for r in D]
            print(f"        controller: {len(D)} labelled frames, detection median {st.median(det):.1f} ms (unit {D[0]['det_unit']}), "
                  f"faces per frame median {st.median(faces):.0f} (max {max(faces)}), participants now {D[-1]['participants']}, "
                  f"decisions {sum(1 for r in D if r['requested'] == '1')}, state {D[-1]['state']}" + (f", note: {D[0]['note']}" if D[0]['note'] else ""))
    return ok

if __name__ == "__main__":
    if sys.argv[1] == "decisions":
        sys.exit(0 if decisions(*sys.argv[2:8]) else 1)
    sys.exit(0 if run(sys.argv[2], len(sys.argv) > 3) else 1)
