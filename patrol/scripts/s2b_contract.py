import geopandas as gpd, networkx as nx, numpy as np, sys
from shapely.ops import linemerge
from shapely.geometry import MultiLineString
BEAT=sys.argv[1]
s=gpd.read_file(f'data/segs_{BEAT}.gpkg'); B=gpd.read_file(f'data/beat_{BEAT}.gpkg').geometry.iloc[0]
key=lambda p:(round(p[0],1),round(p[1],1))
G=nx.MultiGraph()
for i,g in enumerate(s.geometry):
    c=list(g.coords); G.add_edge(key(c[0]),key(c[-1]),idx=i)
# contract degree-2 nodes where both edges share the street name
changed=True; geoms={i:g for i,g in enumerate(s.geometry)}; names=dict(enumerate(s.name)); mt=dict(enumerate(s.mtfcc)); nid=len(s)
while changed:
    changed=False
    for n in list(G.nodes):
        if n not in G or G.degree(n)!=2: continue
        es=list(G.edges(n,keys=True,data=True))
        if len(es)!=2: continue
        (a,b1,k1,d1),(a2,b2,k2,d2)=es
        if b1==n and b2==n: continue  # loop
        i1,i2=d1['idx'],d2['idx']
        if names[i1]!=names[i2]: continue
        m=linemerge(MultiLineString([geoms[i1],geoms[i2]]))
        if m.geom_type!='LineString': continue
        G.remove_edge(a,b1,k1); G.remove_edge(a2,b2,k2); G.remove_node(n)
        geoms[nid]=m; names[nid]=names[i1]; mt[nid]=mt[i1]
        G.add_edge(b1,b2,idx=nid); nid+=1; changed=True
keep=[d['idx'] for _,_,d in G.edges(data=True)]
out=gpd.GeoDataFrame({'name':[names[i] for i in keep],'mtfcc':[mt[i] for i in keep]},geometry=[geoms[i] for i in keep],crs=s.crs)
out['len_ft']=out.length
out['inside']=out.geometry.interpolate(0.5,normalized=True).within(B.buffer(30))
out['seg_id']=range(len(out))
print(BEAT,'segments',len(out),'inside(incl boundary)',out.inside.sum(),'miles',round(out[out.inside].len_ft.sum()/5280,2),
      'short<75 inside',((out.len_ft<75)&out.inside).sum(), 'components',nx.number_connected_components(G))
out.to_file(f'data/segs_{BEAT}.gpkg',driver='GPKG')
