exec(open('m_maps.py').read().split("if __name__=='__main__':")[0])
import networkx as nx, pickle
P=pickle.load(open(f'data/plans_{BEAT}.pkl','rb')); plans,dep=P['plans'],P['dep']
key=lambda p:(round(p[0],1),round(p[1],1))
G=nx.Graph(); geo={}
for r in allseg.itertuples():
    c=list(r.geometry.coords); u,v=key(c[0]),key(c[-1])
    if not G.has_edge(u,v) or G[u][v]['w']>r.len_ft: G.add_edge(u,v,w=r.len_ft); geo[frozenset((u,v))]=r.geometry
ends=lambda i:(key(list(S.geometry[i].coords)[0]),key(list(S.geometry[i].coords)[-1]))
def path(i,j):
    best=None
    for a in ends(i):
        for b in ends(j):
            L=nx.shortest_path_length(G,a,b,weight='w')
            if best is None or L<best[0]: best=(L,a,b)
    p=nx.shortest_path(G,best[1],best[2],weight='w')
    return [geo[frozenset((p[k],p[k+1]))] for k in range(len(p)-1)]
VC=['#7B3294','#E69800','#1B9E77']
R=pd.read_csv(f'data/top_grid_{BEAT}.csv')
cases=[('Second','Count (EB)',2,120,15),('Third','Count (EB)',2,120,15),('Third','Gi* hot segments (contiguity, 95%+)',2,120,15)]
fig,axs=plt.subplots(1,3,figsize=(13,7.9)); plt.subplots_adjust(wspace=0.03)
for ax,(wt,nm,K,T,dw) in zip(axs,cases):
    rr=R[(R.watch==wt)&(R.input==nm)&(R.K==K)&(R['T']==T)&(R.dwell==dw)].iloc[0]
    lab={'Count (EB)':'count-based risk','Gi* hot segments (contiguity, 95%+)':'Gi* hot segments'}[nm]
    base(ax,f'{wt} watch, {lab}\n{K} vehicles, {T} min directed patrol, {dw}-min stops')
    n=S[f'n_main_{wt}'].values
    S[n>0].plot(ax=ax,color='#FCBBA1',lw=2.0,zorder=4)
    for k,rt in enumerate(plans[(wt,nm,K,T,dw)]):
        seq=[dep]+rt+[dep]
        for a_,b_ in zip(seq[:-1],seq[1:]):
            for g in path(a_,b_): gpd.GeoSeries([g]).plot(ax=ax,color=VC[k],lw=1.4,alpha=0.8,zorder=7)
        for o,i in enumerate(rt):
            S.iloc[[i]].plot(ax=ax,color=VC[k],lw=4.2,zorder=8)
            p=S.geometry[i].interpolate(0.5,normalized=True)
            ax.annotate(str(o+1),(p.x,p.y),fontsize=6.5,ha='center',va='center',zorder=12,color='black',fontweight='bold',path_effects=HALO)
    p=S.geometry[dep].interpolate(0.5,normalized=True); ax.scatter([p.x],[p.y],marker='s',s=60,c='white',edgecolor='black',zorder=13)
    ax.text(0.02,0.985,f"Stops: {int(rr.stops)}\nTraining incidents on visited segments: {rr.train_captured_pct:.1f}%\n2024 incidents on visited segments: {rr.test2024_captured_pct:.1f}%",
            transform=ax.transAxes,va='top',fontsize=7.2,zorder=21,bbox=dict(fc='white',ec='#404040',lw=0.6))
    legend(ax,[Line2D([],[],color=VC[k],lw=4,label=f'Vehicle {k+1} (stop order numbered)') for k in range(K)]+
           [Line2D([],[],color='#FCBBA1',lw=2,label=f'Segment with {wt.lower()}-watch incidents'),Line2D([],[],color='#1F4E9C',lw=1.6,label=f'Beat {BEAT} boundary'),
            Line2D([],[],ls='none',marker='s',markerfacecolor='white',markeredgecolor='black',label='Start/end (Beat entry nearest District 11 station)')],ncol=1)
fig.savefig(OUT+f'Patrol_{BEAT}_Routes.png',dpi=200,bbox_inches='tight')
