# Trace Data and Provenance

This public artifact candidate includes `TRACE_MANIFEST.csv`, which records each trace filename, branch-event count, and SHA-256 digest. The compressed trace inputs themselves are not included pending confirmation of redistribution rights.

The measured workload list is CoreMark and twelve Embench-IoT programs, plus a startup-only trace retained in the authors' private archive. The manifest identifies the original compressed inputs.

Each trace event is represented as `<program-counter-hex> <conditional-branch-outcome-0-or-1>`. The included `scripts/trace_branches.py` helper describes the branch-event extraction approach and expects an RV64G Linux ELF, `riscv64-linux-gnu-objdump`, and `qemu-riscv64`.

The trace files are conditional-branch events only, not a complete instruction-fetch stream. The next-PC heuristic has the known corner case that a taken branch whose target equals its fall-through address is ambiguous. The original benchmark sources, compiled ELFs, full QEMU instruction logs, and exact toolchain/build records are not included. Therefore, trace replay and complete trace regeneration are not possible from this public candidate alone.
