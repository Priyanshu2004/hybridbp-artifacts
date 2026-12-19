# Validation Status — HybridBP v5.3.6 (current release; older sections are historical)

**Audit date:** 2026-12-19

This file separates checks rerun in the project package environment from owner-run Windows/Vivado checks and historical evidence. A PASS applies only to the named check and input set.

## Re-run in the project package environment

| Check | Result | Notes |
|---|---:|---|
| `python tests/run_canonical_regression.py` | PASS — 29/29 | 18 behavioural/model, 6 static source-contract, 5 data-integrity checks |
| `python scripts/number_audit.py` | PASS — 22/22 | Recalculates reported metrics from preserved raw inputs and PPA summary |
| `python scripts/gen_tables.py` | PASS | Writes `paper/tables_generated.tex` (44 lines); Table III boldface uses exact integer misprediction/branch ratios |
| `python -m py_compile model/*.py scripts/*.py tests/*.py` | PASS | No syntax errors |
| Trace manifest validation | PASS — 14/14 | `scripts/validate_trace_manifest.py` checks compressed SHA-256 hashes, event counts, and event-line syntax for 13 workloads plus startup trace |
| Cold-vs-warm startup check | PASS — 13/13 workloads | Each workload run checked all four cold delay-2 predictor rates against the committed raw CSV within 0.02 percentage points; merged output is `results/warmup_comparison_verified.csv` |
| Supplemental equal-bit-budget CoreMark sweep | PASS — 25 data rows | Separate experiment; not manuscript Table IV |

The warm-up comparison replays the first 26,000 branch events without scoring, then measures the same application window used by the cold-start run. Approximate equal-weight means from the two-decimal per-workload output are:

| Predictor | Cold (%) | 26,000-event warm-up (%) |
|---|---:|---:|
| Bimodal | 10.89 | 10.88 |
| Gshare-12 | 8.43 | 8.33 |
| HybridBP-A | 14.36 | 14.44 |
| HybridBP-B | 14.57 | 14.59 |

The aggregate ordering is unchanged. Maximum absolute per-workload shifts in the rounded output are 0.06 pp (Bimodal), 1.04 pp (Gshare-12), 0.73 pp (HybridBP-A), and 0.40 pp (HybridBP-B). The CSV stores per-workload rates to two decimal places; these warm-up means and maxima are consequently reported at that precision.

## Owner-run local validation (Windows, 2026-12-18)

The project package owner ran `sim\\run_xsim_regression.bat` in Vivado 2025.2 and supplied terminal output showing:

- `PASS: tb_runtime_mode_directed`
- `PASS: tb_core_runtime_mode`

The raw `sim_out/*.log` files were not supplied for this packaging audit. The pass status is therefore recorded as owner-run terminal evidence, not independently replayed from archived simulator logs.

The owner supplied successful MiKTeX/pdfTeX compile output for the earlier Figure-1-fixed paper. The final source, including Parts 2–5 changes, was compiled twice with pdfTeX (TeX Live 2025). The output is four pages (249,927 bytes), with PDF title and author metadata set. All four pages were rendered and visually inspected. Figure 1 boxes and arrows are separated; Tables I–IV, Figure 2, and all references fit without visible clipping. The final log contains underfull-box warnings, one small 5.1-pt overfull-box warning, and an underfull-vbox warning. The earlier `\balance` placement warning was removed by moving the balance point to the start of the final-page material.

## Not freshly rerun / still historical

- Vivado 2025.2 synthesis, placement, routing, and power estimation were not rerun. `ppa_reports/` remains historical evidence.
- The release XDC matching the precheck hash is now included at `rtl/nexys_a7_hybridbp_release.xdc`. The exact Tcl driver for the specific 13-row PPA summary and its per-run detailed logs/reports/checkpoints remain unavailable. Older P6/P7 runs have configuration differences and are not substitutes; see `ppa_reports/README.md`.
- Trace regeneration from original benchmark sources, ELFs, complete QEMU logs, and exact toolchain/build records is not self-contained; only compressed branch-event inputs and the extractor helper are included.
- Board-level validation and measured power are not available; the manuscript discloses this.

## Integrity/provenance note

Historical raw CSVs and PPA summaries are preserved. The supplemental equal-bit-budget CoreMark sweep writes to a separate output and does not overwrite `results/raw/` or any manuscript input. Manuscript Table IV remains the same-entry-count sensitivity experiment; `scripts/sweep_equal_storage.py` is a distinct equal-bit-budget experiment. See `SWEEP_DEFINITIONS.md`.


## Local author handoff (2026-12-19)

The manuscript no longer includes an external access link or persistent identifier. It states that supporting materials are retained by the authors and are not included with the manuscript. No RTL, raw input data, or reported experimental values were changed during this packaging refresh.

## Review revision v5.2 — additional checks (2026-12-19)

| Check | Result | Notes |
|---|---:|---|
| Canonical Python regression | PASS — 29/29 | 18 model/behavioural, 6 static source-contract, 5 data-integrity checks; includes a direct-read/no-loopback model unit test |
| Numerical audit | PASS — 22/22 | Same preserved inputs; no reported result values were overwritten |
| Trace manifest validation | PASS — 14/14 | 13 workload traces plus startup trace |
| Loopback-bypass diagnostic | PASS — 7 rows | Predictor-model-only `aha-mont64` diagnostic; not RTL, XSim, or Vivado evidence |
| Python byte-compilation | PASS | `model/`, `scripts/`, and `tests/` |
| LaTeX source | Recompiled | Current letter layout and bibliography; final PDF is rendered and visually checked separately |

