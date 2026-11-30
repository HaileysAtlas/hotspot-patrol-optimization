import pandas as pd, geopandas as gpd, numpy as np, pickle, sys, json, itertools
from top_lib import solve_top, SPEED
BEAT=sys.argv[1]; TL=float(sys.argv[2]) if len(sys.argv)>2 else 120
S=gpd.read_file(f'data/risk_{BEAT}.gpkg'); D=pickle.load(open(f'data/net_{BEAT}.pkl','rb'))['D']
a=pd.read_parquet(f'data/inc_{BEAT}.parquet')
st=gpd.read_file('gis/PoliceStationsDec2012.shp').to_crs(S.crs); stn=st[st.DIST=='11'].geometry.iloc[0]
dep=int(np.argmin(S.geometry.interpolate(0.5,normalized=True).distance(stn)))
L=S.len_ft.values
def eb(x,t):
    r=x/t; m=r.mean(); v=r.var(ddof=1)-(m/t).mean()
    if v<=0: return np.full_like(r,m,dtype=float)
    al=m*m/v; be=m/v; return (x+al)/(t+be)
MAINYRS=[2019,2022,2023]
def cnt(mask):
    c=a[mask].groupby('seg_id').size(); return S.seg_id.map(c).fillna(0).values.astype(float)
res=[]; plans={}; VALS={}; CANDS={}
for wt in ['First','Second','Third']:
    tr=cnt(a.yr.isin(MAINYRS)&(a.watch==wt)); te=cnt((a.yr==2024)&(a.watch==wt)); cv=cnt(a.yr.between(2019,2023)&(a.watch==wt))
    inputs={'Count (EB)':eb(tr,3.0),
            'Density per 100 ft (EB)':eb(tr,3.0*L/100.0),
            'Gi* hot segments (contiguity, 95%+)':tr*(S[f'bin_GI_Contiguity_{wt}'].values>=2),
            'Count incl. COVID years (EB)':eb(cv,5.0)}
    for nm,val in inputs.items():
        order=[c for c in np.argsort(-val,kind='stable') if c!=dep and val[c]>0][:30]
        if len(order)<30: order+= [c for c in np.argsort(-tr,kind="stable") if c!=dep and c not in order][:30-len(order)]
        VALS[f'{wt}|{nm}']=val; CANDS[f'{wt}|{nm}']=np.array(order)
        for K,T,dw in itertools.product([1,2,3],[60,120,240],[10,15]):
            if nm=='Count incl. COVID years (EB)' and dw!=15: continue
            r=solve_top(D,dep,val,order,K,T,dw,timelimit=TL)
            v=r['visited']
            res.append(dict(beat=BEAT,watch=wt,input=nm,K=K,T=T,dwell=dw,objective=r['obj'],bound=r['bound'],status=r['status'],gap=r['gap'],seconds=round(r['sec'],1),
                stops=len(v),cand_share_of_input=100*val[order].sum()/max(val.sum(),1e-9),segments_visited=';'.join(str(int(S.seg_id[i])) for i in v),
                train_incidents=tr.sum(),train_captured_pct=100*tr[v].sum()/max(tr.sum(),1),
                test2024_incidents=te.sum(),test2024_captured_pct=100*te[v].sum()/max(te.sum(),1),
                street_miles_visited=L[v].sum()/5280,pct_beat_street_miles=100*L[v].sum()/L.sum(),
                route_minutes=';'.join(f'{m:.1f}' for m in r['route_min']),travel_min=sum(r['route_min'])-dw*len(v)))
            plans[(wt,nm,K,T,dw)]=r['routes']
            print(wt,nm[:12],K,T,dw,r['status'],round(r['gap'],4),len(v),round(res[-1]['train_captured_pct'],1),round(res[-1]['test2024_captured_pct'],1),round(r['sec'],1),flush=True)
R=pd.DataFrame(res); R.to_csv(f'data/top_grid_{BEAT}.csv',index=False)
np.savez(f'data/Patrol_Bundle_{BEAT}.npz',D=D,dep=dep,vals=VALS,cands=CANDS)
pickle.dump(dict(plans=plans,dep=dep),open(f'data/plans_{BEAT}.pkl','wb'))
