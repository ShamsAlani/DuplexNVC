#!/usr/bin/env python3
"""E2 tables for one session on one laptop: python3 e2_sum.py <session dir>

Per call (results/e2_calls.csv): frames sent / received / lost / incomplete, decode failures, frames the sender dropped,
round trip and clock offset, network time and end-to-end delay (peer's send -> decoded here, offset-corrected),
late frames, bitrate both ways, switches, model init times, UDP drops. Per setting inside each call
(results/e2_by_setting.csv): encode and decode time, end-to-end delay and late frames of the frames of that setting,
so the controller's 540p and 720p parts can be compared with the fixed calls. The text summary gives the median of
the three rounds of each kind of call.
"""
import csv, json, os, re, statistics as st, sys
from pathlib import Path

S = Path(sys.argv[1])
os.makedirs(S / "results", exist_ok=True)


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    i = (len(xs) - 1) * p / 100
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def kv(path):
    return dict(l.rstrip("\n").split("=", 1) for l in open(path) if "=" in l) if path.exists() else {}


def udp_drops(s):
    m = re.search(r"(\d+) dropped due to full socket buffers", s or "")
    return int(m[1]) if m else None


calls, bys = [], []
for d in sorted(p for p in S.iterdir() if p.is_dir() and re.match(r".+_c\d\d_", p.name)):
    meta, ex = kv(d / "run.txt"), kv(d / "extra.txt")
    row = {"call": d.name, "kind": ex.get("kind", ""), "round": ex.get("round", ""), "n": ex.get("n", "")}
    if not meta or not (d / "frames.csv").exists():
        row["status"] = "no result (did not start)"
        calls.append(row)
        continue
    sm = json.load(open(d / "summary.json")) if (d / "summary.json").exists() else {}
    rows = list(csv.DictReader(open(d / "frames.csv")))
    t0 = float(meta["t0_epoch_ms"])
    off = float(meta.get("clock_offset_ms_median", "nan"))
    dl = float(meta.get("deadline_ms", 33.333))
    names = {int(k[7:]): v.split("|")[0] for k, v in meta.items() if re.fullmatch(r"setting\d+", k)}
    E = [r for r in rows if r["dir"] == "E" and int(r["slot"]) >= 64]
    Dr = [r for r in rows if r["dir"] == "D" and int(r["slot"]) >= 64]
    secs = float(meta.get("seconds", 60))

    def e2e(r):
        try:
            s = float(r["send_us"]) / 1000 - off
            return t0 + float(r["end_ms"]) - s if float(r["send_us"]) > 0 else None
        except ValueError:
            return None

    def net(r):
        try:
            return float(r["complete_recv_us"]) / 1000 - (float(r["send_us"]) / 1000 - off) if float(r["send_us"]) > 0 else None
        except ValueError:
            return None

    ee = [x for x in map(e2e, Dr) if x is not None]
    nn = [x for x in map(net, Dr) if x is not None]
    sendb = sum(int(r["bytes"]) for r in rows if r["dir"] == "E")
    recvb = sum(int(r["bytes"]) for r in rows if r["dir"] == "D")
    late_e = sum(int(r["late"]) for r in E)
    drop = int(meta.get("encoder_dropped", 0))
    row.update({
        "status": "ok" if meta.get("peer_bye_seen") == "1" and int(meta.get("frames_received", 0)) > 0 else "CHECK (no frames or no hang-up from the peer)",
        "sent": meta.get("frames_sent"), "received": meta.get("frames_received"), "lost": meta.get("frames_lost"),
        "incomplete": meta.get("frames_incomplete"), "decode_failures": meta.get("decoder_failures"), "sender_dropped": drop,
        "rtt_ms": meta.get("rtt_ms_median"), "clock_offset_ms": meta.get("clock_offset_ms_median"),
        "network_ms_p50": round(pct(nn, 50), 2), "network_ms_p99": round(pct(nn, 99), 2),
        "e2e_ms_p50": round(pct(ee, 50), 2), "e2e_ms_p95": round(pct(ee, 95), 2), "e2e_ms_p99": round(pct(ee, 99), 2),
        "send_late_or_dropped_pct": round(100 * (late_e + drop) / max(1, len(E) + drop), 2),
        "recv_late_pct": round(100 * sum(int(r["late"]) for r in Dr) / max(1, len(Dr)), 2),
        "send_kbps": round(sendb * 8 / 1000 / secs, 1), "recv_kbps": round(recvb * 8 / 1000 / secs, 1),
        "switches": meta.get("switches", "0"),
        "enc_init_ms": ";".join(f"{names.get(i, i)}:{float(meta[f'setting{i}_enc_init_ms']):.0f}" for i in sorted(names)),
        "dec_init_ms": ";".join(f"{names.get(i, i)}:{float(meta[f'setting{i}_dec_init_ms']):.0f}" for i in sorted(names)),
        "udp_full_buffer_drops": (udp_drops(ex.get("udp_after")) or 0) - (udp_drops(ex.get("udp_before")) or 0)
                                 if udp_drops(ex.get("udp_after")) is not None else "",
    })
    calls.append(row)
    for i, nm in sorted(names.items()):
        e = [r for r in E if int(r["setting"]) == i]
        dd = [r for r in Dr if int(r["setting"]) == i]
        if not e and not dd:
            continue
        de = [x for x in map(e2e, dd) if x is not None]
        bys.append({
            "call": d.name, "kind": row["kind"], "setting": nm, "sent_frames": len(e), "recv_frames": len(dd),
            "encode_ms_mean": round(st.mean(float(r["service_ms"]) for r in e), 2) if e else "",
            "encode_ms_p99": round(pct([float(r["service_ms"]) for r in e], 99), 2) if e else "",
            "send_late_pct": round(100 * sum(int(r["late"]) for r in e) / len(e), 2) if e else "",
            "decode_ms_mean": round(st.mean(float(r["service_ms"]) for r in dd), 2) if dd else "",
            "decode_ms_p99": round(pct([float(r["service_ms"]) for r in dd], 99), 2) if dd else "",
            "recv_late_pct": round(100 * sum(int(r["late"]) for r in dd) / len(dd), 2) if dd else "",
            "e2e_ms_p50": round(pct(de, 50), 2) if de else "", "e2e_ms_p99": round(pct(de, 99), 2) if de else "",
            "decode_failures": sum(r["ok"] == "0" for r in dd),
            "i_frame_encode_ms_mean": round(st.mean(float(r["service_ms"]) for r in e if r["frame_type"] == "0"), 2)
                                       if any(r["frame_type"] == "0" for r in e) else "",
        })

