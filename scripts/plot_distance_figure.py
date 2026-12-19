#!/usr/bin/env python3
"""Regenerate the supplementary controlled-distance plot from the checked-in CSV."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "results" / "raw" / "distance_verify.csv"
OUTPUT = ROOT / "paper" / "fig_distance.pdf"

LABELS = {
    "ModeA": "Mode A (4-bit)",
    "ModeB": "Mode B (8-bit)",
    "gshare12": "gshare-12",
    "bimodal": "bimodal",
}
FORMATS = {"ModeA": "o-", "ModeB": "s-", "gshare12": "^--", "bimodal": "x:"}


def main() -> None:
    if not INPUT.is_file():
        raise FileNotFoundError(f"Missing input CSV: {INPUT}")

    rows: dict[str, list[tuple[float, float, float]]] = {name: [] for name in LABELS}
    with INPUT.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"D", "predictor", "C_miss_pct_mean", "stdev"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"CSV must contain columns: {sorted(required)}")
        for row in reader:
            predictor = row["predictor"]
            if predictor not in rows:
                continue
            rows[predictor].append((float(row["D"]), float(row["C_miss_pct_mean"]), float(row["stdev"])))

    fig, ax = plt.subplots(figsize=(5.4, 3.25))
    for predictor, label in LABELS.items():
        values = sorted(rows[predictor])
        if not values:
            raise ValueError(f"No rows found for predictor {predictor}")
        x, y, err = zip(*values)
        ax.errorbar(x, y, yerr=err, fmt=FORMATS[predictor], capsize=2, linewidth=1.2, markersize=4, label=label)

    ax.set_xlabel("Branches between source and target, $D$")
    ax.set_ylabel("Target-branch miss rate (%)")
    ax.set_xlim(-0.2, 10.2)
    ax.set_ylim(0, 55)
    ax.set_xticks(range(0, 11))
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.01), frameon=True)
    fig.tight_layout()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
