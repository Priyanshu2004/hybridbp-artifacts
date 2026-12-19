#!/usr/bin/env python3
"""Cold-start vs. 26k unscored warm-up check with fail-closed baseline verification.

Requires --traces-dir pointing to the 13 packaged .trace.gz workload files.
Use --workload to run one workload at a time; without it, all 13 are processed.
Uses exact delay=2 queue (len(pending) >= delay before append) and verifies
cold-start Bimodal, Gshare-12, HybridBP-A and HybridBP-B against the committed
results/raw/results_real_traces.csv before reporting warm-up deltas.
"""
from __future__ import annotations
import argparse, csv, gzip, statistics as st, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from model.hybridbp_model import HybridBPModel, PredictorConfig, TrainingInputs, TwoBitCounterPredictor

WORKLOADS = [
    ("coremark", 0), ("embench_aha-mont64", 120000), ("embench_crc32", 120000),
    ("embench_edn", 120000), ("embench_huffbench", 120000), ("embench_matmult-int", 120000),
    ("embench_md5sum", 120000), ("embench_nsichneu", 120000), ("embench_picojpeg", 120000),
    ("embench_qrduino", 120000), ("embench_slre", 120000), ("embench_statemate", 120000),
    ("embench_ud", 120000),
]

def eval_hybrid(warmup_tr, meas_tr, mode: int, use_warmup: bool, delay: int = 2) -> float:
    m = HybridBPModel(PredictorConfig(), strict_runtime_metadata=True)
    pending = []
    def step(pc, act, score):
        if len(pending) >= delay and delay > 0:
            op, oa = pending.pop(0)
            r = m.cycle(pc, mode, TrainingInputs.from_prediction(op, oa))
        else:
            r = m.cycle(pc, mode, train_en=False)
        pending.append((r.prediction, act))
        return int(r.prediction.taken != bool(act)) if score else 0
    if use_warmup:
        for pc, act in warmup_tr: step(pc, act, False)
    mis = sum(step(pc, act, True) for pc, act in meas_tr)
    return 100.0 * mis / len(meas_tr)

def eval_2bit(warmup_tr, meas_tr, entries: int, gshare: bool, ghr_bits: int, use_warmup: bool, delay: int = 2) -> float:
    p = TwoBitCounterPredictor(entries=entries, gshare=gshare, history_len=ghr_bits)
    pending = []
    def step(pc, act, score):
        pt, idx = p.predict(pc)
        pending.append((idx, act))
        if len(pending) > delay:
            oi, oa = pending.pop(0)
            p.resolve(oi, bool(oa))
        return int(pt != bool(act)) if score else 0
    if use_warmup:
        for pc, act in warmup_tr: step(pc, act, False)
    mis = sum(step(pc, act, True) for pc, act in meas_tr)
    return 100.0 * mis / len(meas_tr)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--traces-dir", required=True, help="Directory containing *.trace.gz")
    ap.add_argument("--out", default=str(ROOT / "results" / "warmup_comparison_verified.csv"))
    ap.add_argument("--workload", choices=[name for name, _ in WORKLOADS], help="Run only one workload (useful for long jobs or parallel runs)")
    args = ap.parse_args()

    tdir = Path(args.traces_dir)
    if not tdir.exists():
        raise FileNotFoundError(f"Traces directory not found: {tdir}")

    with open(ROOT / "results" / "raw" / "results_real_traces.csv", newline="") as f:
        rt = list(csv.DictReader(f))
    def rv(t, p):
        matches = [r for r in rt if r["trace"] == t and r["predictor"] == p and r["delay"] == "2"]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one reference row for {t}/{p}/delay=2; found {len(matches)}")
        return float(matches[0]["miss_pct"])

    rows = []
    selected = [item for item in WORKLOADS if args.workload is None or item[0] == args.workload]
    for index, (wname, maxb) in enumerate(selected, start=1):
        print(f"[{index}/{len(selected)}] Checking {wname}", flush=True)
        gz = tdir / f"{wname}.trace.gz"
        if not gz.exists():
            raise FileNotFoundError(f"Missing trace: {gz}")
        with gzip.open(gz, "rt") as f:
            parsed = [(int(a, 16), int(b)) for a, b in (x.split() for x in f.read().splitlines()[1:])]
        warm, meas = parsed[:26000], (parsed[26000:26000+maxb] if maxb else parsed[26000:])
        if not meas:
            raise ValueError(f"No measured branches remain for {wname} after 26000 warm-up branches")
        bim_c = eval_2bit(warm, meas, 1316, False, 0, False)
        bim_w = eval_2bit(warm, meas, 1316, False, 0, True)
        g12_c = eval_2bit(warm, meas, 1310, True, 12, False)
        g12_w = eval_2bit(warm, meas, 1310, True, 12, True)
        hbA_c = eval_hybrid(warm, meas, 0, False)
        hbA_w = eval_hybrid(warm, meas, 0, True)
        hbB_c = eval_hybrid(warm, meas, 1, False)
        hbB_w = eval_hybrid(warm, meas, 1, True)

        for label, got, csv_name in (
            ("bimodal", bim_c, "bimodal"),
            ("gshare-12", g12_c, "gshare12"),
            ("HybridBP-A", hbA_c, "HybridBP-A (fixed RTL)"),
            ("HybridBP-B", hbB_c, "HybridBP-B (fixed RTL)"),
        ):
            expected = rv(wname, csv_name)
            if abs(got - expected) >= 0.02:
                raise ValueError(
                    f"Cold-start mismatch on {wname} [{label}]: got {got:.2f}%, "
                    f"expected {expected:.2f}% from results_real_traces.csv"
                )
        rows.append([wname, len(meas), round(bim_c,2), round(bim_w,2), round(g12_c,2), round(g12_w,2),
                     round(hbA_c,2), round(hbA_w,2), round(hbB_c,2), round(hbB_w,2)])

    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["workload","measured_branches","bimodal_cold","bimodal_warm","gshare12_cold","gshare12_warm","hbA_cold","hbA_warm","hbB_cold","hbB_warm"])
        w.writerows(rows)
    print(f"Wrote {args.out} ({len(rows)} rows)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
