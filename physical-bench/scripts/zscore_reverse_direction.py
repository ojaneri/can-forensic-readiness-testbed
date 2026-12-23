#!/usr/bin/env python3
"""POST-HOC check (not part of the frozen strategies): the reverse direction of the cross-run z-score detector.

The paper reports the detector fitted on the first 120 windows of run A and applied to run B (every normal
window of B flagged) and fitted on B and applied to run C. This script adds B -> A, and also reports the
per-feature drivers, using exactly the frozen functions zfit/zflag of strategies_eval_B.py (copied verbatim).
It was written after the paper's r9 review; it changes no earlier file.

Needs the normalized CSVs written by normalize_and_eval.py (run A) and strategies_eval_B.py (run B).
usage (repository root): python3 physical-bench/scripts/zscore_reverse_direction.py
"""
import sys, json
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/scripts"))
import rf_baseline as rb

RUN_A = ROOT / "physical-bench/runs/2026-11-05_runA"
RUN_B = ROOT / "physical-bench/runs/2026-11-05_runB"
F = rb.FEATURE_NAMES


def windows(csv):
    ws = rb.build_features(rb.load_rows(csv), 1.0)
    X = np.nan_to_num(np.array([[w["features"][f] for f in F] for w in ws], dtype=float))
    return X, np.array([w["label"] for w in ws])


def zfit(X):  # verbatim from strategies_eval_B.py
    mu = X.mean(0)
    sd = X.std(0)
    s = np.maximum.reduce([sd, 0.05 * np.abs(mu), np.full_like(sd, 1e-3)])
    return mu, s, 2.0 * np.abs((X - mu) / s).max(1).max()


def zflag(X, mu, s, thr):  # verbatim from strategies_eval_B.py
    return np.abs((X - mu) / s).max(1) > thr


XA, yA = windows(RUN_A / "frames_normalized.csv")
XB, yB = windows(RUN_B / "frames_normalized.csv")
assert len(XA) == 600 and len(XB) == 600, (len(XA), len(XB))
out = {"note": "post-hoc; frozen zfit/zflag of strategies_eval_B.py; fit = first 120 windows; labels 0 normal, 1 spoofing, 2 flooding",
       "label_counts": {"A": np.bincount(yA).tolist(), "B": np.bincount(yB).tolist()}}


def direction(tag, Xfit, Xtest, ytest):
    mu, s, thr = zfit(Xfit[:120])
    z = np.abs((Xtest - mu) / s)
    flag = zflag(Xtest, mu, s, thr)
    normal = ytest == 0
    base = np.arange(0, 180)
    over = (z > thr)[normal].mean(0)  # per-feature share of normal windows where that feature alone exceeds the threshold
    top = sorted(zip(F, over.tolist()), key=lambda t: -t[1])[:5]
    r = {"threshold": round(float(thr), 4),
         "flag_rate_baseline_windows_0_179": round(float(flag[base].mean()), 4),
         "flag_rate_all_normal_windows": round(float(flag[normal].mean()), 4),
         "n_normal_windows": int(normal.sum()),
         "detect_spoofing": round(float(flag[ytest == 1].mean()), 4),
         "detect_flooding": round(float(flag[ytest == 2].mean()), 4),
         "features_exceeding_threshold_on_normal_windows_top5": [[n, round(v, 4)] for n, v in top if v > 0]}
    out[tag] = r
    print(tag, json.dumps(r))


direction("fit_on_A_applied_to_B_(paper_direction)", XA, XB, yB)
direction("fit_on_B_applied_to_A_(reverse)", XB, XA, yA)
direction("fit_on_A_applied_to_A_(in-run_reference)", XA, XA, yA)
direction("fit_on_B_applied_to_B_(in-run_reference)", XB, XB, yB)
(RUN_A / "derived_zscore_reverse_direction.json").write_text(json.dumps(out, indent=2))
print("wrote", RUN_A / "derived_zscore_reverse_direction.json")
