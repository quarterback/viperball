# Elect restart study data

See [AAR](AAR.md) for the owner decisions, local restart study, separately supplied engine trial, interpretation and statistical contract.

## Files

- [elect_return_study.py](elect_return_study.py): original executed Python experiment, with frozen roster-derived inputs. Byte-for-byte copy.
- [elect_restart_summary.csv](elect_restart_summary.csv): all 225 aggregate conditions transferred through a CSV-reading connector. Numeric formatting is normalized by that connector (some final floating-point digits differ); the original script reproduces the original file.
- [engine_trial_400_games.csv](engine_trial_400_games.csv): full set of aggregates supplied by the separate engine agent. Control elect counts are zero because elects were disabled; blank means not applicable. Percentages are percentages, not fractions. The agent did not supply raw game logs or its uncommitted test code.
- [verify_study.py](verify_study.py): verifies reproduction in a temporary directory; tests condition counts, results, and the original byte hashes under NumPy 2.3.5.

The original 40,950-row pairing CSV (5,411,451 bytes) was too large for the connector's CSV reader, which exposes only the first 1,000 data rows. Rather than commit a truncated file, retain the complete generator and its fixed seed, with the original output hash. The data are fully reproducible without fetching any rosters. The original study was rerun locally with NumPy 2.3.5 and both CSVs matched byte for byte.

## Reproduce

From this directory:

```sh
python -m pip install numpy==2.3.5
python verify_study.py
python elect_return_study.py
```

The verification step does not overwrite the committed summary. The last command regenerates both original CSV files in this directory (including the original summary, which can differ in final floating-point digits from the archived normalized CSV).

Original SHA-256:

| File | Bytes | SHA-256 |
|---|---:|---|
| elect_return_study.py | 12410 | 2f3e647e3f933fe076b9a58ede7897bbd79424c9e74c01cfa65aececec7f776a |
| elect_restart_summary.csv | 42401 | 1bb2e25ec48a1ae6aae36dc6c40f58ab16281b2bebe35dae5fcbdcbc00d18feb |
| elect_restart_pairings.csv | 5411451 | 10c7e49c67ac4f7d31f3b5b962af0ddc7fe70096178212ef3f9c3258b8837c26 |

## Data dictionary

Each pairing row identifies an ordered kicker/receiver pair and a condition: launch, scenario, OOB penalty, accidental OOB probability, offered Delta spot. The reported kick action minimizes the receiver's expected restart value. Expected gain is the resulting mean restart value less the historical offensive drive value of accepting the offered spot. The paired row's mean start is conditional on a receiving drive. Better/worse spot, Discount, lost muff, pindown, OOB and value-beats-Delta rates are fractions of all draws, with spot indicators requiring a resulting receiving drive.

Each summary condition weights 182 ordered pairings equally. Election rate is the fraction with gain strictly above 0.05 points; positive rate is strictly above zero. Mean gain all is the average if all pairs elect; mean gain option averages max(gain, 0), not the thresholded policy. Mean gain if elect, kick OOB share, mean start and outcome rates use only pairs clearing 0.05. Empty elected populations are represented by zero in those fields; that zero is not a measured rate. Kick OOB share is the fraction of elected pairs choosing deliberate OOB; total OOB includes accidental outcomes. Worst/best/median gain summarize all pairings. These are model outputs, not full-game rates or independently observed match outcomes.

The local model uses the current own-10 Delta floor. Its threshold and coefficients are experimental, not official rules. The engine-trial CSV is a distinct source; do not combine the two datasets into a common sample.
