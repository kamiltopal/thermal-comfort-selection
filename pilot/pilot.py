#!/usr/bin/env python3
"""Pilot: does selecting thermal-sensation (TSV) models by QWK pick the model that
best matches observed thermal preference?  See PILOT_PREREG.md (written before results).

Nested, publication-grouped CV on ASHRAE DB II v2.1.0. CPU only.
Usage:
  python pilot.py --measurements db_measurements_v2.1.0.csv.gz --metadata db_metadata.csv --out results
  python pilot.py ... --quick          # small smoke test
"""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold
from sklearn.metrics import cohen_kappa_score, f1_score
from scipy.stats import kendalltau

NUM = ["ta", "rh", "vel", "met", "clo"]
CAT = ["cooling_type", "climate", "building_type", "season"]
PREFS = ["cooler", "no change", "warmer"]          # index 0,1,2
TSV_VALUES = np.arange(-3, 4)                        # index 0..6
MIN_STUDY_N = 50
SEED = 0


# ---------------------------------------------------------------- data
def load(meas, meta):
    d = pd.read_csv(meas, low_memory=False)
    m = pd.read_csv(meta, low_memory=False)
    d = d.merge(m[["building_id", "publication", "climate", "building_type", "cooling_type"]],
                on="building_id", how="left", validate="many_to_one")
    t = pd.to_numeric(d.thermal_sensation, errors="coerce")
    d["tsv"] = t.where(t.notna() & t.between(-3, 3) & np.isclose(t, t.round()))
    d["pref"] = d.thermal_preference.astype("string").str.strip().str.lower()
    d["publication"] = d.publication.astype("string").str.strip()
    keep = (d.tsv.notna() & d.pref.isin(PREFS) & d[NUM].notna().all(axis=1) & d.publication.notna())
    d = d[keep].reset_index(drop=True)
    for c in CAT:
        d[c] = d[c].astype("string").fillna("missing")
    d["y_tsv"] = (d.tsv.astype(int) + 3).astype(int)
    d["y_pref"] = d.pref.map({p: i for i, p in enumerate(PREFS)}).astype(int)
    return d


def preprocessor():
    return ColumnTransformer([("num", StandardScaler(), NUM),
                              ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)])


# ---------------------------------------------------------------- models
def full_proba(model, X, n):
    """predict_proba padded to n classes (a class may be absent from a training fold)."""
    p = model.predict_proba(X)
    out = np.zeros((len(X), n))
    out[:, model.classes_.astype(int)] = p
    return out


class Prob:
    def __init__(self, est, n):
        self.est, self.n = est, n
    def fit(self, X, y):
        self.m = make_pipeline(preprocessor(), self.est).fit(X, y); return self
    def proba(self, X):
        return full_proba(self.m, X, self.n)


class FrankHall:
    """Ordinal via cumulative binary tasks P(y > k), k = 0..5 (Frank & Hall 2001)."""
    def __init__(self, est_factory):
        self.f = est_factory
    def fit(self, X, y):
        self.ms = []
        for k in range(6):
            yk = (y > k).astype(int)
            if yk.min() == yk.max():
                self.ms.append(float(yk[0])); continue
            self.ms.append(make_pipeline(preprocessor(), self.f()).fit(X, yk))
        return self
    def proba(self, X):
        g = np.column_stack([np.full(len(X), m) if isinstance(m, float) else m.predict_proba(X)[:, 1]
                             for m in self.ms])
        g = np.minimum.accumulate(g, axis=1)                    # enforce monotone P(y>k)
        p = np.column_stack([1 - g[:, 0], g[:, :-1] - g[:, 1:], g[:, -1]])
        p = np.clip(p, 0, None)
        return p / p.sum(axis=1, keepdims=True)


class Reg:
    """Point regression on TSV, rounded. No probabilities."""
    def __init__(self, est):
        self.est = est
    def fit(self, X, y):
        self.m = make_pipeline(preprocessor(), self.est).fit(X, y); return self
    def point(self, X):
        return np.clip(np.rint(self.m.predict(X)), 0, 6).astype(int)


