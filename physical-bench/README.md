# Physical two-node CAN bench (Exp. 020--022)

Captures, firmware and evaluation scripts for the physical-bench experiments reported in the paper
(section "Physical CAN Bench Validation"). Everything here was produced on an isolated bench of our own
hardware. No vehicle, production ECU or operational system was involved, and the attack frames were sent only
on that bench bus. Do not connect this setup to a vehicle.

## Hardware and wiring

- ECU node: STM32 Nucleo-L476RG with an MCP2515/TJA1050 module (8 MHz crystal), SPI at 1 MHz, bus at 500 kbit/s.
- Monitor and attacker node: CANable V2.0 Pro (slcan firmware), driven from a PC with `python-can` (`slcan` interface).
- Module wiring: `VCC` to the Nucleo 5 V pin; `GND`; `CS` to D10; `SCK` to D13; `SI` to D11; `SO` to D12 through a
  voltage divider (1 kOhm in series, 2.2 kOhm from the junction to GND); `INT` not connected.
- Bus: `H` to `CANH`, `L` to `CANL`, common ground. Termination: module jumper J1 fitted and the CANable 120 Ohm switch ON.
  Header J3 (between the H and L markings) must stay without a jumper: a jumper there shorts H to L.
- The TJA1050 needs a 5 V supply. Powered from 3.3 V, the module received the injected frames but could not transmit
  (`runs/2026-11-05_3v3_short`).
- Firmware: `firmware/can_ecu.ino` (smooth speed profile, used in Exp. 021, 022 and the 3.3 V test) and
  `firmware/can_ecu_exp020_random_speed.ino` (random speed byte, used in Exp. 020). Both: STM32duino core 3.0.0, `mcp_can` 1.5.1, FQBN
  `STMicroelectronics:stm32:Nucleo_64:pnum=NUCLEO_L476RG`). It sends IDs 0x100, 0x120, 0x188 and 0x300 every
  20, 50, 100 and 200 ms and prints its receive counters on the ST-Link serial port once per second. Exp. 020 used a
  random speed byte (`27 + random(0, 66)`); Exp. 021, 022 and the 3.3 V test use the smooth profile in this file.

## Runs

| Directory | Exp. | Protocol | Injected / delivered | One-second windows |
|---|---|---|---|---|
| `runs/2026-11-05_runA` | 020 | 180/120/120/180 s baseline/spoofing/flooding/recovery; spoofing 50 Hz (speed 180-200), flooding 100 Hz random IDs; seed 2026110501 | 18,000 / 18,000 | 600 (360/120/120) |
| `runs/2026-11-05_runB` | 021 | same protocol, smooth ECU speed; seed 2026110502 | 18,000 / 18,000 | 600 (360/120/120) |
| `runs/2026-11-05_runC` | 022 | 60 s baseline, then six attackers of 45 s with 15 s recovery between; seed 2026110503 | 30,824 / 30,824 | 421 (151/135/135) |
| `runs/2026-11-05_3v3_short` | - | 4 x 10 s, module powered from 3.3 V | 1,500 received; 1 ECU frame seen by the monitor | - |

Exp. 022 attackers: spoofing at 5 Hz (180-200 km/h), flooding at 10 Hz (random IDs), spoofing at 50 Hz (95-110 km/h),
flooding at 100 Hz with eight unknown IDs (0x7E0-0x7E7), spoofing at 20 Hz (140-160 km/h), ID 0x000 at 500 Hz.

A CAN node does not receive its own frames. Injected frames are therefore logged at send time (`*_tx.log`), frames seen
on the bus are in `*_rx.log`, and delivery is checked against the receive counters that the victim ECU prints
(`*_nucleo_serial.txt`, difference between the first and the last counter).

## Files in each run

- `*_rx.log`, `*_tx.log`: `candump -L` style lines, `(epoch) can0 ID#DATA`.
- `*_phases.json`: start and end (epoch seconds), planned length, injection rate, injected frames and send errors per phase.
- `*_nucleo_serial.txt`: one line per second, `send= TEC= EFLG= rx= spoof= other=` (counters from the victim ECU).
- `derived_*.json`, `eval_physical_bench.json`: results written by the scripts.
- Not committed (the scripts generate them): `frames_normalized.csv` and a per-run `MANIFEST.sha256.json`.

## Reproduce the evaluation

Needs `numpy` and `scikit-learn`, plus `dataset/all_frames_normalized.csv` and `analysis/scripts/rf_baseline.py`
from this repository. Run in this order from the repository root (the scripts write the normalized CSVs that the
later ones read):

