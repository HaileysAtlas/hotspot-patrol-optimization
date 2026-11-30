import pandas as pd, geopandas as gpd, numpy as np, pickle
SP='data/raw/'
beats=gpd.read_file(SP+'local/chi.gdb',layer='ChicagoPoliceBeats_Project')
print(beats.crs.to_epsg(), len(beats), beats.columns.tolist()[:8])
d=pd.read_parquet('data/narc_full.parquet')
d=d[(d.date>='2015-01-01')]
d=d[d.x_coordinate.notna()&(d.x_coordinate>0)]
g=gpd.GeoDataFrame(d,geometry=gpd.points_from_xy(d.x_coordinate,d.y_coordinate),crs=3435).to_crs(beats.crs)
g=gpd.sjoin(g,beats[['beat_num','geometry']],how='left',predicate='within').drop(columns='index_right')
g['yr']=g.date.dt.year
print('unmatched',g.beat_num.isna().sum(), 'portal beat agrees', (g.beat_num.astype(float)==g.beat.astype(float)).mean())
g.to_parquet('data/narc_2015_beats.parquet')
T=pickle.load(open(SP+'edit/d32_tables.pkl','rb'))[9]
M=pd.DataFrame(T[1:],columns=T[0])
sel={}
for _,r in M.iterrows():
    for c in ['p=1 Selected Area','p=2 Selected Areas']:
        for b in str(r[c]).split(','): b=b.strip().rstrip('*'); sel[b]=sel.get(b,0)+1
ct=g.pivot_table(index='beat_num',columns='yr',values='id',aggfunc='count',fill_value=0)
rk=ct.rank(ascending=False)
rows=[]
for b,n in sorted(sel.items(),key=lambda x:-x[1]):
    c=ct.loc[b] if b in ct.index else pd.Series(0,index=ct.columns)
    rows.append(dict(beat=b,mclp_selections=n,main_window=int(c[2019]+c[2022]+c[2023]),y2019_2023=int(c[[2019,2020,2021,2022,2023]].sum()),
        y2023=int(c[2023]),y2024=int(c[2024]),
        top25_years_2015_2024=int((rk.loc[b,list(range(2015,2025))]<=25).sum()) if b in rk.index else 0,
        area_sqmi=float(beats[beats.beat_num==b].area.iloc[0]/5280**2)))
R=pd.DataFrame(rows); print(R.to_string())
R.to_csv('data/beat_candidates.csv',index=False)