for name, rows in (("e2_calls.csv", calls), ("e2_by_setting.csv", bys)):
    if rows:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(S / "results" / name, "w", newline="") as f:
            w = csv.DictWriter(f, keys); w.writeheader(); w.writerows(rows)

LAB = {"bstar": "B* (full MLVC 360p, NE-NE)", "s540a1": "MLVC-S 540p + A1 (NE-NE)",
       "s720g": "MLVC-S 720p (GPU encoder, A1 + A2)", "ctl": "controller (540p <-> 720p, E1 plan)"}
print(f"E2 session {S.name}: {sum(1 for c in calls if c.get('status') == 'ok')} of {len(calls)} calls complete")
for c in calls:
    if c.get("status") != "ok":
        print(f"   {c['call']}: {c.get('status')}")
print("\nmedian of the rounds of each kind (this laptop: 'send' = what it sent, 'recv' = what it received from the other laptop)")
print(f"   {'kind':38s} {'sent':>5s} {'recv':>5s} {'lost':>4s} {'fail':>4s} {'rtt':>6s} {'net p50':>7s} {'e2e p50':>7s} {'e2e p99':>7s} "
      f"{'send late':>9s} {'recv late':>9s} {'kbps out':>8s} {'kbps in':>8s} {'switch':>6s}")
for k in ("bstar", "s540a1", "s720g", "ctl"):
    cs = [c for c in calls if c["kind"] == k and c.get("status") == "ok" and c["round"] != "0"]
    if not cs:
        continue
    m = lambda f: st.median(float(c[f]) for c in cs)
    print(f"   {LAB[k]:38s} {m('sent'):5.0f} {m('received'):5.0f} {m('lost'):4.0f} {m('decode_failures'):4.0f} {m('rtt_ms'):6.1f} "
          f"{m('network_ms_p50'):7.1f} {m('e2e_ms_p50'):7.1f} {m('e2e_ms_p99'):7.1f} {m('send_late_or_dropped_pct'):8.2f}% "
          f"{m('recv_late_pct'):8.2f}% {m('send_kbps'):8.0f} {m('recv_kbps'):8.0f} {m('switches'):6.0f}   ({len(cs)} calls)")
ctl = [b for b in bys if b["kind"] == "ctl"]
if ctl:
    print("\ninside the controller calls, per setting (mean of the calls)")
    for nm in ("s540a1", "s720g"):
        b = [x for x in ctl if x["setting"] == nm]
        if b:
            g = lambda f: st.mean(float(x[f]) for x in b if x[f] != "")  if any(x[f] != "" for x in b) else float("nan")
            print(f"   {nm:7s} encode {g('encode_ms_mean'):6.1f} ms (I-frames at switches {g('i_frame_encode_ms_mean'):6.1f})  "
                  f"send late {g('send_late_pct'):5.2f} %  decode {g('decode_ms_mean'):6.1f} ms  recv late {g('recv_late_pct'):5.2f} %  "
                  f"e2e p50 {g('e2e_ms_p50'):6.1f} ms")
print(f"\nwritten: {S / 'results'}/e2_calls.csv, e2_by_setting.csv")
