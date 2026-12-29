"""The chain of Table 5, written from the paper (LEM Working Paper 2019/22), from the job and customs files to the panel.

Steps (pages of the working paper):
  jobs      principal jobs present on December 31 of t and t-1 (pp. 5-6, footnotes 11 and 12)
  flows     firm employment, hirings, separations, rates (Equation 1, p. 7)
  sector    NAF rev. 1 to rev. 2 by majority, permanent 2-digit sector (footnotes 6 and 7)
  imports   importers, automation imports by the codes of Table A1 (pp. 8-9, Appendix A)
  spike     the largest automation import year of each firm (p. 13)
  panel     manufacturing importers, continuing firm-years, spike dummies (pp. 9 and 16)
"""
import glob
import os
import numpy as np
import pandas as pd


def sw(cfg, name):
    return cfg["switches"][name]["value"]


def _files(inputs, pattern, what):
    files = sorted(glob.glob(os.path.join(inputs, pattern)))
    if not files:
        raise SystemExit(f"STOP: no {what} files match {pattern} under the inputs folder")
    return files


def read_jobs(inputs, cfg):
    c = cfg["dads"]["columns"]
    keep = list(c.values())
    frames = []
    for f in _files(inputs, cfg["dads"]["file_glob"], "DADS Postes"):
        d = pd.read_csv(f, usecols=keep, dtype={c["siret"]: str, c["worker"]: str, c["ape"]: str})
        frames.append(d)
    d = pd.concat(frames, ignore_index=True).rename(columns={v: k for k, v in c.items()})
    d["siret"] = d["siret"].str.strip().str.zfill(14)
    d["siren"] = d["siret"].str[:9]          # footnote 5: the first nine digits of SIRET
    return d


def present(filt, start, end, cfg):
    """Principal job present on December 31 (footnotes 11 and 12; switches principal_value, dec31_day, payshift_days)."""
    principal = filt.eq(sw(cfg, "principal_value"))
    end_adj = end + np.where(start < 0, sw(cfg, "payshift_days"), 0)
    return (principal & (end_adj >= sw(cfg, "dec31_day"))).fillna(False).to_numpy(bool)


def firm_flows(jobs, cfg):
    j = jobs
    i_t = present(j["filter_t"], j["start_t"], j["end_t"], cfg)
    i_t1 = present(j["filter_t1"], j["start_t1"], j["end_t1"], cfg)
    f = pd.DataFrame({"siren": j["siren"], "year": j["year"],
                      "emp": i_t.astype(int), "emp_1": i_t1.astype(int),
                      "H": (i_t & ~i_t1).astype(int), "S": (~i_t & i_t1).astype(int)})
    fy = f.groupby(["siren", "year"], as_index=False).sum()
    return fy


def firm_year_ape(jobs):
    a = jobs.dropna(subset=["ape"])
    a = a.groupby(["siren", "year"])["ape"].agg(lambda s: s.value_counts().index[0]).reset_index()
    return a


def naf_mapping(ape, cfg):
    """Footnote 6: rev. 1 class A maps to rev. 2 class B when the majority of firms in A in 2007 are in B in 2008.
    No strict majority: the largest group; a tie goes to the lowest rev. 2 class (switch naf_tie)."""
    y0, y1 = sw(cfg, "naf_switch_years")
    a0 = ape[ape.year == y0].assign(r1=lambda d: d.ape.str[:4])[["siren", "r1"]]
    a1 = ape[ape.year == y1].assign(r2=lambda d: d.ape.str[:4])[["siren", "r2"]]
    m = a0.merge(a1, on="siren")
    cnt = m.groupby(["r1", "r2"]).size().reset_index(name="n")
    mapping, notes = {}, []
    for r1, g in cnt.groupby("r1"):
        top = g.n.max()
        best = sorted(g.r2[g.n == top])
        mapping[r1] = best[0]
        if top * 2 <= g.n.sum():
            notes.append(f"{r1}: no strict majority ({top} of {g.n.sum()}), mapped to {best[0]}")
    return mapping, notes


def permanent_sector(ape, mapping, cfg):
    """Footnote 7: the most frequent 2-digit division over the years; more than one mode: the one of the latest year."""
    last_r1 = sw(cfg, "naf_rev1_last_year")
    a = ape.copy()
    rev1 = a.year <= last_r1
    a["r2"] = np.where(rev1, a.ape.str[:4].map(mapping), a.ape.str[:4])
    a = a.dropna(subset=["r2"])
    a["div"] = a.r2.str[:2].astype(int)
    out = {}
    for siren, g in a.groupby("siren"):
        cnt = g["div"].value_counts()
        modes = cnt.index[cnt == cnt.max()]
        if len(modes) == 1:
            out[siren] = int(modes[0])
        else:
            last = g[g["div"].isin(modes)].sort_values("year").iloc[-1]
            out[siren] = int(last["div"])
    return pd.Series(out, name="sector")


