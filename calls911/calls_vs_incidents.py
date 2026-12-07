"""Calls for service as alternative demand (Paper 2, "Calls for Service as Demand").

Compares 2023 dispatched 911 calls with the call type SELLING NARCOTICS with 2023 recorded narcotics
incidents across Chicago police beats, recomputes Gi* under the paper's seven spatial relationships with
calls as the count, and solves the beat-level MCLP (15,000 ft; one and two teams) with call demand.
The MCLP is solved exactly by enumerating every beat and every pair of beats.

Inputs:
  calls911/SellingNarcotics_911Calls_2023_by_Beat.csv  (read from the Inspector General dashboard; see calls911/README.md)
  hotspots/boundaries/chicago_beats_districts.gpkg
  data/raw/Crimes_2023.csv  (2023 export of the Chicago "Crimes - 2001 to Present" dataset)
Usage (from the repository root):  python calls911/calls_vs_incidents.py [path/to/Crimes_2023.csv]
"""
import os, sys, itertools, numpy as np, pandas as pd, geopandas as gpd
from scipy.stats import spearmanr
from scipy.spatial.distance import cdist
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'hotspots'))
from gilib import weights, gi

THR = 17820.73   # Gi* distance threshold for beats (ft)
COVER = 15000.0  # MCLP coverage standard (ft)
CRIMES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'data', 'raw', 'Crimes_2023.csv')
CALLS = os.path.join(ROOT, 'calls911', 'SellingNarcotics_911Calls_2023_by_Beat.csv')
OUT = os.path.join(ROOT, 'calls911', 'Paper2_911_Calls_vs_Incidents_2023.xlsx')

g = gpd.read_file(os.path.join(ROOT, 'hotspots', 'boundaries', 'chicago_beats_districts.gpkg'), layer='beats')
g['beat'] = g['beat'].astype(str).str.zfill(4)
calls = pd.read_csv(CALLS, dtype={'beat': str}); calls['beat'] = calls.beat.str.zfill(4)
g = g.merge(calls, on='beat', how='left'); g['calls'] = g.calls.fillna(0)
_c = pd.read_csv(CRIMES, usecols=['primary_type', 'beat', 'date'], low_memory=False)
_c = _c[(_c.primary_type == 'NARCOTICS') & (_c.date.astype(str).str[:4] == '2023')]
g['inc'] = g.beat.map(_c.beat.astype(int).astype(str).str.zfill(4).value_counts()).fillna(0)
n = len(g)
print('beats', n, 'incidents', int(g.inc.sum()), 'calls', int(g.calls.sum()))
W = weights(g, THR)
SPEC = {'IDV': 'Inverse distance', 'IDV2': 'Inverse distance squared', 'FDB': 'Fixed distance band', 'ZOID': 'Zone of indifference',
        'KNN': 'K-nearest neighbors', 'CE': 'Contiguity, edges', 'CEC': 'Contiguity, edges/corners'}

# validation: Python Gi* on incident counts reproduces Paper 2 Table 2 (annual hot spot beats and demand)
TABLE2 = {'IDV': (11, 1983), 'FDB': (62, 2834), 'KNN': (21, 2182), 'CE': (24, 2253), 'CEC': (27, 2307)}
val = []
for k, (nb, dm) in TABLE2.items():
    z, p = gi(g.inc.values.astype(float), W[k]); h = (z > 0) & (p < .05)
    val.append(dict(spec=SPEC[k], hot_python=int(h.sum()), hot_table2=nb, demand_python=int(g.inc[h].sum()), demand_table2=dm))
val = pd.DataFrame(val); print(val.to_string(index=False))

# ---------- MCLP (exact by enumeration) ----------
pts = g.geometry.apply(lambda s: s.centroid if s.contains(s.centroid) else s.representative_point())
P = np.c_[pts.x, pts.y]; DP = cdist(P, P); COV = DP <= COVER
bnum = g.beat.astype(int).values if g.beat.str.isdigit().all() else np.array([int(''.join(ch for ch in b if ch.isdigit())) for b in g.beat])

