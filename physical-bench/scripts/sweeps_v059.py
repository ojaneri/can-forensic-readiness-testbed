#!/usr/bin/env python3
"""POST-HOC sweeps added in v0.5.9 (not part of the frozen strategies; changes no earlier file).

Two questions raised by the review of the paper after v0.5.8:
 1. Seed: Table III reports one seed (42) for the forest rows. How do the forest rows of run C vary with the seed?
 2. Factor: the z-score threshold is  factor x (largest |z| seen in training), with factor frozen at 2.0.
    How do the cross-run results (A->B, B->A) and the run C results depend on that constant?

Everything below reuses the frozen definitions (copied verbatim from strategies_eval_C.py / strategies_eval_B.py):
features, RF hyperparameters (200 trees, max_depth 12, class_weight balanced), the injection-augmentation recipe
(rng seed 2026, 25 % of normal windows, 50 injected frames of 180-200 km/h), zfit/zflag and the window sets of run C.
Only the seed (RF random_state; second variant: also the augmentation rng) or the factor changes.

Seeds swept: 42 (reported) and 0..9. Factors swept: 1.0, 1.5, 2.0 (frozen), 2.25, 2.5, 2.6, 2.7, 3.0, 4.0
(2.6 and 2.7 were added after the review of the draft citing v0.5.9, because the coarse grid hid where the run C loss starts).
A third block (added in the same review) repeats the forest rows on runs A and B (S0, S1 without the speed-average
features, S2 with the augmentation fixed at 2026) and the IsolationForest of S3 over the same seeds.
At seed 42 / factor 2.0 the script must reproduce the stored derived_strategies_eval_C.json, derived_strategies_eval.json,
derived_strategies_eval_B.json and derived_zscore_reverse_direction.json; the check is written to the output ("consistency").

Needs the normalized CSVs written by normalize_and_eval.py (A), strategies_eval_B.py (B) and strategies_eval_C.py (C).
usage (repository root): python3 physical-bench/scripts/sweeps_v059.py
output: physical-bench/runs/2026-11-05_runC/derived_sweeps_v059.json
"""
import sys, json, math, random, platform
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import sklearn
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/scripts"))
import rf_baseline as rb
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import confusion_matrix

RUN_A = ROOT / "physical-bench/runs/2026-11-05_runA"
RUN_B = ROOT / "physical-bench/runs/2026-11-05_runB"
RUN_C = ROOT / "physical-bench/runs/2026-11-05_runC"
SYN = ROOT / "dataset/all_frames_normalized.csv"
F = rb.FEATURE_NAMES
SEEDS = [42] + list(range(10))
FACTORS = [1.0, 1.5, 2.0, 2.25, 2.5, 2.6, 2.7, 3.0, 4.0]
EXPECTED = {"spoof_low_rate": 1, "spoof_stealth": 1, "spoof_mid": 1, "flood_slow": 2, "flood_targeted": 2, "dos_id0": 2}


def arr(ws):
    X = np.nan_to_num(np.array([[w["features"][f] for f in F] for w in ws], dtype=float))
    return X, np.array([w["label"] for w in ws])


def win(p):
    return arr(rb.build_features(rb.load_rows(p), 1.0))


def RF(seed):  # verbatim hyperparameters of strategies_eval_C.py, seed made a parameter
    return RandomForestClassifier(n_estimators=200, max_depth=12, random_state=seed, class_weight="balanced", n_jobs=-1)


XA, yA = win(RUN_A / "frames_normalized.csv")
XB, yB = win(RUN_B / "frames_normalized.csv")
XC, yC = win(RUN_C / "frames_normalized.csv")
assert len(XA) == 600 and len(XB) == 600, (len(XA), len(XB))

# window sets of run C (verbatim logic of strategies_eval_C.py)
phases = json.loads(next(RUN_C.glob("*_phases.json")).read_text())["phases"]
t0 = phases[0]["start_epoch_s"]
sets = defaultdict(list)
for ph in phases:
    a0 = ph["start_epoch_s"] - t0
    b0 = ph["end_epoch_s"] - t0
    for k in range(int(math.ceil(a0)), int(math.floor(b0))):
        if k < len(XC):
            sets[ph["variant"]].append(k)
recov = np.array(sets["recovery"])

