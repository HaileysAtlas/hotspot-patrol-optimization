"""Rebuild the annual (2023) Gi* hot spot tables for police beats and districts.

The annual tables previously in this repository were built from a count field that did not hold the
2023 narcotics incident counts (it summed to 1,928 for beats and 1,929 for districts instead of 5,455),
so they did not reproduce Tables 1 and 2 of the paper. This script recomputes them from the incident
records with the same seven spatial relationships and distance thresholds as the ArcGIS Pro analysis.

Checks (printed when run):
  * weekly and monthly beat tables: the Python Gi* reproduces the ArcGIS Pro hot spot sets exactly;
  * annual beats: 11, 11, 62, 62, 21, 24 and 27 hot spot beats (Table 1) and the Table 2 demand;
  * annual districts: 1, 1, 1, 1, 4, 3 and 3 hot spot districts and no cold spots (dissertation Table 5).

Usage (from the repository root):
    python hotspots/regenerate_annual_tables.py data/raw/Crimes_2023.csv
where Crimes_2023.csv is the 2023 export of the City of Chicago "Crimes - 2001 to Present" dataset
(ijzp-q8t2). Only records with primary type NARCOTICS are used; beat and district come from the
record's own beat and district fields.
"""
import os, sys, glob
import numpy as np, pandas as pd, geopandas as gpd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gilib import weights, gi

HERE = os.path.dirname(os.path.abspath(__file__))
TABLES = os.path.join(HERE, 'tables')
GPKG = os.path.join(HERE, 'boundaries', 'chicago_beats_districts.gpkg')
THR = {'Beats': 17820.73, 'Districts': 31494.86}   # incremental spatial autocorrelation, first peak (ft)
SPECS = ['IDV', 'IDV2', 'FDB', 'ZOID', 'KNN', 'CE', 'CEC']
MASTER_COLS = {  # column names of Master_HS_Table.xlsx, kept as published
    'IDV': ('Inverse Distance Gi ZScore', 'Inverse Distance P-Value ', 'Inver Distance NNeighbors'),
    'IDV2': ('Inverse Distance Squared Gi ZScore', 'Inverse Distance Squared P-Value ', 'Inverse Distance Squared NNeighbors'),
    'FDB': ('Fixed Distance Band Gi Zscore', 'Fdixed Distance P-Value', 'Fixed Distance Nneighbors'),
    'ZOID': ('Zone of Indiffernce Gi Zscore', 'Zone of Difference P-Value', 'Zone of Difference Nneighbors'),
    'KNN': ('KNN Gi Zscore', 'KNN P-Value', 'KNN Nneighbors'),
    'CE': ('Contiguity Edges Gi Zscore', 'Contiguity Edges P-Vlaue', 'Contiguity Edges Nneighbors'),
    'CEC': ('Contiguity Edges/Corners Gi Zscore', 'Contiguity Edges/Corner P-Value', 'Contiguity Edges/Corner Nneighbors')}
FILE_CODE = {'Beats': {s: s for s in SPECS}, 'Districts': {**{s: s for s in SPECS}, 'IDV': 'IVD', 'IDV2': 'IVD2'}}


def gi_bin(z, p):
    return (np.where(p < .01, 3, np.where(p < .05, 2, np.where(p < .10, 1, 0))) * np.sign(z)).astype(int)


def build(unit, g, counts):
    W = weights(g, THR[unit])
    master = pd.DataFrame({'Geography': unit, 'Time': 'Year', 'Geographic Unit': g['id'].values, 'Crime Total': counts})
    per = {}
    for s in SPECS:
        z, p = gi(counts, W[s]); nn = (W[s] > 0).sum(1)
        zc, pc, nc = MASTER_COLS[s]
        master[zc], master[pc], master[nc] = z, p, nn
        per[s] = pd.DataFrame({'Geographic_Unit': g['id'].values, 'Count_2023': counts, 'GiZScore': z, 'GiPValue': p,
                               'NNeighbors': nn, 'Gi_Bin': gi_bin(z, p)})
    return master, per, W


