# thermal-comfort-selection

Does selecting thermal-sensation (TSV) models by prediction metrics such as QWK pick the model that
best matches occupants' observed thermal preference? Data: ASHRAE Global Thermal Comfort Database II v2.1.0.

| Folder | Content |
|---|---|
| `inventory/` | Data inventory: paired TSV–preference coverage, study regimes, heterogeneity |
| `pilot/` | Nested, publication-grouped pilot (exploratory; pre-registration, code, results) |
| `generalization/` | Pre-registered source hold-out experiment for thermal preference (v1, single seed) |
| `full/` | Pre-registered full experiment v2: 5 repeats, 8 candidate models, selection regret (H3) |
| `sensitivity/` | Post hoc contributor-grouped sensitivity (protocol committed before code) |
| `extensions/` | Pre-registered v3: outdoor temperature, ASHRAE 55 adaptive rule, few local labels |
| `adaptive/` | Pre-registered v4: adaptive-comfort deviation as a feature, wider outdoor coverage |
| `external/` | Pre-registered v5: external validation on the independent Chinese Thermal Comfort Dataset (sensation target), simulation |

Raw data is not stored here. Scripts download it from the official repository:
https://github.com/CenterForTheBuiltEnvironment/ashrae-db-II

```bash
python -m pip install -r requirements.txt
python inventory/inventory.py --out inventory/results --raw-dir raw
python pilot/pilot.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out pilot/results
```

Status: pilot (exploratory) G1 not supported. Pre-registered source hold-out experiment: HA, HB, HC all passed
(see `generalization/RESULTS.md`). Run: `python generalization/run.py --measurements ... --metadata ... --out generalization/results`.
Full experiment v2 (`full/RESULTS.md`): H1 optimism gap +4.99 pp and H2 skill over always-"no change" +5.58 pp passed;
H3 selection regret +0.20 pp did not pass. Run: `python full/run.py --measurements ... --metadata ... --out full/results`.
Post hoc contributor grouping (`sensitivity/RESULTS.md`): M(P) − M(C) = −0.43 pp [−1.10, 0.21]; conclusions unchanged.
Extensions v3 (`extensions/RESULTS.md`): H5 outdoor temperature under P −0.09 pp (not passed; raises record-wise optimism),
H6 model over local majority (k=20) +5.48 pp passed, H7 prior-shift calibration −0.81 pp not passed; untrained adaptive rule ≈ model on new sources.
Adaptive v4 (`adaptive/RESULTS.md`, 30 publications): H8 deviation feature under P +0.13 pp [−1.19, 1.34] and
H9 model over adaptive rule +1.30 pp [−0.52, 3.40] not passed; optimism 5.2–5.7 pp for every feature set.
External v5 (`external/RESULTS.md`; CTCD from https://osf.io/d465n/, not stored here): record-wise estimate overstates
accuracy on the independent database by 10.4 pp [5.6, 15.5] (H10 passed), publication-grouped estimate within 1.3 pp
(H11 passed); optimism within CTCD 7.6 pp (H13 passed); untrained adaptive rule beats the transferred model by 10.2 pp.