srows = rb.load_rows(SYN)
Xs, ys = arr(rb.build_features(srows, 1.0))


def augmentation(rng_seed):  # verbatim recipe of strategies_eval_C.py, rng seed made a parameter
    rng = random.Random(rng_seed)
    by = defaultdict(list)
    for r in srows:
        if not math.isnan(r["_t"]):
            by[(r["experiment_id"], int(r["_t"] // 1.0))].append(r)
    aug = []
    for (exp, idx), wr in sorted(by.items()):
        lab = Counter(r["attack_label"] for r in wr).most_common(1)[0][0]
        if rb.LABEL_MAP.get(lab, 0) != 0 or rng.random() > 0.25:
            continue
        key = f"{exp}__inj{idx}"
        for r in wr:
            r2 = dict(r)
            r2["experiment_id"] = key
            r2["_t"] = r["_t"] - idx
            r2["attack_label"] = "spoofing"
            aug.append(r2)
        for i in range(50):
            t = (i + rng.random() * 0.5) / 50
            spd = rng.randint(180, 200)
            aug.append({"experiment_id": key, "_t": t, "_speed": float(spd), "_id": "100", "_payload": f"{spd:02X}0094115F5B4600",
                        "attack_label": "spoofing", "relative_time_s": str(t)})
    return arr(rb.build_features(aug, 1.0))


def per_attacker(pred):
    row = {"false_positive_rate_recovery": round(float((pred[recov] != 0).mean()), 4)}
    for v, cls in EXPECTED.items():
        idx = np.array(sets[v])
        row[v] = round(float((pred[idx] == cls).mean()), 3)
    return row


def summarize(rows):
    keys = ["false_positive_rate_recovery"] + list(EXPECTED)
    return {k: {"min": min(r[k] for r in rows), "median": float(np.median([r[k] for r in rows])), "max": max(r[k] for r in rows),
                "n_seeds_equal_1": int(sum(r[k] == 1.0 for r in rows)), "n_seeds_equal_0": int(sum(r[k] == 0.0 for r in rows))}
            for k in keys}


out = {"note": "post hoc, v0.5.9; frozen recipes of strategies_eval_B/C.py with only the seed or the factor changed",
       "software": {"python": platform.python_version(), "numpy": np.__version__, "scikit_learn": sklearn.__version__},
       "seeds": SEEDS, "factors": FACTORS, "n_windows_run_C": int(len(XC)),
       "window_counts_run_C": {k: len(v) for k, v in sets.items()}}

# ---------------- 1. seed sweep (forest rows of Table III) ----------------
Xa42, ya42 = augmentation(2026)
seedres = {"S0_rf_synthetic": {}, "S2_rf_synth_plus_injection_aug__aug_fixed_2026": {},
           "S2_rf_synth_plus_injection_aug__aug_seed_equals_rf_seed": {}, "P_AB_rf_physical_A_plus_B": {}}
for s in SEEDS:
    seedres["S0_rf_synthetic"][s] = per_attacker(RF(s).fit(Xs, ys).predict(XC))
    seedres["S2_rf_synth_plus_injection_aug__aug_fixed_2026"][s] = per_attacker(
        RF(s).fit(np.vstack([Xs, Xa42]), np.concatenate([ys, ya42])).predict(XC))
    Xa, ya = augmentation(s)
    seedres["S2_rf_synth_plus_injection_aug__aug_seed_equals_rf_seed"][s] = per_attacker(
        RF(s).fit(np.vstack([Xs, Xa]), np.concatenate([ys, ya])).predict(XC))
    seedres["P_AB_rf_physical_A_plus_B"][s] = per_attacker(
        RF(s).fit(np.vstack([XA, XB]), np.concatenate([yA, yB])).predict(XC))
    print("seed", s, "done", flush=True)
out["seed_sweep"] = {}
for name, d in seedres.items():
    others = [d[s] for s in SEEDS if s != 42]  # the ten new seeds 0..9
    out["seed_sweep"][name] = {"seed_42_reported": d[42], "per_seed": {str(s): d[s] for s in SEEDS},
                               "summary_seeds_0_to_9": summarize(others), "summary_all_11_seeds": summarize([d[s] for s in SEEDS])}
    print(name, json.dumps(out["seed_sweep"][name]["summary_seeds_0_to_9"]))


# ---------------- 3. runs A and B: forest rows and IsolationForest over the seeds ----------------
# (verbatim recipes of strategies_eval.py / strategies_eval_B.py; only the seed changes)
DROP = {"mean_speed", "min_speed", "std_speed", "speed_count"}
cols1 = [i for i, f in enumerate(F) if f not in DROP]
held = np.r_[120:180, 420:600]  # held-out normal windows of runs A and B


def rec(y, pred):
    cm = confusion_matrix(y, pred, labels=[0, 1, 2])
    return {"recall_normal": round(float(cm[0, 0] / cm[0].sum()), 4), "recall_spoofing": round(float(cm[1, 1] / cm[1].sum()), 4),
            "recall_flooding": round(float(cm[2, 2] / cm[2].sum()), 4), "cm": cm.tolist()}


def iso_rates(X, seed):
    sc = StandardScaler().fit(X[:120])
    flag = IsolationForest(n_estimators=200, contamination=0.01, random_state=seed).fit(sc.transform(X[:120])).predict(sc.transform(X)) == -1
    return {"false_positive_rate_heldout_normal": round(float(flag[held].mean()), 4), "detection_rate_spoofing": round(float(flag[180:300].mean()), 4),
            "detection_rate_flooding": round(float(flag[300:420].mean()), 4)}


ab = {}
for s in SEEDS:
    row = {}
    for run, X, y in (("A", XA, yA), ("B", XB, yB)):
        row["S0_rf_synthetic_run_" + run] = rec(y, RF(s).fit(Xs, ys).predict(X))
        row["S1_rf_no_speed_avg_run_" + run] = rec(y, RF(s).fit(Xs[:, cols1], ys).predict(X[:, cols1]))
        row["S2_rf_synth_plus_injection_aug_aug_fixed_2026_run_" + run] = rec(
            y, RF(s).fit(np.vstack([Xs, Xa42]), np.concatenate([ys, ya42])).predict(X))
        row["S3_isolation_forest_run_" + run] = iso_rates(X, s)
    ab[s] = row
    print("runs A/B seed", s, "done", flush=True)
ab_summary = {}
for key in ab[42]:
    met = [k for k in ab[42][key] if k != "cm"]
    others = [ab[s][key] for s in SEEDS if s != 42]
    ab_summary[key] = {m: {"seed_42": ab[42][key][m], "min_seeds_0_to_9": min(r[m] for r in others),
                           "median_seeds_0_to_9": float(np.median([r[m] for r in others])), "max_seeds_0_to_9": max(r[m] for r in others)}
                       for m in met}
out["runs_A_B_seed_sweep"] = {"per_seed": {str(s): ab[s] for s in SEEDS}, "summary": ab_summary}
for k, v in ab_summary.items():
    print(k, json.dumps({m: [x["seed_42"], x["min_seeds_0_to_9"], x["max_seeds_0_to_9"]] for m, x in v.items()}))


# ---------------- 2. z-score factor sweep ----------------
def zfit(X, factor):  # zfit of strategies_eval_B.py with the constant 2.0 made a parameter
    mu = X.mean(0)
    sd = X.std(0)
    s = np.maximum.reduce([sd, 0.05 * np.abs(mu), np.full_like(sd, 1e-3)])
    return mu, s, factor * np.abs((X - mu) / s).max(1).max()


def zflag(X, mu, s, thr):
    return np.abs((X - mu) / s).max(1) > thr


def cross(Xfit, Xtest, ytest, factor):
    mu, s, thr = zfit(Xfit[:120], factor)
    fl = zflag(Xtest, mu, s, thr)
    return {"threshold": round(float(thr), 4), "flag_rate_normal_windows": round(float(fl[ytest == 0].mean()), 4),
            "detect_spoofing": round(float(fl[ytest == 1].mean()), 4), "detect_flooding": round(float(fl[ytest == 2].mean()), 4)}


def runC_det(Xfit, n, factor):
    mu, s, thr = zfit(Xfit[:n], factor)
    fl = zflag(XC, mu, s, thr)
    row = {"false_positive_rate_recovery": round(float(fl[recov].mean()), 4)}
    for v in EXPECTED:
        row[v] = round(float(fl[np.array(sets[v])].mean()), 3)
    return row


zs = {}
for f in FACTORS:
    zs[str(f)] = {"fit_A_test_B": cross(XA, XB, yB, f), "fit_B_test_A": cross(XB, XA, yA, f),
                  "fit_A_test_A_in_run": cross(XA, XA, yA, f), "fit_B_test_B_in_run": cross(XB, XB, yB, f),
                  "run_C_fit_C_first_60": runC_det(XC, 60, f), "run_C_fit_B_first_120": runC_det(XB, 120, f)}
    print("factor", f, json.dumps({k: (v.get("flag_rate_normal_windows", v.get("false_positive_rate_recovery"))) for k, v in zs[str(f)].items()}))
out["zscore_factor_sweep"] = zs

# ---------------- consistency with the stored frozen outputs ----------------
cons = {}
stored = json.loads((RUN_C / "derived_strategies_eval_C.json").read_text())
for key, name in [("S0_rf_synthetic", "S0_rf_synthetic"), ("S2_rf_synth_plus_injection_aug", "S2_rf_synth_plus_injection_aug__aug_fixed_2026"),
                  ("P_AB_rf_physical_A_plus_B", "P_AB_rf_physical_A_plus_B")]:
    mine = seedres[name][42]
    cons[key + "_seed42_equals_stored"] = all(stored[key][k] == v for k, v in mine.items())
for key, tag in [("S3b_zscore_fit_on_C_baseline", "run_C_fit_C_first_60"), ("S3b_zscore_fit_on_B_baseline", "run_C_fit_B_first_120")]:
    cons[key + "_factor2_equals_stored"] = all(stored[key][k] == v for k, v in zs["2.0"][tag].items())
rev = json.loads((RUN_A / "derived_zscore_reverse_direction.json").read_text())
cons["fit_A_test_B_factor2_equals_stored"] = (rev["fit_on_A_applied_to_B_(paper_direction)"]["flag_rate_all_normal_windows"] == zs["2.0"]["fit_A_test_B"]["flag_rate_normal_windows"])
cons["fit_B_test_A_factor2_equals_stored"] = (rev["fit_on_B_applied_to_A_(reverse)"]["flag_rate_all_normal_windows"] == zs["2.0"]["fit_B_test_A"]["flag_rate_normal_windows"])
stA = json.loads((RUN_A / "derived_strategies_eval.json").read_text())
stB = json.loads((RUN_B / "derived_strategies_eval_B.json").read_text())
cons["runA_S0_seed42_cm_equals_stored"] = ab[42]["S0_rf_synthetic_run_A"]["cm"] == stA["S0_rf_synth"]["cm"]
cons["runA_S1_seed42_cm_equals_stored"] = ab[42]["S1_rf_no_speed_avg_run_A"]["cm"] == stA["S1_rf_no_speed_avg"]["cm"]
cons["runA_S2_seed42_cm_equals_stored"] = ab[42]["S2_rf_synth_plus_injection_aug_aug_fixed_2026_run_A"]["cm"] == stA["S2_rf_synth_plus_injection_aug"]["cm"]
cons["runA_S3_seed42_equals_stored"] = ab[42]["S3_isolation_forest_run_A"] == stA["S3_oneclass"]
cons["runB_S0_seed42_cm_equals_stored"] = ab[42]["S0_rf_synthetic_run_B"]["cm"] == stB["S0"]["cm"]
cons["runB_S2_seed42_cm_equals_stored"] = ab[42]["S2_rf_synth_plus_injection_aug_aug_fixed_2026_run_B"]["cm"] == stB["S2"]["cm"]
cons["runB_S3_seed42_equals_stored"] = all(stB["S3_iforest_fit_on_B_baseline"][k] == v for k, v in
    {"false_positive_rate": ab[42]["S3_isolation_forest_run_B"]["false_positive_rate_heldout_normal"],
     "detect_spoofing": ab[42]["S3_isolation_forest_run_B"]["detection_rate_spoofing"],
     "detect_flooding": ab[42]["S3_isolation_forest_run_B"]["detection_rate_flooding"]}.items())
out["consistency"] = cons
print("consistency", json.dumps(cons))
(RUN_C / "derived_sweeps_v059.json").write_text(json.dumps(out, indent=2))
print("wrote", RUN_C / "derived_sweeps_v059.json")
if not all(cons.values()):
    sys.exit("consistency check FAILED: the frozen values were not reproduced")