class MTMLP:
    """Multi-task MLP in numpy: shared ReLU trunk, TSV head (7) + preference head (3), Adam."""
    def __init__(self, hidden=64, wd=1e-4, epochs=20, lr=1e-3, batch=256, seed=SEED):
        self.h, self.wd, self.ep, self.lr, self.bs, self.seed = hidden, wd, epochs, lr, batch, seed
    @staticmethod
    def _sm(z):
        z = z - z.max(axis=1, keepdims=True); e = np.exp(z); return e / e.sum(axis=1, keepdims=True)
    def _fwd(self, X):
        H = np.maximum(X @ self.P["W1"] + self.P["b1"], 0)
        return H, self._sm(H @ self.P["Wt"] + self.P["bt"]), self._sm(H @ self.P["Wp"] + self.P["bp"])
    def fit(self, X, yt, yp):
        self.pre = preprocessor().fit(X); Z = self.pre.transform(X).astype(np.float64)
        r = np.random.default_rng(self.seed); d = Z.shape[1]
        self.P = {"W1": r.normal(0, np.sqrt(2 / d), (d, self.h)), "b1": np.zeros(self.h),
                  "Wt": r.normal(0, np.sqrt(1 / self.h), (self.h, 7)), "bt": np.zeros(7),
                  "Wp": r.normal(0, np.sqrt(1 / self.h), (self.h, 3)), "bp": np.zeros(3)}
        M = {k: np.zeros_like(v) for k, v in self.P.items()}; V = {k: np.zeros_like(v) for k, v in self.P.items()}
        Yt, Yp = np.eye(7)[yt], np.eye(3)[yp]; step = 0
        for _ in range(self.ep):
            idx = r.permutation(len(Z))
            for s in range(0, len(Z), self.bs):
                b = idx[s:s + self.bs]; x = Z[b]; n = len(b)
                H, pt, pp = self._fwd(x)
                dt, dp = (pt - Yt[b]) / n, (pp - Yp[b]) / n
                G = {"Wt": H.T @ dt, "bt": dt.sum(0), "Wp": H.T @ dp, "bp": dp.sum(0)}
                dH = (dt @ self.P["Wt"].T + dp @ self.P["Wp"].T) * (H > 0)
                G["W1"], G["b1"] = x.T @ dH, dH.sum(0)
                step += 1
                for k in self.P:
                    g = G[k] + (self.wd * self.P[k] if k.startswith("W") else 0)
                    M[k] = 0.9 * M[k] + 0.1 * g; V[k] = 0.999 * V[k] + 0.001 * g * g
                    self.P[k] -= self.lr * (M[k] / (1 - 0.9 ** step)) / (np.sqrt(V[k] / (1 - 0.999 ** step)) + 1e-8)
        return self
    def proba_both(self, X):
        _, pt, pp = self._fwd(self.pre.transform(X).astype(np.float64)); return pt, pp


def tsv_candidates(quick):
    lr = lambda C: LogisticRegression(C=C, max_iter=3000)
    hgb = lambda **k: HistGradientBoostingClassifier(learning_rate=0.1, max_iter=150, random_state=SEED, **k)
    c = {"lr_C0.01": lambda: Prob(lr(0.01), 7),
         "lr_C1": lambda: Prob(lr(1.0), 7),
         "fh_lr_C1": lambda: FrankHall(lambda: lr(1.0)),
         "hgb_d3": lambda: Prob(hgb(max_depth=3), 7),
         "hgb_deep": lambda: Prob(hgb(max_leaf_nodes=31), 7),
         "fh_hgb_d3": lambda: FrankHall(lambda: hgb(max_depth=3)),
         "reg_hgb_d3": lambda: Reg(HistGradientBoostingRegressor(max_depth=3, max_iter=150, random_state=SEED)),
         "reg_hgb_deep": lambda: Reg(HistGradientBoostingRegressor(max_leaf_nodes=31, max_iter=150, random_state=SEED))}
    if not quick:
        c["fh_lr_C0.01"] = lambda: FrankHall(lambda: lr(0.01))
        c["fh_hgb_deep"] = lambda: FrankHall(lambda: hgb(max_leaf_nodes=31))
    return c


