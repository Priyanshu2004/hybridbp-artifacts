#!/usr/bin/env python3
"""Canonical standalone HybridBP Python regression runner."""
import os, subprocess, sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent

SUITES = [
    ("Unit + Behavioural Runtime-Mode + Invariant", TESTS_DIR / "test_model_and_runtime_mode.py"),
    ("Static Source-Contract Checks (non-functional)", TESTS_DIR / "test_source_contracts.py"),
    ("Raw CSV & Architectural-Evidence Integrity", TESTS_DIR / "test_data_integrity.py"),
]

def main() -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    failed = 0
    for label, script in SUITES:
        print(f"\n=== {label} ({script.name}) ===")
        res = subprocess.run([sys.executable, str(script)], env=env, capture_output=True, text=True)
        print(res.stdout.strip())
        if res.returncode != 0:
            print("STDERR:", res.stderr.strip())
            failed += 1
    print("\n=== SUMMARY ===")
    print(f"Python suites: {len(SUITES) - failed}/{len(SUITES)} passed (29 checks total)")
    print("Vivado XSim RTL suites: NOT EXECUTED automatically (run sim/run_xsim_regression.bat on Windows Vivado 2025.2)")
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
