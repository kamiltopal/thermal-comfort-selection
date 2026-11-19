#!/usr/bin/env python3
"""Source hold-out experiment for thermal preference (see generalization/PREREG.md).

Schemes: R record-wise stratified, B building-grouped, P publication-grouped (5 outer / 3 inner folds).
Usage:
  python generalization/run.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out generalization/results
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, StratifiedKFold
from sklearn.metrics import f1_score, balanced_accuracy_score

_spec = importlib.util.spec_from_file_location("pilot", Path(__file__).resolve().parents[1] / "pilot" / "pilot.py")
pilot = importlib.util.module_from_spec(_spec); sys.modules["pilot"] = pilot; _spec.loader.exec_module(pilot)
SEED, MIN_N, B_ITER = 0, 50, 2000
SCHEMES = ["R", "B", "P"]


def splitter(scheme, k, seed):
    if scheme == "R":
        return lambda X, y, d: StratifiedKFold(k, shuffle=True, random_state=seed).split(X, y)
    col = "building_id" if scheme == "B" else "publication"
    return lambda X, y, d: GroupKFold(k, shuffle=True, random_state=seed).split(X, y, d[col].to_numpy())


def t1_rule(tr, te):
    glob = tr.y_pref.mode().iloc[0]
    cell = tr.groupby(["cooling_type", "season"]).y_pref.agg(lambda s: s.mode().iloc[0])
    key = pd.MultiIndex.from_frame(te[["cooling_type", "season"]])
    return pd.Series(cell.reindex(key).to_numpy(), index=te.index).fillna(glob).astype(int).to_numpy(), glob


def t2_rule(pmv):
    return np.where(pmv > 0.5, 0, np.where(pmv < -0.5, 2, 1))


def run_scheme(d, scheme, PC, log):
    X, y = d[pilot.NUM + pilot.CAT], d.y_pref.to_numpy()
    out = {k: np.full(len(d), -1) for k in ["M", "T0", "T1"]}
    for f, (tr, te) in enumerate(splitter(scheme, 5, SEED)(X, y, d)):
        dtr = d.iloc[tr]
        inner = list(splitter(scheme, 3, SEED + 1 + f)(X.iloc[tr], y[tr], dtr))
        scores = {}
        for name, fac in PC.items():
            dec = np.zeros(len(tr), int)
            for a, b in inner:
                dec[b] = fac().fit(X.iloc[tr[a]], y[tr[a]]).proba(X.iloc[tr[b]]).argmax(1)
            scores[name] = pilot.study_macro(dec == y[tr], dtr.publication.to_numpy())
        best = max(scores, key=scores.get)
        out["M"][te] = PC[best]().fit(X.iloc[tr], y[tr]).proba(X.iloc[te]).argmax(1)
        out["T1"][te], glob = t1_rule(dtr, d.iloc[te])
        out["T0"][te] = glob
        log.append({"scheme": scheme, "fold": f, "selected": best, **{f"inner_{k}": round(v, 4) for k, v in scores.items()}})
        print(f"  [{scheme} fold {f}] selected={best}", flush=True)
    assert all((v >= 0).all() for v in out.values())
    return out


def per_pub_confusions(y, yhat, pubs, keep):
    """3x3 confusion matrix per publication (only publications in `keep`)."""
    C = {}
    for p in keep:
        s = pubs == p; m = np.zeros((3, 3)); np.add.at(m, (y[s], yhat[s]), 1); C[p] = m
    return C


def macro_f1_from_conf(m):
    tp = np.diag(m); fp = m.sum(0) - tp; fn = m.sum(1) - tp
    f1 = np.divide(2 * tp, 2 * tp + fp + fn, out=np.zeros(3), where=(2 * tp + fp + fn) > 0)
    return f1.mean()


def evaluate(d, preds, tag, out):
    y, pubs = d.y_pref.to_numpy(), d.publication.to_numpy()
    size = d.groupby("publication").size(); keep = size[size >= MIN_N].index.to_numpy()
    rows, acc = [], {}
    for k, yhat in preds.items():
        c = yhat == y
        per = pd.Series(c).groupby(pubs).mean().loc[keep]; acc[k] = per
        bmacro = pd.Series(c).groupby(d.building_id.to_numpy()).agg(["mean", "size"])
        rows.append({"set": tag, "pred": k, "study_macro_acc": per.mean(), "pooled_acc": c.mean(),
                     "macro_f1": f1_score(y, yhat, average="macro"), "balanced_acc": balanced_accuracy_score(y, yhat),
                     "building_macro_acc": bmacro[bmacro["size"] >= 20]["mean"].mean(), "n": len(y)})
    rng = np.random.default_rng(SEED); idx = rng.integers(0, len(keep), size=(B_ITER, len(keep)))
    conf = {k: per_pub_confusions(y, v, pubs, keep) for k, v in preds.items()}
    diffs = []
    def add(label, a, b, metric):
        if metric == "acc":
            dv = (acc[a] - acc[b]).to_numpy(); point = dv.mean(); bs = dv[idx].mean(1)
        else:
            Ca = np.stack([conf[a][p] for p in keep]); Cb = np.stack([conf[b][p] for p in keep])
            point = macro_f1_from_conf(Ca.sum(0)) - macro_f1_from_conf(Cb.sum(0))
            bs = np.array([macro_f1_from_conf(Ca[i].sum(0)) - macro_f1_from_conf(Cb[i].sum(0)) for i in idx])
        scale = 100 if metric == "acc" else 1
        diffs.append({"set": tag, "comparison": label, "metric": "study_macro_acc_pp" if metric == "acc" else "macro_f1",
                      "diff": scale * point, "ci_lo": scale * np.percentile(bs, 2.5), "ci_hi": scale * np.percentile(bs, 97.5),
                      "n_studies": len(keep)})
    for a, b, lab in [("M_R", "M_P", "HA: M(R)-M(P)"), ("M_R", "M_B", "M(R)-M(B)"), ("M_B", "M_P", "M(B)-M(P)"),
                      ("M_P", "T1_P", "HB: M(P)-T1(P)"), ("M_P", "T0_P", "M(P)-T0(P)"), ("T1_P", "T0_P", "T1(P)-T0(P)"),
                      ("M_R", "T1_R", "M(R)-T1(R)")]:
        if a in preds and b in preds:
            add(lab, a, b, "acc")
    for a, b, lab in [("M_P", "T1_P", "HC: M(P)-T1(P)"), ("M_R", "M_P", "M(R)-M(P)")]:
        if a in preds and b in preds:
            add(lab, a, b, "f1")
    if "T2" in preds:
        add("M(P)-T2", "M_P", "T2", "acc"); add("T1(P)-T2", "T1_P", "T2", "acc")
    return pd.DataFrame(rows), pd.DataFrame(diffs)


def run_all(d, PC, log, tag):
    preds = {}
    for s in SCHEMES:
        print(f"[{tag}] scheme {s}", flush=True)
        for k, v in run_scheme(d, s, PC, log).items():
            preds[f"{k}_{s}"] = v
    preds["CEILING_true_tsv_sign"] = pilot.sign_rule(d.y_tsv.to_numpy())
    return preds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--out", default="generalization/results")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); t0 = time.time()
    d = pilot.load(a.measurements, a.metadata)
    meta = pd.read_csv(a.metadata, usecols=["building_id", "building_id_inf"])
    d = d.merge(meta, on="building_id", how="left", validate="many_to_one")
    d["pmv"] = pd.to_numeric(d.pmv, errors="coerce")
    print(f"records={len(d)} publications={d.publication.nunique()} buildings={d.building_id.nunique()}", flush=True)
    PC, log = pilot.pref_candidates(), []

    preds = run_all(d, PC, log, "main")
    met, dif = evaluate(d, preds, "main", out)
    # sensitivity 1: exclude Oseland from evaluation
    k = ~d.publication.str.startswith("Oseland").to_numpy()
    m2, d2 = evaluate(d[k].reset_index(drop=True), {n: v[k] for n, v in preds.items()}, "excl_Oseland", out)
    # sensitivity 2: PMV subset with T2
    k = d.pmv.notna().to_numpy()
    sub = {n: v[k] for n, v in preds.items() if n in ("M_P", "T1_P", "T0_P")}; sub["T2"] = t2_rule(d.pmv.to_numpy()[k])
    m3, d3 = evaluate(d[k].reset_index(drop=True), sub, "pmv_subset", out)
    # sensitivity 3: rerun all schemes on records with non-inferred building ids
    dn = d[d.building_id_inf.astype(str).str.lower().eq("no")].reset_index(drop=True)
    print(f"non-inferred subset: records={len(dn)} publications={dn.publication.nunique()}", flush=True)
    m4, d4 = evaluate(dn, run_all(dn, PC, log, "noninferred"), "noninferred_ids", out)

    met = pd.concat([met, m2, m3, m4]); dif = pd.concat([dif, d2, d3, d4])
    met.round(4).to_csv(out / "metrics.csv", index=False); dif.round(3).to_csv(out / "differences.csv", index=False)
    pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    pd.DataFrame({"publication": d.publication, "building_id": d.building_id, "y_pref": d.y_pref, **preds}).to_csv(
        out / "oof_predictions.csv.gz", index=False)
    def gate(label, metric, thr):
        r = dif[(dif.set == "main") & (dif.comparison == label) & (dif.metric == metric)].iloc[0]
        return {"diff": round(r["diff"], 3), "ci": [round(r.ci_lo, 3), round(r.ci_hi, 3)], "pass": bool(r["diff"] >= thr and r.ci_lo > 0)}
    verdict = {"HA_optimism_gap_pp": gate("HA: M(R)-M(P)", "study_macro_acc_pp", 3),
               "HB_skill_over_T1_pp": gate("HB: M(P)-T1(P)", "study_macro_acc_pp", 3),
               "HC_skill_over_T1_macroF1": gate("HC: M(P)-T1(P)", "macro_f1", 0.03),
               "records": int(len(d)), "runtime_s": round(time.time() - t0)}
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2))
    pd.set_option("display.width", 220)
    print(met.round(4).to_string(index=False)); print(dif.round(3).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
