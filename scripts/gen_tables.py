#!/usr/bin/env python3
"""Generate manuscript tables from preserved CSV/PPA evidence.

Table III values are displayed to two decimal places, but boldface is selected
using exact integer misprediction/branch ratios to avoid false ties caused by
rounding the displayed percentages.
"""
from __future__ import annotations

import argparse
import csv
import statistics as st
from fractions import Fraction
from pathlib import Path

ROW_END = r" \\"  # LaTeX table row terminator.

def grouped(n: int | str) -> str:
    return f"{int(n):,}".replace(",", r"\,")


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def unique_row(rows: list[dict[str, str]], **criteria: str) -> dict[str, str]:
    found = [r for r in rows if all(r.get(k) == v for k, v in criteria.items())]
    if len(found) != 1:
        raise ValueError(f"Expected one row matching {criteria}; found {len(found)}")
    return found[0]


def exact_rate_pct(row: dict[str, str]) -> float:
    branches = int(row["branches"])
    if branches <= 0:
        raise ValueError(f"Non-positive branch denominator in row: {row}")
    return 100.0 * int(row["mispredictions"]) / branches


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=None, help="Package root (default: parent of scripts/)")
    ap.add_argument("--out", default=None, help="Output .tex path")
    args = ap.parse_args()

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    raw = root / "results" / "raw"
    ppa_dir = root / "ppa_reports"
    out: list[str] = []
    tex = out.append

    ppa = read_rows(ppa_dir / "ppa_summary.csv")
    fmt = lambda x: ("$-$" + x[1:]) if x.startswith("-") else x
    ppa_row = lambda r, label, directive: (
        f"{label} & {directive} & {fmt(r['WNS'])} & {fmt(r['WHS'])} & {int(r['LUT']):,} & {int(r['FF']):,}".replace(",", r"\,") + ROW_END
    )
    selected_ppa = [
        ("fixed_A", "Fixed A (4-bit)", "Explore"),
        ("fixed_A__ExtraTimingOpt", "Fixed A (4-bit)", "ExtraTimingOpt"),
        ("fixed_A__WLDrivenBlockPlacement", "Fixed A (4-bit)", "WLDriven"),
        ("fixed_A__ExtraNetDelay_high", "Fixed A (4-bit)", "ExtraNetDelay\\_high"),
        ("fixed_B", "Fixed B (8-bit)", "Explore"),
        ("fixed_B__ExtraTimingOpt", "Fixed B (8-bit)", "ExtraTimingOpt"),
        ("fixed_B__WLDrivenBlockPlacement", "Fixed B (8-bit)", "WLDriven"),
        ("fixed_B__ExtraNetDelay_high", "Fixed B (8-bit)", "ExtraNetDelay\\_high"),
        ("runtime_pol0", "Runtime", "Explore"),
        ("runtime_pol0__ExtraTimingOpt", "Runtime", "ExtraTimingOpt"),
        ("runtime_pol0__WLDrivenBlockPlacement", "Runtime", "WLDriven"),
        ("runtime_pol0__ExtraNetDelay_high", "Runtime", "ExtraNetDelay\\_high"),
    ]
    by_ppa = {r["folder"]: r for r in ppa}
    tex(
        "\\begin{table}[!t]\n"
        "\\caption{Post-route results, Artix-7 XC7A100T, 100~MHz target, Vivado 2025.2, BTB policy~0, identical flow for all builds (WNS/WHS in ns).}\n"
        "\\label{tab:ppa}\n\\centering\\scriptsize\\setlength{\\tabcolsep}{3.5pt}\n"
        "\\begin{tabular}{llrrrr}\n\\toprule\n"
        "Build & Directive & WNS & WHS & LUT & FF " + ROW_END + "\n\\midrule"
    )
    for key, label, directive in selected_ppa:
        tex(ppa_row(by_ppa[key], label, directive))
    tex("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    task11 = read_rows(raw / "task11_ablation.csv")
    redirect_off = unique_row(task11, variant="baseline", redirect_gate="0", mode="1")
    redirect_on = unique_row(task11, variant="baseline", redirect_gate="1", mode="1")
    task12 = {r["run"]: r for r in read_rows(raw / "task12_rtl_curghr_restore.csv")}
    real = read_rows(raw / "results_real_traces.csv")

    def rate(trace: str, predictor: str, delay: int) -> float:
        return exact_rate_pct(unique_row(real, trace=trace, predictor=predictor, delay=str(delay)))

    tex(
        "\\begin{table}[!t]\n"
        "\\caption{Sequential ablation of the redirect-priority gate and GHR repair. Controlled test: Mode~B, 1\\,010 expected branches; CoreMark: two branches in flight. The branch-count row diagnoses event conservation; 75-to-97 is not an accuracy comparison because the first run omits one branch.}\n"
        "\\label{tab:defects}\n\\centering\\footnotesize\n"
        "\\begin{tabular}{p{2.45cm}p{2.75cm}rr}\n\\toprule\n"
        "Comparison & Measure & Before fix & After fix " + ROW_END + "\n\\midrule"
    )
    tex(
        f"Redirect gate off/on & Mispredictions, controlled & {redirect_off['mispredictions']} & {redirect_on['mispredictions']}" + ROW_END
    )
    tex(f" & Observed branches$^\\dagger$ & {grouped(redirect_off['branches'])} & {grouped(redirect_on['branches'])}" + ROW_END)
    tex(r"\multicolumn{4}{p{0.96\columnwidth}}{\scriptsize $^\dagger$ The count is the number of observed branch events; the gate-disabled run omits one expected event, so the two miss counts are not directly comparable.}\\")
    tex(
        "\\midrule\nSnapshot/current GHR & Mispredictions, controlled & "
        f"{task12['B_p0']['p6_snapshot_restore_mispred']} & {task12['B_p0']['cur_ghr_restore_mispred']}" + ROW_END
    )
    tex(
        " & CoreMark miss rate (\\%), Mode A & "
        f"{rate('coremark', 'HybridBP-A (old RTL, snapshot restore)', 2):.2f} & "
        f"{rate('coremark', 'HybridBP-A (fixed RTL)', 2):.2f}" + ROW_END
    )
    tex(
        " & CoreMark miss rate (\\%), Mode B & "
        f"{rate('coremark', 'HybridBP-B (old RTL, snapshot restore)', 2):.2f} & "
        f"{rate('coremark', 'HybridBP-B (fixed RTL)', 2):.2f}" + ROW_END
    )
    tex("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    predictors = [
        ("bimodal", "bimodal"),
        ("gshare12", "gshare-12"),
        ("HybridBP-A (fixed RTL)", "HybridBP-A"),
        ("HybridBP-B (fixed RTL)", "HybridBP-B"),
    ]
    workloads = [("coremark", "CoreMark")] + [
        (f"embench_{bench}", bench)
        for bench in [
            "aha-mont64", "crc32", "edn", "huffbench", "matmult-int", "md5sum",
            "nsichneu", "picojpeg", "qrduino", "slre", "statemate", "ud",
        ]
    ]
    tex(
        "\\begin{table}[!t]\n"
        "\\caption{Conditional-branch miss rate (\\%) on real programs at equal 2\\,632-bit storage, two older branches in flight. Bold marks the exact minimum from integer event counts; displayed rates are rounded to two decimals. The practical-tie comparison in the text is separate: the best HybridBP mode is compared pairwise with bimodal using a 0.05-percentage-point threshold.}\n"
        "\\label{tab:real}\n\\centering\\footnotesize\n\\begin{tabular}{lrrrr}\n\\toprule\n"
        "Workload & bimodal & gshare-12 & HybridBP-A & HybridBP-B " + ROW_END + "\n\\midrule"
    )
    columns: list[list[float]] = [[] for _ in predictors]
    for trace, label in workloads:
        rowset = [unique_row(real, trace=trace, predictor=predictor, delay="2") for predictor, _ in predictors]
        exact = [Fraction(int(r["mispredictions"]), int(r["branches"])) for r in rowset]
        shown = [100.0 * float(x) for x in exact]
        minimum = min(exact)
        for column, value in zip(columns, shown):
            column.append(value)
        cells = [
            f"\\textbf{{{value:.2f}}}" if ratio == minimum else f"{value:.2f}"
            for value, ratio in zip(shown, exact)
        ]
        tex(f"{label} & " + " & ".join(cells) + ROW_END)
    tex("\\midrule\nMean (13) & " + " & ".join(f"{st.mean(col):.2f}" for col in columns) + ROW_END)
    tex("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    sweep = read_rows(raw / "sweep_mine.csv")

    def sweep_rate(entries: int, predictor: str) -> float:
        r = unique_row(sweep, entries=str(entries), predictor=predictor)
        return 100.0 * int(r["mispredictions_of_100000"]) / 100000.0

    tex(
        "\\begin{table}[!t]\n"
        "\\caption{CoreMark (first 100\\,000 branches after startup), miss rate (\\%) versus table-entry count (not equal storage), with two branches in flight. A HybridBP entry holds 41~bits; each bimodal/gshare counter holds 2~bits.}\n"
        "\\label{tab:sweep}\n\\centering\\footnotesize\n\\begin{tabular}{rrrrr}\n\\toprule\n"
        "Entries & bimodal & gshare-8 & gshare-12 & HybridBP-B " + ROW_END + "\n\\midrule"
    )
    for entries in (64, 128, 256, 512, 1024):
        tex(
            f"{entries} & {sweep_rate(entries, 'bimodal'):.2f} & "
            f"{sweep_rate(entries, 'gshare8'):.2f} & {sweep_rate(entries, 'gshare12'):.2f} & "
            f"{sweep_rate(entries, 'hybrid'):.2f}" + ROW_END
        )
    tex("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

    output = Path(args.out) if args.out else (root / "paper" / "tables_generated.tex")
    output.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {output} ({len(out)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
