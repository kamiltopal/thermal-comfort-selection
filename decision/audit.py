"""Exploratory analysis of frozen OUT2 predictions. Run from the repository root."""
from pathlib import Path
import hashlib, sys
import numpy as np
import pandas as pd
path=Path(sys.argv[1] if len(sys.argv)>1 else 'adaptive/results/oof_predictions.csv.gz')
assert hashlib.sha256(path.read_bytes()).hexdigest()=='6904b14efec8f7db79e58a90cf34a41362a2d93aa47a81e189bb22992a88ccb6'
d=pd.read_csv(path)
out=Path(__file__).parent/'results'
out.mkdir(exist_ok=True)
def save(name,rows):
    pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False,float_format='%.7f')
def ci(x):
    x=np.asarray(x)
    bs=np.random.default_rng(20261215).choice(x,(20000,len(x))).mean(axis=1)
    return dict(mean=x.mean(),lo=np.quantile(bs,.025),hi=np.quantile(bs,.975))
summary,details,local,thresholds=[],[],[],[]
rng=np.random.default_rng(1729)
nv=d.cooling_type.eq('naturally ventilated')
for subset,data in [('all',d),('NV',d[nv]),('monthly',d[d.has_tmot]),('NV_monthly',d[nv & d.has_tmot])]:
    rows=[]
    for pub,g in data.groupby('publication'):
        n=len(g)
        if n<50: continue
        y=g.y_pref.to_numpy()[:,None]
        row=dict(subset=subset,publication=pub,n=n)
        correct={}
        for tag,key in [('T','T3'),('R','MBASE_R'),('P','MBASE_P')]:
            p=g[[f'rep{i}_{key}' for i in range(5)]].to_numpy()
            assert np.isin(p,[0,1,2]).all() and np.isin(y,[0,1,2]).all()
            correct[tag]=(p==y).astype(int)
            rates=[p==y,abs(p-y)==2,(y==1)&(p!=1),(y!=1)&(p==1)]
            assert np.all(np.stack(rates).sum(0)==1)
            for label,a in zip(['acc','opposite','extra','miss'],rates):
                row[tag+'_'+label]=100*a.mean()
        rows.append(row)
        if subset not in ['all','NV']: continue
        # Each of 5 frozen P fits makes a separate choice on the same k labels.
        # Evaluate only on the complement. Ties retain T3.
        delta=correct['P']-correct['T']
        ks=[k for k in [5,10,20,50,100,200] if n>=k+30]
        draws=np.array([rng.choice(n,max(ks),replace=False) for _ in range(500)])
        sums=np.cumsum(delta[draws],axis=1)
        for k in ks:
            train=sums[:,k-1,:]
            gain=100*(delta.sum(axis=0)-train)/(n-k)
            for margin in [0,2]:
                take=train*100>margin*k
                local.append(dict(subset=subset,publication=pub,n=n,k=k,margin=margin,
                    choose_P_pct=100*take.mean(),vs_T=(take*gain).mean(),vs_P=((take-1)*gain).mean(),
                    P_vs_T=gain.mean()))
    a=pd.DataFrame(rows)
    details.extend(rows)
    meta=dict(subset=subset,sources=len(a),records=a.n.sum())
    for col in a.columns[3:]:
        summary.append(dict(**meta,metric=col,**ci(a[col])))
    for m in ['acc','opposite','extra','miss']:
        summary.append(dict(**meta,metric='P-T_'+m,**ci(a['P_'+m]-a['T_'+m])))
    r=a.R_acc-a.T_acc
    p=a.P_acc-a.T_acc
    for lab,x in [('R-T',r),('R-P',r-p)]:
        summary.append(dict(**meta,metric=lab,**ci(x)))
    for t in [0,1,2,3,5]:
        yes=r>t+1e-10
        ok=p>t+1e-10
        thresholds.append(dict(**meta,threshold=t,R_yes=yes.sum(),P_yes=ok.sum(),both=(yes&ok).sum(),
                               R_only=(yes&~ok).sum(),P_only=(~yes&ok).sum(),neither=(~yes&~ok).sum(),
                               R_only_P_negative=(yes&(p< -1e-10)).sum()))
save('summary',summary)
save('sources',details)
save('thresholds',thresholds)
save('local_by_source',local)
l=pd.DataFrame(local)
res=[]
for cohort,min_n in [('common',250),('common_short',50),('available',0)]:
    for (sub,k,t),g in l[l.n>=min_n].groupby(['subset','k','margin']):
        if cohort=='common_short' and k>20: continue
        for metric in ['vs_T','vs_P','choose_P_pct','P_vs_T']:
            res.append(dict(cohort=cohort,subset=sub,k=k,margin=t,sources=len(g),metric=metric,**ci(g[metric])))
save('local_summary',res)
s=pd.DataFrame(summary).query("subset=='all'").set_index('metric')['mean']
assert round(s['R-P'],2)==5.65 and round(s['P-T_acc'],2)==1.17
print('Reference checks passed')
