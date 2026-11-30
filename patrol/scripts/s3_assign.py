import pandas as pd, geopandas as gpd, numpy as np, re, sys
BEAT=sys.argv[1]
s=gpd.read_file(f'data/segs_{BEAT}.gpkg'); B=gpd.read_file(f'data/beat_{BEAT}.gpkg').geometry.iloc[0]
SUF={'AVENUE':'AVE','STREET':'ST','BOULEVARD':'BLVD','ROAD':'RD','DRIVE':'DR','COURT':'CT','PLACE':'PL','PARKWAY':'PKWY','CIRCLE':'CIR'}
DIRS={'N','S','E','W'}
def norm(x):
    if not isinstance(x,str): return ('','')
    t=re.sub(r'^\d+X*\s+','',x.upper().strip())  # drop hundred block
    t=[SUF.get(w,w) for w in t.replace('.','').split()]
    if t and t[0] in DIRS: t=t[1:]
    t=[w for w in t if w!='MC'] if False else t
    full=' '.join(t); base=' '.join([w for w in t if w not in SUF.values()])
    return full.replace('MC ','MC'), base.replace('MC ','MC')
s[['nfull','nbase']]=pd.DataFrame([norm(n) for n in s.name],index=s.index)
g=gpd.read_parquet('data/narc_2015_beats.parquet')
g=g[g.geometry.within(B.buffer(600))].copy()
g[['bfull','bbase']]=pd.DataFrame([norm(n) for n in g.block],index=g.index)
cand=gpd.sjoin_nearest(g[['id','geometry']],s[['seg_id','nfull','nbase','geometry']],how='left',max_distance=300,distance_col='dist')
# keep all candidates within 300 ft (sjoin_nearest returns only nearest); do proper candidate search
sidx=s.sindex
out=[]
for i,r in g.iterrows():
    idx=sidx.query(r.geometry.buffer(300))
    if len(idx)==0: out.append((r.id,np.nan,np.nan,'none')); continue
    c=s.iloc[idx]; dist=c.distance(r.geometry)
    m=c[(c.nfull==r.bfull)]; how='name_full'
    if m.empty: m=c[c.nbase==r.bbase]; how='name_base'
    if m.empty: m=c; how='nearest'
    k=dist.loc[m.index].idxmin()
    out.append((r.id,s.at[k,'seg_id'],dist[k],how))
A=pd.DataFrame(out,columns=['id','seg_id','snap_ft','method'])
g=g.merge(A,on='id')
g['inside_seg']=g.seg_id.map(s.set_index('seg_id').inside).fillna(False).astype(bool)
# intersection flag: within 40 ft of an endpoint of its segment
ends={r.seg_id:(r.geometry.boundary) for r in s.itertuples()}
g['near_node']=[ (ends[sid].distance(p)<=40) if sid==sid else False for sid,p in zip(g.seg_id,g.geometry)]
k=g[g.inside_seg]
print(BEAT,'incidents snapped to Beat segments 2015-2024:',len(k[k.yr<=2024]))
print(k.method.value_counts(normalize=True).round(3).to_dict(), 'median snap ft',k.snap_ft.median().round(1),'p95',k.snap_ft.quantile(.95).round(1))
print('within 40 ft of intersection',round(k.near_node.mean(),3), 'alley share', round((k.location_description=='ALLEY').mean(),3))
print('also in beat polygon', round(k.geometry.within(B).mean(),3))
g.drop(columns='geometry').assign(x=g.geometry.x,y=g.geometry.y).to_parquet(f'data/assigned_{BEAT}.parquet')
s.to_file(f'data/segs_{BEAT}.gpkg',driver='GPKG')
