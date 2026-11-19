#!/usr/bin/env python3
"""Full experiment v2 (see full/PREREG.md): 5 repeats x schemes R/B/P, 8-model pool, selection regret.

Usage:
  python full/run.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out full/results
  python full/run.py ... --reps 1 --max-per-pub 150 --out /tmp/smoke     # smoke test
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, ExtraTreesClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import f1_score, balanced_accuracy_score

ROOT = Path(__file__).resolve().parents[1]
def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s)
    sys.modules[name] = m; s.loader.exec_module(m); return m
gen = _load("gen", ROOT / "generalization" / "run.py")
pilot = gen.pilot
MIN_N, B_ITER = 50, 2000


def candidates():
    P = lambda est: (lambda: pilot.Prob(est(), 3))
    return {
        "lr_C0.01": P(lambda: LogisticRegression(C=0.01, max_iter=3000)),
        "lr_C1": P(lambda: LogisticRegression(C=1.0, max_iter=3000)),
        "hgb_d3": P(lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=150, random_state=0)),
        "hgb_deep": P(lambda: HistGradientBoostingClassifier(max_leaf_nodes=31, max_iter=150, random_state=0)),
        "rf": P(lambda: RandomForestClassifier(200, min_samples_leaf=20, n_jobs=2, random_state=0)),
        "rf_deep": P(lambda: RandomForestClassifier(200, min_samples_leaf=5, n_jobs=2, random_state=0)),
        "et": P(lambda: ExtraTreesClassifier(200, min_samples_leaf=20, n_jobs=2, random_state=0)),
        "mlp": P(lambda: MLPClassifier((64,), alpha=1e-3, early_stopping=True, max_iter=100, random_state=0)),
    }


def inner_scores(C, X, y, dtr, tr, scheme, seed):
    split = list(gen.splitter(scheme, 3, seed)(X.iloc[tr], y[tr], dtr))
    out = {}
    for name, fac in C.items():
        dec = np.zeros(len(tr), int)
        for a, b in split:
            dec[b] = fac().fit(X.iloc[tr[a]], y[tr[a]]).proba(X.iloc[tr[b]]).argmax(1)
        out[name] = pilot.study_macro(dec == y[tr], dtr.publication.to_numpy())
    return out


def run_rep(d, C, rep, log):
    X, y = d[pilot.NUM + pilot.CAT], d.y_pref.to_numpy()
    P = {}
    for scheme in ["R", "B", "P"]:
        base = 1000 * rep + {"R": 0, "B": 100, "P": 200}[scheme]
        for k in ["M", "T0", "T1"] + [f"cand_{c}" for c in C] + (["M_Rsel"] if scheme == "P" else []):
            P[f"{k}_{scheme}"] = np.full(len(d), -1)
        for f, (tr, te) in enumerate(gen.splitter(scheme, 5, base)(X, y, d)):
            dtr = d.iloc[tr]
            s_same = inner_scores(C, X, y, dtr, tr, scheme, base + 10 + f)
            s_R = inner_scores(C, X, y, dtr, tr, "R", base + 50 + f) if scheme == "P" else None
            for name, fac in C.items():
                P[f"cand_{name}_{scheme}"][te] = fac().fit(X.iloc[tr], y[tr]).proba(X.iloc[te]).argmax(1)
            m_same = max(s_same, key=s_same.get)
            P[f"M_{scheme}"][te] = P[f"cand_{m_same}_{scheme}"][te]
            row = {"rep": rep, "scheme": scheme, "fold": f, "selected_same": m_same,
                   **{f"inner_{scheme}_{k}": round(v, 4) for k, v in s_same.items()}}
            if s_R is not None:
                m_r = max(s_R, key=s_R.get); P["M_Rsel_P"][te] = P[f"cand_{m_r}_P"][te]
                row.update({"selected_Rinner": m_r, **{f"inner_R_{k}": round(v, 4) for k, v in s_R.items()}})
            P[f"T1_{scheme}"][te], glob = gen.t1_rule(dtr, d.iloc[te]); P[f"T0_{scheme}"][te] = glob
            log.append(row)
            print(f"  rep{rep} {scheme} fold{f} same={m_same} Rinner={row.get('selected_Rinner','-')} "
                  f"t={time.time()-T0:.0f}s", flush=True)
    assert all((v >= 0).all() for v in P.values())
    return P


def study_acc(d, preds_by_rep, name, keep):
    """per-publication accuracy averaged over repeats -> Series indexed by publication (keep)."""
    y, g = d.y_pref.to_numpy(), d.publication.to_numpy()
    M = [pd.Series(P[name] == y).groupby(g).mean().loc[keep] for P in preds_by_rep]
    return pd.concat(M, axis=1).mean(axis=1), [m.mean() for m in M]


def evaluate(d, reps, tag, names_extra=None):
    y = d.y_pref.to_numpy()
    size = d.groupby("publication").size(); keep = size[size >= MIN_N].index.to_numpy()
    names = [n for n in reps[0] if not n.startswith("rep")]
    acc, per_rep = {}, {}
    rows = []
    for n in names:
        acc[n], per_rep[n] = study_acc(d, reps, n, keep)
        f1 = [f1_score(y, P[n], average="macro") for P in reps]
        ba = [balanced_accuracy_score(y, P[n]) for P in reps]
        pooled = [float((P[n] == y).mean()) for P in reps]
        rows.append({"set": tag, "pred": n, "study_macro_acc": acc[n].mean(), "rep_min": min(per_rep[n]),
                     "rep_max": max(per_rep[n]), "pooled_acc": np.mean(pooled), "macro_f1": np.mean(f1),
                     "balanced_acc": np.mean(ba), "n": len(y), "n_studies": len(keep)})
    rng = np.random.default_rng(0); idx = rng.integers(0, len(keep), size=(B_ITER, len(keep)))
    diffs = []
    def add(label, a, b):
        if a not in acc or b not in acc: return
        dv = (acc[a] - acc[b]).to_numpy(); bs = dv[idx].mean(1)
        rd = [x - z for x, z in zip(per_rep[a], per_rep[b])]
        diffs.append({"set": tag, "comparison": label, "diff_pp": 100 * dv.mean(),
                      "ci_lo_pp": 100 * np.percentile(bs, 2.5), "ci_hi_pp": 100 * np.percentile(bs, 97.5),
                      "rep_min_pp": 100 * min(rd), "rep_max_pp": 100 * max(rd),
                      "share_studies_better": float((dv > 0).mean()), "n_studies": len(keep)})
    add("H1: M(R)-M(P)", "M_R", "M_P"); add("M(R)-M(B)", "M_R", "M_B"); add("M(B)-M(P)", "M_B", "M_P")
    add("H2: M(P)-T0(P)", "M_P", "T0_P"); add("M(P)-T1(P)", "M_P", "T1_P"); add("T1(P)-T0(P)", "T1_P", "T0_P")
    add("H3: M(P)-M_Rsel(P)", "M_P", "M_Rsel_P"); add("M(P)-T2", "M_P", "T2"); add("T0(P)-T2", "T0_P", "T2")
    for c in [n[5:-2] for n in names if n.startswith("cand_") and n.endswith("_R")]:
        add(f"H4 {c}: R-P", f"cand_{c}_R", f"cand_{c}_P")
    return pd.DataFrame(rows), pd.DataFrame(diffs)


def main():
    global T0
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--out", default="full/results"); ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--max-per-pub", type=int, default=0)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); T0 = time.time()
    d = pilot.load(a.measurements, a.metadata)
    d["pmv"] = pd.to_numeric(d.pmv, errors="coerce")
    if a.max_per_pub:
        d = d.groupby("publication", group_keys=False).head(a.max_per_pub).reset_index(drop=True)
    print(f"records={len(d)} publications={d.publication.nunique()} buildings={d.building_id.nunique()}", flush=True)
    C, log, reps = candidates(), [], []
    for r in range(a.reps):
        reps.append(run_rep(d, C, r, log))
        pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    met, dif = evaluate(d, reps, "main")
    k = ~d.publication.str.startswith("Oseland").to_numpy()
    m2, d2 = evaluate(d[k].reset_index(drop=True), [{n: v[k] for n, v in P.items()} for P in reps], "excl_Oseland")
    k = d.pmv.notna().to_numpy(); t2 = gen.t2_rule(d.pmv.to_numpy()[k])
    sub = [{**{n: P[n][k] for n in ("M_P", "T0_P", "T1_P")}, "T2": t2} for P in reps]
    m3, d3 = evaluate(d[k].reset_index(drop=True), sub, "pmv_subset")
    met = pd.concat([met, m2, m3]); dif = pd.concat([dif, d2, d3])
    # H4 rank correlation of candidates between R and P, per repeat
    keep = d.groupby("publication").size(); keep = keep[keep >= MIN_N].index.to_numpy()
    rho = []
    for r, P in enumerate(reps):
        sR = [study_acc(d, [P], f"cand_{c}_R", keep)[0].mean() for c in C]
        sP = [study_acc(d, [P], f"cand_{c}_P", keep)[0].mean() for c in C]
        rho.append({"rep": r, "spearman_R_vs_P": spearmanr(sR, sP).statistic})
    pd.DataFrame(rho).to_csv(out / "rank_correlation.csv", index=False)
    met.round(4).to_csv(out / "metrics.csv", index=False); dif.round(3).to_csv(out / "differences.csv", index=False)
    pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    pd.concat([pd.DataFrame({f"rep{r}_{n}": v for n, v in P.items()}) for r, P in enumerate(reps)], axis=1).assign(
        publication=d.publication, y_pref=d.y_pref).to_csv(out / "oof_predictions.csv.gz", index=False)
    def gate(label, thr):
        r = dif[(dif.set == "main") & (dif.comparison == label)].iloc[0]
        return {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                "rep_range_pp": [round(r.rep_min_pp, 2), round(r.rep_max_pp, 2)], "pass": bool(r.diff_pp >= thr and r.ci_lo_pp > 0)}
    verdict = {"H1_optimism_gap": gate("H1: M(R)-M(P)", 3), "H2_skill_over_T0": gate("H2: M(P)-T0(P)", 3),
               "H3_selection_regret": gate("H3: M(P)-M_Rsel(P)", 2), "records": int(len(d)), "reps": a.reps,
               "runtime_s": round(time.time() - T0)}
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2))
    pd.set_option("display.width", 220)
    print(met.round(4).to_string(index=False)); print(dif.round(2).to_string(index=False))
    print(pd.DataFrame(rho).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
