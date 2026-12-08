# _superseded/: stopped attempts (not used)

These runs were stopped and then restarted from scratch under the correct conditions. They are kept for transparency only. **No result in the report uses them.**

| Folder | What happened |
|---|---|
| `e3a_aborted/` | First attempt of the Phase 1 check (experiment 02). It started with Wi-Fi on and before the screen brightness was fixed, so it was stopped after the first runs. The complete run is in [`02_phase1_check_experiment/raw_data/e3a/`](../../../02_phase1_check_experiment/raw_data/e3a/) |
| `bl_energy_old_223915/` | First energy attempt. The script hung after run 1: `wait` also waited on the sudo keep-alive loop (fixed with `wait $!`). It was stopped and rerun; the complete energy run is in [`06_energy_experiment/raw_data/bl_energy/`](../../../06_energy_experiment/raw_data/bl_energy/) |
