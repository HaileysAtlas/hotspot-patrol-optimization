"""Confirm the 189 Beat 1122 patrol (team orienteering) scenarios with the full Gurobi license.
Self-contained: paste this whole cell into a notebook in ANY ArcGIS Pro project (or run with python).
It only needs these two files in FOLDER: Patrol_Bundle_1122.npz and Patrol_TOP_Grid_1122.csv.
Progress is saved after every scenario to Gurobi_Confirm_Patrol_1122_progress.csv; re-run the cell to resume.
Final output: Gurobi_Confirm_Patrol_1122.xlsx in FOLDER."""
import os
FOLDER = r"C:\Users\hnric\Box\CrimeClustering\Drug_Crime_Clusters\Optimization\Patrol_Beat1122"
os.chdir(FOLDER)
import numpy as np, pandas as pd
# ---------------- solver (same code as top_lib.py) ----------------
import numpy as np, gurobipy as gp, networkx as nx
from gurobipy import GRB
SPEED=15*5280/60  # 15 mph, ft per minute
def solve_top(D,dep,val,cand,K,T,dwell,timelimit=300,quiet=True):
    """Team orienteering problem (Chao, Golden & Wasil, 1996), vehicle-indexed undirected formulation with
    lazily generated generalized subtour-elimination constraints.
    K identical vehicles leave the depot segment and return within T minutes (network travel at SPEED plus dwell per stop);
    each candidate segment is visited at most once; maximize the summed value of the visited segments."""
    idx=[dep]+list(cand); m=len(cand); N=m+1; V=range(1,N); Kr=range(K)
    c=D[np.ix_(idx,idx)]/SPEED; c=(c+c.T)/2
    E=[(i,j) for i in range(N) for j in range(i+1,N)]
    md=gp.Model(); md.Params.OutputFlag=0 if quiet else 1; md.Params.TimeLimit=timelimit; md.Params.MIPGap=0; md.Params.Threads=2
    md.Params.LazyConstraints=1
    x={}
    for k in Kr:
        for (i,j) in E: x[i,j,k]=md.addVar(vtype=GRB.INTEGER if i==0 else GRB.BINARY,ub=2 if i==0 else 1)
    y=md.addVars(V,Kr,vtype=GRB.BINARY); z=md.addVars(Kr,vtype=GRB.BINARY)
    md.setObjective(gp.quicksum(val[cand[i-1]]*y[i,k] for i in V for k in Kr),GRB.MAXIMIZE)
    inc=lambda n,k: gp.quicksum(x[min(n,o),max(n,o),k] for o in range(N) if o!=n)
    for k in Kr:
        md.addConstr(inc(0,k)==2*z[k])
        for i in V: md.addConstr(inc(i,k)==2*y[i,k]); md.addConstr(y[i,k]<=z[k])
        md.addConstr(gp.quicksum(c[i,j]*x[i,j,k] for (i,j) in E)+dwell*gp.quicksum(y[i,k] for i in V)<=T)
        if k: md.addConstr(gp.quicksum(y[i,k] for i in V)<=gp.quicksum(y[i,k-1] for i in V))
    for i in V: md.addConstr(gp.quicksum(y[i,k] for k in Kr)<=1)
    def cb(model,where):
        if where!=GRB.Callback.MIPSOL: return
        xv=model.cbGetSolution(x); yv=model.cbGetSolution(y)
        for k in Kr:
            G=nx.Graph(); G.add_edges_from((i,j) for (i,j) in E if xv[i,j,k]>.5)
            for comp in nx.connected_components(G):
                if 0 in comp: continue
                Sset=list(comp)
                for mnode in Sset:
                    model.cbLazy(gp.quicksum(x[min(a,b),max(a,b),k] for a in Sset for b in Sset if a<b)<=gp.quicksum(y[i,k] for i in Sset)-y[mnode,k])
    md.optimize(cb)
    vis=[]; routes=[]; rtime=[]
    for k in Kr:
        Gk=nx.MultiGraph()
        for (i,j) in E:
            for _ in range(int(round(x[i,j,k].X))): Gk.add_edge(i,j)
        if Gk.number_of_edges()==0: continue
        cyc=[u for u,v in nx.eulerian_circuit(Gk,source=0)]
        rt=[cand[i-1] for i in cyc if i!=0]; routes.append(rt); vis+=rt
        seq=cyc+[0]; rtime.append(sum(c[seq[t],seq[t+1]] for t in range(len(seq)-1))+dwell*len(rt))
    assert all(t<=T+1e-6 for t in rtime) and len(set(vis))==len(vis)
    return dict(status=md.Status,gap=md.MIPGap,obj=md.ObjVal,bound=md.ObjBound,visited=vis,routes=routes,route_min=rtime,sec=md.Runtime,
                nvars=md.NumVars,ncons=md.NumConstrs)

# ---------------- run ----------------
BEAT = '1122'
Z = np.load(f'Patrol_Bundle_{BEAT}.npz', allow_pickle=True)
D, dep = Z['D'], int(Z['dep']); vals = Z['vals'].item(); cands = Z['cands'].item()
G = pd.read_csv(f'Patrol_TOP_Grid_{BEAT}.csv')
# progress is saved after every scenario, so the run can be stopped and restarted without losing work
PROG = f'Gurobi_Confirm_Patrol_{BEAT}_progress.csv'
done = pd.read_csv(PROG) if os.path.exists(PROG) else pd.DataFrame()
key_ = lambda w, i, K, T, d: f'{w}|{i}|{int(K)}|{float(T)}|{float(d)}'
seen = set(key_(*x) for x in done[['watch', 'input', 'K', 'T', 'dwell']].itertuples(index=False)) if len(done) else set()
print(f'{len(seen)} of {len(G)} scenarios already done; saving to', os.path.join(FOLDER, PROG), flush=True)
for n, r in enumerate(G.itertuples(), 1):
    if key_(r.watch, r.input, r.K, r.T, r.dwell) in seen: continue
    key = f'{r.watch}|{r.input}'
    s = solve_top(D, dep, vals[key], list(cands[key]), int(r.K), float(r.T), float(r.dwell), timelimit=3600)
    row = dict(watch=r.watch, input=r.input, K=r.K, T=r.T, dwell=r.dwell, sandbox_obj=r.objective, gurobi_obj=s['obj'],
               diff=abs(s['obj'] - r.objective), status=s['status'], gap=s['gap'])
    pd.DataFrame([row]).to_csv(PROG, mode='a', header=not os.path.exists(PROG), index=False)
    print(n, 'of', len(G), row, flush=True)
O = pd.read_csv(PROG); O.to_excel(f'Gurobi_Confirm_Patrol_{BEAT}.xlsx', index=False)
print('DONE. Saved', os.path.join(FOLDER, f'Gurobi_Confirm_Patrol_{BEAT}.xlsx'))
print('max objective difference:', O['diff'].max(), '| scenarios not optimal:', (O.status != 2).sum())
