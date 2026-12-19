#!/usr/bin/env python3
"""Fail-closed equal-storage capacity sweep (Python behavioral model, no Icarus dependency)."""
from __future__ import annotations
import argparse, csv, gzip, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from model.hybridbp_model import HybridBPModel, PredictorConfig, TrainingInputs, TwoBitCounterPredictor

def hybrid_bits(E: int) -> int:
    return 41 * E + 8

def baseline_entries(budget: int, gshare: bool, ghr_bits: int) -> int:
    rem = budget - (ghr_bits if gshare else 0)
    if rem <= 0 or rem % 2 != 0:
        raise ValueError(f"Budget {budget} not exact")
    return rem // 2

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace", required=True, help="Path to .trace.gz file")
    ap.add_argument("--skip", type=int, default=26000)
    ap.add_argument("--maxb", type=int, default=100000)
    ap.add_argument("--delay", type=int, default=2)
    ap.add_argument("--out", required=True, help="Output CSV path (must be new; historical raw results are protected)")
    ap.add_argument("--force", action="store_true", help="Overwrite an existing non-historical output file")
    args = ap.parse_args()

    if args.skip < 0 or args.maxb < 0:
        raise ValueError("skip and maxb must be non-negative")
    if args.delay < 1:
        raise ValueError("delay must be at least 1 for the registered training pipeline")

    tr_path = Path(args.trace).expanduser().resolve()
    if not tr_path.is_file():
        raise FileNotFoundError(f"Trace not found: {tr_path}")
    out_path = Path(args.out).expanduser().resolve()
    raw_dir = (ROOT / "results" / "raw").resolve()
    if out_path == raw_dir / "sweep_mine.csv" or raw_dir in out_path.parents:
        raise ValueError(f"Refusing to write into historical raw CSV directory: {out_path}")
    if out_path.exists() and not args.force:
        raise FileExistsError(f"Output already exists; choose a new versioned path or pass --force: {out_path}")
    with gzip.open(tr_path, "rt") as f:
        lines = f.read().splitlines()[1 + args.skip:]
    if args.maxb:
        lines = lines[:args.maxb]
    tr = []
    for line_no, line in enumerate(lines, start=2 + args.skip):
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"Malformed trace row {line_no}: expected '<pc_hex> <outcome>', got {line!r}")
        pc, outcome = int(fields[0], 16), int(fields[1])
        if outcome not in (0, 1):
            raise ValueError(f"Invalid branch outcome at trace row {line_no}: {outcome}")
        tr.append((pc, outcome))
    if not tr:
        raise ValueError(f"No branch events remain after skip={args.skip} and maxb={args.maxb}: {tr_path}")
    n_br, n_uniq = len(tr), len({pc for pc, _ in tr})

    rows = []
    for E in (64, 128, 256, 512, 1024):
        budget = hybrid_bits(E)
        ib = int(math.log2(E))
        n_bim = baseline_entries(budget, False, 0)
        n_g8  = baseline_entries(budget, True, 8)
        n_g12 = baseline_entries(budget, True, 12)
        for mode, pname in ((0, "HybridBP-A"), (1, "HybridBP-B")):
            cfg = PredictorConfig(history_len=8, hist_len_pow=4, num_entries=E, index_bits=ib, weight_bits=2)
            m = HybridBPModel(cfg, strict_runtime_metadata=True)
            if m.storage_bits != budget or m.cfg.num_entries != E or m.cfg.index_bits != ib:
                raise ValueError(f"HybridBP config/budget mismatch for E={E}, {pname}: got {m.storage_bits} bits, expected {budget}")
            pending, mis = [], 0
            for pc, act in tr:
                if len(pending) >= args.delay:
                    op, oa = pending.pop(0)
                    r = m.cycle(pc, mode, TrainingInputs.from_prediction(op, oa))
                else:
                    r = m.cycle(pc, mode, train_en=False)
                mis += int(r.prediction.taken != bool(act))
                pending.append((r.prediction, act))
            rows.append([tr_path.stem, E, pname, E, budget, n_br, n_uniq, mis, round(100.0 * mis / n_br, 2), args.delay])
        for pname, ent, gsh, ghr in (("bimodal", n_bim, False, 0), ("gshare-8", n_g8, True, 8), ("gshare-12", n_g12, True, 12)):
            p = TwoBitCounterPredictor(entries=ent, gshare=gsh, history_len=ghr)
            actual_bits = ent * 2 + (ghr if gsh else 0)
            if actual_bits != budget or p.entries != ent or p.history_len != (ghr if gsh else 0):
                raise ValueError(f"Baseline config/budget mismatch for {pname}: got {actual_bits} bits, expected {budget}")
            pending, mis = [], 0
            for pc, act in tr:
                pt, idx = p.predict(pc)
                mis += int(pt != bool(act))
                pending.append((idx, act))
                if len(pending) > args.delay:
                    oi, oa = pending.pop(0)
                    p.resolve(oi, bool(oa))
            rows.append([tr_path.stem, E, pname, ent, budget, n_br, n_uniq, mis, round(100.0 * mis / n_br, 2), args.delay])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["workload", "hybrid_entries", "predictor", "table_entries", "state_bits", "branches", "unique_static_pcs", "mispredictions", "miss_rate_pct", "delay"])
        w.writerows(rows)
    print(f"Wrote {out_path} ({len(rows)} rows)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
