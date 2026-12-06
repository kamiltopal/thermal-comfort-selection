#!/usr/bin/env python3
"""Pre-registered extensions v3 (see extensions/PREREG.md).

E1  outdoor temperature (t_mot_isd) on the OUT subset: nested selection, schemes R and P, BASE vs BASE+OUT
E2  ASHRAE 55 adaptive rule T3 on the OUT subset (descriptive)
E3  few local labels from a new source under P: local majority vs prior-shifted model

Usage:
  python extensions/run.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out extensions/results
  python extensions/run.py ... --reps 1 --max-per-pub 150 --out /tmp/smoke      # smoke test
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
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
NUM, CAT, OUT = pilot.NUM, pilot.CAT, "t_mot_isd"
MIN_N, B_ITER, KS, K_MAIN, DRAWS, MIN_REST = 50, 2000, (10, 20, 40), 20, 5, 15
T_START = time.time()


# ---------------------------------------------------------------- models (same pool as full/run.py)
class Prob:
    def __init__(self, est, num):
        self.est, self.num = est, num
    def fit(self, X, y):
        pre = ColumnTransformer([("num", StandardScaler(), self.num),
                                 ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)])
        self.m = make_pipeline(pre, self.est).fit(X, y); return self
    def proba(self, X):
        return pilot.full_proba(self.m, X, 3)


def estimators():
    return {
        "lr_C0.01": lambda: LogisticRegression(C=0.01, max_iter=3000),
        "lr_C1": lambda: LogisticRegression(C=1.0, max_iter=3000),
        "hgb_d3": lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=150, random_state=0),
        "hgb_deep": lambda: HistGradientBoostingClassifier(max_leaf_nodes=31, max_iter=150, random_state=0),
        "rf": lambda: RandomForestClassifier(200, min_samples_leaf=20, n_jobs=2, random_state=0),
        "rf_deep": lambda: RandomForestClassifier(200, min_samples_leaf=5, n_jobs=2, random_state=0),
        "et": lambda: ExtraTreesClassifier(200, min_samples_leaf=20, n_jobs=2, random_state=0),
        "mlp": lambda: MLPClassifier((64,), alpha=1e-3, early_stopping=True, max_iter=100, random_state=0),
    }


def pool(num, names=None):
    E = estimators()
    return {n: (lambda f=f: Prob(f(), num)) for n, f in E.items() if names is None or n in names}


# ---------------------------------------------------------------- rules
def operative(d):
    top, ta, tr = (pd.to_numeric(d[c], errors="coerce") for c in ("top", "ta", "tr"))
    return top.fillna((ta + tr) / 2).fillna(ta).to_numpy()


def t3_rule(d, band=3.5):
    tpma = pd.to_numeric(d[OUT], errors="coerce").clip(10, 33.5).to_numpy()
    tcmf, top = 0.31 * tpma + 17.8, operative(d)
    return np.where(top > tcmf + band, 0, np.where(top < tcmf - band, 2, 1))


# ---------------------------------------------------------------- nested selection (E1)
def nested(d, C, scheme, seed_base, log, tag):
    X, y = d, d.y_pref.to_numpy()
    M, T0 = np.full(len(d), -1), np.full(len(d), -1)
    for f, (tr, te) in enumerate(gen.splitter(scheme, 5, seed_base)(X, y, d)):
        dtr = d.iloc[tr]
        inner = list(gen.splitter(scheme, 3, seed_base + 10 + f)(X.iloc[tr], y[tr], dtr))
        sc = {}
        for name, fac in C.items():
            dec = np.zeros(len(tr), int)
            for a, b in inner:
                dec[b] = fac().fit(X.iloc[tr[a]], y[tr[a]]).proba(X.iloc[tr[b]]).argmax(1)
            sc[name] = pilot.study_macro(dec == y[tr], dtr.publication.to_numpy())
        best = max(sc, key=sc.get)
        M[te] = C[best]().fit(X.iloc[tr], y[tr]).proba(X.iloc[te]).argmax(1)
        T0[te] = dtr.y_pref.mode().iloc[0]
        log.append({"exp": "E1", "tag": tag, "scheme": scheme, "fold": f, "selected": best,
                    **{f"inner_{k}": round(v, 4) for k, v in sc.items()}})
        print(f"  E1 {tag} {scheme} fold{f} selected={best} t={time.time()-T_START:.0f}s", flush=True)
    return M, T0


# ---------------------------------------------------------------- outer probabilities (E3)
def outer_proba(d, C, seed_base, log, rep):
    X, y = d, d.y_pref.to_numpy()
    P = {n: np.zeros((len(d), 3)) for n in C}
    pi_tr, t0 = np.zeros((len(d), 3)), np.full(len(d), -1)
    for f, (tr, te) in enumerate(gen.splitter("P", 5, seed_base)(X, y, d)):
        for n, fac in C.items():
            P[n][te] = fac().fit(X.iloc[tr], y[tr]).proba(X.iloc[te])
        pi_tr[te] = np.bincount(y[tr], minlength=3) / len(tr)
        t0[te] = np.bincount(y[tr], minlength=3).argmax()
        log.append({"exp": "E3", "rep": rep, "fold": f, "n_test_pubs": d.iloc[te].publication.nunique()})
        print(f"  E3 rep{rep} fold{f} t={time.time()-T_START:.0f}s", flush=True)
    return P, pi_tr, t0


def local_majority(lab, t0_class, pi_tr):
    c = np.bincount(lab, minlength=3); top = np.flatnonzero(c == c.max())
    if len(top) == 1: return int(top[0])
    if t0_class in top: return int(t0_class)
    return int(top[np.argmax(pi_tr[top])])


def e3_draws(d, probs_by_rep, rep_seeds):
    """returns long DataFrame: rep, draw, k, publication, strategy, acc (on the remaining records)."""
    y, pubs = d.y_pref.to_numpy(), d.publication.to_numpy()
    rows = []
    for rep, (P, pi_tr, t0) in enumerate(probs_by_rep):
        for pub in np.unique(pubs):
            idx = np.flatnonzero(pubs == pub)
            ptr, c0 = pi_tr[idx[0]], int(t0[idx[0]])
            for k in KS:
                if len(idx) - k < MIN_REST: continue
                for draw in range(DRAWS):
                    rng =np.random.default_rng(rep_seeds[rep] * 1_000_003 + k * 101 + draw * 7 + _pub_code(pub))
                    loc = rng.choice(idx, size=k, replace=False); rest = np.setdiff1d(idx, loc)
                    lab = y[loc]; yr = y[rest]
                    pi_loc = (np.bincount(lab, minlength=3) + 1) / (k + 3)
                    acc = {"T0": np.mean(yr == c0), "T_loc": np.mean(yr == local_majority(lab, c0, ptr))}
                    for n, pr in P.items():
                        p = pr[rest]
                        acc[f"M0_{n}"] = np.mean(p.argmax(1) == yr)
                        acc[f"Mshift_{n}"] = np.mean((p * (pi_loc / np.maximum(ptr, 1e-9))).argmax(1) == yr)
                    for s, a in acc.items():
                        rows.append((rep, draw, k, pub, s, a))
    return pd.DataFrame(rows, columns=["rep", "draw", "k", "publication", "strategy", "acc"])


_PUB_CODES: dict = {}
def _pub_code(pub):
    return _PUB_CODES.setdefault(pub, len(_PUB_CODES))


# ---------------------------------------------------------------- evaluation helpers
def per_pub(d, preds_by_rep, name, min_n=MIN_N):
    y, g = d.y_pref.to_numpy(), d.publication.to_numpy()
    size = pd.Series(g).value_counts(); keep = np.sort(size[size >= min_n].index.to_numpy())
    M = [pd.Series(P[name] == y).groupby(g).mean().loc[keep] for P in preds_by_rep]
    return pd.concat(M, axis=1).mean(axis=1), [m.mean() for m in M]


def boot_diff(a: pd.Series, b: pd.Series, label, tag, ra=None, rb=None):
    dv = (a - b).to_numpy(); rng = np.random.default_rng(0)
    idx = rng.integers(0, len(dv), size=(B_ITER, len(dv))); bs = dv[idx].mean(1)
    r = {"set": tag, "comparison": label, "diff_pp": 100 * dv.mean(), "ci_lo_pp": 100 * np.percentile(bs, 2.5),
         "ci_hi_pp": 100 * np.percentile(bs, 97.5), "share_pubs_better": float((dv > 0).mean()), "n_pubs": len(dv)}
    if ra is not None:
        rd = [x - z for x, z in zip(ra, rb)]; r.update(rep_min_pp=100 * min(rd), rep_max_pp=100 * max(rd))
    return r


def metric_rows(d, preds_by_rep, names, tag, min_n=MIN_N):
    y, rows = d.y_pref.to_numpy(), []
    for n in names:
        s, _ = per_pub(d, preds_by_rep, n, min_n)
        rows.append({"set": tag, "pred": n, "study_macro_acc": s.mean(), "n_pubs": len(s), "n": len(y),
                     "pooled_acc": np.mean([np.mean(P[n] == y) for P in preds_by_rep]),
                     "macro_f1": np.mean([f1_score(y, P[n], average="macro") for P in preds_by_rep]),
                     "balanced_acc": np.mean([balanced_accuracy_score(y, P[n]) for P in preds_by_rep])})
    return rows


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--out", default="extensions/results"); ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--max-per-pub", type=int, default=0)
    ap.add_argument("--only", default="E1,E3")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    d = pilot.load(a.measurements, a.metadata)
    for c in ("pmv", OUT, "top", "tr"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    if a.max_per_pub:
        d = d.groupby("publication", group_keys=False).head(a.max_per_pub).reset_index(drop=True)
    o = d[d[OUT].notna()].reset_index(drop=True)
    print(f"records={len(d)} pubs={d.publication.nunique()} | OUT subset records={len(o)} pubs={o.publication.nunique()} "
          f"pubs>=50={(o.publication.value_counts() >= MIN_N).sum()}", flush=True)
    log, metrics, diffs, verdict = [], [], [], {"reps": a.reps, "records": len(d), "out_records": len(o)}
    only = set(a.only.split(","))

    # ---------------- E1 + E2
    if "E1" in only:
        C_base, C_out = pool(NUM), pool(NUM + [OUT])
        reps = []
        for r in range(a.reps):
            P = {}
            for scheme, off in (("R", 400), ("P", 410)):
                sb = 1000 * r + off
                P[f"Mbase_{scheme}"], P[f"T0_{scheme}"] = nested(o, C_base, scheme, sb, log, "BASE")
                P[f"Mout_{scheme}"], _ = nested(o, C_out, scheme, sb, log, "BASE+OUT")
            P["T3"] = t3_rule(o); P["T3_90"] = t3_rule(o, 2.5)
            reps.append(P)
            pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
        names = list(reps[0])
        def block(sub, tag, comps):
            k = sub.to_numpy()
            dd = o[k].reset_index(drop=True); rr = [{n: P[n][k] for n in names} for P in reps]
            if "T2" in [c for cc in comps for c in cc[1:]]:
                for P in rr: P["T2"] = gen.t2_rule(dd.pmv.to_numpy())
            metrics.extend(metric_rows(dd, rr, list(rr[0]), tag))
            acc = {n: per_pub(dd, rr, n) for n in rr[0]}
            for lab, x, z in comps:
                diffs.append(boot_diff(acc[x][0], acc[z][0], lab, tag, acc[x][1], acc[z][1]))
        main_comps = [("H5: Mout(P)-Mbase(P)", "Mout_P", "Mbase_P"), ("Mout(R)-Mbase(R)", "Mout_R", "Mbase_R"),
                      ("Mbase(R)-Mbase(P)", "Mbase_R", "Mbase_P"), ("Mout(R)-Mout(P)", "Mout_R", "Mout_P"),
                      ("Mbase(P)-T0(P)", "Mbase_P", "T0_P"), ("Mout(P)-T0(P)", "Mout_P", "T0_P"),
                      ("T3-T0(P)", "T3", "T0_P"), ("Mout(P)-T3", "Mout_P", "T3"), ("T3_90-T0(P)", "T3_90", "T0_P")]
        block(pd.Series(True, index=o.index), "OUT", main_comps)
        block(o.cooling_type.eq("naturally ventilated"), "OUT_NV",
              [c for c in main_comps if not c[0].startswith("H5")])
        block(o.pmv.notna(), "OUT_PMV", [("T3-T0(P)", "T3", "T0_P"), ("T2-T0(P)", "T2", "T0_P"), ("T3-T2", "T3", "T2"),
                                         ("Mout(P)-T3", "Mout_P", "T3")])
        dif = pd.DataFrame(diffs)
        r = dif[(dif.set == "OUT") & dif.comparison.str.startswith("H5")].iloc[0]
        verdict["H5_outdoor_temperature"] = {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                                             "pass": bool(r.diff_pp >= 2 and r.ci_lo_pp > 0)}
        pd.concat([pd.DataFrame({f"rep{i}_{n}": v for n, v in P.items()}) for i, P in enumerate(reps)], axis=1).assign(
            publication=o.publication, y_pref=o.y_pref, cooling_type=o.cooling_type).to_csv(
            out / "e1_oof_predictions.csv.gz", index=False)

    # ---------------- E3
    if "E3" in only:
        C3 = pool(NUM, ["lr_C0.01", "hgb_d3"])
        probs, seeds = [], []
        for r in range(a.reps):
            probs.append(outer_proba(d, C3, 1000 * r + 420, log, r)); seeds.append(1000 * r + 420)
        long = e3_draws(d, probs, seeds)
        long.to_csv(out / "e3_draws.csv.gz", index=False)
        pp = long.groupby(["k", "strategy", "publication"]).acc.mean()
        for k in KS:
            s = lambda n: pp.loc[(k, n)]
            for lab, x, z in [("H6: Mshift-T_loc", "Mshift_lr_C0.01", "T_loc"),
                              ("H7: Mshift-M0", "Mshift_lr_C0.01", "M0_lr_C0.01"),
                              ("T_loc-T0", "T_loc", "T0"), ("M0-T0", "M0_lr_C0.01", "T0"),
                              ("hgb Mshift-T_loc", "Mshift_hgb_d3", "T_loc"), ("hgb Mshift-M0", "Mshift_hgb_d3", "M0_hgb_d3")]:
                diffs.append(boot_diff(s(x), s(z), lab, f"E3_k{k}"))
            for n in pp.loc[k].index.get_level_values(0).unique():
                metrics.append({"set": f"E3_k{k}", "pred": n, "study_macro_acc": s(n).mean(), "n_pubs": len(s(n))})
        dif = pd.DataFrame(diffs)
        for h, lab in (("H6_model_over_local_majority", "H6: Mshift-T_loc"), ("H7_calibration_gain", "H7: Mshift-M0")):
            r = dif[(dif.set == f"E3_k{K_MAIN}") & (dif.comparison == lab)].iloc[0]
            verdict[h] = {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                          "share_pubs_better": round(r.share_pubs_better, 3), "pass": bool(r.diff_pp >= 2 and r.ci_lo_pp > 0)}

    verdict["runtime_s"] = round(time.time() - T_START)
    pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    pd.DataFrame(metrics).round(4).to_csv(out / "metrics.csv", index=False)
    pd.DataFrame(diffs).round(3).to_csv(out / "differences.csv", index=False)
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2))
    pd.set_option("display.width", 220)
    print(pd.DataFrame(metrics).round(4).to_string(index=False))
    print(pd.DataFrame(diffs).round(2).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
