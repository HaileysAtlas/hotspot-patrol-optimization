import pandas as pd, geopandas as gpd, numpy as np, networkx as nx, sys, pickle
from scipy.stats import norm, spearmanr
BEAT=sys.argv[1]
s=gpd.read_file(f'data/segs_{BEAT}.gpkg'); a=pd.read_parquet(f'data/assigned_{BEAT}.parquet')
a=a[a.inside_seg & (a.yr<=2024)].copy()
h=a.date.dt.hour
a['watch']=np.where((h>=23)|(h<7),'First',np.where(h<15,'Second','Third'))
S=s[s.inside].copy().reset_index(drop=True); ids=S.seg_id.tolist(); n=len(S)
key=lambda p:(round(p[0],1),round(p[1],1))
# network over full window
G=nx.Graph()
for r in s.itertuples():
    c=list(r.geometry.coords); u,v=key(c[0]),key(c[-1])
    if G.has_edge(u,v): G[u][v]['w']=min(G[u][v]['w'],r.len_ft)
    else: G.add_edge(u,v,w=r.len_ft)
ends={r.seg_id:(key(list(r.geometry.coords)[0]),key(list(r.geometry.coords)[-1]),r.len_ft) for r in S.itertuples()}
nodes=set(x for e in ends.values() for x in e[:2])
sp={u:nx.single_source_dijkstra_path_length(G,u,weight='w') for u in nodes}
D=np.full((n,n),np.inf)
for i,si in enumerate(ids):
    ui,vi,li=ends[si]
    for j,sj in enumerate(ids):
        if i==j: D[i,j]=0; continue
        uj,vj,lj=ends[sj]
        best=min(sp[x].get(y,np.inf) for x in (ui,vi) for y in (uj,vj))
        D[i,j]=li/2+best+lj/2
C=np.zeros((n,n))
for i,si in enumerate(ids):
    for j,sj in enumerate(ids):
        if i==j or set(ends[si][:2])&set(ends[sj][:2]): C[i,j]=1
W={'Contiguity (shared intersection)':C,'Network distance 500 ft':(D<=500).astype(float),'Network distance 1,000 ft':(D<=1000).astype(float)}
def gistar(x,w):
    n=len(x); xb=x.mean(); Sd=np.sqrt((x**2).mean()-xb**2)
    sw=w.sum(1); num=w@x-xb*sw; den=Sd*np.sqrt((n*(w**2).sum(1)-sw**2)/(n-1))
    z=num/den; p=2*(1-norm.cdf(np.abs(z)))
    b=np.where(p<.01,3,np.where(p<.05,2,np.where(p<.10,1,0)))*np.sign(z)
    return z,p,b.astype(int)
def counts(mask):
    c=a[mask].groupby('seg_id').size(); return S.seg_id.map(c).fillna(0).values
WIN={'Main (2019, 2022, 2023)':a.yr.isin([2019,2022,2023]),'All 2019-2023 (incl. COVID)':a.yr.between(2019,2023),'COVID only (2020-2021)':a.yr.isin([2020,2021]),'Test 2024':a.yr==2024}
for yr in range(2015,2025): S[f'n{yr}']=counts(a.yr==yr)
for k,m in WIN.items(): S['n_'+k]=counts(m)
for wt in ['First','Second','Third']:
    S['n_main_'+wt]=counts(a.yr.isin([2019,2022,2023])&(a.watch==wt))
# Empirical Bayes (Poisson-gamma, method of moments on per-year counts) for main window, total and by watch
def eb(x,t):
    r=x/t; m=r.mean(); v=r.var(ddof=1)-m/t
    if v<=0: return np.full_like(r,m)
    al=m*m/v; be=m/v
    return (x+al)/(t+be)
S['risk_main']=eb(S['n_Main (2019, 2022, 2023)'].values,3.0)
for wt in ['First','Second','Third']: S['risk_'+wt]=eb(S['n_main_'+wt].values,3.0)
S['risk_all5']=eb(S['n_All 2019-2023 (incl. COVID)'].values,5.0)
rows=[]
for wn,w in W.items():
    for k in ['Main (2019, 2022, 2023)','All 2019-2023 (incl. COVID)']:
        z,p,b=gistar(S['n_'+k].values.astype(float),w)
        tag=('GI_'+wn.split()[0]+'_'+k.split()[0]); S['z_'+tag]=z; S['bin_'+tag]=b
        rows.append(dict(weights=wn,window=k,mean_neighbors=round(w.sum(1).mean()-1,1),hot99=(b==3).sum(),hot95=(b==2).sum(),hot90=(b==1).sum(),hot_95plus=(b>=2).sum(),cold_95plus=(b<=-2).sum()))
    for wt in ['First','Second','Third']:
        z,p,b=gistar(S['n_main_'+wt].values.astype(float),w)
        S['bin_GI_'+wn.split()[0]+'_'+wt]=b
        rows.append(dict(weights=wn,window='Main, '+wt+' watch',mean_neighbors=round(w.sum(1).mean()-1,1),hot99=(b==3).sum(),hot95=(b==2).sum(),hot90=(b==1).sum(),hot_95plus=(b>=2).sum(),cold_95plus=(b<=-2).sum()))
GI=pd.DataFrame(rows); print(GI.to_string())
# concentration
x=S['n_Main (2019, 2022, 2023)'].values; tot=x.sum(); o=np.sort(x)[::-1]
print('segments',n,'main incidents',tot,'zero segs',(x==0).sum(),'top10% share',round(o[:int(np.ceil(.1*n))].sum()/tot,3),'segments for 50%',int(np.searchsorted(np.cumsum(o),tot*.5)+1))
print('by watch totals',{wt:int(S['n_main_'+wt].sum()) for wt in ['First','Second','Third']})
print('yearly totals',{yr:int(S[f'n{yr}'].sum()) for yr in range(2015,2025)})
# rank agreement
top=lambda v,k=15:set(np.argsort(-v)[:k])
R={'Raw count':x.astype(float),'EB risk':S.risk_main.values,'Gi* z (contiguity)':S['z_GI_Contiguity_Main'].values,'Gi* z (500 ft)':S['z_GI_Network_Main'].values}
print('top-15 overlap'); 
for k1 in R:
    print(k1,[len(top(R[k1])&top(R[k2])) for k2 in R])
print('main vs all5 top15 overlap',len(top(S.risk_main.values)&top(S.risk_all5.values)),
      'watch top15 overlaps F-S,F-T,S-T',len(top(S.risk_First.values)&top(S.risk_Second.values)),len(top(S.risk_First.values)&top(S.risk_Third.values)),len(top(S.risk_Second.values)&top(S.risk_Third.values)))
print('spearman main vs covid', spearmanr(S['n_Main (2019, 2022, 2023)'],S['n_COVID only (2020-2021)']).correlation.round(3),
      'main vs 2024',spearmanr(S['n_Main (2019, 2022, 2023)'],S['n_Test 2024']).correlation.round(3))
S.to_file(f'data/risk_{BEAT}.gpkg',driver='GPKG'); GI.to_csv(f'data/gi_{BEAT}.csv',index=False)
pickle.dump(dict(D=D,ids=ids,C=C),open(f'data/net_{BEAT}.pkl','wb'))
a.to_parquet(f'data/inc_{BEAT}.parquet')