def pref_candidates():
    return {"lr_C0.01": lambda: Prob(LogisticRegression(C=0.01, max_iter=3000), 3),
            "lr_C1": lambda: Prob(LogisticRegression(C=1.0, max_iter=3000), 3),
            "hgb_d3": lambda: Prob(HistGradientBoostingClassifier(max_depth=3, max_iter=150, random_state=SEED), 3),
            "hgb_deep": lambda: Prob(HistGradientBoostingClassifier(max_leaf_nodes=31, max_iter=150, random_state=SEED), 3)}


def mt_candidates(quick):
    ep = 5 if quick else 20
    return {"mt_h64_wd1e-4": lambda: MTMLP(64, 1e-4, ep), "mt_h64_wd1e-3": lambda: MTMLP(64, 1e-3, ep)}


# ---------------------------------------------------------------- decisions & metrics
def sign_rule(tsv_idx):            # TSV index 0..6 -> preference index
    v = tsv_idx - 3
    return np.where(v > 0, 0, np.where(v < 0, 2, 1))


def region_bayes(p):                # argmax over P(warm side), P(neutral), P(cold side)
    reg = np.column_stack([p[:, 4:].sum(1), p[:, 3], p[:, :3].sum(1)])   # cooler, no change, warmer
    return reg.argmax(1)


def fit_bridge(y_tsv, y_pref, ctx):
    """p(t | y, ctx) with add-one smoothing; falls back to p(t | y) for unseen ctx."""
    base = np.ones((7, 3)); np.add.at(base, (y_tsv, y_pref), 1)
    tab = {"__all__": base / base.sum(1, keepdims=True)}
    for c in np.unique(ctx):
        b = np.ones((7, 3)); s = ctx == c; np.add.at(b, (y_tsv[s], y_pref[s]), 1)
        tab[c] = b / b.sum(1, keepdims=True)
    return tab


def apply_bridge(tab, p_tsv, ctx):
    out = np.zeros((len(p_tsv), 3))
    for c in np.unique(ctx):
        s = ctx == c
        out[s] = p_tsv[s] @ tab.get(c, tab["__all__"])
    return out.argmax(1)


def study_macro(correct, studies):
    s = pd.DataFrame({"c": correct, "s": studies}).groupby("s").c.agg(["mean", "size"])
    s = s[s["size"] >= MIN_STUDY_N]
    return float(s["mean"].mean()) if len(s) else float(np.mean(correct))


def qwk(y, yhat):
    return float(cohen_kappa_score(y, yhat, weights="quadratic", labels=list(range(7))))


# ---------------------------------------------------------------- one fit/predict unit
def fit_predict_tsv(factory, Xtr, ytr, Xte):
    m = factory().fit(Xtr, ytr)
    if isinstance(m, Reg):
        pt = m.point(Xte); return pt, None
    p = m.proba(Xte); return p.argmax(1), p


