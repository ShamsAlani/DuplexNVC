# parallel_course_submissions/

The project's submissions for the parallel computing course, in their final versions.

| File | Pages | What it is |
|---|---|---|
| [`DuplexNVC_Literature_Review.pdf`](DuplexNVC_Literature_Review.pdf) | 7 | **Literature review, research gap and proposed innovation** (IEEE format). Reviews 25 peer-reviewed studies (2021–2026) in six methodological groups, compares the DCVC family on a common anchor, and identifies the gap: no learned codec has been run full duplex on a consumer device, and the effect of placing its parts on the CPU, GPU and NPU on throughput, latency, energy and decoding correctness is unknown. Proposes DuplexNVC, an energy-aware scheduler that pipelines both call directions across an Apple Silicon laptop's CPU, GPU and Neural Engine |
| [`DuplexNVC_Phase2_Baseline_Report.pdf`](DuplexNVC_Phase2_Baseline_Report.pdf) | 38 | **Phase 2 baseline report** (ACM format), as submitted. Covers experiments 01–09 of the baseline (experiment 10 came after submission) ([`../baseline/`](../baseline/)), from the core baseline B\* to the placement experiment: method, every metric with its equation, quiet mode, all results tables and figures, the table of feasible settings and the latency–quality–energy balance |
| [`DuplexNVC_Survey.pdf`](DuplexNVC_Survey.pdf) | 71 | **Survey and proposed research direction** (ACM format), the latest version. Reviews 62 studies (2018–2026) on learned video codecs, the energy of video coding and content-aware coding, and proposes DuplexNVC |
| [`DuplexNVC_Final_Report.pdf`](DuplexNVC_Final_Report.pdf) | 39 | **Final report** (IEEE format), *DuplexNVC: Adapting Full-Duplex Neural Video to Content and Energy on Laptop SoCs with Drift-Aware, Peer-Agreed Placement*. The same study framed as a parallel program: the call decomposed into tasks, its task-dependency graph (the critical path is the slower network, so the speedup over taking turns on the Neural Engine is at most two), an analytic model of the frame time, the mapping of the networks and the controller to the Neural Engine, GPU and CPU, the three parallel task placement study, and the cost of each placement in energy and bits |
| [`DuplexNVC_Final_Slides.pptx`](DuplexNVC_Final_Slides.pptx) | 23 slides | **Final presentation slides** (PowerPoint). The demo slide plays the two before/after videos, someone joining the call and someone walking past, automatically and on a loop; the same videos are in [`../demo/before_after/results/`](../demo/before_after/results/). The slides use the IBM Plex Sans and Source Serif 4 fonts (free from Google Fonts); without them PowerPoint shows similar fonts in their place |

The parallel-design experiments behind the report are in [`../controller/`](../controller/): the runtime ([`R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/)), the runtime tests ([`runtime_tests/`](../controller/runtime_tests/)) and the three parallel task placement study ([`Three_parallel_task_placement_study/`](../controller/Three_parallel_task_placement_study/)); the placement experiment of the baseline is [`../baseline/09_placement_experiment/`](../baseline/09_placement_experiment/).

## How the baseline report maps to this repository

| Report section | Repository |
|---|---|
| Measurement program, analysis, reproducibility, scripts table | `baseline/common/`, `baseline/REPRODUCE.md` |
| Smoke tests (S1, S2) | `baseline/01_smoke_test_experiment/` |
| Check of Phase 1 (E3a) | `baseline/02_phase1_check_experiment/` |
| E1, E2, E3/E4, B\* | `baseline/03_timing_experiment/` |
| E5: correctness and drift | `baseline/04_correctness_experiment/` |
| E6: compression quality | `baseline/05_quality_experiment/` |
| E7: energy | `baseline/06_energy_experiment/` |
| X1: placement trace, processors alone | `baseline/07_processor_experiment/` |
| X2: new models and inputs | `baseline/08_model_conversion_experiment/` |
| X3: table of feasible settings, 720p question, latency–quality–energy balance | `baseline/09_placement_experiment/` |
