#!/usr/bin/env python3
"""Pre-registered v5, part C (see external/PREREG.md): simulation with known new-source accuracy.

Usage:
  python external/simulate.py --out external/results            # full (4 sigma x 10 reps)
  python external/simulate.py --reps 1 --out /tmp/smoke_sim       # smoke test
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, GroupKFold
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s)
    sys.modules[name] = m; s.loader.exec_module(m); return m
ext = _load("ext", ROOT / "extensions" / "run.py")
SIGMAS = [0.0, 0.25, 0.5, 1.0]
BETA = np.array([1.0, 0.3, -0.3, 0.2, 0.5]); GAMMA = np.array([-0.3, 0.0, 0.2, 0.4]); THR = 1.6
LEARNERS = ["lr_C1", "rf_deep"]
XCOLS = [f"x{i}" for i in range(1, 6)]
T_START = time.time()


SCEN = {"W": dict(mu_sd=0.5, gamma=GAMMA, seed0=9000), "S": dict(mu_sd=1.0, gamma=-0.3 + 0.7 * np.arange(12) / 11, seed0=9500)}


def world(rng, n_src, sigma, offset=0, mu_sd=0.5, gamma=GAMMA):
    rows = []
    for s in range(n_src):
        n = int(np.clip(round(np.exp(rng.normal(np.log(700), 0.6))), 150, 3000))
        mu = rng.normal(0, mu_sd, 5); c = rng.integers(0, len(gamma))
        u, b = rng.normal(0, sigma), rng.normal(0, sigma / 2)
        x = rng.normal(mu, 1, (n, 5))
        z = x @ BETA + 0.5 * x[:, 1] * x[:, 2] + gamma[c] + u + b * x[:, 0] + rng.logistic(0, 1, n)
        y = np.where(z < -THR, 0, np.where(z > THR, 2, 1))
        rows.append(pd.DataFrame(x, columns=XCOLS).assign(c=str(c), source=f"s{offset + s}", y=y))
    return pd.concat(rows, ignore_index=True)


def model(name):
    pre = ColumnTransformer([("num", StandardScaler(), XCOLS), ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["c"])])
    return make_pipeline(pre, ext.estimators()[name]())


def src_macro(correct, src):
    return float(pd.Series(correct).groupby(np.asarray(src)).mean().mean())


def cv(d, name, scheme, seed):
    y, pred = d.y.to_numpy(), np.zeros(len(d), int)
    sp = (StratifiedKFold(5, shuffle=True, random_state=seed).split(d, y) if scheme == "R"
          else GroupKFold(5, shuffle=True, random_state=seed).split(d, y, d.source.to_numpy()))
    for tr, te in sp:
        pred[te] = model(name).fit(d.iloc[tr], y[tr]).predict(d.iloc[te])
    return src_macro(pred == y, d.source)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="external/results"); ap.add_argument("--reps", type=int, default=10)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    res = []
    for sc, cfg in SCEN.items():
      for si, sigma in enumerate(SIGMAS):
        for r in range(a.reps):
            seed = cfg["seed0"] + 100 * si + r; rng = np.random.default_rng(seed)
            kw = dict(mu_sd=cfg["mu_sd"], gamma=cfg["gamma"])
            tr, te = world(rng, 30, sigma, **kw), world(rng, 30, sigma, offset=1000, **kw)
            shares = np.bincount(tr.y, minlength=3) / len(tr)
            for name in LEARNERS:
                R, P = cv(tr, name, "R", seed), cv(tr, name, "P", seed)
                truth = src_macro(model(name).fit(tr, tr.y).predict(te) == te.y.to_numpy(), te.source)
                res.append({"scenario": sc, "sigma": sigma, "rep": r, "learner": name, "n_train": len(tr), "R": R, "P": P, "truth": truth,
                            "R_minus_truth_pp": 100 * (R - truth), "P_minus_truth_pp": 100 * (P - truth),
                            "share_cool": shares[0], "share_neutral": shares[1], "share_warm": shares[2]})
                print(f"  {sc} sigma={sigma} rep={r} {name} R={R:.3f} P={P:.3f} truth={truth:.3f} t={time.time()-T_START:.0f}s", flush=True)
            pd.DataFrame(res).to_csv(out / "C_simulation_runs.csv", index=False)
    d = pd.DataFrame(res)
    q = lambda s, p: float(np.percentile(s, p))
    summ = d.groupby(["scenario", "sigma", "learner"]).agg(
        R_minus_truth_mean=("R_minus_truth_pp", "mean"), R_minus_truth_p2_5=("R_minus_truth_pp", lambda s: q(s, 2.5)),
        R_minus_truth_p97_5=("R_minus_truth_pp", lambda s: q(s, 97.5)),
        P_minus_truth_mean=("P_minus_truth_pp", "mean"), absP_minus_truth_mean=("P_minus_truth_pp", lambda s: s.abs().mean()),
        absR_minus_truth_mean=("R_minus_truth_pp", lambda s: s.abs().mean()),
        P_minus_truth_p2_5=("P_minus_truth_pp", lambda s: q(s, 2.5)), P_minus_truth_p97_5=("P_minus_truth_pp", lambda s: q(s, 97.5)),
        truth_mean=("truth", "mean"), share_neutral=("share_neutral", "mean")).reset_index()
    summ.round(3).to_csv(out / "C_simulation_summary.csv", index=False)
    g = summ.set_index(["scenario", "sigma", "learner"])
    verdict = {"reps": a.reps}
    for sc in SCEN:
        m = g.loc[(sc, 0.5, "rf_deep")]
        verdict[sc] = {"H14_R_overstates_truth_sigma0.5_rf_deep": {"mean_pp": round(m.R_minus_truth_mean, 2), "p2_5_pp": round(m.R_minus_truth_p2_5, 2),
                                                                  "pass": bool(m.R_minus_truth_mean >= 2 and m.R_minus_truth_p2_5 > 0)},
                       "H15_P_tracks_truth_sigma0.5_rf_deep": {"mean_abs_pp": round(m.absP_minus_truth_mean, 2), "pass": bool(m.absP_minus_truth_mean < 1)},
                       "H16_no_optimism_sigma0": {ln: {"mean_abs_pp": round(g.loc[(sc, 0.0, ln)].absR_minus_truth_mean, 2),
                                                       "pass": bool(g.loc[(sc, 0.0, ln)].absR_minus_truth_mean < 1)} for ln in LEARNERS}}
    verdict["runtime_s"] = round(time.time() - T_START)
    (out / "C_verdict.json").write_text(json.dumps(verdict, indent=2))
    pd.set_option("display.width", 250); print(summ.round(2).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
