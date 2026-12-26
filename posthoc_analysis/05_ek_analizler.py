"""Post hoc analyses added in the J.UCS revision. All are computed from the saved
out-of-fold predictions in the public repository; no model is refitted.
Usage: python 05_ek_analizler.py <repo_root> <db_measurements.csv.gz> <db_metadata.csv>
Bootstrap: paired percentile over publications, 10,000 resamples, seed 2026."""
import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
R, MEAS, META = sys.argv[1:4]
B = 10000
rng = np.random.default_rng(2026)
NUM = ["ta", "rh", "vel", "met", "clo"]
PREFS = ["cooler", "no change", "warmer"]

def ci(dv):
    dv = np.asarray(dv, float); i = rng.integers(0, len(dv), (B, len(dv))); bs = dv[i].mean(1)
    return "%.2f (%.2f, %.2f)" % (100*dv.mean(), 100*np.percentile(bs, 2.5), 100*np.percentile(bs, 97.5))

d = pd.read_csv(f"{R}/full/results/oof_predictions.csv.gz")
y = d.y_pref.to_numpy(); g = d.publication.to_numpy()
pubs = np.unique(g); idx = {p: np.where(g == p)[0] for p in pubs}
assert min(len(v) for v in idx.values()) >= 50

def acc(name, mask=None):
    m = np.ones(len(d), bool) if mask is None else np.asarray(mask)
    gg = pd.Series(g[m]); n = gg.value_counts(); keep = n[n >= 50].index
    return pd.concat([pd.Series((d[f"rep{r}_{name}"].to_numpy() == y)[m]).groupby(gg.values).mean().loc[keep]
                      for r in range(5)], axis=1).mean(1)

def conf(name):
    C = np.zeros((len(pubs), 3, 3))
    for r in range(5):
        p = d[f"rep{r}_{name}"].to_numpy()
        for i, k in enumerate(pubs):
            np.add.at(C[i], (y[idx[k]], p[idx[k]]), 1)
    return C
def f1(m):
    tp = np.diag(m); fp = m.sum(0)-tp; fn = m.sum(1)-tp; return np.mean(2*tp/np.maximum(2*tp+fp+fn, 1))
def bacc(m): return np.mean(np.diag(m)/m.sum(1))
def rec(m): return np.diag(m)/m.sum(1)

print("== A. Selection regret (M_P minus M_Rsel_P) and class-wise recall")
print("study accuracy pp:", ci(acc("M_P")-acc("M_Rsel_P")))
I = rng.integers(0, len(pubs), (B, len(pubs)))
CF = {k: conf(k) for k in ["M_R", "M_B", "M_P", "M_Rsel_P", "T1_P", "T0_P", "cand_lr_C0.01_P", "cand_rf_deep_P"]}
for a, b in [("M_P", "M_Rsel_P"), ("cand_lr_C0.01_P", "cand_rf_deep_P")]:
    for fn, nm in ((f1, "pooled macro-F1"), (bacc, "pooled balanced accuracy")):
        pt = fn(CF[a].sum(0))-fn(CF[b].sum(0)); bs = [fn(CF[a][i].sum(0))-fn(CF[b][i].sum(0)) for i in I]
        print(f"{a} - {b} {nm}: {pt:.3f} ({np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f})")
for k, C in CF.items():
    m = C.sum(0)
    print(f"{k:18s} pooled acc {np.trace(m)/m.sum():.3f} macroF1 {f1(m):.3f} bal.acc {bacc(m):.3f} recall cooler/no change/warmer",
          np.round(rec(m), 3), "pred shares", np.round(m.sum(0)/m.sum(), 3))

print("== B. Inferred building identifiers")
meas = pd.read_csv(MEAS, low_memory=False); meta = pd.read_csv(META, low_memory=False)
x = meas.merge(meta[["building_id", "building_id_inf", "publication"]], on="building_id", how="left", validate="many_to_one")
t = pd.to_numeric(x.thermal_sensation, errors="coerce")
tsv = t.where(t.notna() & t.between(-3, 3) & np.isclose(t, t.round()))
pref = x.thermal_preference.astype("string").str.strip().str.lower()
pub = x.publication.astype("string").str.strip()
keep = tsv.notna() & pref.isin(PREFS) & x[NUM].notna().all(axis=1) & pub.notna()
x = x[keep].reset_index(drop=True)
assert len(x) == len(d) and (pub[keep].reset_index(drop=True).to_numpy() == g).all()
inf = x.building_id_inf.astype(str).str.strip().str.lower().eq("yes").to_numpy()
print("records", len(x), "buildings", x.building_id.nunique(), "inferred-id records", inf.sum(), "share %.3f" % inf.mean(),
      "inferred-id buildings", x.building_id[inf].nunique(), "publications with any inferred id", pd.Series(g[inf]).nunique(),
      "publications with only inferred ids", int((pd.Series(inf).groupby(g).mean() == 1).sum()))
