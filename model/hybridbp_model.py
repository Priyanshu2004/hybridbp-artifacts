"""Bit-exact behavioral model of the HybridBP predictor state machine.

The cycle() interface mirrors the predictor module's per-clock inputs. A cycle
performs prediction from the registered loopback copy, copies wt[pidx] into
lb[pidx] using pre-edge state, and then applies the optional training inputs
using prediction-time train_index, train_mode, and GHR (falling back to
current mode / recomputed index only when omitted). This is intended for comparison
against a per-cycle CSV emitted by sim/tb_cycle_trace.v.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional


def u32(value: int) -> int:
    return value & 0xFFFFFFFF


def s32(value: int) -> int:
    value &= 0xFFFFFFFF
    return value - (1 << 32) if value & 0x80000000 else value


def sign_extend(value: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (value & (sign - 1)) - (value & sign)


@dataclass(frozen=True)
class PredictorConfig:
    history_len: int = 8
    hist_len_pow: int = 4
    num_entries: int = 64
    index_bits: int = 6
    weight_bits: int = 2
    theta_scale_percent: int = 100

    def validate(self) -> None:
        if self.history_len < 2:
            raise ValueError("history_len must be >= 2 (RTL shift uses HISTORY_LEN-2:0)")
        if not 1 <= self.hist_len_pow <= self.history_len:
            raise ValueError("hist_len_pow must be in [1, history_len]")
        if self.num_entries != (1 << self.index_bits):
            raise ValueError("num_entries must equal 2**index_bits")
        if self.weight_bits < 2:
            raise ValueError("weight_bits must be >= 2")
        if not 0 <= self.theta_scale_percent <= 200:
            raise ValueError("theta_scale_percent must be in [0,200]")


@dataclass(frozen=True)
class Prediction:
    pc: int
    mode: int
    pidx: int
    dot: int
    taken: bool
    ghr: int


@dataclass(frozen=True)
class TrainingInputs:
    train_pc: int
    ghr_at_pred: int
    dot_at_pred: int
    actual_taken: int
    was_mispredict: int
    train_index: Optional[int] = None
    train_mode: Optional[int] = None

    @classmethod
    def from_prediction(cls, pred: Prediction, actual_taken: int) -> "TrainingInputs":
        outcome = int(bool(actual_taken))
        return cls(
            train_pc=pred.pc,
            ghr_at_pred=pred.ghr,
            dot_at_pred=pred.dot,
            actual_taken=outcome,
            was_mispredict=int(pred.taken != bool(outcome)),
            train_index=pred.pidx,
            train_mode=pred.mode,
        )


@dataclass(frozen=True)
class CycleResult:
    prediction: Prediction
    tidx: int
    do_train: bool
    theta_base: int
    adaptive_theta: int
    copied_loopback_row: tuple[int, ...]
    confidence: int
    ghr_out: int


class HybridBPModel:
    def __init__(self, config: PredictorConfig = PredictorConfig(), strict_runtime_metadata: bool = True,
                 use_loopback_copy: bool = True) -> None:
        config.validate()
        self.cfg = config
        self.strict_runtime_metadata = bool(strict_runtime_metadata)
        self.use_loopback_copy = bool(use_loopback_copy)
        h, n = config.history_len, config.num_entries
        self.w_max = (1 << (config.weight_bits - 1)) - 1
        self.ghr = 0
        self.ghr_out = 0
        self.confidence = 0
        self.wt = [[0] * (h + 1) for _ in range(n)]
        # The direct-read diagnostic omits the registered loopback array entirely.
        self.lb = ([[0] * (h + 1) for _ in range(n)] if self.use_loopback_copy else [])
        self.conf = [0] * n
        self.cold = [True] * n
        self.cycles = 0
        self.train_events = 0
        self.weight_update_events = 0
        self.weight_update_skipped = 0
        self.mispredictions = 0

    def active_len(self, mode: int) -> int:
        return self.cfg.history_len if mode else self.cfg.hist_len_pow

    def fold_history(self, history: int, length: int) -> int:
        h, ib = self.cfg.history_len, self.cfg.index_bits
        mask = (1 << h) - 1
        masked = history & ((1 << length) - 1) & mask
        folded = 0
        for chunk in range((h + ib - 1) // ib):
            folded ^= (masked >> (chunk * ib)) & ((1 << ib) - 1)
        return folded & ((1 << ib) - 1)

    def index(self, pc: int, history: int, length: int) -> int:
        ibmask = (1 << self.cfg.index_bits) - 1
        pc_index = (pc >> 2) & ibmask
        return (pc_index ^ self.fold_history(history, length)) & ibmask

    def predict(self, pc: int, mode: int) -> Prediction:
        mode = int(bool(mode))
        length = self.active_len(mode)
        idx = self.index(pc, self.ghr, length)
        # The optional direct-read path is an exploratory model diagnostic. It
        # predicts from the current weight table and does not model RTL timing.
        row = self.lb[idx] if self.use_loopback_copy else self.wt[idx]
        dot = row[0]
        for i in range(1, length + 1):
            w = row[i]
            dot += w if ((self.ghr >> (i - 1)) & 1) else -w
        return Prediction(u32(pc), mode, idx, dot, dot >= 0, self.ghr)

    def _theta(self, mode: int, tidx: int) -> tuple[int, int]:
        length = self.active_len(mode)
        theta_base = (length * self.w_max * self.cfg.theta_scale_percent) // 200
        conf_hi = (self.conf[tidx] >> 2) & 0b11
        conf_lo = self.conf[tidx] & 0b111
        adaptive = max(0, theta_base + conf_hi - conf_lo)
        return theta_base, adaptive

    def _sat_inc(self, value: int) -> int:
        return min(self.w_max, value + 1)

    def _sat_dec(self, value: int) -> int:
        return max(-self.w_max, value - 1)

    def cycle(self, fetch_pc: int, mode: int,
              training: Optional[TrainingInputs] = None,
              train_en: Optional[bool] = None) -> CycleResult:
        """Advance one rising edge; return values observed immediately pre-edge.

        `training` carries the predictor input-register values even on cycles
        where train_en=0. `train_en` controls whether the weight/confidence/GHR
        update occurs. When omitted it defaults to (training is not None).
        """
        prediction = self.predict(fetch_pc, mode)
        hmask = (1 << self.cfg.history_len) - 1
        # Values visible at the trace sampling point before this edge.
        pre_confidence = self.confidence
        pre_ghr_out = self.ghr_out
        # The RTL registers confidence and the GHR output every clock. Both
        # are computed from pre-edge predictor state, before any training NBA.
        pred_theta_base = (self.active_len(mode) * self.w_max *
                           self.cfg.theta_scale_percent) // 200
        pred_dot_abs = abs(s32(prediction.dot))
        if self.cold[prediction.pidx]:
            next_confidence = 0
        elif pred_dot_abs < (pred_theta_base >> 1):
            next_confidence = 1
        elif pred_dot_abs < pred_theta_base:
            next_confidence = 2
        else:
            next_confidence = 3
        next_ghr_out = prediction.ghr
        train_present = (training is not None) if train_en is None else bool(train_en)
        if training is None:
            training = TrainingInputs(0, 0, 0, 0, 0)
        if train_present and self.strict_runtime_metadata:
            if training.train_index is None or training.train_mode is None:
                raise ValueError('strict_runtime_metadata=True requires explicit train_index and train_mode')
        train_ghr = training.ghr_at_pred & hmask
        ibmask = (1 << self.cfg.index_bits) - 1
        eff_train_mode = int(bool(mode if training.train_mode is None else training.train_mode))
        if training.train_index is None:
            tidx = self.index(training.train_pc, train_ghr, self.active_len(eff_train_mode))
        else:
            tidx = training.train_index & ibmask
        theta_base, adaptive = self._theta(eff_train_mode, tidx)
        dot_abs = abs(s32(training.dot_at_pred))
        do_train = bool(train_present and (
            # RTL: do_train_dynamic = train_mode ? do_train_speed : do_train_power.
            # Mode B (train_mode=1) trains every eligible event; Mode A (train_mode=0)
            # gates training on misprediction, cold entry, or |dot| < adaptive_theta.
            eff_train_mode or training.was_mispredict or self.cold[tidx] or dot_abs < adaptive
        ))
        copied = tuple(self.wt[prediction.pidx])
        # Nonblocking assignment semantics: when enabled, lb receives the old
        # wt row even when this same edge also updates wt[tidx].
        if self.use_loopback_copy:
            self.lb[prediction.pidx] = list(copied)

        if train_present:
            self.train_events += 1
            self.mispredictions += int(bool(training.was_mispredict))
            outcome = int(bool(training.actual_taken))
            if do_train:
                row = self.wt[tidx]
                row[0] = self._sat_inc(row[0]) if outcome else self._sat_dec(row[0])
                for i in range(1, self.cfg.history_len + 1):
                    history_bit = (train_ghr >> (i - 1)) & 1
                    row[i] = self._sat_inc(row[i]) if history_bit == outcome else self._sat_dec(row[i])
                self.cold[tidx] = False
                self.weight_update_events += 1
            else:
                self.weight_update_skipped += 1

            if training.was_mispredict:
                self.conf[tidx] = 0
            else:
                self.conf[tidx] = min(15, self.conf[tidx] + 1)

            # FIX (defect 2, audit 2026-12-06): GHR is committed-only, so on a
            # mispredict the fetch-time snapshot (train_ghr) is stale relative
            # to branches that resolved after this one was fetched. Always
            # shift from the current committed ghr, matching the RTL fix.
            self.ghr = ((self.ghr << 1) | outcome) & hmask

        self.confidence = next_confidence
        self.ghr_out = next_ghr_out
        self.cycles += 1
        return CycleResult(prediction, tidx, do_train, theta_base, adaptive,
                           copied, pre_confidence, pre_ghr_out)

    @property
    def storage_bits(self) -> int:
        """Learned-table/state budget used for same-storage trace baselines.

        This counts weight storage, the optional loopback copy, confidence/cold
        arrays and GHR; it excludes the shared BTB and predictor interface/output
        pipeline registers. With use_loopback_copy=False, the loopback array is
        absent and prediction reads the current weight table directly. This is
        an algorithmic diagnostic, not an RTL timing model.
        """
        c = self.cfg
        row_bits = c.num_entries * (c.history_len + 1) * c.weight_bits
        loopback_bits = row_bits if self.use_loopback_copy else 0
        return (row_bits + loopback_bits + c.num_entries * 4
                + c.num_entries + c.history_len)


class TwoBitCounterPredictor:
    """Bit-budgeted bimodal/gshare table with 2-bit saturating counters."""
    def __init__(self, entries: int, gshare: bool = False, history_len: int = 8):
        if entries <= 0:
            raise ValueError("entries must be positive")
        self.entries = entries
        self.gshare = gshare
        self.history_len = history_len if gshare else 0
        self.ghr = 0
        self.table = [1] * entries  # weakly not-taken initial state
        self.predictions = 0
        self.mispredictions = 0

    def predict(self, pc: int) -> tuple[bool, int]:
        base = pc >> 2
        idx = ((base ^ self.ghr) if self.gshare else base) % self.entries
        self.predictions += 1
        return self.table[idx] >= 2, idx

    def resolve(self, idx: int, taken: bool) -> None:
        if taken:
            self.table[idx] = min(3, self.table[idx] + 1)
        else:
            self.table[idx] = max(0, self.table[idx] - 1)
        if self.gshare:
            self.ghr = ((self.ghr << 1) | int(taken)) & ((1 << self.history_len) - 1)
