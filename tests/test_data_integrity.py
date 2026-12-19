"""Data & architectural-evidence integrity checks (standalone, self-contained)."""
import csv, inspect, sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
PPA = ROOT / "ppa_reports"

def test_data_redirect_ablation_75_to_97_and_1009_to_1010():
    with open(RAW / "task11_ablation.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    off = [r for r in rows if r["variant"] == "baseline" and r["redirect_gate"] == "0" and r["mode"] == "1"][0]
    on  = [r for r in rows if r["variant"] == "baseline" and r["redirect_gate"] == "1" and r["mode"] == "1"][0]
    assert (off["branches"], off["mispredictions"]) == ("1009", "75")
    assert (on["branches"], on["mispredictions"]) == ("1010", "97")

def test_data_ghr_fix_97_to_20_and_arch_state_verified():
    with open(RAW / "task12_rtl_curghr_restore.csv", newline="") as f:
        t12 = {r["run"]: r for r in csv.DictReader(f)}
    assert t12["B_p0"]["p6_snapshot_restore_mispred"] == "97"
    assert t12["B_p0"]["cur_ghr_restore_mispred"] == "20"
    with open(RAW / "task12_arch_verified_2x3.csv", newline="") as f:
        arch_rows = list(csv.DictReader(f))
    assert len(arch_rows) == 12
    for r in arch_rows:
        assert r["branches"] == "1010" and r["retired"] == "2285"

def test_data_multibranch_96_runs_all_match_iss():
    with open(RAW / "results_raw.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 96
    assert all(r["arch_ok"] == "1" for r in rows)

def test_data_ppa_symmetric_3x4_matrix_present():
    with open(PPA / "ppa_summary.csv", newline="") as f:
        ppa = {r["folder"]: r for r in csv.DictReader(f)}
    for fld in (
        "fixed_A", "fixed_A__ExtraTimingOpt", "fixed_A__WLDrivenBlockPlacement", "fixed_A__ExtraNetDelay_high",
        "fixed_B", "fixed_B__ExtraTimingOpt", "fixed_B__WLDrivenBlockPlacement", "fixed_B__ExtraNetDelay_high",
        "runtime_pol0", "runtime_pol0__ExtraTimingOpt", "runtime_pol0__WLDrivenBlockPlacement", "runtime_pol0__ExtraNetDelay_high",
    ):
        assert fld in ppa


def test_data_exact_count_rankings_and_practical_ties():
    with open(RAW / "results_real_traces.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    workloads = ["coremark"] + [f"embench_{b}" for b in (
        "aha-mont64", "crc32", "edn", "huffbench", "matmult-int", "md5sum",
        "nsichneu", "picojpeg", "qrduino", "slre", "statemate", "ud")]
    predictors = ("bimodal", "gshare12", "HybridBP-A (fixed RTL)", "HybridBP-B (fixed RTL)")

    def rate(workload, predictor):
        found = [r for r in rows if r["trace"] == workload and r["predictor"] == predictor and r["delay"] == "2"]
        assert len(found) == 1
        r = found[0]
        return Fraction(int(r["mispredictions"]), int(r["branches"]))

    minima = {p: 0 for p in predictors}
    wins = ties = losses = a_lower = b_lower = mode_ties = 0
    threshold = Fraction(5, 100)  # 0.05 percentage points, after multiplying rates by 100.
    for workload in workloads:
        values = {p: rate(workload, p) for p in predictors}
        best = min(values.values())
        for predictor, value in values.items():
            if value == best:
                minima[predictor] += 1
        best_hybrid = min(values["HybridBP-A (fixed RTL)"], values["HybridBP-B (fixed RTL)"])
        delta_hb = 100 * (best_hybrid - values["bimodal"])
        if delta_hb < -threshold:
            wins += 1
        elif abs(delta_hb) <= threshold:
            ties += 1
        else:
            losses += 1
        delta_modes = 100 * (values["HybridBP-A (fixed RTL)"] - values["HybridBP-B (fixed RTL)"])
        if delta_modes < -threshold:
            a_lower += 1
        elif delta_modes > threshold:
            b_lower += 1
        else:
            mode_ties += 1

    assert minima == {"bimodal": 5, "gshare12": 6, "HybridBP-A (fixed RTL)": 1, "HybridBP-B (fixed RTL)": 1}
    assert (wins, ties, losses) == (2, 2, 9)
    assert (a_lower, b_lower, mode_ties) == (6, 5, 2)

if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(inspect.getmembers(sys.modules[__name__], inspect.isfunction)) if n.startswith("test_")]
    for n, f in fns:
        f()
        print(f"PASS [data]: {n}")
    print(f"{len(fns)}/{len(fns)} data integrity checks passed.")
