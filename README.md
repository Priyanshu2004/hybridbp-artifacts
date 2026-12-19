# HybridBP — Public Research Artifacts (release candidate)

**Artifact package version:** 5.3.6-public-candidate  
**Manuscript:** *HybridBP: Defect-Driven Evaluation of a Runtime-Selectable Perceptron Branch Predictor for Embedded RISC-V Cores*

This repository contains the RTL implementation, reference models, verification testbenches, analysis scripts, derived result tables, and historical implementation summaries supporting the HybridBP study. The reported equal-storage evaluation is a negative result: HybridBP does not outperform the simple counter-based baselines on the reported 13-workload aggregate.

## Contents

- `rtl/` — predictor/core RTL and reference baseline RTL.
- `sim/` — Vivado XSim directed testbenches and Windows launcher.
- `model/` — Python behavioral predictor model.
- `tests/` — canonical Python regression and source/data-integrity checks.
- `scripts/` — table generation, numerical audit, trace extraction/validation, and diagnostic scripts.
- `results/` — derived and raw CSVs used by the manuscript and audits.
- `ppa_reports/` — historical Vivado 2025.2 summary/status records; not a fresh PPA rerun.
- `data/traces/TRACE_MANIFEST.csv` — trace names, event counts, and SHA-256 values.
- `paper/` — generated LaTeX tables and supplementary distance plot. The manuscript PDF/source are distributed separately.
- `docs/` — artifact evidence index, trace provenance, validation status, and limitations.

## Trace-input availability

The compressed `*.trace.gz` inputs are intentionally **not included** in this public candidate because redistribution permissions have not yet been confirmed. The trace manifest is included for identification and integrity reference. As a result, `python scripts/validate_trace_manifest.py` and trace-replay commands requiring the compressed inputs cannot pass until the authorized trace files are supplied locally. The trace extraction helper is included, but the original benchmark build trees, ELFs, complete QEMU logs, and exact toolchain provenance are not bundled; end-to-end trace regeneration is not fully self-contained.

## Re-running available checks

Python 3.10+ is recommended. From the repository root:

```bash
python tests/run_canonical_regression.py
python scripts/number_audit.py
python scripts/gen_tables.py
python -m py_compile model/*.py scripts/*.py tests/*.py
```

The trace-manifest validator is provided but requires the 14 compressed trace inputs listed in `data/traces/TRACE_MANIFEST.csv`.

For RTL simulation, use Windows with Vivado 2025.2 and run from the repository root in Vivado Tcl Shell:

```bat
sim\run_xsim_regression.bat
```

The archived XSim PASS status is owner-run terminal evidence; raw `sim_out/*.log` files were not included in the source package. Historical PPA summaries are preserved in `ppa_reports/`; this release does not claim a fresh synthesis/place/route run.

## Rights and reuse

No software or data licence has been selected. Public visibility on GitHub does not grant a licence to reuse, modify, or redistribute these materials. All rights remain with the respective rights holders unless separate written permission or a licence is provided. The authors must agree on a licence and confirm permissions before this candidate is treated as an approved public release.

## Citation

See `CITATION.cff` for author metadata. Please cite the associated manuscript when using or discussing these artifacts.
