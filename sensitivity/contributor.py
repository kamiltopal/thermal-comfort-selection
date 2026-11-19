#!/usr/bin/env python3
"""Post hoc sensitivity (see sensitivity/PROTOCOL.md): contributor-grouped scheme C, 5 repeats.

Usage:
  python sensitivity/contributor.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv \
      --full-oof full/results/oof_predictions.csv.gz --out sensitivity/results
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[1]
_s = importlib.util.spec_from_file_location("full", ROOT / "full" / "run.py")
full = importlib.util.module_from_spec(_s); sys.modules["full"] = full; _s.loader.exec_module(full)
gen, pilot = full.gen, full.pilot
MIN_N, B_ITER = 50, 2000


def csplit(k, seed):
    return lambda X, y, d: GroupKFold(k, shuffle=True, random_state=seed).split(X, y, d.contributor.to_numpy())


def run_rep(d, C, rep):
    X, y = d[pilot.NUM + pilot.CAT], d.y_pref.to_numpy()
    P = {k: np.full(len(d), -1) for k in ("M_C", "T0_C", "T1_C")}
    sel, base = [], 1000 * rep + 300
    for f, (tr, te) in enumerate(csplit(5, base)(X, y, d)):
        dtr = d.iloc[tr]
        assert not set(dtr.contributor) & set(d.contributor.iloc[te])
        inner = list(csplit(3, base + 10 + f)(X.iloc[tr], y[tr], dtr))
        scores = {}
        for name, fac in C.items():
            dec = np.zeros(len(tr), int)
            for a, b in inner:
                dec[b] = fac().fit(X.iloc[tr[a]], y[tr[a]]).proba(X.iloc[tr[b]]).argmax(1)
            scores[name] = pilot.study_macro(dec == y[tr], dtr.publication.to_numpy())
        best = max(scores, key=scores.get)
        P["M_C"][te] = C[best]().fit(X.iloc[tr], y[tr]).proba(X.iloc[te]).argmax(1)
        P["T1_C"][te], glob = gen.t1_rule(dtr, d.iloc[te]); P["T0_C"][te] = glob
        sel.append({"rep": rep, "fold": f, "selected": best, "n_test_contributors": d.contributor.iloc[te].nunique(),
                    **{f"inner_{k}": round(v, 4) for k, v in scores.items()}})
        print(f"  rep{rep} C fold{f} selected={best} t={time.time()-T0:.0f}s", flush=True)
    assert all((v >= 0).all() for v in P.values())
    return P, sel


def main():
    global T0
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--full-oof", default="full/results/oof_predictions.csv.gz")
    ap.add_argument("--out", default="sensitivity/results"); ap.add_argument("--reps", type=int, default=5)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); T0 = time.time()
    d = pilot.load(a.measurements, a.metadata)
    meta = pd.read_csv(a.metadata, usecols=["building_id", "contributor"])
    d = d.merge(meta, on="building_id", how="left", validate="many_to_one")
    assert d.contributor.notna().all()
    oof = pd.read_csv(a.full_oof)
    assert len(oof) == len(d) and (oof.publication.to_numpy() == d.publication.to_numpy()).all() \
        and (oof.y_pref.to_numpy() == d.y_pref.to_numpy()).all(), "record order differs from full run"
    print(f"records={len(d)} publications={d.publication.nunique()} contributors={d.contributor.nunique()}", flush=True)
    C, reps, sel = full.candidates(), [], []
    for r in range(a.reps):
        P, s = run_rep(d, C, r); sel += s
        P.update({k: oof[f"rep{r}_{k}"].to_numpy() for k in ("M_R", "M_P", "T0_P")})
        reps.append(P)
    y, g = d.y_pref.to_numpy(), d.publication.to_numpy()
    size = d.groupby("publication").size(); keep = size[size >= MIN_N].index.to_numpy()
    acc = {n: pd.concat([pd.Series(P[n] == y).groupby(g).mean().loc[keep] for P in reps], axis=1).mean(axis=1)
           for n in reps[0]}
    per_rep = {n: [pd.Series(P[n] == y).groupby(g).mean().loc[keep].mean() for P in reps] for n in reps[0]}
    rng = np.random.default_rng(0); idx = rng.integers(0, len(keep), size=(B_ITER, len(keep)))
    rows = []
    for lab, x, z in [("M(R)-M(C)", "M_R", "M_C"), ("M(P)-M(C)", "M_P", "M_C"), ("M(C)-T0(C)", "M_C", "T0_C"),
                      ("M(C)-T1(C)", "M_C", "T1_C"), ("T1(C)-T0(C)", "T1_C", "T0_C")]:
        dv = (acc[x] - acc[z]).to_numpy(); bs = dv[idx].mean(1)
        rd = [p - q for p, q in zip(per_rep[x], per_rep[z])]
        rows.append({"comparison": lab, "diff_pp": 100 * dv.mean(), "ci_lo_pp": 100 * np.percentile(bs, 2.5),
                     "ci_hi_pp": 100 * np.percentile(bs, 97.5), "rep_min_pp": 100 * min(rd), "rep_max_pp": 100 * max(rd),
                     "share_studies_better": float((dv > 0).mean()), "n_studies": len(keep)})
    dif = pd.DataFrame(rows)
    met = pd.DataFrame([{"pred": n, "study_macro_acc": acc[n].mean(), "rep_min": min(per_rep[n]), "rep_max": max(per_rep[n]),
                         "pooled_acc": np.mean([(P[n] == y).mean() for P in reps])} for n in reps[0]])
    dif.round(3).to_csv(out / "differences.csv", index=False); met.round(4).to_csv(out / "metrics.csv", index=False)
    pd.DataFrame(sel).to_csv(out / "selections.csv", index=False)
    pd.DataFrame({f"rep{r}_{n}": P[n] for r, P in enumerate(reps) for n in ("M_C", "T0_C", "T1_C")}).assign(
        publication=d.publication, contributor=d.contributor, y_pref=d.y_pref).to_csv(out / "oof_predictions.csv.gz", index=False)
    (out / "summary.json").write_text(json.dumps({"records": int(len(d)), "contributors": int(d.contributor.nunique()),
                                                  "reps": a.reps, "runtime_s": round(time.time() - T0)}, indent=2))
    print(met.round(4).to_string(index=False)); print(dif.round(2).to_string(index=False))
    print(pd.DataFrame(sel).selected.value_counts().to_string())


if __name__ == "__main__":
    main()
