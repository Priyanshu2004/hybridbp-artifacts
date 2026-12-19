# v5 Build and Follow-up Validation Record

Date: 2026-12-18

## Original v5 package build checks

The original v5 build environment recorded the following checks. These are retained as historical records of the initial package build:

| Check | Result |
|---|---|
| Canonical Python regression | PASS — 26 checks total at original build time |
| Model/behavioural suite | PASS — 17/17 |
| Static source-contract suite | PASS — 4/4 at original build time |
| Raw CSV/data-integrity suite | PASS — 4/4 at original build time |
| Numerical audit | PASS — 22/22 |
| Python byte-compilation | PASS |
| Table generation | PASS — 44 lines, deterministic |
| Equal-storage arithmetic spot-check | PASS at E=64,128,256,512,1024 |

The original v5 build environment did not have Vivado/XSim, original compressed trace inputs, or IEEEtran. Therefore those checks were not run in that original package-build environment.

## Follow-up in the current project package audit

- Current canonical Python regression: **28/28** passed (17 model/behavioural, 6 static source-contract, 5 data-integrity).
- Numerical audit: **22/22** passed.
- Table generation and Python byte-compilation: passed. Table III boldface now uses exact integer event ratios.
- Added 13 workload branch traces and one startup-only supporting trace, with SHA-256/event-count manifest.
- Validated all 14 trace manifest entries.
- Completed all 13 cold-vs-warm workload runs; each cold run matched the committed delay-2 values for all four predictors within 0.02 percentage points. Merged data are in `results/warmup_comparison_verified.csv`.
- Ran the separate CoreMark equal-bit-budget sweep: 25 data rows generated. It is distinct from the manuscript's same-entry-count Table IV.
- Removed the unsupported historical “47 tests passed” statement from the manuscript because no authoritative final log supporting that count was available.

## Owner-run local validation

The project package owner reports the following Windows results on 2026-12-18:

- Vivado 2025.2 `sim\\run_xsim_regression.bat`: predictor-level and core-level tests both reported PASS.
- MiKTeX/pdfTeX: the Figure-1-fixed paper compiled twice, producing a four-page PDF. The latest Part 2 source is separately rebuilt in the packaging environment.

Raw XSim log files were not included in the supplied materials. The earlier PDF build included underfull-box warnings and a column-balance warning; Part 5 later moved the balance point and removed the column-balance warning. The final source was recompiled twice and visually inspected; see `VALIDATION_STATUS.md`.

## Figure 1 layout correction

- Updated the TikZ coordinates for the Index, Weights, Dot product, and BTB nodes to `(0.85,1.7)`, `(3.65,1.7)`, `(6.20,1.7)`, and `(8.25,1.7)`.
- Recompiled with pdfTeX; the output remained four pages.
- Rendered all four pages and visually confirmed on page 2 that the boxes no longer overlap and the arrows between them are visible.

## Still not run / external decisions

- Fresh Vivado synthesis/implementation/PPA rerun.
- Board-level test and measured power evaluation.
- Full regeneration of branch traces from benchmark sources/ELFs/QEMU instruction logs.
- Choice of reuse licence, co-author approval, and third-party data redistribution permissions remain author decisions.
