"""Re-solve every Beat patrol (team orienteering) scenario with the author's full Gurobi license and compare with the sandbox results.
Run in the ArcGIS Pro Python window or any Python with gurobipy:  python Confirm_Gurobi_Patrol.py
Needs, in the same folder: Patrol_Bundle_<BEAT>.npz, Patrol_TOP_Grid_<BEAT>.csv, top_lib.py"""
import numpy as np, pandas as pd, sys, os
# works both as a script and pasted into an ArcGIS Pro / Jupyter notebook cell
FOLDER = r"C:\Users\hnric\Box\CrimeClustering\Drug_Crime_Clusters\Optimization\Patrol_Beat1122"
try:
    FOLDER = os.path.dirname(os.path.abspath(__file__))
except NameError:
    pass
os.chdir(FOLDER); sys.path.insert(0, FOLDER)
from top_lib import solve_top
BEAT = sys.argv[1] if (len(sys.argv) > 1 and sys.argv[1].isdigit()) else '1122'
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