# ---------------------------------------------------------------- main
def run(args):
    t0 = time.time()
    d = load(args.measurements, args.metadata)
    if args.quick:
        keep = d.publication.drop_duplicates().sample(frac=0.5, random_state=SEED)
        d = d[d.publication.isin(keep)].groupby("publication", group_keys=False).head(800).reset_index(drop=True)
    X, yt, yp = d[NUM + CAT], d.y_tsv.to_numpy(), d.y_pref.to_numpy()
    grp, ctx = d.publication.to_numpy(), d.cooling_type.to_numpy().astype(str)
    print(f"records={len(d)} publications={d.publication.nunique()}", flush=True)

    TC, PC, MC = tsv_candidates(args.quick), pref_candidates(), mt_candidates(args.quick)
    n = len(d)
    oof = pd.DataFrame({"publication": grp, "y_tsv": yt, "y_pref": yp, "cooling_type": ctx})
    for k in ["S1", "S2", "S3", "S4", "S5", "S6", "S1_tsv", "S3_tsv"]:
        oof[k] = -1
    inner_log, sel_log = [], []
    outer = GroupKFold(n_splits=5, shuffle=True, random_state=SEED)

    for f, (tr, te) in enumerate(outer.split(X, yt, grp)):
        print(f"[fold {f}] train={len(tr)} test={len(te)} t={time.time()-t0:.0f}s", flush=True)
        Xtr, Xte = X.iloc[tr], X.iloc[te]
        inner = list(GroupKFold(n_splits=3, shuffle=True, random_state=SEED + f).split(Xtr, yt[tr], grp[tr]))
        # --- inner OOF for every candidate
        sc = {}
        for name, fac in TC.items():
            pt_oof = np.zeros(len(tr), int); dec_sign = np.zeros(len(tr), int); dec_br = np.full(len(tr), -1)
            for itr, iva in inner:
                a, b = tr[itr], tr[iva]
                pt, p = fit_predict_tsv(fac, X.iloc[a], yt[a], X.iloc[b])
                pt_oof[iva] = pt; dec_sign[iva] = sign_rule(pt)
                if p is not None:
                    dec_br[iva] = apply_bridge(fit_bridge(yt[a], yp[a], ctx[a]), p, ctx[b])
            row = {"fold": f, "family": "tsv", "cand": name, "inner_qwk": qwk(yt[tr], pt_oof),
                   "inner_pref_sign": study_macro(dec_sign == yp[tr], grp[tr]),
                   "inner_pref_bridge": study_macro(dec_br == yp[tr], grp[tr]) if (dec_br >= 0).all() else np.nan}
            sc[name] = row; inner_log.append(row)
        pc = {}
        for name, fac in PC.items():
            dec = np.zeros(len(tr), int)
            for itr, iva in inner:
                a, b = tr[itr], tr[iva]
                dec[iva] = fac().fit(X.iloc[a], yp[a]).proba(X.iloc[b]).argmax(1)
            pc[name] = study_macro(dec == yp[tr], grp[tr])
            inner_log.append({"fold": f, "family": "pref", "cand": name, "inner_pref": pc[name]})
        mc = {}
        for name, fac in MC.items():
            dec = np.zeros(len(tr), int)
            for itr, iva in inner:
                a, b = tr[itr], tr[iva]
                dec[iva] = fac().fit(X.iloc[a], yt[a], yp[a]).proba_both(X.iloc[b])[1].argmax(1)
            mc[name] = study_macro(dec == yp[tr], grp[tr])
            inner_log.append({"fold": f, "family": "multitask", "cand": name, "inner_pref": mc[name]})
        # --- selection (inner only)
        m_qwk = max(sc, key=lambda k: sc[k]["inner_qwk"])
        m_pref = max(sc, key=lambda k: sc[k]["inner_pref_sign"])
        m_br = max((k for k in sc if not np.isnan(sc[k]["inner_pref_bridge"])), key=lambda k: sc[k]["inner_pref_bridge"])
        m_dir, m_mt = max(pc, key=pc.get), max(mc, key=mc.get)
        sel_log.append({"fold": f, "S1_S2_m_qwk": m_qwk, "S3_m_pref": m_pref, "S4_bridge": m_br,
                        "S5_direct": m_dir, "S6_multitask": m_mt,
                        "kendall_tau_qwk_vs_pref": kendalltau([sc[k]["inner_qwk"] for k in sc],
                                                              [sc[k]["inner_pref_sign"] for k in sc]).statistic})
        print(f"  selected: QWK={m_qwk} pref={m_pref} bridge={m_br} direct={m_dir} mt={m_mt}", flush=True)
        # --- refit selected on outer train, predict outer test
        cache = {}
        for name in {m_qwk, m_pref, m_br}:
            cache[name] = fit_predict_tsv(TC[name], Xtr, yt[tr], Xte)
        pt, p = cache[m_qwk]
        oof.loc[te, "S1_tsv"] = pt; oof.loc[te, "S1"] = sign_rule(pt)
        oof.loc[te, "S2"] = region_bayes(p) if p is not None else sign_rule(pt)
        pt3, _ = cache[m_pref]; oof.loc[te, "S3_tsv"] = pt3; oof.loc[te, "S3"] = sign_rule(pt3)
        oof.loc[te, "S4"] = apply_bridge(fit_bridge(yt[tr], yp[tr], ctx[tr]), cache[m_br][1], ctx[te])
        oof.loc[te, "S5"] = PC[m_dir]().fit(Xtr, yp[tr]).proba(Xte).argmax(1)
        oof.loc[te, "S6"] = MC[m_mt]().fit(Xtr, yt[tr], yp[tr]).proba_both(Xte)[1].argmax(1)

    assert (oof[["S1", "S2", "S3", "S4", "S5", "S6"]] >= 0).all().all(), "every record must be predicted once"
    return d, oof, pd.DataFrame(inner_log), pd.DataFrame(sel_log), time.time() - t0


