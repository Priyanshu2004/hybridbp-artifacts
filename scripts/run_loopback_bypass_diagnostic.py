#!/usr/bin/env python3
"""Run an exploratory model-only loopback-bypass diagnostic.

The direct-read variant omits the registered loopback array and predicts from
current weight-table state. It is a predictor-model diagnostic only: it does not
model the RTL read path, timing, placement, or hardware feasibility.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from model.hybridbp_model import HybridBPModel, PredictorConfig, TrainingInputs, TwoBitCounterPredictor


def load_trace(path: Path, skip: int, max_branches: int) -> list[tuple[int, int]]:
    with gzip.open(path, "rt") as stream:
        lines = stream.read().splitlines()
    if not lines:
        raise ValueError(f"Empty trace: {path}")
    rows = []
    for line_number, line in enumerate(lines[1 + skip:], start=2 + skip):
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"Malformed trace row {line_number}: {line!r}")
        pc, outcome = int(fields[0], 16), int(fields[1])
        if outcome not in (0, 1):
            raise ValueError(f"Invalid outcome at trace row {line_number}: {outcome}")
        rows.append((pc, outcome))
        if max_branches and len(rows) >= max_branches:
            break
    if not rows:
        raise ValueError("No measured branches remain after startup skip")
    return rows


def run_hybrid(trace: list[tuple[int, int]], mode: int, use_loopback: bool, delay: int) -> int:
    model = HybridBPModel(
        PredictorConfig(history_len=8, hist_len_pow=4, num_entries=64, index_bits=6, weight_bits=2),
        strict_runtime_metadata=True,
        use_loopback_copy=use_loopback,
    )
    expected_bits = 2632 if use_loopback else 1480
    if model.storage_bits != expected_bits:
        raise AssertionError(f"Unexpected model state budget: {model.storage_bits} != {expected_bits}")
    pending: list[tuple[object, int]] = []
    misses = 0
    for pc, actual in trace:
        if len(pending) >= delay:
            prediction, outcome = pending.pop(0)
            cycle = model.cycle(pc, mode, TrainingInputs.from_prediction(prediction, outcome))
        else:
            cycle = model.cycle(pc, mode, train_en=False)
        misses += int(cycle.prediction.taken != bool(actual))
        pending.append((cycle.prediction, actual))
    return misses


def run_counter(trace: list[tuple[int, int]], entries: int, gshare: bool, history_len: int, delay: int) -> int:
    predictor = TwoBitCounterPredictor(entries=entries, gshare=gshare, history_len=history_len)
    misses = 0
    pending: list[tuple[int, int]] = []
    for pc, actual in trace:
        prediction, index = predictor.predict(pc)
        misses += int(prediction != bool(actual))
        pending.append((index, actual))
        if len(pending) > delay:
            old_index, old_outcome = pending.pop(0)
            predictor.resolve(old_index, bool(old_outcome))
    return misses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", default="data/traces/embench_aha-mont64.trace.gz")
    parser.add_argument("--skip", type=int, default=26000)
    parser.add_argument("--maxb", type=int, default=120000, help="0 means all remaining events")
    parser.add_argument("--delay", type=int, default=2)
    parser.add_argument("--out", default="results/loopback_bypass_aha_mont64.csv")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.skip < 0 or args.maxb < 0 or args.delay < 1:
        raise ValueError("skip/maxb must be nonnegative and delay must be at least 1")

    trace_path = Path(args.trace)
    if not trace_path.is_absolute():
        trace_path = ROOT / trace_path
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    if out_path.exists() and not args.force:
        raise FileExistsError(f"Refusing to overwrite {out_path}; pass --force")
    if out_path.resolve() == (ROOT / "results/raw").resolve() or (ROOT / "results/raw").resolve() in out_path.resolve().parents:
        raise ValueError("Refusing to write into the historical results/raw directory")

    trace = load_trace(trace_path, args.skip, args.maxb)
    n = len(trace)
    rows: list[list[object]] = []

    for use_loopback, state_bits, suffix in ((True, 2632, "loopback"), (False, 1480, "direct_read")):
        for mode, label in ((0, "HybridBP-A"), (1, "HybridBP-B")):
            misses = run_hybrid(trace, mode, use_loopback, args.delay)
            rows.append([label, suffix, state_bits, n, misses, 100.0 * misses / n])

    # Exact same 1,480-bit state budget as the direct-read HybridBP diagnostic.
    for label, entries, gshare, history in (
        ("bimodal", 740, False, 0),
        ("gshare-8", 736, True, 8),
        ("gshare-12", 734, True, 12),
    ):
        assert entries * 2 + history == 1480
        misses = run_counter(trace, entries, gshare, history, args.delay)
        rows.append([label, "matched_baseline", 1480, n, misses, 100.0 * misses / n])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["predictor", "variant", "state_bits", "branches", "mispredictions", "miss_rate_pct"])
        writer.writerows(rows)
    print(f"Trace: {trace_path}")
    print(f"Measured branches: {n}; startup skip: {args.skip}; delay: {args.delay}")
    for label, variant, bits, branches, misses, rate in rows:
        print(f"{label:10s} {variant:14s} {bits:4d} bits {misses:6d}/{branches}: {rate:.4f}%")
    print(f"Wrote: {out_path}")
    print("WARNING: direct-read results are model-only diagnostics, not RTL/XSim or Vivado evidence.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