```bash
python3 physical-bench/scripts/normalize_and_eval.py
python3 physical-bench/scripts/strategies_eval.py
python3 physical-bench/scripts/strategies_eval_B.py physical-bench/runs/2026-11-05_runB bench006B_20261105_201635
python3 physical-bench/scripts/strategies_eval_C.py physical-bench/runs/2026-11-05_runC bench006C_20261105_203622
python3 physical-bench/scripts/cross_run_rf.py
```

Capturing needs the hardware plus `python-can` and `pyserial`: `bench_capture.py --out <prefix> [--port COM9]` for the
four-phase protocol and `bench_capture_variants.py --out <prefix>` for Exp. 022.

Check file integrity with `sha256sum -c MANIFEST.sha256` from this directory.

## Frozen scripts

`strategies_eval_B.py` and `strategies_eval_C.py` were frozen by file timestamp (modification times 2026-11-05 20:14:41 and
20:35:59, UTC-3, of the as-run files; the captures began at 20:16:35 and 20:36:22) and by as-run SHA-256 (`scripts/AS_RUN_SHA256.txt`). The hash list was published
in this repository on 2026-11-05 at 21:19, after the captures, so the timing is not independently timestamped. The
docstrings of the deposited copies state the intent of the freeze; they are not evidence of its timing. The as-run files
themselves are in `scripts/as_run/`; check them with
`cd scripts/as_run && grep -v '^#' ../AS_RUN_SHA256.txt | sha256sum -c` (they contain the server path of the project as a
constant). The copies in `scripts/` differ from the as-run versions only in path constants, made relative to the
repository, and re-running them reproduces the derived JSON files.

Post-hoc ablation (not a frozen strategy): `scripts/suffix_rate_ablation.py` writes
`runs/2026-11-05_runC/derived_suffix_ablation.json`. It separates the 6-byte payload suffix of the injected frames from
the injection rate in the augmentation recipe, with three seeds per variant. Removing the suffix keeps the 5 Hz and 20 Hz
spoofing detections in all seeds; the 50 Hz spoofing detection ranges from 0.14 to 1.0 across seeds, so the single
100 % reported for the augmented forest is one of several outcomes. Mixed injection rates detect the 50 Hz attacker in
all seeds but flag, on average, 37 to 39 % of recovery windows as attacks (one seed reached 100 %).

Run C evaluates only strategies defined before it. The cross-run forest of `cross_run_rf.py` and the strategies of
`strategies_eval.py` were chosen after seeing the data and are exploratory.

## Limits

One bench, one injector implementation per attacker, phase-level labels, and an ECU that reuses the synthetic IDs and the
speed byte of ID 0x100 but not the synthetic timing: it sends at fixed periods of 20, 50, 100 and 200 ms, whereas the
synthetic ECUs of Exp. 006 send three IDs every 50.4 ms and one every 403 ms. The augmentation used in `strategies_eval*.py`
and the injector share the payload tail of the spoofed 0x100 frames, so the spoofing results of that strategy do not
show that it generalizes to other payloads. The results show how the bench exposes shortcut learning in the triage
models; they do not measure detection performance on vehicles.

## Post-hoc check: reverse direction of the z-score detector

`scripts/zscore_reverse_direction.py` (written on 2026-12-23, after the paper's reviews; it changes no earlier file) applies the frozen
`zfit`/`zflag` of `strategies_eval_B.py` in four directions and writes `runs/2026-11-05_runA/derived_zscore_reverse_direction.json`.
Run it after the commands above. Result: fitted on the first 120 windows of run A it flags 100 % of the 360 normal windows of run B
(threshold 8.0); fitted on run B it flags 90.6 % (326 of 360) of the normal windows of run A (threshold 15.24), through the speed
standard deviation alone. The ECU speed profile is random in run A and smooth in runs B and C, so the failures coincide with that
change; no run isolates it. In-run references (fit and test on the same run) flag 0 % of the normal windows.

## Post-hoc sweeps of the forest seed and the z-score factor (v0.5.9)

`scripts/sweeps_v059.py` (written 2026-12-24, after the review of the paper; it changes no earlier file) re-runs the frozen
recipes of `strategies_eval_C.py` and `strategies_eval_B.py` with one constant changed: the forest `random_state`
(seeds 0-9; 42 is the reported seed) or the z-score factor (1.0, 1.5, 2.0 = frozen, 2.25, 2.5, 2.6, 2.7, 3.0, 4.0 instead of 2.0;
2.6 and 2.7 were added after the review of the draft, because the coarse grid hid where the run C loss starts). A third block
repeats the forest rows on runs A and B (S0, S1 without the speed-average features, S2 with the augmentation fixed at 2026)
and the IsolationForest of S3 over the same seeds. At seed 42 and factor 2.0 it reproduces the stored
`derived_strategies_eval_C.json`, `derived_strategies_eval.json`, `derived_strategies_eval_B.json` and
`derived_zscore_reverse_direction.json` (14 checks in the `consistency` block of the output; exit status 1 otherwise).
Run it after the five commands above and `zscore_reverse_direction.py`; it writes `runs/2026-11-05_runC/derived_sweeps_v059.json`
(its console output is in `derived_sweeps_v059_stdout.txt`, one to two minutes on one 8-vCPU host). Software of the deposited
output: Python 3.12.3, numpy 2.4.6, scikit-learn 1.9.0; other versions can give other forests.

Forest rows, seeds 0-9, fraction of each attacker's 44 windows decided correctly (S5, S20, S50: spoofing at 5, 20, 50 Hz;
F10, F100: flooding at 10 and 100 Hz; D: ID 0x000 at 500 Hz); recovery false positives were 0 in every seed:

