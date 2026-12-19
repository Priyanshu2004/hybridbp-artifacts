"""Canonical behavioural and unit tests for HybridBPModel (Part 2)."""
import inspect
import sys

try:
    from model.hybridbp_model import HybridBPModel, PredictorConfig, TrainingInputs
except ImportError:
    from hybridbp_model import HybridBPModel, PredictorConfig, TrainingInputs


def test_two_bit_weights_are_ternary():
    m = HybridBPModel(PredictorConfig())
    assert m.w_max == 1
    x = 0
    for _ in range(10): x = m._sat_inc(x)
    assert x == 1
    for _ in range(10): x = m._sat_dec(x)
    assert x == -1


def test_lb_is_registered_copy_of_old_weight_row():
    m = HybridBPModel(PredictorConfig())
    tidx = m.index(0x100, 0, 4)
    m.wt[tidx][0] = 0
    r = m.cycle(0x100, 0, TrainingInputs(0x100, 0, 0, 1, 0, train_index=tidx, train_mode=0))
    assert r.prediction.pidx == tidx
    assert r.copied_loopback_row[0] == 0
    assert m.wt[tidx][0] == 1
    assert m.lb[tidx][0] == 0


def test_committed_only_ghr_shifts_from_current_ghr_on_mispredict():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b00010010
    snap = 0b10101010
    idx = m.index(0x1C, snap, 4)
    m.cycle(0x100, 0, TrainingInputs(0x1C, snap, 0, 1, 1, train_index=idx, train_mode=0))
    assert m.ghr == (((0b00010010 << 1) | 1) & 0xFF)


def test_correct_resolution_shifts_current_committed_ghr():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b00010010
    idx = m.index(0x1C, 0xFF, 4)
    m.cycle(0x100, 0, TrainingInputs(0x1C, 0xFF, 0, 0, 0, train_index=idx, train_mode=0))
    assert m.ghr == ((0b00010010 << 1) & 0xFF)


def test_storage_budget_math():
    m = HybridBPModel(PredictorConfig())
    assert m.storage_bits == 2632
    assert 1316 * 2 == 2632
    assert 1312 * 2 + 8 == 2632


def test_loopback_bypass_uses_weight_table_and_reduces_budget():
    cfg = PredictorConfig()
    m = HybridBPModel(cfg, strict_runtime_metadata=True, use_loopback_copy=False)
    idx = m.index(0x100, 0, 4)
    m.wt[idx][0] = 1
    assert m.lb == []
    assert m.storage_bits == 1480
    p = m.predict(0x100, 0)
    assert p.dot == 1
    r = m.cycle(0x100, 0, train_en=False)
    assert r.prediction.dot == 1
    assert m.lb == []


def test_registered_confidence_output_uses_preedge_prediction_state():
    m = HybridBPModel(PredictorConfig())
    pidx = m.index(0x100, 0, 4)
    m.cold[pidx] = False
    first = m.cycle(0x100, 0, train_en=False)
    assert first.confidence == 0 and m.confidence == 1
    second = m.cycle(0x100, 0, train_en=False)
    assert second.confidence == 1


def test_registered_ghr_output_lags_internal_ghr_by_one_edge():
    m = HybridBPModel(PredictorConfig())
    m.ghr = 0b10100101
    assert m.ghr_out == 0
    first = m.cycle(0x100, 0, train_en=False)
    assert first.ghr_out == 0 and m.ghr_out == 0b10100101
    second = m.cycle(0x104, 0, train_en=False)
    assert second.ghr_out == 0b10100101


def test_strict_runtime_metadata_fails_closed_when_missing():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    for bad_ti in (
        TrainingInputs(0x24, 0b10110110, 0, 1, 0),
        TrainingInputs(0x24, 0b10110110, 0, 1, 0, train_index=15, train_mode=None),
        TrainingInputs(0x24, 0b10110110, 0, 1, 0, train_index=None, train_mode=0),
    ):
        raised = False
        try:
            m.cycle(0x0, mode=1, training=bad_ti)
        except ValueError:
            raised = True
        assert raised


def test_directed_1_mode_a_predict_and_resolve_in_mode_a():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p = m.predict(0x24, mode=0)
    assert p.pidx == 15 and p.mode == 0
    r = m.cycle(0x28, mode=0, training=TrainingInputs.from_prediction(p, actual_taken=1))
    assert r.tidx == 15 and r.do_train is True and m.wt[15][0] == 1


def test_directed_2_mode_b_predict_and_resolve_in_mode_b():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p = m.predict(0x24, mode=1)
    assert p.pidx == 61 and p.mode == 1
    r = m.cycle(0x28, mode=1, training=TrainingInputs.from_prediction(p, actual_taken=1))
    assert r.tidx == 61 and r.do_train is True and m.wt[61][0] == 1


def test_directed_3_predict_mode_a_switch_to_mode_b_before_ex2():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p = m.predict(0x24, mode=0)
    assert p.pidx == 15
    m.cold[15] = False
    ti = TrainingInputs(0x24, p.ghr, dot_at_pred=5, actual_taken=1, was_mispredict=0,
                        train_index=p.pidx, train_mode=p.mode)
    r = m.cycle(0x40, mode=1, training=ti)
    assert r.tidx == 15 and r.do_train is False
    assert m.wt[15][0] == 0 and m.wt[61][0] == 0


