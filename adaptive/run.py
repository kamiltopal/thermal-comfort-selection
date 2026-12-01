#!/usr/bin/env python3
"""Pre-registered v4 (see adaptive/PREREG.md): adaptive-deviation feature and wider outdoor coverage.

Usage:
  python adaptive/run.py --measurements raw/db_measurements_v2.1.0.csv.gz --metadata raw/db_metadata.csv --out adaptive/results
  python adaptive/run.py ... --reps 1 --max-per-pub 150 --out /tmp/smoke      # smoke test
"""
from __future__ import annotations
import argparse, importlib.util, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
def _load(name, path):
    s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s)
    sys.modules[name] = m; s.loader.exec_module(m); return m
ext = _load("ext", ROOT / "extensions" / "run.py")
pilot, gen = ext.pilot, ext.gen
NUM = pilot.NUM
FEATS = {"BASE": NUM, "ADAPT": ["dev" if c == "ta" else c for c in NUM], "BASEDEV": NUM + ["dev"]}
T_START = time.time()


def add_adaptive(d):
    d = d.copy()
    for c in ("t_mot_isd", "t_out", "top", "tr", "ta"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["t_pma_raw"] = d.t_mot_isd.fillna(d.t_out)
    d["t_pma"] = d.t_pma_raw.clip(10, 33.5)
    d["t_op"] = ext.operative(d)
    d["dev"] = d.t_op - (0.31 * d.t_pma + 17.8)
    return d


def t3(d, band=3.5):
    return np.where(d.dev > band, 0, np.where(d.dev < -band, 2, 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measurements", required=True); ap.add_argument("--metadata", required=True)
    ap.add_argument("--out", default="adaptive/results"); ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--max-per-pub", type=int, default=0)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    d = add_adaptive(pilot.load(a.measurements, a.metadata))
    if a.max_per_pub:
        d = d.groupby("publication", group_keys=False).head(a.max_per_pub).reset_index(drop=True)
    o = d[d.t_pma_raw.notna()].reset_index(drop=True)
    print(f"OUT2 records={len(o)} pubs={o.publication.nunique()} pubs>=50={(o.publication.value_counts() >= 50).sum()} "
          f"(of {len(d)}, {d.publication.nunique()} pubs)", flush=True)

    log, reps = [], []
    pools = {k: ext.pool(v) for k, v in FEATS.items()}
    for r in range(a.reps):
        P = {}
        for scheme, off in (("R", 500), ("P", 510)):
            sb = 1000 * r + off
            for k, C in pools.items():
                P[f"M{k}_{scheme}"], t0 = ext.nested(o, C, scheme, sb, log, k)
            P[f"T0_{scheme}"] = t0
        P["T3"] = t3(o)
        reps.append(P)
        pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    names = list(reps[0])
    pd.concat([pd.DataFrame({f"rep{i}_{n}": v for n, v in P.items()}) for i, P in enumerate(reps)], axis=1).assign(
        publication=o.publication, y_pref=o.y_pref, cooling_type=o.cooling_type, climate=o.climate,
        has_tmot=o.t_mot_isd.notna(), has_top=o.top.notna(), dev=o.dev.round(3)).to_csv(
        out / "oof_predictions.csv.gz", index=False)

    metrics, diffs = [], []
    comps = [("H8: MADAPT(P)-MBASE(P)", "MADAPT_P", "MBASE_P"), ("H9: MADAPT(P)-T3", "MADAPT_P", "T3"),
             ("MBASEDEV(P)-MBASE(P)", "MBASEDEV_P", "MBASE_P"), ("MBASEDEV(P)-T3", "MBASEDEV_P", "T3"),
             ("MBASE(R)-MBASE(P)", "MBASE_R", "MBASE_P"), ("MADAPT(R)-MADAPT(P)", "MADAPT_R", "MADAPT_P"),
             ("MBASEDEV(R)-MBASEDEV(P)", "MBASEDEV_R", "MBASEDEV_P"),
             ("MBASE(P)-T0(P)", "MBASE_P", "T0_P"), ("MADAPT(P)-T0(P)", "MADAPT_P", "T0_P"),
             ("T3-T0(P)", "T3", "T0_P"), ("MBASE(P)-T3", "MBASE_P", "T3")]

    def block(mask, tag):
        k = np.asarray(mask)
        dd = o[k].reset_index(drop=True); rr = [{n: P[n][k] for n in names} for P in reps]
        metrics.extend(ext.metric_rows(dd, rr, names, tag))
        acc = {n: ext.per_pub(dd, rr, n) for n in names}
        for lab, x, z in comps:
            diffs.append(ext.boot_diff(acc[x][0], acc[z][0], lab, tag, acc[x][1], acc[z][1]))

    block(np.ones(len(o), bool), "OUT2")
    block(o.cooling_type.eq("naturally ventilated").to_numpy(), "OUT2_NV")
    block(o.t_mot_isd.notna().to_numpy(), "OUT2_restricted_to_tmot")

    dif = pd.DataFrame(diffs)
    verdict = {"reps": a.reps, "out2_records": len(o), "runtime_s": round(time.time() - T_START)}
    for h, lab in (("H8_adaptive_feature", "H8: MADAPT(P)-MBASE(P)"), ("H9_model_over_adaptive_rule", "H9: MADAPT(P)-T3")):
        r = dif[(dif.set == "OUT2") & (dif.comparison == lab)].iloc[0]
        verdict[h] = {"diff_pp": round(r.diff_pp, 2), "ci_pp": [round(r.ci_lo_pp, 2), round(r.ci_hi_pp, 2)],
                      "share_pubs_better": round(r.share_pubs_better, 3), "pass": bool(r.diff_pp >= 2 and r.ci_lo_pp > 0)}
    pd.DataFrame(log).to_csv(out / "selections.csv", index=False)
    pd.DataFrame(metrics).round(4).to_csv(out / "metrics.csv", index=False)
    dif.round(3).to_csv(out / "differences.csv", index=False)
    (out / "verdict.json").write_text(json.dumps(verdict, indent=2))
    pd.set_option("display.width", 220)
    print(pd.DataFrame(metrics).round(4).to_string(index=False))
    print(dif.round(2).to_string(index=False)); print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