- RF synthetic: S5, S20, S50, F10 and D are 0 in all 10 seeds; F100 ranges 0.0 to 1.0 (median 0.78; 1.0 in 1 seed, 0.0 in 4).
- RF synthetic + injection augmentation (augmentation seed fixed at 2026): S5 and S20 are 1.0 in all 10 seeds; S50 ranges
  0.023 to 1.0 (median 0.91; 1.0 in 2 seeds); F100 ranges 0.955 to 1.0 (1.0 in 9 seeds); F10 and D are 0 in all seeds.
  With the augmentation seed set equal to the forest seed: S50 0.023 to 1.0 (median 0.97; 1.0 in 5 seeds); F100 0.773 to 1.0 (1.0 in 8 seeds).
- RF physical (runs A + B): the same values in all 10 seeds (S50, F100 and D 1.0; the others 0.0).

Z-score detector, fraction of normal windows flagged (the first 120 windows of the fitting run; run C: 60 windows of
run C or the first 120 of run B):

| factor | A to B | B to A | run C, fit on B: S5 / S20 / S50 detected |
|---|---|---|---|
| 1.0 | 1.000 | 1.000 | 1.0 / 1.0 / 1.0 |
| 1.5 | 1.000 | 1.000 | 1.0 / 1.0 / 1.0 |
| 2.0 (frozen) | 1.000 | 0.906 | 1.0 / 1.0 / 1.0 |
| 2.25 | 1.000 | 0.356 | 1.0 / 1.0 / 1.0 |
| 2.5 | 0.997 | 0.033 | 1.0 / 1.0 / 1.0 |
| 2.6 | 0.997 | 0.000 | 1.0 / 1.0 / 0.886 |
| 2.7 | 0.997 | 0.000 | 1.0 / 1.0 / 0.477 |
| 3.0 | 0.997 | 0.000 | 1.0 / 1.0 / 0.432 |
| 4.0 | 0.533 | 0.000 | 0.659 / 0.727 / 0.273 |

Run C fitted on its own first 60 windows flagged no recovery window and every attacker window at every factor. All attack
windows of runs A and B are flagged at every factor. The in-run false-positive rate of run A is 0.003 at factor 1.0 and
0 above. A to B flags at least 53 % of run B's normal windows at every factor tested (1.0 to 4.0). B to A falls to 3.3 % at
2.5 with no loss on run C and to 0 at 2.6, where the detector fitted on run B already loses part of run C's 50 Hz spoofing
(0.886; 0.477 at 2.7, 0.432 at 3.0); at 4.0 it also loses part of the 5 and 20 Hz spoofing (0.659, 0.727). So no factor tried
gives both no false positive on run A and every attacker of run C.

Runs A and B, same seeds (seed 42 = reported; range over seeds 0-9). No spoofing window is detected by the synthetic forest
(S0) or by the forest without the speed-average features (S1) in any seed, on either run; with the injection augmentation
(S2) all spoofing windows are detected in every seed, on either run. S0 flooding recall on runs A and B is 1.0 at seed 42 and
down to 0.81 (A) and 0.88 (B) in other seeds. IsolationForest (fitted on the first 120 baseline windows; the paper's
single-seed numbers are seed 42): run A spoofing 0.975 at seed 42, 0.075 to 1.0 over seeds 0-9 (0.075 in one seed, the
other nine 0.95 to 1.0); run B spoofing 0.483 at seed 42, 0.95 to 0.975 over seeds 0-9; flooding 0.017 to 0.158 (A) and 0 to
0.008 (B); held-out normal windows flagged 0.004 to 0.0125 (A) and 0 (B). The seeds vary only the model initialisation, not
the capture: all numbers come from the same 600 windows per run.