nb = x.groupby(g).building_id.nunique()
for tag, m in [("all records", np.ones(len(x), bool)), ("reported ids", ~inf), ("inferred ids", inf)]:
    a = acc("M_R", m)
    print(f"{tag}: n={m.sum()} pubs={len(a)} R-B {ci(acc('M_R',m)-acc('M_B',m))} | B-P {ci(acc('M_B',m)-acc('M_P',m))} | R-P {ci(acc('M_R',m)-acc('M_P',m))}")
dBP = acc("M_B")-acc("M_P"); dRB = acc("M_R")-acc("M_B")
for tag, sel in [("<=2 buildings", nb <= 2), ("3-9 buildings", (nb >= 3) & (nb <= 9)), (">=10 buildings", nb >= 10)]:
    k = nb[sel].index
    print(f"publications with {tag}: {len(k)} pubs, records {int(pd.Series(g).isin(k).sum())} | R-B {ci(dRB.loc[k])} | B-P {ci(dBP.loc[k])}")

print("== C. External test: H10/H11 with 200,000 resamples; pooled accuracies")
db = pd.read_csv(f"{R}/external/results/A/A_main_dbii_oof.csv.gz"); ct = pd.read_csv(f"{R}/external/results/A/A_ctcd_predictions.csv.gz")
def sacc(df, cols):
    n = df.groupby("source").size(); keep = n[n >= 50].index
    return pd.concat([(df[c] == df.y).groupby(df.source).mean().loc[keep] for c in cols], axis=1).mean(1)
eR, eP = sacc(db, [f"rep{r}_R" for r in range(3)]), sacc(db, [f"rep{r}_P" for r in range(3)])
xR, xP, xT = sacc(ct, [f"rep{r}_R" for r in range(3)]), sacc(ct, [f"rep{r}_P" for r in range(3)]), sacc(ct, ["T0"])
E_ = np.c_[eR, eP]; X_ = np.c_[xR, xP]
print("est_R est_P ext_R ext_P T0:", [round(v.mean(), 4) for v in (eR, eP, xR, xP, xT)])
h10 = []; h11 = []; eerr = []
r2 = np.random.default_rng(2026)
for _ in range(20):
    i = r2.integers(0, len(E_), (10000, len(E_))); j = r2.integers(0, len(X_), (10000, len(X_)))
    e = E_[i].mean(1); xx = X_[j].mean(1)
    h10.append(e[:, 0]-xx[:, 0]); eerr.append(e[:, 1]-xx[:, 1]); h11.append(np.abs(e[:, 0]-xx[:, 0])-np.abs(e[:, 1]-xx[:, 1]))
h10, h11, eerr = map(np.concatenate, (h10, h11, eerr))
pt = lambda v: 100*v
print("H10 %.2f (%.2f, %.2f)" % (pt(eR.mean()-xR.mean()), *np.percentile(pt(h10), [2.5, 97.5])))
print("est_P-ext_P %.2f (%.2f, %.2f)" % (pt(eP.mean()-xP.mean()), *np.percentile(pt(eerr), [2.5, 97.5])))
print("H11 %.2f (%.2f, %.2f); share of resamples <=0: %.4f" % (pt(abs(eR.mean()-xR.mean())-abs(eP.mean()-xP.mean())), *np.percentile(pt(h11), [2.5, 97.5]), (h11 <= 0).mean()))
print("CTCD pooled accuracy: transferred P model %.3f, R pipeline %.3f, always neutral %.3f; neutral share %.3f" % (
    np.mean([(ct[f"rep{r}_P"] == ct.y).mean() for r in range(3)]), np.mean([(ct[f"rep{r}_R"] == ct.y).mean() for r in range(3)]), (ct.T0 == ct.y).mean(), (ct.y == 1).mean()))

print("== D. Sensitivity of the adaptive rule T3 to its half-width")
a = pd.read_csv(f"{R}/adaptive/results/oof_predictions.csv.gz"); ya = a.y_pref.to_numpy(); ga = a.publication
n = ga.value_counts(); keep = n[n >= 50].index
def acca(nm): return pd.concat([(a[f"rep{r}_{nm}"] == ya).groupby(ga).mean().loc[keep] for r in range(5)], axis=1).mean(1)
bR, bP = acca("MBASE_R"), acca("MBASE_P")
for band in [2.0, 2.5, 3.0, 3.5, 4.0, 5.0]:
    p = np.where(a.dev > band, 0, np.where(a.dev < -band, 2, 1)); t3 = pd.Series(p == ya).groupby(ga).mean().loc[keep]
    print(f"band {band}: T3 {t3.mean():.3f} | BASE(R)-T3 {ci(bR-t3)} wins {(bR>t3).sum()}/{len(t3)} | BASE(P)-T3 {ci(bP-t3)} wins {(bP>t3).sum()}/{len(t3)}")
print("== E. lr_C0.01 minus rf_deep under P, study accuracy pp:", ci(acc("cand_lr_C0.01_P")-acc("cand_rf_deep_P")))
