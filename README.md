# thermal-comfort-selection

Does selecting thermal-sensation (TSV) models by prediction metrics such as QWK pick the model that
best matches occupants' observed thermal preference? Data: ASHRAE Global Thermal Comfort Database II v2.1.0.

| Folder | Content |
|---|---|
| `inventory/` | Data inventory: paired TSV–preference coverage, study regimes, heterogeneity |
| `pilot/` | Nested, publication-grouped pilot (pre-registration, code, results) |

Raw data is not stored here. Scripts download it from the official repository:
https://github.com/CenterForTheBuiltEnvironment/ashrae-db-II

```bash
python -m pip install -r requirements.txt
python inventory/inventory.py --out inventory/results --raw-dir raw
python pilot/pilot.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out pilot/results
```

Status: pilot finished (see `pilot/PILOT_RESULTS.md`). Primary hypothesis (G1) not supported; framing under review.