The direct-read variant is a deliberately limited behavioural experiment. It bypasses the Python model's loopback copy and counts storage at 1,480 bits; it does not establish an RTL implementation, cycle-level equivalence, timing, or area. The distance plot remains a reproducible supplementary project package artifact rather than part of the four-page letter. The final v5.2 PDF includes all 13 references on page 4.

The following were not rerun as part of v5.2: Vivado/XSim, synthesis/place/route, the historical PPA matrix, RV32 bare-metal end-to-end core replay, board-level power, and the complete source-to-trace capture pipeline. Owner-run XSim evidence from 2026-12-18 remains separately attributed as terminal output, not independently regenerated here.


The final v5.2 PDF was rebuilt after the four-page layout adjustment and reference correction. It contains four pages including all references; the separate distance plot is reproducible from the raw CSV and is not embedded in the letter. All four pages were rendered and visually inspected at 160 dpi with no clipping or overlap observed.


## v5.3 manuscript corrections (2026-12-19)

The title now names HybridBP and matches the user's selected wording. The abstract labels the two HybridBP mean rates as Modes A and B. The distance-test paragraph no longer makes the unsupported comparison that gshare-12 reaches farther when the plot is not in the main letter. Table II's executed-branch count has added spacing and a dagger footnote clarifying that it is an event-conservation diagnostic. The Discussion now states that a further undiscovered defect cannot be ruled out. The updated PDF remains four pages including all 13 references. project package visibility and permission clearance remain unresolved; no public distribution was made.


## v5.3.3 — confidential submission-package build (2026-12-19)

The manuscript availability statement now says that supporting materials are retained by the authors and are not included with the manuscript. No change was made to RTL, raw input data, or reported experimental values.

Re-run in the packaging environment: canonical Python regression PASS (29/29); numerical audit PASS (22/22); trace-manifest validation PASS (14/14); Python byte-compilation PASS; PDF build PASS (4 pages). Vivado/XSim, synthesis/place/route, and PPA were not rerun.

The complete project archive contains compressed branch-event trace inputs. The authors must confirm that applicable third-party benchmark/data terms permit redistribution to the journal's editorial team and reviewers before uploading the full archive. A separate no-raw-traces archive is provided as a fallback; it is not sufficient to replay the full trace evaluation without separately obtaining the trace inputs.

## v5.3.4 local author handoff refresh (2026-12-19)

The manuscript availability wording now states that supporting materials are retained by the authors and are not included with the paper. Host-specific links, identifiers, and upload instructions have been removed from the handoff package. No RTL, raw trace inputs, evaluation CSVs, or reported experimental values were changed.

Packaging checks rerun for this handoff: canonical Python regression 29/29, numerical audit 22/22, compressed trace manifest 14/14, Python byte-compilation, two-pass LaTeX build, and four-page PDF rendering/visual inspection. Vivado XSim was not rerun during this packaging refresh.


## v5.3.5 — reviewer-evidence submission package (2026-12-19)

The manuscript now states that a separate supplementary artifact package accompanies the submission. `docs/ARTIFACT_EVIDENCE_INDEX.md` maps the central claims to the RTL, XSim testbenches, raw CSV inputs, trace data, scripts, PPA summaries, and supplementary distance data. The package includes the compressed branch-event traces and manifest.

The unsupported oracle phase-boundary gain (6.6--14.5%) and 35-FF controller result were removed from the manuscript because corresponding raw outputs and scripts were not present in the archive. The constructed distance diagnostic remains and is backed by `results/raw/distance_verify.csv`, `paper/fig_distance.pdf`, and `scripts/plot_distance_figure.py`.

Re-run for v5.3.5: canonical Python regression, numerical audit, trace-manifest validation, Python byte-compilation, generated-table build, and two-pass LaTeX compilation. PDF: four pages; all four pages rendered and visually inspected. Vivado/XSim and PPA were not rerun.


## v5.3.6 — final reviewer-evidence package (2026-12-19)

- Restored an explicit supplementary artifact statement in the manuscript and included a claim-to-file index, rerun instructions, the RTL, both XSim testbenches, behavioral model, regression tests, scripts, raw result CSVs, trace manifest/inputs, historical PPA summaries, and supplementary distance data/plot.
- Fixed O-GEHL DOI [8] to `10.1145/1080695.1070003`; removed the disputed DOI from Ho et al. [12] while retaining its full proceedings citation because secondary metadata sources disagree and direct ACM DL confirmation was unavailable. See `docs/REFERENCE_AUDIT.md`.
- Canonical Python regression PASS (29/29); numerical audit PASS (22/22); trace-manifest validator PASS (14/14); Python byte-compilation PASS; generated tables (45 lines); two-pass LaTeX build PASS.
- Final PDF: 4 pages, 241,838 bytes. All four pages rendered and visually inspected. One 5.10-pt overfull hbox warning remains in the abstract area; no visible clipping was observed.
- Vivado/XSim and synthesis/place/route were not rerun. Historical PPA status remains as documented; no fresh PPA campaign is claimed.
