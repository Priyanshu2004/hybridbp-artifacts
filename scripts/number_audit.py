#!/usr/bin/env python3
"""Standalone manuscript number audit (reads from packaged results/raw and ppa_reports)."""
from __future__ import annotations
import argparse, csv, statistics as st
from pathlib import Path

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None, help="Package root (default: parent of scripts/)")
    ap.add_argument("--out", default=None, help="Output report path")
    args = ap.parse_args()

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    raw = root / "results" / "raw"
    ppa_dir = root / "ppa_reports"

    with open(raw / "results_real_traces.csv", newline="") as f:
        rt = list(csv.DictReader(f))
    def result_row(trace: str, predictor: str, delay: int) -> dict[str, str]:
        found = [r for r in rt if r["trace"] == trace and r["predictor"] == predictor and r["delay"] == str(delay)]
        if len(found) != 1:
            raise ValueError(f"Expected one row for {trace}/{predictor}/delay={delay}; found {len(found)}")
        return found[0]

    # Compute percentages from integer event counts, not the rounded miss_pct column.
    def rv(trace: str, predictor: str, delay: int) -> float:
        row = result_row(trace, predictor, delay)
        branches = int(row["branches"])
        if branches <= 0:
            raise ValueError(f"Invalid branch denominator: {row}")
        return 100.0 * int(row["mispredictions"]) / branches

    with open(ppa_dir / "ppa_summary.csv", newline="") as f:
        ppa = {r["folder"]: r for r in csv.DictReader(f)}
    with open(raw / "sweep_mine.csv", newline="") as f:
        sw = list(csv.DictReader(f))
    gv = lambda E, p: 100.0 * int([r for r in sw if r["entries"] == str(E) and r["predictor"] == p][0]["mispredictions_of_100000"]) / 100000.0
    with open(raw / "task11_ablation.csv", newline="") as f:
        t11 = list(csv.DictReader(f))
    with open(raw / "task12_rtl_curghr_restore.csv", newline="") as f:
        t12 = {r["run"]: r for r in csv.DictReader(f)}

    W = ["coremark"] + [f"embench_{b}" for b in ["nsichneu", "crc32", "matmult-int", "edn", "aha-mont64", "md5sum", "slre", "ud", "statemate", "huffbench", "qrduino", "picojpeg"]]
    P = {"bim": "bimodal", "g12": "gshare12", "A": "HybridBP-A (fixed RTL)", "B": "HybridBP-B (fixed RTL)"}
    mean = {k: st.mean(rv(w, v, 2) for w in W) for k, v in P.items()}

    res = []
    chk = lambda claim, ok: res.append((claim, "PASS" if ok else "FAIL"))

    chk("75 -> 97 (redirect gate off/on, Mode B)",
        [r for r in t11 if r["variant"] == "baseline" and r["redirect_gate"] == "0" and r["mode"] == "1"][0]["mispredictions"] == "75"
        and [r for r in t11 if r["variant"] == "baseline" and r["redirect_gate"] == "1" and r["mode"] == "1"][0]["mispredictions"] == "97")
    chk("97 -> 20 (history restore, Mode B, policy 0)",
        t12["B_p0"]["p6_snapshot_restore_mispred"] == "97" and t12["B_p0"]["cur_ghr_restore_mispred"] == "20")
    chk("roughly four to five times the corrected value (75/20=3.75, 97/20=4.85)", 3.7 < 75/20 < 4.9 and 3.7 < 97/20 < 4.9)
    chk("CoreMark d=2: A 19.6->16.2, B 24.1->15.4",
        [round(rv("coremark", "HybridBP-A (old RTL, snapshot restore)", 2), 1), round(rv("coremark", "HybridBP-A (fixed RTL)", 2), 1),
         round(rv("coremark", "HybridBP-B (old RTL, snapshot restore)", 2), 1), round(rv("coremark", "HybridBP-B (fixed RTL)", 2), 1)] == [19.6, 16.2, 24.1, 15.4])
    chk("costs 3.4 and 8.7 points",
        round(rv("coremark", "HybridBP-A (old RTL, snapshot restore)", 2) - rv("coremark", "HybridBP-A (fixed RTL)", 2), 1) == 3.4
        and round(rv("coremark", "HybridBP-B (old RTL, snapshot restore)", 2) - rv("coremark", "HybridBP-B (fixed RTL)", 2), 1) == 8.7)
    chk("means 10.9 / 8.4 / 14.4 / 14.6", [round(mean[k], 1) for k in ("bim", "g12", "A", "B")] == [10.9, 8.4, 14.4, 14.6])
    hb = lambda w: min(rv(w, P["A"], 2), rv(w, P["B"], 2))
    b = sum(hb(w) < rv(w, "bimodal", 2) - 0.05 for w in W)
    t = sum(abs(hb(w) - rv(w, "bimodal", 2)) <= 0.05 for w in W)
    l = sum(hb(w) > rv(w, "bimodal", 2) + 0.05 for w in W)
    chk("best HybridBP vs bimodal: >0.05 pp wins=2, <=0.05 pp practical ties=2, losses=9", (b, t, l) == (2, 2, 9))
    chk("beats bimodal on edn and md5sum", [w for w in W if hb(w) < rv(w, "bimodal", 2) - 0.05] == ["embench_edn", "embench_md5sum"])
    a = sum(rv(w, P["A"], 2) < rv(w, P["B"], 2) - 0.05 for w in W)
    bb = sum(rv(w, P["B"], 2) < rv(w, P["A"], 2) - 0.05 for w in W)
    chk("Mode A/B comparison: >0.05 pp lower on 6/5 workloads, 2 practical ties", (a, bb, 13 - a - bb) == (6, 5, 2))
    chk("CoreMark ideal exact-count rates: bimodal 7.92, gshare-12 7.17, HB-A/B 14.15/13.74",
        [round(rv("coremark", "bimodal", 0), 2), round(rv("coremark", "gshare12", 0), 2), round(rv("coremark", P["A"], 0), 2), round(rv("coremark", P["B"], 0), 2)] == [7.92, 7.17, 14.15, 13.74])
    chk("CoreMark delay-2 exact-count rates: bimodal 7.95, gshare-12 8.55",
        round(rv("coremark", "bimodal", 2), 2) == 7.95 and round(rv("coremark", "gshare12", 2), 2) == 8.55)
    R, B_, A_ = ppa["runtime_pol0"], ppa["fixed_B"], ppa["fixed_A"]
    d = lambda x, y, c: (int(x[c]) - int(y[c]), round(100 * (int(x[c]) - int(y[c])) / int(y[c]), 1))
    chk("runtime vs Fixed B: +486 LUT (+20.3%), +356 FF (+7.4%)", d(R, B_, "LUT") == (486, 20.3) and d(R, B_, "FF") == (356, 7.4))
    chk("runtime vs Fixed A: +647 LUT (+29.0%), +1070 FF (+26.2%)", d(R, A_, "LUT") == (647, 29.0) and d(R, A_, "FF") == (1070, 26.2))
    rr = [ppa[k] for k in ppa if k.startswith("runtime_pol0")]; wn = [float(r["WNS"]) for r in rr]
    chk("runtime: 4 directives, 2 close, WNS spread 0.369 (-0.288..+0.081)", len(rr) == 4 and sum(w > 0 for w in wn) == 2 and round(max(wn) - min(wn), 3) == 0.369 and min(wn) == -0.288 and max(wn) == 0.081)
    chk("Fixed A / Fixed B close with Explore (WNS>0, WHS>0)", all(float(ppa[k]["WNS"]) > 0 and float(ppa[k]["WHS"]) > 0 for k in ("fixed_A", "fixed_B")))
    chk("policy 3 fails by 0.141 with Explore", ppa["runtime_pol3"]["WNS"] == "-0.141")
    chk("20.5x bits at 256 entries; 44% loopback", round((256 * 41 + 8) / (256 * 2), 1) == 20.5 and round(100 * 1152 / 2632) == 44 and 64 * (9 * 2 * 2 + 4 + 1) + 8 == 2632)
    gaps = [round(gv(E, "hybrid") - gv(E, "gshare8"), 2) for E in (128, 256, 512, 1024)]
    chk("HybridBP-B trails gshare-8 by 0.7..1.2 points (128..1024), ~equal at 64", min(gaps) >= 0.7 and max(gaps) <= 1.25 and abs(gv(64, "hybrid") - gv(64, "gshare8")) <= 0.25)
    chk("gshare-12 == gshare-8 up to 256 entries", all(gv(E, "gshare12") == gv(E, "gshare8") for E in (64, 128, 256)))
    with open(raw / "robust_windows.csv", newline="") as f: ws = list(csv.DictReader(f))
    with open(raw / "robust_delays.csv", newline="") as f: ds = list(csv.DictReader(f))
    chk("window ranges bimodal 8.2-8.5, gshare12 9.0-9.8, A 16.7-17.2, B 16.2-16.7, spread<=0.9",
        all(abs(min(float(r[k]) for r in ws) - lo) < 0.06 and abs(max(float(r[k]) for r in ws) - hi) < 0.06
            for k, lo, hi in (("bimodal", 8.2, 8.5), ("gshare-12", 9.0, 9.8), ("HybridBP-A", 16.7, 17.2), ("HybridBP-B", 16.2, 16.7)))
        and max(max(float(r[k]) for r in ws) - min(float(r[k]) for r in ws) for k in ("bimodal", "gshare-12", "HybridBP-A", "HybridBP-B")) <= 0.9)
    dd = {int(r["delay"]): r for r in ds}; dd[2] = ws[0]
    gap = [float(dd[x][k]) - float(dd[x]["bimodal"]) for x in (0, 1, 2, 4) for k in ("HybridBP-A", "HybridBP-B")]
    chk("HybridBP 6.0..9.0 points above bimodal at d=0,1,2,4", round(min(gap), 1) == 6.0 and round(max(gap), 1) == 9.0)
    chk("gshare-12 beats bimodal at d=0,1 (7.7,7.9 vs 8.2) and trails at 2,4 (9.0,8.5 vs 8.2,8.4)",
        [round(float(dd[x]["gshare-12"]), 1) for x in (0, 1, 2, 4)] == [7.7, 7.9, 9.0, 8.5]
        and [round(float(dd[x]["bimodal"]), 1) for x in (0, 1, 2, 4)] == [8.2, 8.2, 8.2, 8.4])

    out_path = Path(args.out) if args.out else (root / "results" / "number_audit.txt")
    out_path.write_text("\n".join(f"{r} - {c}" for c, r in res) + "\n")
    passed = sum(r == "PASS" for _, r in res)
    print(f"{passed} of {len(res)} pass -> {out_path}")
    return 0 if passed == len(res) else 1

if __name__ == "__main__":
    raise SystemExit(main())
