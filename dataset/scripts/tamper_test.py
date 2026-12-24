#!/usr/bin/env python3
"""One-byte tamper test of the evidence manifest (added in v0.5.9; written for the review of the paper).

For each distinct file listed in dataset/manifest.json (experiment files, the combined dataset and the derived files),
append one byte, run dataset/scripts/validate_hashes.py, expect it to exit with status 1, restore the file, and finally
check that the restored tree validates (exit 0).

WARNING: it modifies files in place (and restores them). Run it on a scratch copy, never on the only copy:
    cp -r <repository> /tmp/tamper_copy && cd /tmp/tamper_copy && python3 dataset/scripts/tamper_test.py
Exit status 0 only if every file was detected and the restored tree validates.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
m = json.loads((ROOT / "dataset/manifest.json").read_text())
paths = []
for exp, meta in m["experiments"].items():
    for n in meta["files"]:
        paths.append(ROOT / "dataset/experiments" / exp / n)
if m.get("combined_dataset"):
    paths.append(ROOT / m["combined_dataset"]["path"])
for rel in m.get("derived_files", {}):
    paths.append(ROOT / rel)
distinct = sorted(set(paths))
print("manifest entries", len(paths), "distinct files", len(distinct), flush=True)
undetected = []
for p in distinct:
    b = p.read_bytes()
    p.write_bytes(b + b"\x00")
    try:
        r = subprocess.run([sys.executable, "dataset/scripts/validate_hashes.py"], cwd=ROOT, capture_output=True)
    finally:
        p.write_bytes(b)
    if r.returncode != 1:
        undetected.append((str(p.relative_to(ROOT)), r.returncode))
print("detected", len(distinct) - len(undetected), "of", len(distinct), "undetected", undetected, flush=True)
final = subprocess.run([sys.executable, "dataset/scripts/validate_hashes.py"], cwd=ROOT, capture_output=True).returncode
print("restored tree validates (exit status)", final)
sys.exit(0 if not undetected and final == 0 else 1)