def mclp(w):
    tot = w.sum(); hot = w > 0
    best1 = max(range(n), key=lambda j: (w[COV[:, j]].sum(), hot[COV[:, j]].sum(), -bnum[j]))
    v1 = w[COV[:, best1]].sum(); n1 = sum(np.isclose(w[COV[:, j]].sum(), v1) for j in range(n))
    best2, key2, n2 = None, None, 0
    for a, b in itertools.combinations(range(n), 2):
        c = COV[:, a] | COV[:, b]; v = w[c].sum(); key = (v, hot[c].sum(), -min(bnum[a], bnum[b]), -max(bnum[a], bnum[b]))
        if key2 is None or key > key2: best2, key2 = (a, b), key
    v2 = key2[0]
    n2 = sum(np.isclose(w[COV[:, a] | COV[:, b]].sum(), v2) for a, b in itertools.combinations(range(n), 2))
    return (g.beat[best1], 100 * v1 / tot, n1, ', '.join(g.beat[list(best2)]), 100 * v2 / tot, n2)

rows = []
zc = {}
for k in SPEC:
    z_c, p_c = gi(g.calls.values.astype(float), W[k]); zc[k] = (z_c, p_c)
    z_i, p_i = gi(g.inc.values.astype(float), W[k])
    hi = (z_i > 0) & (p_i < .05); hc = (z_c > 0) & (p_c < .05)
    wi = np.where(hi, g.inc.values, 0.0); wc = np.where(hc, g.calls.values, 0.0)
    ri = mclp(wi); rc = mclp(wc)
    jac = (hi & hc).sum() / max((hi | hc).sum(), 1)
    rows.append(dict(spec=SPEC[k], inc_hot=int(hi.sum()), call_hot=int(hc.sum()), both=int((hi & hc).sum()), jaccard=round(jac, 2),
                     inc_demand_beats=int((wi > 0).sum()), inc_demand=int(wi.sum()), call_demand_beats=int((wc > 0).sum()), call_demand=int(wc.sum()),
                     inc_p1=ri[0], inc_p1_pct=round(ri[1], 2), inc_p1_ties=ri[2], inc_p2=ri[3], inc_p2_pct=round(ri[4], 2),
                     call_p1=rc[0], call_p1_pct=round(rc[1], 2), call_p1_ties=rc[2], call_p2=rc[3], call_p2_pct=round(rc[4], 2),
                     inc_alloc_cov_of_calls_p1=round(100 * wc[COV[:, g.beat.tolist().index(ri[0])]].sum() / wc.sum(), 2)))
R = pd.DataFrame(rows)
pd.set_option('display.width', 300); print(R.to_string(index=False))

# raw (unweighted) demand
ri = mclp(g.inc.values.astype(float)); rc = mclp(g.calls.values.astype(float))
print('raw incidents', ri); print('raw calls', rc)
j = lambda b: g.beat.tolist().index(b)
print('raw-incident p1 site covers % of calls:', round(100 * g.calls.values[COV[:, j(ri[0])]].sum() / g.calls.sum(), 2),
      '| raw-call p1 site covers % of incidents:', round(100 * g.inc.values[COV[:, j(rc[0])]].sum() / g.inc.sum(), 2))

rho = spearmanr(g.inc, g.calls)
top = lambda col, k: set(g.nlargest(k, col).beat)
print('spearman', round(rho.correlation, 3), rho.pvalue, '| pearson', round(np.corrcoef(g.inc, g.calls)[0, 1], 3))
for k in (10, 25):
    print(f'top{k} overlap', len(top('inc', k) & top('calls', k)))
g['ratio'] = g.calls / g.inc.replace(0, np.nan)
print('calls per incident citywide', round(g.calls.sum() / g.inc.sum(), 2))
print(g.nlargest(10, 'calls')[['beat', 'calls', 'inc']].to_string(index=False))
print('beats with calls but 0 incidents', int(((g.calls > 0) & (g.inc == 0)).sum()), '| incidents but 0 calls', int(((g.inc > 0) & (g.calls == 0)).sum()))
# share of total in top 10% of beats
for col in ('inc', 'calls'):
    s = np.sort(g[col].values)[::-1]; print(col, 'share in top 28 beats', round(100 * s[:28].sum() / s.sum(), 1),
          '| beats for half', int(np.searchsorted(np.cumsum(s) / s.sum(), .5) + 1))
out = g[['beat', 'inc', 'calls']].copy()
for k in SPEC:
    out[f'calls_gi_z_{k}'] = zc[k][0]; out[f'calls_gi_p_{k}'] = zc[k][1]
with pd.ExcelWriter(OUT) as xw:
    out.to_excel(xw, sheet_name='Beats', index=False); R.to_excel(xw, sheet_name='HotSpots_MCLP', index=False); val.to_excel(xw, sheet_name='GiValidation', index=False)
