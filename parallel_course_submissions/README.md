# parallel_course_submissions/

The project's submissions for the parallel computing course, in their final versions.

| File | Pages | What it is |
|---|---|---|
| [`DuplexNVC_Survey.pdf`](DuplexNVC_Survey.pdf) | 71 | **Survey and proposed research direction** (ACM format), the latest version, the same file as [`../reports/DuplexNVC_Survey.pdf`](../reports/DuplexNVC_Survey.pdf). Reviews 62 studies (2018–2026) on learned video codecs, the energy of video coding and content-aware coding, and proposes DuplexNVC |
| [`DuplexNVC_Final_Report.pdf`](DuplexNVC_Final_Report.pdf) | 39 | **Final report** (IEEE format), *DuplexNVC: Adapting Full-Duplex Neural Video to Content and Energy on Laptop SoCs with Drift-Aware, Peer-Agreed Placement*. The same study framed as a parallel program: the call decomposed into tasks, its task-dependency graph (the critical path is the slower network, so the speedup over taking turns on the Neural Engine is at most two), an analytic model of the frame time, the mapping of the networks and the controller to the Neural Engine, GPU and CPU, the three parallel task placement study, and the cost of each placement in energy and bits |
| [`DuplexNVC_Final_Slides.pdf`](DuplexNVC_Final_Slides.pdf) | 23 | **Final presentation slides**, exported as PDF. The demo slide shows a still of each video; the videos are in [`../demo/before_after/results/`](../demo/before_after/results/) |

The parallel-design experiments behind the report are in [`../controller/`](../controller/): the runtime ([`R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/)), the runtime tests ([`runtime_tests/`](../controller/runtime_tests/)) and the three parallel task placement study ([`Three_parallel_task_placement_study/`](../controller/Three_parallel_task_placement_study/)); the placement experiment of the baseline is [`../baseline/09_placement_experiment/`](../baseline/09_placement_experiment/).
