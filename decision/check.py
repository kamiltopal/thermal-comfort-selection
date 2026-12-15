"""Independent verification via per-source confusion matrices, standard library only."""
import csv, gzip, sys
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
root=Path(__file__).parent/'results'
groups=defaultdict(Counter)
with gzip.open(sys.argv[1] if len(sys.argv)>1 else 'adaptive/results/oof_predictions.csv.gz','rt',encoding='utf8') as f:
    for r in csv.DictReader(f):
        key=r['publication']
        for sub in ['all']+(['NV'] if r['cooling_type']=='naturally ventilated' else []):
            for m in ['T3','MBASE_R','MBASE_P']:
                c=groups[sub,key,m]
                for i in range(5):
                    c[int(r['y_pref']),int(r[f'rep{i}_{m}'])]+=1
with open(root/'sources.csv',encoding='utf8') as f:
    for r in csv.DictReader(f):
        if r['subset'] not in ['all','NV']: continue
        for tag,m in zip('TRP',['T3','MBASE_R','MBASE_P']):
            c=groups[r['subset'],r['publication'],m]
            assert sum(c.values())==5*int(r['n'])
            counts=dict(acc=sum(c[i,i] for i in range(3)),opposite=c[0,2]+c[2,0],extra=c[1,0]+c[1,2],miss=c[0,1]+c[2,1])
            for name,v in counts.items():
                assert abs(100*v/sum(c.values())-float(r[tag+'_'+name]))<1e-6
for r in csv.DictReader(open(root/'local_by_source.csv',encoding='utf8')):
    assert abs(float(r['vs_T'])-float(r['vs_P'])-float(r['P_vs_T']))<1e-6
    assert int(r['n'])-int(r['k'])>=30
print('Confusion matrices and local gain identities passed')
