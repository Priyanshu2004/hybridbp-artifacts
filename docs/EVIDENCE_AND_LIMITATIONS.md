# Evidence and Limitations

This file separates evidence preserved in the project package from checks rerun during the packaging audit and owner-run local checks. Do not infer a fresh Vivado PPA run from the presence of historical reports.

## Evidence preserved in the project package

- Historical raw branch-result CSVs for CoreMark and twelve Embench-IoT workloads.
- Historical same-entry-count sensitivity results in `results/raw/sweep_mine.csv` (the input to manuscript Table IV).
- Historical Vivado 2025.2 post-route summary tables in `ppa_reports/`.
- Compressed branch-event traces in `data/traces/` (13 measured workloads plus startup-only input) with SHA-256 and event-count manifest.
- Python behavioural model, directed RTL testbenches, and v5 regression tests.
- Full 13-workload cold-vs-warm output in `results/warmup_comparison_verified.csv`.

## Re-run during the project package audit (2026-12-18)

- Canonical Python regression: **28/28** checks passed (17 model/behavioural, 6 static source-contract, 5 data-integrity).
- Numerical manuscript audit: **22/22** checks passed.
- LaTeX table generation: passed; 44 lines generated. Table III boldface now uses exact integer event ratios, not rounded display percentages.
- Python byte-compilation: passed.
- Trace manifest validation: **14/14** hashes and event counts matched.
- Full cold-vs-warm check: **13/13** workload runs completed. Each run reproduced the committed cold-start delay-2 values for all four predictors within 0.02 percentage points. The warm condition replays the first 26,000 branches as unscored warm-up before measuring the same application window.
- Separate equal-bit-budget CoreMark sweep: completed and produced 25 data rows at delay 2, first 100,000 measured branches after the 26,000-event startup skip. This is supplemental and is not manuscript Table IV.

The warm-up results preserve aggregate ordering. Approximate equal-weight means from the per-workload CSV rounded to two decimals are: Bimodal 10.88%, Gshare-12 8.33%, HybridBP-A 14.44%, and HybridBP-B 14.59%. Maximum individual cold-to-warm shifts are 0.06, 1.04, 0.73, and 0.40 percentage points, respectively. See `results/warmup_comparison_verified.csv`.

## Owner-run local checks (Windows, 2026-12-18)

The project package owner supplied Vivado 2025.2 terminal output showing both `tb_runtime_mode_directed` and `tb_core_runtime_mode` passing through `sim\\run_xsim_regression.bat`. Raw `sim_out/` logs were not supplied for independent inspection.

The owner supplied successful MiKTeX/pdfTeX compilation output for the earlier Figure-1-fixed manuscript. The packaging environment compiles the updated source again after editorial changes and inspects the resulting PDF; see `VALIDATION_STATUS.md` and the top-level release audit.

## Not completed / not rerun

- No fresh Vivado PPA synthesis/implementation run was performed during this audit. `ppa_reports/` remains historical evidence.
- No board-level validation or measured power evaluation is included.
- The compressed traces are branch-only events. Original benchmark source trees, compiled ELFs, full QEMU instruction logs, toolchain versions/hashes, and a complete source-to-trace regeneration chain are not all present.
- The matching release XDC is included at `rtl/nexys_a7_hybridbp_release.xdc` and matches the recorded precheck hash. The exact Tcl driver for the specific 13-row summary and its per-run detailed logs/reports/checkpoints are still not included; older P6/P7 run artefacts have configuration differences and are not substitutes. See `ppa_reports/README.md`.
- Raw owner-run XSim logs are not included; only the supplied pass-marker terminal output is recorded.

## Equal-storage accounting

For the packaged HybridBP configuration, predictor-state budget is `41*E + 8` bits. Gshare-12 capacity at equal total state is `(41*E + 8 - 12)/2 = (41*E - 4)/2` two-bit counters. Do not use `(41*E - 12)/2`.

## Important interpretation

Python/static validation is not HDL simulation. Owner-run XSim output is reported separately above. Historical CSVs and PPA summaries have not been relabelled as freshly rerun results. Table III is the fixed 2,632-bit comparison; Table IV is a same-entry-count sensitivity experiment; the `sweep_equal_storage.py` script runs a distinct equal-bit-budget sweep. See `SWEEP_DEFINITIONS.md`.
