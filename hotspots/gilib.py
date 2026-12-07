import itertools, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.spatial.distance import cdist

def weights(g, thr, k=4):
    """ArcGIS Pro-style Gi* weights from polygon centroids; each unit is its own neighbor (weight 1)."""
    n = len(g); C = np.c_[g.geometry.centroid.x, g.geometry.centroid.y]; D = cdist(C, C); off = ~np.eye(n, dtype=bool)
    W = {'IDV': np.where((D <= thr) & off, 1 / np.maximum(D, 1), 0), 'IDV2': np.where((D <= thr) & off, 1 / np.maximum(D, 1) ** 2, 0),
         'FDB': np.where((D <= thr) & off, 1.0, 0), 'ZOID': np.where(off, np.where(D <= thr, 1.0, 1 / (D - thr + 1)), 0)}
    o = np.argsort(D, 1)[:, 1:k + 1]; K = np.zeros((n, n)); K[np.repeat(np.arange(n), k), o.ravel()] = 1; W['KNN'] = K
    geoms = list(g.geometry.buffer(0)); E = np.zeros((n, n)); Q = np.zeros((n, n))
    for i, j in itertools.combinations(range(n), 2):
        if geoms[i].distance(geoms[j]) < 1.0:
            Q[i, j] = Q[j, i] = 1
            if geoms[i].buffer(1.0).intersection(geoms[j].buffer(1.0)).area > 40:
                E[i, j] = E[j, i] = 1
    W['CE'] = E; W['CEC'] = Q
    for w in W.values(): np.fill_diagonal(w, 1.0)
    return W

def gi(x, w):
    x = np.asarray(x, float); n = len(x); xb = x.mean(); S = np.sqrt((x ** 2).mean() - xb ** 2)
    sw = w.sum(1); s2 = (w ** 2).sum(1)
    z = (w @ x - xb * sw) / (S * np.sqrt((n * s2 - sw ** 2) / (n - 1)))
    return z, 2 * (1 - norm.cdf(np.abs(z)))
