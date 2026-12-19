# Sweep Definitions — Do Not Conflate These Experiments

There are three distinct evaluation views in this project.

## Table III: equal-storage accuracy comparison

Table III compares Bimodal, Gshare-12, HybridBP-A, and HybridBP-B at a fixed 2,632-bit predictor-state budget. The values are read from `results/raw/results_real_traces.csv` at delay 2. This is the paper's main equal-storage accuracy comparison.

## Table IV: same-entry-count table-size sensitivity

Table IV is generated from `results/raw/sweep_mine.csv`. At each row, every predictor uses the same *number of table entries* (64, 128, 256, 512, or 1,024). It is not an equal-bit-budget comparison: a HybridBP entry holds 41 bits while a two-bit counter entry holds 2 bits. The caption and discussion state this difference.

## `scripts/sweep_equal_storage.py`: separate equal-bit-budget capacity experiment

For a HybridBP table with `E` entries, the modeled HybridBP state budget is `41*E + 8` bits. The comparator capacities are then derived from that budget:

- Bimodal entries: `(41*E + 8)/2`
- Gshare-8 entries: `(41*E + 8 - 8)/2`
- Gshare-12 entries: `(41*E + 8 - 12)/2 = (41*E - 4)/2`

For `E=64`, this gives 2,632 bits: 1,316 Bimodal counters, 1,312 Gshare-8 counters, and 1,310 Gshare-12 counters. This script's output is a different question from Table IV and must not be substituted into Table IV.

`results/supplemental_equal_storage_capacity_coremark.csv` is one run of this separate script using the included CoreMark trace, skipping 26,000 startup branches, measuring the next 100,000 branches, and using delay 2. It is supplemental and is not cited by the present manuscript.
