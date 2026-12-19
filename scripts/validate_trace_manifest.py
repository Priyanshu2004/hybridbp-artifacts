#!/usr/bin/env python3
"""Verify compressed trace hashes, event counts, and basic branch-event syntax."""
from __future__ import annotations

import csv
import gzip
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRACE_DIR = ROOT / "data" / "traces"
MANIFEST = TRACE_DIR / "TRACE_MANIFEST.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate() -> int:
    if not MANIFEST.is_file():
        print(f"FAIL: missing manifest: {MANIFEST}", file=sys.stderr)
        return 1

    with MANIFEST.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        expected = {"filename", "branch_events", "sha256"}
        if set(reader.fieldnames or ()) != expected:
            print(f"FAIL: manifest columns must be {sorted(expected)}", file=sys.stderr)
            return 1
        rows = list(reader)

    if not rows:
        print("FAIL: manifest contains no trace rows", file=sys.stderr)
        return 1

    names = [row["filename"] for row in rows]
    if len(names) != len(set(names)):
        print("FAIL: duplicate trace filename in manifest", file=sys.stderr)
        return 1

    failed = 0
    for row in rows:
        name = row["filename"]
        path = (TRACE_DIR / name).resolve()
        if path.parent != TRACE_DIR.resolve() or not path.is_file():
            print(f"FAIL: missing or unsafe trace path: {name}")
            failed += 1
            continue

        actual_hash = sha256(path)
        if actual_hash.lower() != row["sha256"].strip().lower():
            print(f"FAIL: SHA-256 mismatch: {name}")
            failed += 1
            continue

        count = 0
        syntax_error = None
        try:
            with gzip.open(path, "rt", encoding="utf-8", errors="strict") as trace:
                for line_no, line in enumerate(trace, 1):
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    fields = stripped.split()
                    if len(fields) != 2:
                        syntax_error = f"line {line_no}: expected <hex_pc> <0|1>"
                        break
                    try:
                        int(fields[0], 16)
                    except ValueError:
                        syntax_error = f"line {line_no}: invalid hexadecimal PC"
                        break
                    if fields[1] not in {"0", "1"}:
                        syntax_error = f"line {line_no}: outcome must be 0 or 1"
                        break
                    count += 1
        except (OSError, EOFError, UnicodeError) as exc:
            syntax_error = f"cannot read gzip trace: {exc}"

        if syntax_error:
            print(f"FAIL: {name}: {syntax_error}")
            failed += 1
        elif count != int(row["branch_events"]):
            print(f"FAIL: {name}: expected {row['branch_events']} events, found {count}")
            failed += 1
        else:
            print(f"PASS: {name}: {count} events, SHA-256 {actual_hash[:16]}…")

    actual_files = {p.name for p in TRACE_DIR.glob("*.trace.gz")}
    listed_files = set(names)
    extras = sorted(actual_files - listed_files)
    missing = sorted(listed_files - actual_files)
    if extras:
        print(f"FAIL: unmanifested compressed traces: {', '.join(extras)}")
        failed += 1
    if missing:
        print(f"FAIL: manifest traces missing from directory: {', '.join(missing)}")
        failed += 1

    print(f"\nTrace manifest: {len(rows) - failed}/{len(rows)} rows passed; {len(rows)} listed inputs.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(validate())
