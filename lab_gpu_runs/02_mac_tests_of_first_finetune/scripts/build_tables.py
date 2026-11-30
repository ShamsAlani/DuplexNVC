#!/usr/bin/env python3
"""Mac tests of the first fine-tune: every table in ../results from the Mac's raw outputs in ../raw_data/mac.

  conversion_and_sanity.csv  per model: converter entry, 30-frame sanity check (NE, QP 26), pass or fail
                             (from out_tierb_runs.txt, the final run of 27 Nov 7:35 PM, and the first sanity version at 7:00 PM)
  quality_ne.csv             quality on the 20 VCD evaluation clips, encoder and decoder on the NE (from quality.csv)
  drift.csv                  drift per encoder -> decoder pair (from drift.csv)
  drift_by_qp.csv            drift per QP and pair for the B1 models (from runs/<model>_ne_gpu.csv) and released MLVC
                             (baseline experiment 11's r.csv in this repository)
  same_processor.csv         encoder and decoder on the same processor: PSNR-Y, bit-exact jobs, whether decoding twice gives
                             the same result (first clip), encode/decode time per frame; released MLVC from experiment 11
  diagnosis_pytorch.csv      diagnosis B: PyTorch fp32 without conversion (from out_diag_tierb.txt)
  diagnosis_conversion.csv   diagnosis C: released MLVC re-converted, the control on every processor (from out_diag_tierb.txt)
Usage: python3 build_tables.py
"""
import csv
import os
import re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "raw_data", "mac")
OUT = os.path.join(HERE, "..", "results")
ENTRY = {"released": "dmc61sbr_reglu (released bundle)", "control": "dmc61sbr_reglu", "control_s2": "dmc61sbr_reglu",
         "b2p25": "dmc61sbr_reglu", "b2p75": "dmc61sbr_reglu", "b1": "dmc61sbr_reglu_b1", "b1_e399": "dmc61sbr_reglu_b1",
         "b1gate": "dmc61sbr_reglu_b1gate"}
CKPT = {"released": "mlvc-psnr-v1.ckpt", "b1_e399": "b1_epo399.ckpt"}


EXP11 = os.path.join(HERE, "..", "..", "..", "baseline", "11_correctness_drift_experiment", "raw_data", "r.csv")


def same_rows(m, rr):
    """Same-processor encode and decode: quality, bit-exactness, repeatability (first clip, decoded twice), time per frame."""
    out = []
    for u in ("npu", "gpu"):
        g = [r for r in rr if r["enc"] == u and r["dec"] == u]
        det = {r["dec"]: r["det"] for r in rr if r["det"] not in ("", None) and r["enc"] == u}
        out.append(dict(model=m, unit=u, jobs=len(g), psnr_y_mean_db=round(st.mean(float(r["psnr_y"]) for r in g), 3),
                        bitexact_jobs=sum(1 for r in g if r["bitexact"] == "1"),
                        decode_repeatable_first_clip="yes" if det.get(u) == "1" else ("no" if det.get(u) == "0" else ""),
                        enc_ms_per_frame=round(1000 * st.mean(float(r["t_enc_s"]) / float(r["frames"]) for r in g), 1),
                        dec_ms_per_frame=round(1000 * st.mean(float(r["t_dec_s"]) / float(r["frames"]) for r in g), 1)))
    return out