def main(csv):
    c = pd.read_csv(csv, usecols=['primary_type', 'beat', 'district', 'date'], low_memory=False)
    n = c[(c.primary_type == 'NARCOTICS') & (c.date.astype(str).str[:4] == '2023')]
    print('2023 narcotics incidents:', len(n))
    beats = gpd.read_file(GPKG, layer='beats'); beats['id'] = beats['beat'].astype(str)
    dup = beats['id'].duplicated(keep=False)   # Beat 3100 is stored as three polygons (3100a-c), as in the ArcGIS layer
    beats.loc[dup, 'id'] = beats.loc[dup, 'id'] + beats[dup].groupby('id').cumcount().map(dict(enumerate('abc')))
    dist = gpd.read_file(GPKG, layer='districts'); dist['id'] = dist['district'].astype(str)
    bcnt = beats['id'].str.zfill(4).map(n.beat.astype(int).astype(str).str.zfill(4).value_counts()).fillna(0).values
    dcnt = dist['id'].astype(int).map(n.district.astype(int).value_counts()).fillna(0).values
    print('assigned to beats:', int(bcnt.sum()), '| to districts:', int(dcnt.sum()))

    out = {}
    for unit, g, cnt in (('Beats', beats, bcnt), ('Districts', dist, dcnt)):
        master, per, W = build(unit, g, cnt)
        out[unit] = master
        hot = {s: int(((per[s].GiZScore > 0) & (per[s].GiPValue < .05)).sum()) for s in SPECS}
        cold = {s: int(((per[s].GiZScore < 0) & (per[s].GiPValue < .05)).sum()) for s in SPECS}
        dem = {s: int(per[s].Count_2023[(per[s].GiZScore > 0) & (per[s].GiPValue < .05)].sum()) for s in SPECS}
        print(f'{unit} annual hot spots:', hot, '| cold:', cold, '| hotspot-weighted demand:', dem)
        folder = os.path.join(TABLES, f'{unit}_2023')
        for f in glob.glob(os.path.join(folder, '*.xls')):
            os.remove(f)
        for s in SPECS:
            per[s].to_csv(os.path.join(folder, f'{FILE_CODE[unit][s]}.csv'), index=False)
        if unit == 'Beats':
            validate_beats(g, W)

    # Master workbook: replace the two annual sheets, keep the weekly and monthly sheets as exported from ArcGIS Pro
    mpath = os.path.join(TABLES, 'Master_HS_Table.xlsx')
    sheets = pd.read_excel(mpath, sheet_name=None)
    sheets['Beats_2023'] = out['Beats']; sheets['Districts_2023'] = out['Districts']
    with pd.ExcelWriter(mpath) as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
    out['Beats'].to_excel(os.path.join(TABLES, 'beats_Year.xlsx'), index=False)
    out['Districts'].to_excel(os.path.join(TABLES, 'districts_year.xlsx'), index=False)
    print('Annual tables written.')


def validate_beats(g, W):
    """Compare the Python Gi* with the ArcGIS Pro weekly and monthly beat tables kept in this repository."""
    mpath = os.path.join(TABLES, 'Master_HS_Table.xlsx')
    for sheet in ('Beats_Week', 'Beats_Month'):
        m = pd.read_excel(mpath, sheet_name=sheet)
        m['id'] = m['Geographic Unit'].astype(str)
        m = g[['id']].merge(m, on='id', how='left')
        x = m['Crime Total'].fillna(0).values
        same = []
        for s in SPECS:
            z, p = gi(x, W[s]); a = m[MASTER_COLS[s][0]].values; pa = m[MASTER_COLS[s][1]].values
            same.append(np.array_equal((z > 0) & (p < .05), (a > 0) & (pa < .05)))
        print(f'{sheet}: hot spot sets identical to ArcGIS Pro for all seven relationships:', all(same))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join('data', 'raw', 'Crimes_2023.csv'))
