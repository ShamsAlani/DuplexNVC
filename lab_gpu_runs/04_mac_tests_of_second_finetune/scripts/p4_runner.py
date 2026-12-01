#!/usr/bin/env python3
"""Lab GPU Runs, part 4: baseline experiment 11's job (drift_runner.py) on each model of the second fine-tune.
Per model: 20 VCD evaluation clips x QP 16/24/32/40, encoder and decoder on the NE and the GPU (4 pairs), two structures:
  main = I-frame every 64 (B*), i32 = I-frame every 32. Same inputs as experiment 11 (phase2/5/in). RESUMABLE.
env P4_OK="r2_control_f32_e19 ..." (models that passed the sanity check). Output: phase2/p4/<model>/r.csv
"""
import os, sys, time

D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(D, "..", "5"))
try:
    import drift_runner as c
except ImportError:
    import c

WORK = c.WORK
c.IN = f"{WORK}/phase2/5/in"
c.B4 = f"{WORK}/phase2/p4/none"
c.UNITS = ["npu", "gpu"]
c.A2 = ["i32"]                      # the second structure: I-frame every 32


def main():
    for m in os.environ.get("P4_OK", "").split():
        s = f"p4{m.replace('_', '')}_360p"          # setting name: the part after "_" gives the resolution
        c.OUT = f"{WORK}/phase2/p4/{m}"
        c.TMP = f"{c.OUT}/tmp"
        c.SETTINGS = [s]
        c.bundle = lambda _s, m=m: f"{WORK}/bundles/tb_{m}"
        os.makedirs(c.IN, exist_ok=True)
        os.environ["PHASE"], os.environ["ONLY"] = "all", s      # main (I-frame 64) then i32
        print(f"\n== model {m}  ({time.strftime('%I:%M %p')})  bundle {c.bundle(s)}")
        try:
            c.main()
        except SystemExit as e:
            print(f"   model {m} stopped: {e}")


if __name__ == "__main__":
    main()
