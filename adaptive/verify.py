import numpy as np, pandas as pd, sys
o = pd.read_csv(sys.argv[1]); reps = 5
def pp(mask, a, b):
    d = o[mask]; keep = d.publication.value_counts(); keep = keep[keep >= 50].index; d = d[d.publication.isin(keep)]
    acc = lambda n: np.mean([(d[f"rep{r}_{n}"] == d.y_pref).groupby(d.publication).mean() for r in range(reps)], axis=0)
    x, z = acc(a), acc(b); diff = x - z; rng = np.random.default_rng(0)
    bs = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)]
    return 100*diff.mean(), 100*np.percentile(bs, 2.5), 100*np.percentile(bs, 97.5), (diff > 0).mean(), len(diff)
allm = np.ones(len(o), bool)
for lab, a, b in [("H8", "MADAPT_P", "MBASE_P"), ("H9", "MADAPT_P", "T3"), ("BASEDEV-BASE", "MBASEDEV_P", "MBASE_P"),
                  ("BASEDEV-T3", "MBASEDEV_P", "T3"), ("MBASE_P-T3", "MBASE_P", "T3"), ("R-P", "MBASE_R", "MBASE_P")]:
    print(lab, ["%.2f" % v for v in pp(allm, a, b)])
print("--- exploratory: top measured")
m = o.has_top.to_numpy()
print("records", m.sum(), "pubs>=50", (o[m].publication.value_counts() >= 50).sum())
for lab, a, b in [("MBASE_P-T3", "MBASE_P", "T3"), ("MADAPT_P-T3", "MADAPT_P", "T3"), ("ADAPT-BASE", "MADAPT_P", "MBASE_P"), ("T3-T0", "T3", "T0_P")]:
    print(lab, ["%.2f" % v for v in pp(m, a, b)])
print("--- top not measured")
m = ~o.has_top.to_numpy()
print("records", m.sum(), "pubs>=50", (o[m].publication.value_counts() >= 50).sum())
for lab, a, b in [("MBASE_P-T3", "MBASE_P", "T3"), ("MADAPT_P-T3", "MADAPT_P", "T3"), ("ADAPT-BASE", "MADAPT_P", "MBASE_P")]:
    print(lab, ["%.2f" % v for v in pp(m, a, b)])
print("--- by pub: T3 - MBASE_P")
rows = []
for p, d in o.groupby("publication"):
    if len(d) < 50: continue
    mb = np.mean([(d[f"rep{r}_MBASE_P"] == d.y_pref).mean() for r in range(reps)])
    t3 = (d.rep0_T3 == d.y_pref).mean()
    rows.append(dict(pub=p, n=len(d), cooling=d.cooling_type.mode()[0], climate=d.climate.mode()[0],
                     t3_minus_mbase_pp=100*(t3-mb), abs_dev=d.dev.abs().median()))
r = pd.DataFrame(rows)
print(r.groupby("cooling").t3_minus_mbase_pp.agg(["count", "mean", "median", lambda s: (s > 0).mean()]).round(2))
r["clim1"] = r.climate.astype(str).str[:1]
print(r.groupby("clim1").t3_minus_mbase_pp.agg(["count", "mean", "median", lambda s: (s > 0).mean()]).round(2))
print(r.groupby("climate").t3_minus_mbase_pp.agg(["count", "mean"]).round(2))
r.to_csv(sys.argv[2], index=False)
