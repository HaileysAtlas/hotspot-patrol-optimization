import pandas as pd, geopandas as gpd, numpy as np, re, sys
from shapely.ops import unary_union, linemerge
from shapely.geometry import LineString, Point
SP='data/raw/'
BEAT=sys.argv[1]
beats=gpd.read_file(SP+'local/chi.gdb',layer='ChicagoPoliceBeats_Project')
B=beats[beats.beat_num==BEAT].geometry.iloc[0]
roads=gpd.read_file('gis/tl_2022_17031_roads.shp').to_crs(beats.crs)
roads=roads[roads.MTFCC.isin(['S1200','S1400'])]
win=B.buffer(2000)
r=roads[roads.intersects(win)].copy(); r['geometry']=r.intersection(win)
r=r.explode(index_parts=False)
r=r[r.geom_type=='LineString']
# node: split all lines at mutual intersections, keep street name
U=unary_union(list(r.geometry))
parts=[g for g in (U.geoms if hasattr(U,'geoms') else [U])]
segs=gpd.GeoDataFrame(geometry=parts,crs=beats.crs)
# attach name by max overlap with source road
src=r[['FULLNAME','MTFCC','geometry']].reset_index(drop=True)
mid=segs.geometry.interpolate(0.5,normalized=True)
j=gpd.sjoin_nearest(gpd.GeoDataFrame(geometry=mid,crs=beats.crs),src,how='left',distance_col='dd')
j=j[~j.index.duplicated()]
segs['name']=j.FULLNAME.values; segs['mtfcc']=j.MTFCC.values
segs['len_ft']=segs.length
segs=segs[segs.len_ft>1].reset_index(drop=True)
segs['inside']=segs.geometry.interpolate(0.5,normalized=True).within(B)
segs['seg_id']=range(len(segs))
print(BEAT,'segments in window',len(segs),'inside beat',segs.inside.sum(),'short<75ft inside',((segs.len_ft<75)&segs.inside).sum(),
      'inside miles',round(segs[segs.inside].len_ft.sum()/5280,2))
segs.to_file(f'data/segs_{BEAT}.gpkg',driver='GPKG')
gpd.GeoDataFrame({'beat':[BEAT]},geometry=[B],crs=beats.crs).to_file(f'data/beat_{BEAT}.gpkg',driver='GPKG')
