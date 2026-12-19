"""Static source-contract checks (non-functional structural checks)."""
import inspect, re, sys
from pathlib import Path

RTL_DIR = Path(__file__).resolve().parent.parent / "rtl"

def test_static_redirect_priority_gate_present():
    core = (RTL_DIR / "riscv_7stage_clean.v").read_text(encoding="utf-8", errors="replace")
    assert re.search(r"btb_redirect_ok\s*=\s*[^;]*&\s*~id_redirect\s*;", core)

def test_static_committed_ghr_shift_not_snapshot_restore():
    bp = (RTL_DIR / "compactNovelBP_hybrid_clean.v").read_text(encoding="utf-8", errors="replace")
    code = re.sub(r"//[^\n]*", "", bp)
    assert not re.search(r"ghr\s*<=\s*\{\s*ghr_at_pred\[", code)
    assert re.search(r"ghr\s*<=\s*\{\s*ghr\[HISTORY_LEN-2:0\]\s*,\s*actual_taken\s*\}", code)

def test_static_pipeline_carries_pred_index_and_mode():
    core = (RTL_DIR / "riscv_7stage_clean.v").read_text(encoding="utf-8", errors="replace")
    for sig in ("if2_bp_index", "id_bp_index", "ex1_bp_index", "ex2_bp_index",
                "if2_mode", "id_mode", "ex1_mode", "ex2_mode"):
        assert sig in core

def test_static_predictor_uses_train_index_and_train_mode():
    bp = (RTL_DIR / "compactNovelBP_hybrid_clean.v").read_text(encoding="utf-8", errors="replace")
    assert re.search(r"wire\s+\[INDEX_BITS-1:0\]\s+tidx\s*=\s*train_index\s*;", bp)
    assert re.search(r"do_train_dynamic\s*=\s*train_mode\s*\?\s*do_train_speed\s*:\s*do_train_power\s*;", bp)

def test_static_core_runtime_tb_matches_rtl_hierarchy_and_registered_latency():
    tb = (RTL_DIR.parent / "sim" / "tb_core_runtime_mode.v").read_text(encoding="utf-8", errors="replace")
    assert re.search(r"\briscv_7stage\s*#\s*\(", tb)
    assert "riscv_7stage_clean #(" not in tb
    assert "dut.u_bp.train_mode" in tb and "dut.u_bp.train_index" in tb
    assert "dut.bp.train_mode" not in tb and "dut.bp.train_index" not in tb
    assert "@(negedge clk)" in tb
    assert "exp_pend" in tb and "next posedge" in tb
    assert "dut.u_bp.ghr" in tb and "dut.u_bp.wt[" in tb


def test_static_table_boldface_uses_exact_integer_event_counts():
    generator = (RTL_DIR.parent / "scripts" / "gen_tables.py").read_text(encoding="utf-8")
    assert "from fractions import Fraction" in generator
    assert 'Fraction(int(r["mispredictions"]), int(r["branches"]))' in generator
    assert "minimum = min(exact)" in generator

if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(inspect.getmembers(sys.modules[__name__], inspect.isfunction)) if n.startswith("test_")]
    for n, f in fns:
        f()
        print(f"PASS [static]: {n}")
    print(f"{len(fns)}/{len(fns)} static contract checks passed.")

