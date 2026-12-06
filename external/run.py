#!/usr/bin/env python3
"""Pre-registered v5, parts A and B (see external/PREREG.md).

A  DB II (China excluded) -> CTCD external validation, 3-class sensation target
B  within-CTCD replication: record-wise vs source-grouped nested CV

Usage:
  python external/run.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv \
      --ctcd "path/to/Final dataset.csv" --out external/results
  python external/run.py ... --reps 1 --max-per-src 150 --out /tmp/smoke      # smoke test
"""
from __future__ import annotations
import argparse, importlib.util, json, re, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import StratifiedKFold, GroupKFold
from sklearn.metrics import f1_score, balanced_accuracy_score

ROOT = Path(__file__).resolve().parents[1]
def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s)
    sys.modules[name] = m; s.loader.exec_module(m); return m
ext = _load("ext", ROOT / "extensions" / "run.py")
pilot = ext.pilot
NUM = pilot.NUM
CAT_A = ["cooling_type", "building_type", "season"]
CAT_B = CAT_A + ["climate"]
MIN_N, B_ITER = 50, 2000
T_START = time.time()
DEVIATIONS = []


# ---------------------------------------------------------------- data
def sens_class(t):
    t = np.asarray(t, float)
    return np.where(t < -0.5, 0, np.where(t > 0.5, 2, 1))


def load_db2(meas, meta):
    d = pd.read_csv(meas, low_memory=False)
    m = pd.read_csv(meta, low_memory=False)
    d = d.merge(m[["building_id", "publication", "building_type", "cooling_type", "country"]],
                on="building_id", how="left", validate="many_to_one")
    d["tsv"] = pd.to_numeric(d.thermal_sensation, errors="coerce")
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["publication"] = d.publication.astype("string").str.strip()
    china = d.country.astype("string").str.lower().str.contains("china").fillna(False)
    keep = d.tsv.between(-3, 3) & d[NUM].notna().all(axis=1) & d.publication.notna() & ~china
    d = d[keep].reset_index(drop=True)
    for c in CAT_A:
        d[c] = d[c].astype("string").str.strip().fillna("missing")
    d["y"] = sens_class(d.tsv)
    d["source"] = d.publication
    return d


MODE_AC = {"Convection cooling", "Convection heating", "Radiant floor cooling", "Floor radiation + fan coil",
           "Split air conditioner", "Cold radiation ceiling cooling", "Air conditioning heating", "Air conditioner + fan"}
MODE_NV = {"Naturally Ventilated", "Radiator heating", "Radiant floor heating", "Furnace heating",
           "Ceiling capillary heating", "self-heating", "Small electric heater heating"}
BTYPE = {"Office": "office", "Educational": "classroom", "Educationnal": "classroom",
         "Residential": "multifamily housing", "Dormitory": "multifamily housing", "Rural residence": "others"}


def _map(s, table, name, default="missing"):
    out = s.map(table)
    miss = sorted(set(s[out.isna()].dropna().unique()) - {"Others"})
    if miss:
        DEVIATIONS.append(f"{name}: unmapped values {miss} -> {default}")
    return out.fillna(default)


