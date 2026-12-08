# E2 real-call test: a real call between two laptops, the package

**Question.** In a real call between two different chips, the M4 Pro and the M1, over the internet: what are the end-to-end delay and the late and lost frames, does the controller's switching work inside the call, and do the offline results hold?

**Status:** this is the first version of the package (30 Nov 2026), tested end to end with a stand-in codec on one machine (both laptops simulated: setup, the package for the M1, loopback, all calls, tables, zip). The real calls of 2 Dec 2026 ran later versions of it, with R0 (the final controller) in place of the separate call program; their results, and the version each laptop ran, are in the two session folders next to this one.

## How the call works

- Both laptops run the call program (`scripts/e2_call.cpp`, built on libmlvc from `crosschip/m1_mohammed/06_m1_e2_call/`'s `duplex_call.cpp`) at the same moment. Each encodes its own video on its Neural Engine at 30 fps and sends every frame as UDP packets (fragments of at most 1,200 bytes), while it receives, reassembles and decodes the other's video on its Neural Engine.
- **Inputs are recorded clips, not the camera,** so every call is reproducible: B\* calls use the baseline's camera and incoming clips; the other settings use `px7ppl` from the M4 Pro and `ce4peo` from the M1. In controller calls each laptop follows E1's decisions (rule a, AC) for its clip, switching between MLVC-S 540p and 720p in the call; the setting travels in every packet, so the receiver switches decoder at the same frame.
- **The laptops reach each other over Tailscale** (one tailnet; each laptop has a 100.x.y.z address), from home. Every packet carries time stamps, so each side measures the round trip and the clock offset to the other.
- **One command runs everything:** a 10 s test call, then 12 calls of 60 s, one every 130 s, in 3 rounds of the 4 arms, in a different order each round (about 27 min).

| Arm | Both laptops |
|---|---|
| B\* | Full MLVC 360p, NE–NE |
| MLVC-S 540p + A1 | NE–NE |
| MLVC-S 720p | Encoder on the GPU, decoder on the NE, A1 + A2 |
| Controller | E1's switches between MLVC-S 540p + A1 and 720p |

## What is logged

- **Before the calls (`pre_checks.txt`):** machine, macOS, power, Wi-Fi, the Tailscale path (direct or relayed), ping, a clock check, the apps open.
- **Every call:** `frames.csv` (every frame sent and received: times, size, setting, QP, fragments, loss), `clock.csv` (round trip and clock offset), `run.txt`, both bitstreams (`outgoing.*`, `received.*`), the console log, UDP counters before and after.
- **Tables (`results/`):** `e2_calls.csv` (per call: delay p50/p99, late, lost, decode failures, bitrate, switches) and `e2_by_setting.csv` (the controller's 540p and 720p frames separately).
- **One zip per laptop** for the combined analysis (`E2_results_<M4|M1>_<time>.zip`, without the bitstreams, which stay on each laptop).

## How to run

1. Both laptops: install Tailscale and sign in to the same tailnet.
2. M4 Pro: copy `scripts/` to `~/Downloads/d/e2/`, then `./e2_setup.sh` (builds the program, makes the inputs, a 12 s loopback call, and `~/Downloads/E2_pack_for_M1.tgz`: the MLVC-S 540p and 720p bundles and the `ce4peo` master). Give the pack and the scripts to the M1.
3. M1: scripts in `~/Downloads/dm1/e2/`, the pack in `~/Downloads`, then `./e2_setup.sh` (checks the pack's checksums, builds, loopback).
4. Agree a start time at least 3 minutes ahead; each laptop runs `./e2_calls.sh <the other laptop's Tailscale address> <time, e.g. 11:30pm>`. Both must show the same package version.

Conditions: both on the charger, lid open, Low Power Mode off, Wi-Fi on near the router, all other apps closed, no other VPN, clocks set automatically. Energy is compared only between arms.
