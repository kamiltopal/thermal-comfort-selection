"""Independent recomputation of v5 hypothesis statistics from saved predictions (no model code imported)."""
import sys, json
import numpy as np, pandas as pd
R = sys.argv[1] if len(sys.argv) > 1 else "external/results"

def acc_by_src(df, cols, min_n=50):
    n = df.groupby("source").size(); keep = n[n >= min_n].index
    return pd.concat([(df[c] == df.y).groupby(df.source).mean().loc[keep] for c in cols], axis=1).mean(axis=1)

def boot(fn, *arrs, B=2000, seed=1):
    rng = np.random.default_rng(seed); out = []
    for _ in range(B):
        out.append(fn(*[a[rng.integers(0, len(a), len(a))] if a is not None else None for a in arrs]))
    return np.percentile(out, [2.5, 97.5]) * 100

res = {}
try:
    db = pd.read_csv(f"{R}/A/A_main_dbii_oof.csv.gz"); ct = pd.read_csv(f"{R}/A/A_ctcd_predictions.csv.gz")
    reps = sorted({c.split("_")[0] for c in db.columns if c.startswith("rep")})
    eR = acc_by_src(db, [f"{r}_R" for r in reps]); eP = acc_by_src(db, [f"{r}_P" for r in reps]).loc[eR.index]
    xR = acc_by_src(ct, [f"{r}_R" for r in reps]); xP = acc_by_src(ct, [f"{r}_P" for r in reps]).loc[xR.index]
    xT0 = acc_by_src(ct, ["T0"]).loc[xR.index]
    E = np.c_[eR, eP]; X = np.c_[xR, xP]
    h10 = lambda e, x: e[:, 0].mean() - x[:, 0].mean()
    h11 = lambda e, x: abs(e[:, 0].mean() - x[:, 0].mean()) - abs(e[:, 1].mean() - x[:, 1].mean())
    res["A"] = {"est_R": eR.mean(), "est_P": eP.mean(), "ext_R": xR.mean(), "ext_P": xP.mean(), "T0_ext": xT0.mean(),
                "H10_pp": 100 * h10(E, X), "H10_ci": boot(h10, E, X).tolist(), "H11_pp": 100 * h11(E, X), "H11_ci": boot(h11, E, X).tolist(),
                "H12_pp": 100 * (xP - xT0).mean(), "H12_ci": boot(lambda d: d.mean(), (xP - xT0).to_numpy()).tolist(),
                "ext_P_pctile_in_DBII_P": float((eP < xP.mean()).mean())}
    h = ct[ct.has_tpma]
    res["A"]["T3s_minus_extP_pp"] = 100 * (acc_by_src(h, ["T3s"]) - acc_by_src(h, [f"{r}_P" for r in reps])).mean()
    res["A"]["T2s_minus_extP_pp"] = 100 * (acc_by_src(ct, ["T2s"]) - xP).mean()
except FileNotFoundError as e:
    res["A"] = str(e)
try:
    b = pd.read_csv(f"{R}/B/B_ctcd_oof.csv.gz"); reps = sorted({c.split("_")[0] for c in b.columns if c.startswith("rep")})
    aR = acc_by_src(b, [f"{r}_R" for r in reps]); aG = acc_by_src(b, [f"{r}_G" for r in reps]); aT = acc_by_src(b, [f"{r}_T0" for r in reps])
    d = (aR - aG).to_numpy(); d2 = (aG - aT).to_numpy()
    res["B"] = {"M_R": aR.mean(), "M_G": aG.mean(), "T0": aT.mean(), "H13_pp": 100 * d.mean(), "H13_ci": boot(lambda x: x.mean(), d).tolist(),
                "G_minus_T0_pp": 100 * d2.mean(), "G_minus_T0_ci": boot(lambda x: x.mean(), d2).tolist()}
except FileNotFoundError as e:
    res["B"] = str(e)
try:
    c = pd.read_csv(f"{R}/C/C_simulation_runs.csv")
    c["Rt"] = 100 * (c.R - c.truth); c["Pt"] = 100 * (c.P - c.truth)
    res["C"] = c.groupby(["scenario", "sigma", "learner"]).agg(R_minus_truth=("Rt", "mean"), R_p2_5=("Rt", lambda s: np.percentile(s, 2.5)),
                                                                abs_P_minus_truth=("Pt", lambda s: s.abs().mean()),
                                                                abs_R_minus_truth=("Rt", lambda s: s.abs().mean())).round(2).reset_index().to_dict("records")
except FileNotFoundError as e:
    res["C"] = str(e)
print(json.dumps(res, indent=1, default=lambda o: round(float(o), 4)))