def load_ctcd(folder):
    files = sorted(Path(folder).glob("Chinese Thermal Comfort Dataset Class *.csv"))
    assert len(files) == 3, files
    raw = pd.concat([pd.read_csv(f, encoding="gbk", header=None, skiprows=2, low_memory=False).iloc[:, :53]
                     for f in files], ignore_index=True)
    num = lambda c: pd.to_numeric(raw[c].astype(str).str.strip(), errors="coerce")
    mean3 = lambda cols: pd.concat([num(c) for c in cols], axis=1).mean(axis=1)
    s = lambda c: raw[c].astype("string").str.strip()
    d = pd.DataFrame({"ta": mean3([24, 29, 34]), "rh": mean3([25, 30, 35]), "vel": mean3([26, 31, 36]),
                      "clo": num(21), "met": num(22), "tsv": num(18), "top": num(41), "pmv": num(44),
                      "t_month": num(48)})
    contrib = s(3).str.replace(r"\s+", " ", regex=True).str.replace("’", "'")
    d["source"] = contrib + " | " + s(5)
    mode = s(10)
    d["cooling_type"] = np.where(mode.isin(MODE_AC), "air conditioned",
                                 np.where(mode.isin(MODE_NV), "naturally ventilated", "missing"))
    extra = sorted(set(mode.dropna()) - MODE_AC - MODE_NV - {"Others"})
    if extra:
        DEVIATIONS.append(f"operation mode: unmapped {extra} -> missing")
    d["building_type"] = _map(s(7), BTYPE, "building_type")
    month = pd.to_datetime(raw[2], errors="coerce").dt.month
    sea = s(4).fillna("").to_numpy(dtype=object); mode = mode.fillna("")
    sea = pd.Series(sea)
    d["season"] = np.where(sea.eq("Winter Season"), "winter", np.where(sea.eq("Summer Season"), "summer",
                  np.where(sea.eq("Transition Season"), np.where(month <= 6, "spring", "autumn"), "missing")))
    d["climate"] = s(6).str.replace("Sever cold", "Severe cold", regex=False).fillna("missing")
    d = d[d.tsv.between(-3, 3) & d[NUM].notna().all(axis=1)].reset_index(drop=True)
    for c in CAT_B:
        d[c] = d[c].astype("string").fillna("missing")
    d["y"] = sens_class(d.tsv)
    return d


