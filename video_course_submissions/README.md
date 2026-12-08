# video_course_submissions/

The project's submissions for the video coding course, in their final versions.

| File | Pages | What it is |
|---|---|---|
| [`DuplexNVC_Survey.pdf`](DuplexNVC_Survey.pdf) | 71 | **Survey and proposed research direction** (ACM format), the latest version. Reviews 62 studies (2018–2026) on learned video codecs, the energy of video coding and content-aware coding, and proposes DuplexNVC |
| [`DuplexNVC_Presentation_1.pptx`](DuplexNVC_Presentation_1.pptx) | 42 slides | **Presentation 1**, the survey presentation (PowerPoint): the survey's 18 core studies and the proposed research direction |
| [`DuplexNVC_Final_Report.pdf`](DuplexNVC_Final_Report.pdf) | 26 | **Final report** (IEEE format), *DuplexNVC: Adapting Full-Duplex Neural Video to Content and Energy on Laptop SoCs with Drift-Aware, Peer-Agreed Placement*. The first full-duplex study of MLVC: released MLVC reproduced as a two-way call on Apple Silicon laptops (the Neural Engine, GPU and CPU, seven model and resolution settings, three chips) as the baseline, five hypotheses drawn from it, one controlled change at a time, and the DuplexNVC controller measured end to end against the baseline |
| [`DuplexNVC_Final_Slides.pptx`](DuplexNVC_Final_Slides.pptx) | 33 slides | **Final presentation slides** (PowerPoint). The demo slide plays the two before/after videos, someone joining the call and someone walking past, automatically and on a loop; the same videos are in [`../demo/before_after/results/`](../demo/before_after/results/). The slides use the IBM Plex Sans and Source Serif 4 fonts (free from Google Fonts); without them PowerPoint shows similar fonts in their place |

The experiments behind the report are in this repository: the baseline in [`../baseline/`](../baseline/), the algorithm enhancements in [`../algorithm_enhancements/`](../algorithm_enhancements/), the network fine-tuning in [`../lab_gpu_runs/`](../lab_gpu_runs/), the controller and the runtime in [`../controller/`](../controller/), the cross-chip study in [`../crosschip/`](../crosschip/) and the real calls in [`../E2_real_call_test/`](../E2_real_call_test/).
