"""Origin: the census project's own code, written for build 1819 (26 December 2026); only this origin line was added.

Weighted linear regression with several sets of fixed effects and errors clustered by one id.

Plain steps:
  1. drop singletons: rows alone in a fixed-effect group, again and again until none is left (Stata reghdfe default);
  2. take out the fixed effects by alternating projections: subtract weighted group means of each set in turn
     until nothing moves (the Frisch-Waugh-Lovell result: the slopes are those of the full dummy regression);
  3. weighted least squares on what is left;
  4. clustered variance: bread x (sum over clusters of the summed weighted scores, squared) x bread,
     times the small-sample factor chosen in config.json.
"""
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy import stats
from scipy.sparse.linalg import lsqr


def codes(values):
    _, inv = np.unique(np.asarray(values, dtype=str), return_inverse=True)
    return inv


def drop_singletons(fes):
    """Boolean mask of rows kept after iterative removal of singletons in every fixed-effect set."""
    keep = np.ones(len(fes[0]), dtype=bool)
    while True:
        changed = False
        for g in fes:
            counts = np.bincount(g[keep], minlength=g.max() + 1)
            single = keep & (counts[g] == 1)
            if single.any():
                keep &= ~single
                changed = True
        if not changed:
            return keep


def demean(M, fes, w, tol, maxiter):
    """Remove all fixed effects from the columns of M: weighted least squares of each column on every fixed-effect
    dummy (sparse LSQR, a conjugate-gradient method), keeping the residual. Then a check: within every group of
    every set the weighted residuals must sum to zero (the normal equations), or the run stops."""
    n = M.shape[0]
    sw = np.sqrt(w)
    offsets = np.cumsum([0] + [g.max() + 1 for g in fes])
    cols = np.concatenate([g + o for g, o in zip(fes, offsets[:-1])])
    D = sparse.csr_matrix((np.tile(sw, len(fes)), (np.tile(np.arange(n), len(fes)), cols)), shape=(n, offsets[-1]))
    out = np.empty_like(M, dtype=float)
    rounds = 0
    for j in range(M.shape[1]):
        res = lsqr(D, sw * M[:, j], atol=tol, btol=tol, iter_lim=maxiter)
        out[:, j] = M[:, j] - (D @ res[0]) / sw
        rounds = max(rounds, res[2])
    scale = max(1.0, float(np.abs(M).max()))
    worst = max(float(np.abs(np.bincount(g, weights=w * out[:, j])).max())
                for g in fes for j in range(M.shape[1])) / (scale * w.sum())
    if worst > 1e-9:
        raise SystemExit(f"STOP: fixed effects not fully removed (largest group sum {worst:g}).")
    return out, rounds


def nested(g, cluster):
    """True when every level of g sits inside one cluster."""
    pairs = np.unique(np.column_stack([g, cluster]), axis=0)
    return len(pairs) == len(np.unique(g))


def absorbed_dof(fes, cluster):
    """Degrees of freedom of the fixed effects not nested in the clusters.

    One set: its levels. Two sets: levels of both minus the connected components of the graph that links them
    (exact for two sets). More sets: levels minus one per extra set (conservative, as reghdfe does past two).
    """
    free = [g for g in fes if not nested(g, cluster)]
    if not free:
        return 0, len(fes)
    levels = [g.max() + 1 for g in free]
    if len(free) == 1:
        return levels[0], len(fes) - 1
    a, b = free[0], free[1]
    graph = sparse.coo_matrix((np.ones(len(a)), (a, b + levels[0])),
                              shape=(levels[0] + levels[1],) * 2)
    ncomp, _ = connected_components(graph, directed=False)
    dof = levels[0] + levels[1] - ncomp + sum(levels[2:]) - (len(free) - 2)
    return dof, len(fes) - len(free)


def fit(y, X, w, fes, cluster, names, dof_adjust="reghdfe", singletons=True, tol=1e-12, maxiter=10000):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    w = np.asarray(w, float)
    fes = [codes(f) for f in fes]
    cl = codes(cluster)
    keep = drop_singletons(fes) if singletons else np.ones(len(y), bool)
    y, X, w, cl = y[keep], X[keep], w[keep], cl[keep]
    fes = [codes(f[keep]) for f in fes]
    cl = codes(cl)
    M, rounds = demean(np.column_stack([y, X]), fes, w, tol, maxiter)
    yt, Xt = M[:, 0], M[:, 1:]
    XtW = Xt.T * w
    bread = np.linalg.inv(XtW @ Xt)
    beta = bread @ (XtW @ yt)
    e = yt - Xt @ beta
    scores = Xt * (w * e)[:, None]
    G = cl.max() + 1
    S = np.zeros((G, X.shape[1]))
    np.add.at(S, cl, scores)
    V_raw = bread @ (S.T @ S) @ bread
    N, k = X.shape
    dof_a, n_nested = absorbed_dof(fes, cl)
    K = k + dof_a
    if dof_adjust == "reghdfe":
        factor = G / (G - 1) * (N - 1) / (N - K) if N > K else np.nan
    elif dof_adjust == "stata_cluster_only":
        factor = G / (G - 1)
    elif dof_adjust == "none":
        factor = 1.0
    else:
        raise SystemExit(f"STOP: unknown dof_adjust {dof_adjust}")
    V = V_raw * factor
    ybar = np.sum(w * y) / np.sum(w)
    tss = np.sum(w * (y - ybar) ** 2)
    ssr = np.sum(w * e ** 2)
    within_tss = np.sum(w * yt ** 2)
    return {
        "names": list(names), "beta": beta, "V": V, "V_raw": V_raw, "factor": factor,
        "N": int(N), "N_dropped_singletons": int((~keep).sum()), "clusters": int(G), "K": int(K),
        "dof_absorbed_not_nested": int(dof_a), "fe_sets_nested_in_cluster": int(n_nested),
        "r2": 1 - ssr / tss, "r2_within": 1 - ssr / within_tss, "demean_rounds": rounds, "keep": keep,
    }


def lincom(res, weights):
    """Estimate, standard error and two-sided p (t with clusters - 1 degrees of freedom) of a sum of coefficients."""
    a = np.array([weights.get(n, 0.0) for n in res["names"]])
    est = float(a @ res["beta"])
    se = float(np.sqrt(a @ res["V"] @ a))
    p = float(2 * stats.t.sf(abs(est / se), res["clusters"] - 1))
    return est, se, p