# ---------------------------------------------------------------- models
class Prob:
    def __init__(self, est, cat):
        self.est, self.cat = est, cat
    def fit(self, X, y):
        tr = [("num", StandardScaler(), NUM)]
        if self.cat:
            tr.append(("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), self.cat))
        self.m = make_pipeline(ColumnTransformer(tr), self.est).fit(X, y); return self
    def proba(self, X):
        return pilot.full_proba(self.m, X, 3)


def pool(cat):
    return {n: (lambda f=f: Prob(f(), cat)) for n, f in ext.estimators().items()}


def splitter(scheme, k, seed):
    if scheme == "R":
        return lambda d: StratifiedKFold(k, shuffle=True, random_state=seed).split(d, d.y)
    return lambda d: GroupKFold(k, shuffle=True, random_state=seed).split(d, d.y, d.source.to_numpy())


def src_macro(correct, src, min_n=MIN_N):
    s = pd.Series(correct).groupby(np.asarray(src))
    n, a = s.size(), s.mean()
    return float(a[n >= min_n].mean())


def inner_select(d, C, scheme, seed):
    inner = list(splitter(scheme, 3, seed)(d))
    y, sc = d.y.to_numpy(), {}
    for name, fac in C.items():
        dec = np.zeros(len(d), int)
        for a, b in inner:
            dec[b] = fac().fit(d.iloc[a], y[a]).proba(d.iloc[b]).argmax(1)
        sc[name] = src_macro(dec == y, d.source)
    return max(sc, key=sc.get), sc


def nested(d, C, scheme, seed_base, log, tag):
    y = d.y.to_numpy()
    M, T0 = np.full(len(d), -1), np.full(len(d), -1)
    for f, (tr, te) in enumerate(splitter(scheme, 5, seed_base)(d)):
        dtr = d.iloc[tr].reset_index(drop=True)
        best, sc = inner_select(dtr, C, scheme, seed_base + 10 + f)
        M[te] = C[best]().fit(dtr, y[tr]).proba(d.iloc[te]).argmax(1)
        T0[te] = np.bincount(y[tr], minlength=3).argmax()
        log.append({"tag": tag, "scheme": scheme, "fold": f, "selected": best, **{f"inner_{k}": round(v, 4) for k, v in sc.items()}})
        print(f"  {tag} {scheme} fold{f} selected={best} t={time.time()-T_START:.0f}s", flush=True)
    return M, T0


def full_fit(d, C, scheme, seed, log, tag):
    best, sc = inner_select(d, C, scheme, seed)
    log.append({"tag": tag, "scheme": scheme, "fold": "full", "selected": best, **{f"inner_{k}": round(v, 4) for k, v in sc.items()}})
    print(f"  {tag} {scheme} full selected={best} t={time.time()-T_START:.0f}s", flush=True)
    return C[best]().fit(d, d.y.to_numpy())


# ---------------------------------------------------------------- evaluation
def per_src(d, preds, min_n=MIN_N):
    """preds: list over reps of prediction arrays -> per-source accuracy averaged over reps, and per-rep macro."""
    y, g = d.y.to_numpy(), d.source.to_numpy()
    size = pd.Series(g).value_counts(); keep = np.sort(size[size >= min_n].index.to_numpy())
    M = [pd.Series(p == y).groupby(g).mean().loc[keep] for p in preds]
    return pd.concat(M, axis=1).mean(axis=1), [m.mean() for m in M]


def boot_external(eR, eP, xR, xP):
    """eR/eP: per-DB-II-publication accuracies (aligned); xR/xP: per-CTCD-source accuracies (aligned)."""
    rng = np.random.default_rng(0)
    eR, eP, xR, xP = (np.asarray(v, float) for v in (eR, eP, xR, xP))
    i = rng.integers(0, len(eR), (B_ITER, len(eR))); j = rng.integers(0, len(xR), (B_ITER, len(xR)))
    bER, bEP, bXR, bXP = eR[i].mean(1), eP[i].mean(1), xR[j].mean(1), xP[j].mean(1)
    h10 = bER - bXR; h11 = np.abs(bER - bXR) - np.abs(bEP - bXP)
    pt10 = eR.mean() - xR.mean(); pt11 = abs(eR.mean() - xR.mean()) - abs(eP.mean() - xP.mean())
    row = lambda lab, pt, bs: {"comparison": lab, "diff_pp": 100 * pt, "ci_lo_pp": 100 * np.percentile(bs, 2.5),
                               "ci_hi_pp": 100 * np.percentile(bs, 97.5)}
    return [row("H10: est_R - ext_R", pt10, h10), row("H11: |est_R-ext_R| - |est_P-ext_P|", pt11, h11),
            row("est_P - ext_P", eP.mean() - xP.mean(), bEP - bXP)]


def metric_rows(d, preds, name, tag):
    y = d.y.to_numpy(); s, _ = per_src(d, preds)
    return {"set": tag, "pred": name, "source_macro_acc": s.mean(), "n_sources": len(s), "n": len(y),
            "pooled_acc": np.mean([np.mean(p == y) for p in preds]),
            "macro_f1": np.mean([f1_score(y, p, average="macro") for p in preds]),
            "balanced_acc": np.mean([balanced_accuracy_score(y, p) for p in preds])}


def t2s(d):
    return sens_class(d.pmv)


def t3s(d):
    tpma = d.t_month.clip(10, 33.5)
    dev = d.top - (0.31 * tpma + 17.8)
    return np.where(dev > 3.5, 2, np.where(dev < -3.5, 0, 1))


# ---------------------------------------------------------------- part A
def part_a(db, ct, reps, cat, tag, out, log):
    C = pool(cat)
    est = {"R": [], "P": []}; xp = {"R": [], "P": []}; t0_db, t0_ct = [], []
    for r in range(reps):
        for scheme, off in (("R", 600), ("P", 610)):
            M, T0 = nested(db, C, scheme, 1000 * r + off, log, f"A_{tag}_rep{r}")
            est[scheme].append(M)
            mdl = full_fit(db, C, scheme, 1000 * r + off + 50, log, f"A_{tag}_rep{r}")
            xp[scheme].append(mdl.proba(ct).argmax(1))
        t0_db.append(T0); t0_ct.append(np.full(len(ct), np.bincount(db.y, minlength=3).argmax()))
    eR, _ = per_src(db, est["R"]); eP, _ = per_src(db, est["P"])
    xR, _ = per_src(ct, xp["R"]); xP, _ = per_src(ct, xp["P"]); xT0, _ = per_src(ct, t0_ct)
    rows = boot_external(eR, eP, xR, xP)
    rows.append(ext.boot_diff(xP, xT0, "H12: ext_P - T0", tag))
    for row in rows:
        row.setdefault("set", tag)
    metrics = [metric_rows(db, est["R"], "est_R (DB II nested R)", f"A_{tag}_DBII"),
               metric_rows(db, est["P"], "est_P (DB II nested P)", f"A_{tag}_DBII"),
               metric_rows(db, t0_db, "T0 (DB II nested)", f"A_{tag}_DBII"),
               metric_rows(ct, xp["R"], "ext_R", f"A_{tag}_CTCD"), metric_rows(ct, xp["P"], "ext_P", f"A_{tag}_CTCD"),
               metric_rows(ct, t0_ct, "T0", f"A_{tag}_CTCD")]
    pd.concat([pd.DataFrame({f"rep{i}_{s}": v for s in ("R", "P") for i, v in enumerate(est[s])}),
               db[["source", "y"]].reset_index(drop=True)], axis=1).to_csv(out / f"A_{tag}_dbii_oof.csv.gz", index=False)
    pred = pd.DataFrame({f"rep{i}_{s}": v for s in ("R", "P") for i, v in enumerate(xp[s])})
    pred["T0"] = t0_ct[0]
    return rows, metrics, pred, eP, xP


def describe_a(ct, pred, eP, xP, reps, out):
    rows, metrics = [], []
    P = [pred[f"rep{i}_P"].to_numpy() for i in range(reps)]
    has = ct.t_month.notna().to_numpy()
    T2, T3 = t2s(ct), t3s(ct)
    metrics.append(metric_rows(ct, [T2], "T2s PMV rule", "A_desc_CTCD"))
    metrics.append(metric_rows(ct, P, "ext_P", "A_desc_CTCD"))
    xT2, _ = per_src(ct, [T2]); rows.append(ext.boot_diff(xP, xT2, "ext_P - T2s(PMV)", "A_desc_CTCD"))
    c2 = ct[has].reset_index(drop=True); P2 = [p[has] for p in P]; T3h = T3[has]
    metrics += [metric_rows(c2, P2, "ext_P", "A_desc_CTCD_tpma"), metric_rows(c2, [T3h], "T3s adaptive rule", "A_desc_CTCD_tpma"),
                metric_rows(c2, [T2[has]], "T2s PMV rule", "A_desc_CTCD_tpma")]
    a, _ = per_src(c2, P2); b, _ = per_src(c2, [T3h]); rows.append(ext.boot_diff(a, b, "ext_P - T3s(adaptive)", "A_desc_CTCD_tpma"))
    pct = float((eP < xP.mean()).mean())
    for col in ("building_type", "climate", "cooling_type"):
        for v, g in ct.groupby(col):
            k = (ct[col] == v).to_numpy()
            if (ct[k].source.value_counts() >= MIN_N).sum() == 0:
                continue
            metrics.append(metric_rows(ct[k].reset_index(drop=True), [p[k] for p in P], "ext_P", f"A_desc_{col}={v}"))
    return rows, metrics, pct


# ---------------------------------------------------------------- part B
def part_b(ct, reps, out, log):
    C = pool(CAT_B); preds = {"R": [], "G": [], "T0": []}
    for r in range(reps):
        for scheme, off in (("R", 700), ("G", 710)):
            M, T0 = nested(ct, C, scheme, 1000 * r + off, log, f"B_rep{r}")
            preds[scheme].append(M)
        preds["T0"].append(T0)
    aR, rR = per_src(ct, preds["R"]); aG, rG = per_src(ct, preds["G"]); aT, rT = per_src(ct, preds["T0"])
    rows = [ext.boot_diff(aR, aG, "H13: M(R) - M(G)", "B_CTCD", rR, rG), ext.boot_diff(aG, aT, "M(G) - T0(G)", "B_CTCD", rG, rT)]
    metrics = [metric_rows(ct, preds[k], f"M_{k}" if k != "T0" else "T0", "B_CTCD") for k in ("R", "G", "T0")]
    pd.concat([pd.DataFrame({f"rep{i}_{k}": v for k in preds for i, v in enumerate(preds[k])}),
               ct[["source", "y", "building_type", "climate"]]], axis=1).to_csv(out / "B_ctcd_oof.csv.gz", index=False)
    return rows, metrics


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--ctcd", required=True); ap.add_argument("--out", default="external/results")
    ap.add_argument("--reps", type=int, default=3); ap.add_argument("--max-per-src", type=int, default=0)
    ap.add_argument("--parts", default="AB")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    db, ct = load_db2(a.measurements, a.metadata), load_ctcd(a.ctcd)
    if a.max_per_src:
        db = db.groupby("source", group_keys=False).head(a.max_per_src).reset_index(drop=True)
        ct = ct.groupby("source", group_keys=False).head(a.max_per_src).reset_index(drop=True)
    vc = lambda d: (d.source.value_counts() >= MIN_N).sum()
    print(f"DB II (no China): records={len(db)} pubs={db.source.nunique()} >=50={vc(db)}; "
          f"CTCD: records={len(ct)} sources={ct.source.nunique()} >=50={vc(ct)}", flush=True)
    print("class shares DB II / CTCD are not printed before the run (pre-registration)", flush=True)
    log, diffs, metrics, verdict = [], [], [], {"reps": a.reps, "dbii_records": len(db), "ctcd_records": len(ct)}
    if "A" in a.parts:
        rows, m, pred, eP, xP = part_a(db, ct, a.reps, CAT_A, "main", out, log)
        diffs += rows; metrics += m
        pred.assign(source=ct.source, y=ct.y, building_type=ct.building_type, climate=ct.climate,
                    cooling_type=ct.cooling_type, has_tpma=ct.t_month.notna(), T2s=t2s(ct), T3s=t3s(ct)).to_csv(
            out / "A_ctcd_predictions.csv.gz", index=False)
        r2, m2, pct = describe_a(ct, pred, eP, xP, a.reps, out); diffs += r2; metrics += m2
        verdict["ext_P_percentile_in_DBII_P_distribution"] = round(pct, 3)
        rows_s, m_s, _, _, _ = part_a(db, ct, 1, [], "numonly", out, log)
        diffs += rows_s; metrics += m_s
        pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    if "B" in a.parts:
        rows, m = part_b(ct, a.reps, out, log); diffs += rows; metrics += m
    dif = pd.DataFrame(diffs)
    def gate(lab, st):
        r = dif[(dif.comparison == lab) & (dif.set == st)].iloc[0]
        return {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                "pass": bool(r.diff_pp >= 2 and r.ci_lo_pp > 0)}
    if "A" in a.parts:
        verdict["H10_recordwise_overstates_external"] = gate("H10: est_R - ext_R", "main")
        verdict["H11_grouped_closer_to_external"] = gate("H11: |est_R-ext_R| - |est_P-ext_P|", "main")
        verdict["H12_model_over_T0_external"] = gate("H12: ext_P - T0", "main")
    if "B" in a.parts:
        verdict["H13_optimism_within_CTCD"] = gate("H13: M(R) - M(G)", "B_CTCD")
    verdict["deviations"] = DEVIATIONS; verdict["runtime_s"] = round(time.time() - T_START)
    pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    pd.DataFrame(metrics).round(4).to_csv(out / "metrics.csv", index=False)
    dif.round(3).to_csv(out / "differences.csv", index=False)
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2, ensure_ascii=False))
    pd.set_option("display.width", 250)
    print(pd.DataFrame(metrics).round(4).to_string(index=False)); print(dif.round(2).to_string(index=False))
    print(json.dumps(verdict, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
