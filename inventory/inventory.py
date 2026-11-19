#!/usr/bin/env python3
"""ASHRAE DB II v2.1.0 inventory for the thermal-sensation/preference study.

No imputation, learned model, data split, or causal/energy claims are made here.
Run with: python inventory.py --out results
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd

BASE = "https://raw.githubusercontent.com/CenterForTheBuiltEnvironment/ashrae-db-II/master/v2.1.0"
SOURCES = {
    "measurements": (f"{BASE}/db_measurements_v2.1.0.csv.gz", "db_measurements_v2.1.0.csv.gz"),
    "metadata": (f"{BASE}/db_metadata.csv", "db_metadata.csv"),
}
COVARIATES = ["ta", "tr", "rh", "vel", "met", "clo"]
OPTIONAL = ["top", "t_out", "t_out_isd", "t_mot_isd", "timestamp", "subject_id"]
GROUPS = ["publication", "contributor", "climate", "building_type", "cooling_type", "country", "season", "building_id_inf"]
PREFS = ["cooler", "no change", "warmer"]


def download_if_needed(value: str | None, key: str, raw_dir: Path) -> Path:
    if value:
        path = Path(value).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"{key} file not found: {path}")
        return path
    raw_dir.mkdir(parents=True, exist_ok=True)
    url, fname = SOURCES[key]
    dst = raw_dir / fname
    if dst.is_file() and dst.stat().st_size > 0:
        return dst
    print(f"Downloading official {key}: {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ThermalComfortInventory/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=100) as resp, dst.open("wb") as out:
            while True:
                data = resp.read(1024 * 1024)
                if not data:
                    break
                out.write(data)
    except Exception:
        dst.unlink(missing_ok=True)
        raise
    return dst


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def normalize_pref(s: pd.Series) -> pd.Series:
    v = s.astype("string").str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    # Strict on purpose: non-standard labels must be reported, not silently recoded.
    return v.where(v.isin(PREFS))


def normalize_tsv(s: pd.Series) -> pd.Series:
    n = pd.to_numeric(s, errors="coerce")
    good = n.notna() & (n >= -3) & (n <= 3) & np.isclose(n, np.round(n), atol=1e-10)
    return n.where(good).astype("Int64")


def csv(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False, encoding="utf-8-sig")


def n_unique(s: pd.Series) -> int:
    return int(s.nunique(dropna=True))


def subgroup_tables(df: pd.DataFrame, out: Path) -> None:
    for col in GROUPS + ["study_id"]:
        if col not in df.columns:
            continue
        group = df[col].astype("string").fillna("[MISSING]")
        tmp = df.assign(__group=group)
        result = (tmp.groupby("__group", dropna=False, sort=False)
                  .agg(records=("_row", "size"), valid_tsv=("has_tsv", "sum"),
                       valid_preference=("has_preference", "sum"),
                       paired=("paired", "sum"),
                       paired_ta_rh=("paired_ta_rh", "sum"),
                       paired_full_six=("paired_full_six", "sum"),
                       buildings=("building_id", n_unique))
                  .reset_index().rename(columns={"__group": col})
                  .sort_values(["paired", "records"], ascending=False))
        result["paired_pct"] = (100 * result.paired / result.records).round(2)
        csv(result, out / f"by_{col}.csv")


def main() -> None:
    pa = argparse.ArgumentParser(description="ASHRAE II v2.1.0 missingness & study audit")
    pa.add_argument("--measurements", help="Local official .csv or .csv.gz; otherwise download official v2.1.0")
    pa.add_argument("--metadata", help="Local official .csv; otherwise download official v2.1.0")
    pa.add_argument("--out", default="results", help="Output directory, default: results")
    pa.add_argument("--raw-dir", default="raw", help="Cache directory for downloaded official files")
    pa.add_argument("--ctcd", help="Optional local CTCD CSV for column/coverage probe ONLY (not an independent test claim)")
    args = pa.parse_args()
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    meas_path = download_if_needed(args.measurements, "measurements", Path(args.raw_dir))
    meta_path = download_if_needed(args.metadata, "metadata", Path(args.raw_dir))
    print("Loading ASHRAE v2.1.0 files...", flush=True)
    d = pd.read_csv(meas_path, low_memory=False)
    m = pd.read_csv(meta_path, low_memory=False)
    d.columns = d.columns.str.strip()
    m.columns = m.columns.str.strip()
    essential = {"building_id", "thermal_sensation", "thermal_preference"}
    absent = sorted(essential - set(d.columns))
    if absent:
        raise RuntimeError(f"Missing measurement columns: {absent}. Check DB version.")
    absent_meta = sorted({"building_id", "publication"} - set(m.columns))
    if absent_meta:
        raise RuntimeError(f"Missing metadata columns: {absent_meta}")
    for name, frame in [("measurement", d), ("metadata", m)]:
        frame["building_id"] = pd.to_numeric(frame["building_id"], errors="coerce").astype("Int64")
        if name == "metadata" and frame["building_id"].duplicated().any():
            raise RuntimeError("Metadata has nonunique building_id; merge would multiply observations.")
    nrows = len(d)
    # Metadata has season only in measurement file, and the remainder of the grouping features in metadata.
    metacols = [col for col in GROUPS if col != "season" and col in m.columns]
    d = d.merge(m[["building_id"] + metacols], on="building_id", how="left", validate="many_to_one", indicator="_join")
    d["_row"] = np.arange(len(d))
    d["tsv"] = normalize_tsv(d.thermal_sensation)
    d["preference"] = normalize_pref(d.thermal_preference)
    d["has_tsv"] = d.tsv.notna()
    d["has_preference"] = d.preference.notna()
    d["paired"] = d.has_tsv & d.has_preference
    for col in COVARIATES + OPTIONAL:
        if col not in d.columns:
            d[col] = np.nan
    for col in COVARIATES:
        d[f"has_{col}"] = pd.to_numeric(d[col], errors="coerce").notna()
    d["paired_ta_rh"] = d.paired & d.has_ta & d.has_rh
    d["paired_full_six"] = d.paired & d[[f"has_{x}" for x in COVARIATES]].all(axis=1)
    d["has_core_six"] = d[[f"has_{x}" for x in COVARIATES]].all(axis=1)
    if "publication" in d.columns:
        pub = d.publication.astype("string").str.strip()
        pub = pub.mask(pub.str.lower().isin(["na", "n/a", "none", "nan", "", "unknown"]).fillna(True))
        d["study_id"] = pub
    else:
        d["study_id"] = pd.Series(pd.NA, index=d.index, dtype="string")
    # Unattributed records are NEVER used as an independent study; a building is not a publication.
    d["has_verified_study"] = d.study_id.notna()

    print("Computing inventory...", flush=True)
    paired = d[d.paired]
    n_classes = len(paired)
    counts = {
        "all_records": int(nrows),
        "joined_metadata_records": int((d._join == "both").sum()),
        "without_metadata_records": int((d._join == "left_only").sum()),
        "valid_tsv": int(d.has_tsv.sum()),
        "valid_preference": int(d.has_preference.sum()),
        "paired_tsv_preference": int(d.paired.sum()),
        "tsv_only": int((d.has_tsv & ~d.has_preference).sum()),
        "preference_only": int((~d.has_tsv & d.has_preference).sum()),
        "neither": int((~d.has_tsv & ~d.has_preference).sum()),
        "paired_ta_rh": int(d.paired_ta_rh.sum()),
        "paired_full_six": int(d.paired_full_six.sum()),
        "all_valid_tsv_with_full_six": int((d.has_tsv & d.has_core_six).sum()),
        "paired_with_known_study": int((d.paired & d.has_verified_study).sum()),
        "paired_without_study": int((d.paired & ~d.has_verified_study).sum()),
        "unique_buildings_total": n_unique(d.building_id),
        "unique_buildings_paired": n_unique(paired.building_id),
        "distinct_known_publications_total": n_unique(d.study_id),
        "distinct_known_publications_paired": n_unique(paired.study_id),
        "unrecognized_nonmissing_preference": int((d.thermal_preference.notna() & ~d.has_preference).sum()),
        "invalid_nonmissing_tsv": int((d.thermal_sensation.notna() & ~d.has_tsv).sum()),
    }
    covrows = []
    for col in COVARIATES + OPTIONAL:
        nonempty = d[col].notna()
        covrows.append({"field": col,"present_in_file": col in pd.read_csv(meas_path, nrows=0).columns,
                        "all_nonmissing": int(nonempty.sum()),
                        "paired_nonmissing": int((nonempty & d.paired).sum()),
                        "paired_nonmissing_pct": round(100 * (nonempty & d.paired).sum() / max(1, n_classes), 2)})
    csv(pd.DataFrame(covrows), out / "field_coverage.csv")
    csv(pd.DataFrame([{"metric": k, "count": v} for k, v in counts.items()]),out / "counts.csv")
    ctab = pd.crosstab(paired.tsv, paired.preference, dropna=False).reindex(index=list(range(-3, 4)), columns=PREFS, fill_value=0)
    csv(ctab.rename_axis("tsv").reset_index(), out / "tsv_preference_counts.csv")
    prow = ctab.div(ctab.sum(axis=1).replace(0, np.nan), axis=0) * 100
    csv(prow.round(2).rename_axis("tsv").reset_index(), out / "tsv_preference_row_percent.csv")
    subgroup_tables(d, out)
    # Two missingness regimes at the publication level, so auxiliary TSV data cannot be mistaken for MCAR samples.
    shift = d.assign(known_publication=d.study_id.fillna("[UNKNOWN PUBLICATION]"))
    shift = (shift.groupby("known_publication", dropna=False)
             .agg(records=("_row", "size"), tsv_only=("has_tsv", lambda x: 0),
                  paired=("paired", "sum"), valid_tsv=("has_tsv", "sum"), valid_preference=("has_preference", "sum"),
                  buildings=("building_id", n_unique))
             .reset_index().rename(columns={"known_publication": "study_id"}))
    shift["tsv_only"] = shift["valid_tsv"] - shift["paired"]
    shift["paired_rate_given_tsv_pct"] = (100 * shift.paired / shift.valid_tsv.replace(0, np.nan)).round(2)
    shift["study_regime"] = np.select(
        [(shift.paired > 0) & (shift.tsv_only > 0), (shift.paired > 0) & (shift.tsv_only == 0),
         (shift.paired == 0) & (shift.tsv_only > 0)],
        ["mixed paired+TSV-only", "paired-only among valid TSV", "TSV-only"], default="no valid TSV")
    csv(shift.sort_values("records", ascending=False), out / "study_missingness_regimes.csv")
    d["label_regime"] = np.select([d.paired, d.has_tsv, d.has_preference], ["paired", "tsv_only", "preference_only"], default="neither")
    for attr in ["climate", "cooling_type", "building_type", "country", "season"]:
        if attr in d.columns:
            ct = pd.crosstab(d[attr].astype("string").fillna("[MISSING]"), d.label_regime)
            csv(ct.reset_index().rename(columns={attr: "group"}), out / f"label_regime_by_{attr}.csv")
    invalid_pref = d.loc[d.thermal_preference.notna() & ~d.has_preference, "thermal_preference"].astype("string").value_counts().head(30)
    invalid_tsv = d.loc[d.thermal_sensation.notna() & ~d.has_tsv, "thermal_sensation"].astype("string").value_counts().head(30)
    csv(invalid_pref.rename_axis("raw_preference").reset_index(name="count"),out / "unrecognized_preference_values.csv")
    csv(invalid_tsv.rename_axis("raw_tsv").reset_index(name="count"),out / "invalid_tsv_values.csv")
    provenance = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "dataset": "ASHRAE Global Thermal Comfort Database II v2.1.0",
                  "source_urls": {key: SOURCES[key][0] for key in SOURCES},
                  "source_files": {"measurements": {"path": str(meas_path),"sha256": sha256(meas_path)},
                                   "metadata": {"path": str(meta_path), "sha256": sha256(meta_path)}},
                  "counts": counts,
                  "assumptions": ["Strict labels: TSV integer -3..+3; preference cooler/no change/warmer.",
                                  "Study defined by nonempty publication string; missing publications not treated as independent studies.",
                                  "No imputation; all counts are raw observational availability.",
                                  "Labels collected in the same observation are not independent survey measurements.",
                                  "No assertion of CTCD independence or overlap-free evaluation."]}
    if args.ctcd:
        ctcd = Path(args.ctcd).expanduser().resolve()
        if not ctcd.exists():
            raise FileNotFoundError(ctcd)
        c = pd.read_csv(ctcd, low_memory=False, encoding="utf-8-sig")
        csv(pd.DataFrame({"column": c.columns, "nonmissing": [int(c[k].notna().sum()) for k in c.columns],
                          "unique_nonmissing": [int(c[k].nunique(dropna=True)) for k in c.columns]}), out / "ctcd_schema_probe.csv")
        provenance["ctcd_schema_probe"] = {"path": str(ctcd), "sha256": sha256(ctcd), "rows": int(len(c)),
                                              "columns": int(len(c.columns)),
                                              "warning": "Raw schema probe only; no harmonization, record deduplication, or independence claim."}
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = ["# ASHRAE DB II v2.1.0 — İlk veri envanteri", "", "## Ana sayımlar", "",
               "| Gösterge | Kayıt |", "|---|---:|"]
    for key, value in counts.items():
        summary.append(f"| {key} | {value:,} |")
    summary += ["", "## TSV × tercih tablosu (sayımlar)", "", ctab.to_markdown(), "",
                "## Metodoloji uyarıları", "",
                "- `publication` boşsa kaydı bağımsız çalışma olarak sayma; yayımlanmış çalışma kimliğini araştır.",
                "- Tam 6 fiziksel değişken (ta, tr, rh, vel, met, clo) ayrı raporlanır; daha hafif alt-küme (ta + rh) da korunur.",
                "- ASHRAE içinde eşleşmiş ve yalnızca TSV etiketli çalışmaların örnek dağılımlarını karşılaştır.",
                "- Eşleşmiş kayıtlar model seçiminde ayrılmış test katına asla bilgi taşıyamaz.",
                "- CTCD bağımsız sayılmadan önce kaynak çalışmalar ve olası mükerrer kayıtlar ayrıca incelenmeli.",
                "- Bu envanter karar başarısı veya enerji tasarrufu hakkında deneysel sonuç içermez.", ""]
    (out / "README_RESULTS.md").write_text("\n".join(summary), encoding="utf-8")
    print(json.dumps(counts, indent=2, ensure_ascii=False))
    print(f"Results: {out}")

if __name__ == "__main__":
    main()