def evaluate(oof, out, seconds, args):
    S = ["S1", "S2", "S3", "S4", "S5", "S6"]
    y, g = oof.y_pref.to_numpy(), oof.publication.to_numpy()
    studies = oof.groupby("publication").size(); studies = studies[studies >= MIN_STUDY_N].index.to_numpy()
    rows = []
    for s in S:
        c = oof[s].to_numpy() == y
        rows.append({"strategy": s, "study_macro_acc": study_macro(c, g), "pooled_acc": c.mean(),
                     "macro_f1": f1_score(y, oof[s], average="macro")})
    met = pd.DataFrame(rows)
    tsvm = pd.DataFrame([{"model": k, "qwk": qwk(oof.y_tsv, oof[k]),
                          "mae": float(np.abs(oof.y_tsv - oof[k]).mean()),
                          "acc": float((oof.y_tsv == oof[k]).mean())} for k in ["S1_tsv", "S3_tsv"]])
    # per-study accuracy matrix and study bootstrap
    per = pd.DataFrame({s: (oof[s] == oof.y_pref) for s in S}).assign(publication=g)
    per = per.groupby("publication")[S].mean().loc[studies]
    rng = np.random.default_rng(SEED)
    B = rng.integers(0, len(per), size=(2000, len(per)))
    comps = {"G1: S3-S1": ("S3", "S1"), "G2: S5-S1": ("S5", "S1"), "S2-S1": ("S2", "S1"),
             "S4-S1": ("S4", "S1"), "S6-S1": ("S6", "S1"), "S5-S3": ("S5", "S3"), "S6-S5": ("S6", "S5")}
    diffs = []
    def boot(perdf, a, b):
        dv = (perdf[a] - perdf[b]).to_numpy(); bs = dv[rng.integers(0, len(dv), size=(2000, len(dv)))].mean(1)
        return dv.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), (dv > 0).mean(), (dv < 0).mean()
    for label, (a, b) in comps.items():
        for scope, pdf in [("all", per), ("excl_Oseland", per[~per.index.str.startswith("Oseland")])]:
            m, lo, hi, win, lose = boot(pdf, a, b)
            diffs.append({"comparison": label, "scope": scope, "n_studies": len(pdf), "diff_pp": 100 * m,
                          "ci_lo_pp": 100 * lo, "ci_hi_pp": 100 * hi, "share_studies_better": win,
                          "share_studies_worse": lose})
    diffs = pd.DataFrame(diffs)
    def gate(label):
        r = diffs[(diffs.comparison == label) & (diffs.scope == "all")].iloc[0]
        return {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                "pass": bool(r.diff_pp >= 3 and r.ci_lo_pp > 0)}
    verdict = {"G1_selection_regret": gate("G1: S3-S1"), "G2_tsv_route_cost": gate("G2: S5-S1"),
               "n_records": int(len(oof)), "n_studies_macro": int(len(per)), "runtime_s": round(seconds),
               "quick": bool(args.quick)}
    met.round(4).to_csv(out / "metrics_preference.csv", index=False)
    tsvm.round(4).to_csv(out / "metrics_tsv_selected_models.csv", index=False)
    diffs.round(3).to_csv(out / "bootstrap_differences.csv", index=False)
    per.round(4).to_csv(out / "per_study_accuracy.csv")
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2))
    return met, tsvm, diffs, verdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--out", default="results"); ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    d, oof, inner, sel, sec = run(args)
    inner.round(4).to_csv(out / "inner_scores.csv", index=False)
    sel.to_csv(out / "selections.csv", index=False)
    oof.to_csv(out / "oof_predictions.csv.gz", index=False)
    met, tsvm, diffs, verdict = evaluate(oof, out, sec, args)
    pd.set_option("display.width", 200)
    print(met.round(4).to_string(index=False)); print(tsvm.round(4).to_string(index=False))
    print(diffs.round(2).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
