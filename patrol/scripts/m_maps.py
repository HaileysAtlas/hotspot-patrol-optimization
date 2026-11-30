import pandas as pd, geopandas as gpd, numpy as np, pickle, sys, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
import matplotlib.patheffects as pe
plt.rcParams.update({'font.family':'Liberation Serif'})
BEAT=sys.argv[1]; OUT='out/'; import os; os.makedirs(OUT,exist_ok=True)
S=gpd.read_file(f'data/risk_{BEAT}.gpkg'); allseg=gpd.read_file(f'data/segs_{BEAT}.gpkg'); B=gpd.read_file(f'data/beat_{BEAT}.gpkg')
SP='data/raw/'
beats=gpd.read_file(SP+'local/chi.gdb',layer='ChicagoPoliceBeats_Project')
GCOL={-3:'#4575B5',-2:'#849EBA',-1:'#C0CCBE',0:'#BDBDBD',1:'#FAB984',2:'#ED7551',3:'#D62F27'}
HALO=[pe.withStroke(linewidth=2.2,foreground='white')]
x0,y0,x1,y1=B.total_bounds; pad=700
def base(ax,title=None):
    ax.set_facecolor('#F0F0F0')
    beats.boundary.plot(ax=ax,color='#9E9E9E',lw=0.6,zorder=1)
    allseg.plot(ax=ax,color='#D9D9D9',lw=0.6,zorder=2)
    B.boundary.plot(ax=ax,color='#1F4E9C',lw=1.6,zorder=6)
    ax.set_xlim(x0-pad,x1+pad); ax.set_ylim(y0-pad,y1+pad); ax.set_aspect('equal',adjustable='box'); ax.set_xticks([]); ax.set_yticks([]); ax.set_xlabel(''); ax.set_ylabel('')
    if title: ax.set_title(title,fontsize=10,loc='left')
    W=x1-x0+2*pad; H=y1-y0+2*pad; sx=x0-pad+0.05*W; sy=y0-pad+0.03*H
    ax.add_patch(Rectangle((sx-0.03*W,sy-0.012*H),1320+0.14*W,0.05*H,fc='white',ec='#404040',lw=0.5,zorder=19))
    ax.add_patch(Rectangle((sx,sy),1320,0.006*H,fc='black',zorder=20)); ax.text(sx+660,sy+0.012*H,'1/4 mile',fontsize=7,ha='center',zorder=20)
    ax.annotate('N',xy=(x1+pad-0.07*W,y1+pad-0.04*H),xytext=(x1+pad-0.07*W,y1+pad-0.11*H),ha='center',fontsize=9,fontweight='bold',arrowprops=dict(arrowstyle='-|>',color='black'),zorder=20)
def legend(ax,h,**k):
    ax.set_xlabel(''); ax.set_ylabel('')
    ax.legend(handles=h,loc='upper center',bbox_to_anchor=(0.5,-0.01),ncol=k.get('ncol',3),fontsize=7.5,frameon=True,fancybox=False,edgecolor='#404040',framealpha=1)
if __name__=='__main__':
    n=S['n_Main (2019, 2022, 2023)'].values
    fig,axs=plt.subplots(1,3,figsize=(13,7.6)); plt.subplots_adjust(wspace=0.03)
    ax=axs[0]; base(ax,f'(a) Narcotics incidents by street segment\nBeat {BEAT}, 2019, 2022, 2023 (n = {int(n.sum())})')
    brk=[0,1,5,15,40,1e9]; lw=[0.8,1.6,2.8,4.2,6.0]; col=['#FEE5D9','#FCAE91','#FB6A4A','#DE2D26','#A50F15']
    for k in range(5):
        m=(n>=brk[k])&(n<brk[k+1]) if k else (n==0)
        S[m].plot(ax=ax,color=col[k],lw=lw[k],zorder=5)
    lab=['0','1–4','5–14','15–39','40+']
    legend(ax,[Line2D([],[],color=col[k],lw=lw[k],label=lab[k]+' incidents') for k in range(5)]+[Line2D([],[],color='#1F4E9C',lw=1.6,label=f'Beat {BEAT} boundary')])
    for ax,col_,t in [(axs[1],'bin_GI_Contiguity_Main','(b) Network Gi*, contiguity (shared intersection)'),(axs[2],'bin_GI_Network_Main','(c) Network Gi*, 500-ft network distance')]:
        base(ax,t+f'\nBeat {BEAT}, 2019, 2022, 2023 segments')
        for b,c in GCOL.items():
            m=S[col_]==b
            if m.any(): S[m].plot(ax=ax,color=c,lw=3.2 if b>0 else 1.3,zorder=5)
        legend(ax,[Line2D([],[],color=GCOL[b],lw=3,label=l) for b,l in [(3,'Hot spot, 99%'),(2,'Hot spot, 95%'),(1,'Hot spot, 90%'),(0,'Not significant')]],ncol=2)
    fig.savefig(OUT+f'Patrol_{BEAT}_Segments_Gi.png',dpi=200,bbox_inches='tight')