def test_directed_4_predict_mode_b_switch_to_mode_a_before_ex2():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p = m.predict(0x24, mode=1)
    assert p.pidx == 61
    m.cold[61] = False
    ti = TrainingInputs(0x24, p.ghr, dot_at_pred=5, actual_taken=1, was_mispredict=0,
                        train_index=p.pidx, train_mode=p.mode)
    r = m.cycle(0x40, mode=0, training=ti)
    assert r.tidx == 61 and r.do_train is True
    assert m.wt[61][0] == 1 and m.wt[15][0] == 0


def test_directed_5_two_inflight_branches_different_modes():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p1 = m.predict(0x24, mode=0)
    m.cycle(0x24, mode=0, train_en=False)
    p2 = m.predict(0x24, mode=1)
    m.cycle(0x24, mode=1, train_en=False)
    assert (p1.pidx, p2.pidx) == (15, 61)
    r1 = m.cycle(0x30, mode=1, training=TrainingInputs.from_prediction(p1, actual_taken=1))
    assert r1.tidx == 15 and m.wt[15][0] == 1 and m.wt[61][0] == 0
    r2 = m.cycle(0x34, mode=0, training=TrainingInputs.from_prediction(p2, actual_taken=0))
    assert r2.tidx == 61 and m.wt[61][0] == -1 and m.wt[15][0] == 1


def test_directed_6_misprediction_recovery_during_mode_switch():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b01010101
    p_old = m.predict(0x24, mode=0)
    p_mid = m.predict(0x28, mode=1)
    m.cycle(0x2C, mode=1, training=TrainingInputs.from_prediction(p_old, actual_taken=1))
    assert m.ghr == (((0b01010101 << 1) | 1) & 0xFF)
    ti_mid = TrainingInputs.from_prediction(p_mid, actual_taken=0)
    assert ti_mid.was_mispredict == 1
    r = m.cycle(0x30, mode=0, training=ti_mid)
    assert r.tidx == p_mid.pidx and m.conf[p_mid.pidx] == 0
    assert m.ghr == (((((0b01010101 << 1) | 1) << 1) | 0) & 0xFF)


def test_directed_7_mode_change_trains_saved_table_entry_only():
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    m.ghr = 0b10110110
    p = m.predict(0x24, mode=0)
    assert p.pidx == 15
    before_61 = list(m.wt[61])
    r = m.cycle(0x80, mode=1, training=TrainingInputs.from_prediction(p, actual_taken=0))
    assert r.tidx == 15 and m.wt[15][0] == -1 and m.wt[61] == before_61


def test_directed_8_fixed_mode_matches_established_baseline():
    seq = [(0x1C, 1), (0x24, 1), (0x1C, 0), (0x24, 1), (0x30, 0), (0x1C, 1), (0x24, 0)]
    for mode in (0, 1):
        m_legacy = HybridBPModel(PredictorConfig(), strict_runtime_metadata=False)
        m_strict = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
        for pc, taken in seq:
            p_l = m_legacy.predict(pc, mode)
            p_s = m_strict.predict(pc, mode)
            assert p_l == p_s
            m_legacy.cycle(pc, mode, TrainingInputs(pc, p_l.ghr, p_l.dot, taken, int(p_l.taken != bool(taken))))
            m_strict.cycle(pc, mode, TrainingInputs.from_prediction(p_s, taken))
        assert m_legacy.ghr == m_strict.ghr
        assert m_legacy.wt == m_strict.wt
        assert m_legacy.lb == m_strict.lb
        assert m_legacy.conf == m_strict.conf
        assert m_legacy.mispredictions == m_strict.mispredictions


def test_invariant_committed_ghr_equals_resolved_outcome_sequence():
    m = HybridBPModel(PredictorConfig(history_len=8), strict_runtime_metadata=True)
    outcomes = [1, 0, 1, 1, 0, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1]
    modes    = [0, 1, 1, 0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0]
    expected_history = 0
    for step, (out, live_mode) in enumerate(zip(outcomes, modes)):
        pc = 0x20 + ((step % 4) << 2)
        pred = m.predict(pc, mode=live_mode)
        stale_ghr = (pred.ghr ^ 0xFF) if (step % 2 == 1) else pred.ghr
        ti = TrainingInputs(
            train_pc=pc, ghr_at_pred=stale_ghr, dot_at_pred=pred.dot,
            actual_taken=out, was_mispredict=int(pred.taken != bool(out)),
            train_index=pred.pidx, train_mode=pred.mode,
        )
        m.cycle(pc + 4, mode=1 - live_mode, training=ti)
        expected_history = ((expected_history << 1) | out) & 0xFF
        assert m.ghr == expected_history


if __name__ == "__main__":
    fns = [
        (name, fn)
        for name, fn in sorted(inspect.getmembers(sys.modules[__name__], inspect.isfunction))
        if name.startswith("test_")
    ]
    for name, fn in fns:
        fn()
        print(f"PASS: {name}")
    print(f"\n{len(fns)}/{len(fns)} tests passed.")
