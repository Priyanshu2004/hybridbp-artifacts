# Historical PPA evidence and reproducibility boundary

The files `ppa_summary.csv`, `ppa_summary.md`, `run_status.txt`, and `rtl_precheck.txt` preserve the reported Vivado 2025.2 implementation matrix used by the manuscript.

## What is preserved

- A 13-row summary: 12 matched-placement-directive runs for Fixed A, Fixed B, and Runtime under BTB policy 0 (four placement directives each), plus one Runtime / BTB policy 3 Explore comparison.
- A compact run-status record showing successful process exit codes for the 13 named runs.
- RTL precheck hashes for `riscv_7stage_clean.v`, `compactNovelBP_hybrid_clean.v`, and `hybridbp_release_top.v`; these match the current project package sources.
- The release constraints file `rtl/nexys_a7_hybridbp_release.xdc`. Its SHA-256 begins `31af46ee69b79812`, matching the constraint hash recorded in `rtl_precheck.txt`.

## What is not preserved for this exact 13-run matrix

- The exact Tcl driver / shell command used to launch all 13 summary rows.
- The individual routed timing, utilization, DRC, power, and route logs for those exact 13 runs.
- Per-run routed checkpoints and netlists.

Older Vivado logs and reports exist in a separate historical P6/P7 audit archive, but their configurations are not identical to this summary matrix (including BTB-policy and run-flow differences). They are intentionally not substituted for evidence for the 13 rows in `ppa_summary.csv`.

Therefore, treat the table as a preserved historical Vivado 2025.2 result summary with matched RTL/XDC hashes and recorded run statuses, **not as a fully clean-clone-reproducible PPA campaign**. A complete reproduction requires the original run driver and per-run generated reports/checkpoints, or a new clean rerun using a documented Tcl flow.

## Interpretation safeguards

- The four placement directives are implementation strategies, not independent random seeds.
- The Runtime / policy 3 row is a separate exploratory configuration and fails the 10 ns setup target (WNS = -0.141 ns); do not include it in the Runtime policy 0 four-directive summary.
- Vectorless power values are not used to claim power superiority; no activity file was supplied for these reports.
- The manuscript's hardware comparison uses whole-design LUT/FF counts and reports timing closure separately from directive-dependent WNS variation.