def write(name, rows, keys=None):
    keys = keys or list(rows[0].keys())
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=""); w.writeheader(); w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(RAW, "out_tierb_runs.txt")).read()
    runs = log.split("== TIER B START")
    final = next(r for r in reversed(runs) if "07:35 PM" in r.splitlines()[0])
    first = next(r for r in runs if r.startswith("  Fri 27 Nov 07:00 PM"))
    san = lambda txt: {m: (int(n), float(p), float(k)) for m, n, p, k in
                       re.findall(r"^   (\w+): (\d+) ([\d.]+) ([\d.]+)  \(frames", txt, re.M)}
    s2, s1 = san(final), san(first)
    failed = set(re.findall(r"^   (\w+): FAILS the sanity check", final, re.M))
    ref = s2["released"][2]
    rows = []
    for m, (n, p, k) in s2.items():
        rows.append(dict(model=m, checkpoint=CKPT.get(m, f"{m}_epo199.ckpt"), converter_entry=ENTRY[m], frames=n, psnr_y_db=p,
                         kbps=k, bitrate_vs_released=f"{k / ref:.2f}x",
                         sanity_check="reference" if m == "released" else ("FAIL" if m in failed else "pass"),
                         psnr_y_db_in_first_run=s1.get(m, ("", "", ""))[1],
                         measured_further="yes (experiment 11)" if m == "released" else ("no" if m in failed else "yes")))
    write("conversion_and_sanity.csv", rows)

    q = list(csv.DictReader(open(os.path.join(RAW, "quality.csv"))))
    write("quality_ne.csv", [dict(model=r["model"], clips=r["clips"], **{f"{a}_qp{x}": r[f"{a}_qp{x}"] for x in (16, 24, 32, 40) for a in ("kbps", "psnr")},
                                  bdrate_vs_released_pct=r["bd_vs_released_pct"], bdrate_vs_released_median_clip_pct=r["bd_vs_released_median_clip_pct"],
                                  bdpsnr_vs_released_db=r["bdpsnr_vs_released_db"]) for r in q])
    d = [r for r in csv.DictReader(open(os.path.join(RAW, "drift.csv"))) if r["enc"] != r["dec"]]
    write("drift.csv", [dict(model=r["model"], pair=f"{r['enc']}>{r['dec']}", jobs=r["jobs"], decode_failures=r["failures"],
                             drift_mean_db=r["drift_mean_db"], drift_worst_frame_db=r["drift_worst_frame_db"],
                             identical_frames_pct=r["identical_frames_pct"], psnr_y_of_that_decode_db=r["psnr_y_mean"]) for r in d])

    byqp, same = [], []
    for f in sorted(os.listdir(os.path.join(RAW, "runs"))):
        m = f.replace("_ne_gpu.csv", "")
        rr = list(csv.DictReader(open(os.path.join(RAW, "runs", f))))
        for qp in ("16", "24", "32", "40"):
            for e, dd in (("npu", "gpu"), ("gpu", "npu")):
                g = [r for r in rr if r["qp"] == qp and r["enc"] == e and r["dec"] == dd and r["dec_ok"] == "1"]
                byqp.append(dict(model=m, qp=qp, pair=f"{e}>{dd}", clips=len(g), drift_mean_db=round(st.mean(float(r["drift_db"]) for r in g), 2),
                                 drift_worst_frame_db=round(min(float(r["drift_min_db"]) for r in g), 2)))
        same += same_rows(m, rr)
    if os.path.exists(EXP11):   # released MLVC, same clips and procedure (baseline experiment 11)
        rel = [r for r in csv.DictReader(open(EXP11)) if r["setting"] == "mlvc_360p" and r["variant"] == "main"]
        same = same_rows("released", rel) + same
        for qp in ("16", "24", "32", "40"):
            for e, dd in (("npu", "gpu"), ("gpu", "npu")):
                g = [r for r in rel if r["qp"] == qp and r["enc"] == e and r["dec"] == dd and r["dec_ok"] == "1"]
                byqp.insert(0, dict(model="released", qp=qp, pair=f"{e}>{dd}", clips=len(g), drift_mean_db=round(st.mean(float(r["drift_db"]) for r in g), 2),
                                    drift_worst_frame_db=round(min(float(r["drift_min_db"]) for r in g), 2)))
    order = ["released", "b1", "b1_e399", "b1gate"]
    byqp.sort(key=lambda r: (order.index(r["model"]) if r["model"] in order else 9, int(r["qp"]), r["pair"]))
    write("drift_by_qp.csv", byqp)
    write("same_processor.csv", same)

    dg = open(os.path.join(RAW, "out_diag_tierb.txt")).read()
    write("diagnosis_pytorch.csv", [dict(model=m, q_index=qi, qp=qp, frames=12, psnr_y_db=p, estimated_kbps=k)
                                    for m, qi, qp, p, k in re.findall(r"^   (\w+)\s+q_index (\d+) \(QP (\d+)\): PSNR-Y ([\d.]+) dB, estimated (\d+) kbps", dg, re.M)])
    lab = {"released": "released MLVC, its own bundle (bundles/mlvc)", "relconv": "released MLVC re-converted (tb_relconv)"}
    write("diagnosis_conversion.csv", [dict(bundle=lab.get(b.split("_")[0], b.split("_")[0]), unit=(b.split("_")[1] if "_" in b else "npu"),
                                            frames=n, psnr_y_db=p, first_frame_db=a, last_frame_db=z, kbps=k)
                                       for b, n, p, a, z, k in re.findall(r"^   (\w+): (\d+) frames, PSNR-Y ([\d.]+) dB \(first ([\d.]+), last ([\d.]+)\), ([\d.]+) kbps", dg, re.M)])
    print("written to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
