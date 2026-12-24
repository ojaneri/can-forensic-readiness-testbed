# Which command produces which result

Run from the repository root. `numpy` and `scikit-learn` are needed for everything that trains a model (`bench/cost/measure_cost.sh` also needs `python-can`, `lscpu`, `free` and `/usr/bin/time`); the deposited
outputs were produced with Python 3.12.3, numpy 2.4.6 and scikit-learn 1.9.0. The commands that need the physical-bench
CSVs follow the order in `physical-bench/README.md` (each script writes the normalized CSV that the next one reads).

| Result | Command | Output |
|---|---|---|
| Integrity of the deposited evidence (171 manifest entries, 170 distinct files) | `python3 dataset/scripts/validate_hashes.py` | exit status 0, one line per file |
| Integrity of the physical bench | `cd physical-bench && sha256sum -c MANIFEST.sha256` | one line per file |
| Random Forest baseline on the synthetic corpus | `python3 analysis/scripts/rf_baseline.py` | `analysis/tables/rf_metrics.json`, `rf_classification_report.csv`, `rf_confusion_matrix.csv` |
| Leave-one-experiment-out ablation | `python3 analysis/scripts/ablation_loeo.py` | `analysis/tables/rf_ablation_loeo.json` |
| Rule-based triage | `python3 analysis/scripts/rule_based_triage.py` | `analysis/tables/rule_based_triage_*.{json,csv}` |
| Run A: strategies and physical evaluation | `python3 physical-bench/scripts/normalize_and_eval.py` and `strategies_eval.py` | `runs/2026-11-05_runA/eval_physical_bench.json`, `derived_strategies_eval.json` |
| Run B: strategies, z-score and IsolationForest | `python3 physical-bench/scripts/strategies_eval_B.py physical-bench/runs/2026-11-05_runB bench006B_20261105_201635` | `runs/2026-11-05_runB/derived_strategies_eval_B.json` |
| Run C: Table III (per-attacker rates) | `python3 physical-bench/scripts/strategies_eval_C.py physical-bench/runs/2026-11-05_runC bench006C_20261105_203622` | `runs/2026-11-05_runC/derived_strategies_eval_C.json` |
| Forest trained on one run, tested on the other | `python3 physical-bench/scripts/cross_run_rf.py` | `runs/2026-11-05_runB/derived_cross_run_rf.json` |
| Z-score detector, B-to-A direction | `python3 physical-bench/scripts/zscore_reverse_direction.py` | `runs/2026-11-05_runA/derived_zscore_reverse_direction.json` |
| Payload-suffix versus injection-rate ablation | `python3 physical-bench/scripts/suffix_rate_ablation.py` | `runs/2026-11-05_runC/derived_suffix_ablation.json` |
| Seed sweep of the forest rows and of the IsolationForest, and factor sweep of the z-score detector (v0.5.9) | `python3 physical-bench/scripts/sweeps_v059.py` | `runs/2026-11-05_runC/derived_sweeps_v059.json` |
| One-byte tamper test of the manifest (170 distinct files; run it on a scratch copy, it edits files in place and restores them) | `cp -r . /tmp/tamper_copy && cd /tmp/tamper_copy && python3 dataset/scripts/tamper_test.py` | prints `detected 170 of 170`, exit status 0 |
| Cost indicators (time, memory, host) | `bash bench/cost/measure_cost.sh` | `bench/cost/out/` (see `bench/cost/out/NOTE.md`) |

Not reproducible from this repository alone: the physical captures (they need the bench hardware), the HCRL frames
(Experiments 014-017: `analysis/scripts/import_hcrl.py` regenerates them from the official files, which are not
redistributed). The one-byte tamper test of the paper was run on v0.5.8; from v0.5.9 its script is `dataset/scripts/tamper_test.py`.

Windows checkouts: the repository stores files byte for byte (`.gitattributes`: `* -text`). Do not let git convert
line endings, or the hashes of the manifest will not match.