def read_customs(inputs, cfg):
    c = cfg["customs"]["columns"]
    frames = []
    for f in _files(inputs, cfg["customs"]["file_glob"], "customs"):
        frames.append(pd.read_csv(f, usecols=list(c.values()),
                                  dtype={c["siren"]: str, c["product"]: str, c["flow"]: str}))
    d = pd.concat(frames, ignore_index=True).rename(columns={v: k for k, v in c.items()})
    d["siren"] = d["siren"].str.strip().str.zfill(9)
    d["product"] = d["product"].str.strip().str.zfill(8)
    y0, y1 = cfg["years"]
    d = d[(d.year >= y0) & (d.year <= y1)]
    return d


def importers(customs, cfg):
    imp = customs[(customs.flow == cfg["customs"]["import_code"]) & (customs.value > 0)]
    return set(imp.siren)


def automation_imports(customs, is_automation, cfg, inputs):
    imp = customs[(customs.flow == cfg["customs"]["import_code"]) & (customs.value > 0)].copy()
    codes = pd.Series(imp["product"].unique())
    flag = dict(zip(codes, codes.map(is_automation)))
    imp = imp[imp["product"].map(flag)]
    defl = sw(cfg, "deflator_file")
    if defl:
        dfl = pd.read_csv(os.path.join(inputs, defl), dtype={"hs2": str})
        if "hs2" in dfl.columns:
            imp["hs2"] = imp["product"].str[:2]
            imp = imp.merge(dfl, on=["year", "hs2"], how="left")
        else:
            imp = imp.merge(dfl, on="year", how="left")
        if imp["index"].isna().any():
            raise SystemExit("STOP: deflator missing for some automation imports")
        imp["value"] = imp["value"] / imp["index"]
    return imp.groupby(["siren", "year"], as_index=False)["value"].sum()


def spikes(auto, cfg, sample_keys=None):
    """p. 13: 'we define as automation spike only the largest event for each firm'."""
    a = auto[auto.value > sw(cfg, "spike_threshold")]
    if sample_keys is not None:
        a = a.merge(sample_keys, on=["siren", "year"])
    asc = sw(cfg, "spike_tie") == "earliest"
    a = a.sort_values(["siren", "value", "year"], ascending=[True, False, asc])
    return a.groupby("siren").first()["year"].rename("spike_year")


def panel(flows, sector, importer_set, auto, cfg, ape_firmyears=None):
    y0, y1 = cfg["years"]
    p = flows[(flows.year >= y0) & (flows.year <= y1)].copy()
    p = p.join(sector, on="siren")
    lo, hi = sw(cfg, "manufacturing_divisions")
    counts = {"firm_years_in_dads": len(p)}
    p = p[p.sector.between(lo, hi)]
    counts["manufacturing"] = len(p)
    p = p[p.siren.isin(importer_set)]
    counts["importers"] = len(p)
    if sw(cfg, "continuing") == "emp_both_positive":
        p = p[(p.emp > 0) & (p.emp_1 > 0)]
    else:
        prev = set(zip(flows.siren, flows.year + 1))
        p = p[[k in prev for k in zip(p.siren, p.year)]]
    counts["continuing"] = len(p)
    if sw(cfg, "spike_years") == "sample_years":
        sp = spikes(auto, cfg, p[["siren", "year"]])
    else:
        sp = spikes(auto, cfg)
    p = p.join(sp, on="siren")
    z = (p.emp + p.emp_1) / 2.0
    p["g"] = (p.emp - p.emp_1) / z
    p["h"] = p.H / z
    p["s"] = p.S / z
    lit = sw(cfg, "event_time") == "literal_subscript"
    for k in range(-2, 3):
        # year_minus_spike: Spike_t+k = 1 when year - spike year = k; literal: spike in year t+k, so year - spike = -k
        target = -k if lit else k
        p[f"spike_{k:+d}"] = ((p.year - p.spike_year) == target).astype(float).fillna(0.0)
    p["sector_year"] = p.sector.astype(str) + "_" + p.year.astype(str)
    return p.reset_index(drop=True), sp, counts
