# thermal-comfort-selection

Does selecting thermal-sensation (TSV) models by prediction metrics such as QWK pick the model that
best matches occupants' observed thermal preference? Data: ASHRAE Global Thermal Comfort Database II v2.1.0.

| Folder | Content |
|---|---|
| `inventory/` | Data inventory: paired TSV–preference coverage, study regimes, heterogeneity |
| `pilot/` | Nested, publication-grouped pilot (exploratory; pre-registration, code, results) |
| `generalization/` | Pre-registered source hold-out experiment for thermal preference |

Raw data is not stored here. Scripts download it from the official repository:
https://github.com/CenterForTheBuiltEnvironment/ashrae-db-II

```bash
python -m pip install -r requirements.txt
python inventory/inventory.py --out inventory/results --raw-dir raw
python pilot/pilot.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out pilot/results
```

Status: pilot (exploratory) G1 not supported. Pre-registered source hold-out experiment: HA, HB, HC all passed
(see `generalization/RESULTS.md`). Run: `python generalization/run.py --measurements ... --metadata ... --out generalization/results`.
