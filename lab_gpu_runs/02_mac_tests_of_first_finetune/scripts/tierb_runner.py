#!/usr/bin/env python3
"""Lab GPU Runs, Mac test: quality and drift: baseline experiment 11's job (drift_runner.py) on each converted fine-tuned model.
Per model: 20 VCD evaluation clips x QP 16/24/32/40, B* structure (I-frame every 64, MLVC's default LTRs), encoder on
NE/GPU/CPU x decoder on NE/GPU/CPU (9 pairs). Same inputs as experiment 11 (phase2/5/in). RESUMABLE.
env TB_OK="control b1" (models that passed the sanity check). Output: phase2/tierb/<model>/ (r.csv, frames/, bits/, cfg/)
"""
import os, sys, time

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(D, "..", "5"))
try:
    import drift_runner as c          # name in the repository
except ImportError:
    import c                          # name on the measurement laptop before the rename

WORK = c.WORK
c.IN = f"{WORK}/phase2/5/in"          # the 360p inputs of experiment 11 (made there if missing)
c.B4 = f"{WORK}/phase2/tierb/none"    # no comparison with experiment 10's bitstreams


def main():
    models = os.environ.get("TB_OK", "control b1").split()
    units = os.environ.get("TB_UNITS", "npu gpu cpu").split()
    c.UNITS = units
    sfx = "" if units == ["npu", "gpu", "cpu"] else "_" + "_".join({"npu": "ne"}.get(u, u) for u in units)
    for m in models:
        s = f"tb{m.replace('_', '')}_360p"          # setting name: res_of() reads the part after "_"
        c.OUT = f"{WORK}/phase2/tierb/{m}{sfx}"
        c.TMP = f"{c.OUT}/tmp"
        c.SETTINGS = [s]
        c.bundle = lambda _s, m=m: f"{WORK}/bundles/tb_{m}"
        os.makedirs(c.IN, exist_ok=True)
        os.environ["PHASE"], os.environ["ONLY"] = "main", s
        print(f"\n== model {m}  ({time.strftime('%I:%M %p')})  bundle {c.bundle(s)}  units {' '.join(units)}")
        try:
            c.main()
        except SystemExit as e:
            print(f"   model {m} stopped: {e}")


if __name__ == "__main__":
    main()
