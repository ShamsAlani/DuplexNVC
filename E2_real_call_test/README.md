# E2 real-call test: a real call between two laptops

**Question.** In a real call between two different chips over the internet: are frames late or lost, does the controller's switching work inside the call, and do the offline results hold?

**Answer.** On 2 Dec 2026, R0, the final controller ([`controller/R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/)), ran two sessions over ZeroTier: 15 calls of 60 s between the M4 Pro and the M1, and 15 between the M4 Pro and the M4 Max (5 arms × 3 rounds each). Every call completed.

- **M4 Pro ↔ M1:** every arm decoded on the M1, with a round trip of 16–17.5 ms. B\* ran at 30 fps (0.35 % late sends). In the controller calls, the controller switched once from 540p to 720p, and the M1 then held MLVC-S 720p NE–NE + A1 at 30 fps (0.3–0.7 % late sends); the timing guard never fired. With A2 on, the M4 Pro's GPU-encoded 720p stream decoded on the M1 with no failure, at +21 % bits (656 against 544 kbps). With A2 off, one call had 13 decode failures.
- **M4 Pro ↔ M4 Max:** B\*, MLVC-S 540p + A1 and the controller had 0 decode failures in all 9 calls, and the controller switched from 540p to 720p once per call. The two arms with the M4 Pro's encoder on the GPU decoded no frames on the M4 Max: the M4 Max listed one setting while the M4 Pro listed two and sent these frames with setting index 1. The later M1 session matched settings by name and decoded these arms.
- In three calls of the M1 session the received frames had delay spikes (p99 0.8–1.3 s), while the same arms in the other rounds were clean; the M1's README lists them under its caveats.

## Folders

| Folder | Contents |
|---|---|
| [`package/`](package/) | The first version of the call package (30 Nov 2026): how a call works, the arms, what is logged and how to run it. The real calls ran later versions of it, with R0 in place of the separate call program |
| [`m1_mohammed/`](m1_mohammed/) | The M1's side of the session of 2 Dec, 6:00–6:40 pm (+04): the results zip, the results per arm, what they show, and the caveats |
| [`m4max_warda/`](m4max_warda/) | The M4 Max's side of the session of 2 Dec, 1:12–1:52 am (+04): the results zip, the results per arm, and the caveats |
