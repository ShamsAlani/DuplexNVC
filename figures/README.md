# figures/

The main figures of DuplexNVC in one place, with the folder that holds the data behind each. Most come from the final reports ([parallel computing course](../parallel_course_submissions/DuplexNVC_Final_Report.pdf), [video coding course](../video_course_submissions/DuplexNVC_Final_Report.pdf)). Two charts from the final slides were redrawn from the repository's own result tables, and two pictures are frames of the demo videos. The main [README](../README.md) uses most of them. Every experiment folder also keeps its own figures in `results/`.

"Report Fig." means the figure number in the parallel computing course's final report.

## How a call runs on one chip

| Figure | What it shows | Source | Data / details |
|---|---|---|---|
| [`fig_chip_in_a_call.png`](fig_chip_in_a_call.png) | An Apple Silicon chip as used in a two-way call: CPU, Neural Engine (NE), GPU and media engine around one unified memory. A network moved from the NE to the GPU needs no copy, but it competes for bandwidth | Report Fig. 1 | [Platform](../README.md#platform) |
| [`fig_call_as_task_graph.png`](fig_call_as_task_graph.png) | One laptop's call as a task graph. The send and receive pipelines share no data. In each direction, frame *t*'s reconstruction is the reference of frame *t*+1, so the two networks are the only chains | Report Fig. 2 | [`controller/R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/) |
| [`fig_task_dependency_two_frames.png`](fig_task_dependency_two_frames.png) | Two frames of a call as R0 runs them: send tasks S1–S6, receive tasks R1–R5 and controller tasks C1–C7, with the reference chains, the shared data the controller reads, and the switch at the next key frame | Report Fig. 3 | [`controller/R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/) |
| [`fig_research_method.png`](fig_research_method.png) | The research method: baseline → research questions and hypotheses → controlled modifications → quantitative experiments → analysis, followed whatever the outcome | Report Fig. 9 | [Summary](../README.md#summary) |

## The baseline

| Figure | What it shows | Source | Data / details |
|---|---|---|---|
| [`fig_energy_per_setting.png`](fig_energy_per_setting.png) | Energy per frame pair of every setting on the M4 Pro (paced calls, `powermetrics`, log scale). Purple: both networks on the NE (the first three with the half-period decoder offset). Green: encoder on the GPU. Moving the encoder to the GPU multiplies the energy by 2.8–4.0 | Report Fig. 4 | [`baseline/09_placement_experiment/`](../baseline/09_placement_experiment/), [`controller/Three_parallel_task_placement_study/`](../controller/Three_parallel_task_placement_study/) |
| [`fig_baseline_quality_vs_bitrate.png`](fig_baseline_quality_vs_bitrate.png) | B\* at QP 40, 32, 24 and 16 (20 VCD clips): coded at 360p, displayed at 1080p, and faces at 1080p. The gap between the coded and the displayed curve is the cost of upscaling to the screen | Report Fig. 5 | [`baseline/05_quality_experiment/`](../baseline/05_quality_experiment/) |
| [`fig_baseline_drift_off_NE.png`](fig_baseline_drift_off_NE.png) | One B\* stream encoded on the NE and decoded on the GPU or the CPU (1,802 frames). Both decodes are correct, but their difference from the NE decode grows along the prediction chain until the next I-frame | Report Fig. 6 | [`baseline/04_correctness_experiment/`](../baseline/04_correctness_experiment/) |
| [`fig_speedup_predicted_vs_measured.png`](fig_speedup_predicted_vs_measured.png) | The speedup over taking turns on the NE, predicted from the network times alone by the report's Eqs. (1) and (2), against the speedup measured in experiment 09. Placements on two different processors lie on the diagonal or just below it. Placements on one unit lie above it, because that unit overlaps its two networks slightly | Report Fig. 10 | [`baseline/09_placement_experiment/`](../baseline/09_placement_experiment/) |

## The changes tested, by hypothesis

| Figure | What it shows | Source | Data / details |
|---|---|---|---|
| [`fig_D6_NE_schedule.png`](fig_D6_NE_schedule.png) | H1. The p99 time per frame of the slower direction under five NE schedules (paced 30 fps, 3 runs each). Starting the decoder half a frame period after the encoder (green) gives the lowest p99 on every setting, with no late frames | Final slides (H1), redrawn from `results/summary.csv` | [`controller/runtime_tests/D6_NE_scheduling_test/`](../controller/runtime_tests/D6_NE_scheduling_test/) |
| [`fig_drift_cost_mismatched_pairs.png`](fig_drift_cost_mismatched_pairs.png) | H2. Extra bits when a full MLVC stream encoded on the NE is decoded on the GPU or the CPU, against NE → NE (BD-rate, coded PSNR-Y, 20 VCD clips) | Final slides (experiment 11), redrawn from the table in experiment 11's README | [`baseline/11_correctness_drift_experiment/`](../baseline/11_correctness_drift_experiment/) |
| [`fig_A2_drift_bounds.png`](fig_A2_drift_bounds.png) | H2. A2: LTR recovery every 32 frames lifts the worst frame about as high as an I-frame every 32 frames does, for about a quarter of the bits on MLVC-S and about 70 % on full MLVC | Report Fig. 11 | [`algorithm_enhancements/A2_drift_bounds/`](../algorithm_enhancements/A2_drift_bounds/) |
| [`fig_D9a_drift_aware_placement.png`](fig_D9a_drift_aware_placement.png) | H2. D9a: for each setting, the cheapest 30 fps placement and, where it drifts, the cheapest drift-free alternative, when the peer decodes on the NE (a) or on the GPU (b) | Report Fig. 12 | [`controller/D9a_drift_aware_placement_analysis/`](../controller/D9a_drift_aware_placement_analysis/) |
| [`../lab_gpu_runs/04_mac_tests_of_second_finetune/results/drift_along_chain.png`](../lab_gpu_runs/04_mac_tests_of_second_finetune/results/drift_along_chain.png) | H2. Drift between NE and GPU decodes along the I-frame period for the fine-tuned models: bounded memory (B1) keeps the network stable but drifts no less | Report Fig. 13 (kept in its own folder) | [`lab_gpu_runs/`](../lab_gpu_runs/) |
| [`fig_NE_time_per_chip.png`](fig_NE_time_per_chip.png) | H4. The time of one network on the NE (mean of encoder and decoder) on each chip. The M4 Pro and the M4 Max are equal at every setting, although the M4 Max has twice the bandwidth. The M3 Pro numbers are from the MLVC paper, and the M1 ran B\* | Report Fig. 14 | [`crosschip/`](../crosschip/) |
| [`fig_contention_three_chips.png`](fig_contention_three_chips.png) | H4. (a) A competing memory load slows the encoder by about 4 % on the M4 Pro and the M4 Max, and by 19 % on the M1. (b) The same load makes a paced B\* call faster, because it keeps the clocks up between frames | Report Fig. 7 | [`baseline/12_contention_experiment/`](../baseline/12_contention_experiment/), [`crosschip/`](../crosschip/) |
| [`fig_rate_distortion_energy_seven_settings.png`](fig_rate_distortion_energy_seven_settings.png) | H5. Rate–distortion at the displayed size (1080p) of all seven settings: (a) display PSNR-Y, (b) face PSNR-Y, (c) face LPIPS. The legend gives each setting's energy per frame pair and frame rate. Solid lines reach 30 fps and dashed lines do not | Report Fig. 15 | [`baseline/10_quality_per_setting_experiment/`](../baseline/10_quality_per_setting_experiment/), [`controller/RDE_rate_distortion_energy_analysis/`](../controller/RDE_rate_distortion_energy_analysis/) |
| [`fig_controller_decision.png`](fig_controller_decision.png) | H5. How the DuplexNVC controller decides: peer agreement once per call, then every 10 frames it reads the faces, applies the seat rule, the energy cap, the content need and the timing guard, and applies the setting at an I-frame | Report Fig. 8 | [`controller/`](../controller/), [`controller/R0_DuplexNVC_runtime/`](../controller/R0_DuplexNVC_runtime/) |

## Demo

| Figure | What it shows | Source |
|---|---|---|
| [`demo_someone_joins.jpg`](demo_someone_joins.jpg) | A frame of [`demo/DuplexNVC_demo_someone_joins.mp4`](../demo/DuplexNVC_demo_someone_joins.mp4): the baseline B\* (left) against DuplexNVC (right) after a second person has joined; the controller counts 2 participants | Frame at 7.5 s of the demo video |
| [`demo_someone_walks_past.jpg`](demo_someone_walks_past.jpg) | A frame of [`demo/DuplexNVC_demo_someone_walks_past.mp4`](../demo/DuplexNVC_demo_someone_walks_past.mp4): someone walks past behind the speaker, and the controller still counts 1 participant | Frame at 4.8 s of the demo video |
