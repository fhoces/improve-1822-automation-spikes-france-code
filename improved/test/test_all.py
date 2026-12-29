"""Checks of our code on made-up files (no number of the paper is used anywhere here).

  python3 test/test_all.py <inputs folder holding the paper's PDF> <scratch folder> [<checks file>]

Makes the made-up files (test/make_fake.py, seed 7) in the scratch folder, runs the chain and compares with the truth.
"""
import glob
import json
import os
import shutil
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(HERE), "code")
sys.path.insert(0, CODE)
sys.path.insert(0, HERE)
import build      # noqa: E402
import hdfe       # noqa: E402
import run_all    # noqa: E402
import table_a1   # noqa: E402
import make_fake  # noqa: E402

HAND_CODES = [("84795000", True), ("85151100", True), ("85151900", True), ("85152000", False), ("85152100", True),
              ("84282000", False), ("84283900", True), ("84284000", False), ("90329900", True), ("90330000", False),
              ("82019000", False), ("82020000", True), ("84469999", True), ("84799000", False), ("87089997", False),
              ("84681000", False), ("84682000", True), ("84540010", False), ("84439910", False)]


def make(pdf, scratch):
    fake = os.path.join(scratch, "fake")
    if not os.path.exists(os.path.join(fake, "truth", "flows.tsv")):
        make_fake.main(fake, 7)
    shutil.copy(pdf, fake)
    return fake


def run_checks(pdf, scratch, cfg_path=None):
    res = []

    def chk(name, ours, target, ok):
        res.append(("passed" if ok else "FAILED", name, ours, target))
    cfg = json.load(open(cfg_path or os.path.join(CODE, "config.json")))
    fake = make(pdf, scratch)
    truth = pd.read_csv(os.path.join(fake, "truth", "flows.tsv"), sep="\t", dtype={"siren": str})
    plant = json.load(open(os.path.join(fake, "truth", "plant.json")))

    tab = table_a1.read_table_a1(pdf)
    nc = [v for k, v in tab.items() if k.startswith("Numerically")]
    codes = [c for v in tab.values() for a, b in v for c in (a, b) if c]
    chk("T1 Table A1: labels read", len(tab), 10, len(tab) == 10)
    chk("T1 Table A1: codes in the numerically controlled row", len(nc[0]) if nc else 0, 24, bool(nc) and len(nc[0]) == 24)
    chk("T1 Table A1: every code has 6 or 8 digits", all(len(c) in (6, 8) for c in codes), True,
        all(len(c) in (6, 8) for c in codes))
    rng_ok = all(int(a) < int(b) for v in tab.values() for a, b in v if b)
    chk("T1 Table A1: every range runs upward", rng_ok, True, rng_ok)
    is_auto = table_a1.matcher(tab)
    wrong = [c for c, want in HAND_CODES if is_auto(c) != want]
    chk("T2 product codes classified as expected (hand list of 19)", len(wrong), 0, not wrong)

    jobs = build.read_jobs(fake, cfg)
    flows = build.firm_flows(jobs, cfg)
    f = flows[(flows.emp > 0) | (flows.emp_1 > 0)]
    m = truth.merge(f, on=["siren", "year"], how="outer", suffixes=("_true", ""), indicator=True)
    chk("T3 firm-years: same keys as the truth", int((m._merge != "both").sum()), 0, (m._merge != "both").sum() == 0)
    both = m[m._merge == "both"]
    for v in ("emp", "emp_1", "H", "S"):
        d = int((both[v] != both[v + "_true"]).sum())
        chk(f"T3 {v} equal to the truth (firm-years that differ)", d, 0, d == 0)

    # T3: a SIRET written as a number (leading zero lost) still gives the 9-digit SIREN (added at the second check)
    tiny = os.path.join(scratch, "tiny_siret")
    os.makedirs(os.path.join(tiny, os.path.dirname(cfg["dads"]["file_glob"])), exist_ok=True)
    cc = cfg["dads"]["columns"]
    pd.DataFrame([{cc["year"]: 2002, cc["siret"]: 1234567800012, cc["worker"]: "W1", cc["ape"]: "294A",
                   cc["filter_t"]: 1, cc["start_t"]: 0, cc["end_t"]: 360, cc["filter_t1"]: 1, cc["start_t1"]: 0,
                   cc["end_t1"]: 360}]).to_csv(os.path.join(tiny, cfg["dads"]["file_glob"].replace("*", "2002")), index=False)
    got_sn = build.read_jobs(tiny, cfg)["siren"].iloc[0]
    chk("T3 SIRET without its leading zero gives SIREN 012345678", got_sn, "012345678", got_sn == "012345678")

    customs = build.read_customs(fake, cfg)
    auto = build.automation_imports(customs, is_auto, cfg, fake)
    # T4: automation imports summed once: their total equals a plain sum of the matching import rows (added at the second check)
    y0, y1 = cfg["years"]
    raw = customs[(customs.flow == cfg["customs"]["import_code"]) & (customs.value > 0) & customs.year.between(y0, y1)]
    plain = float(raw[raw["product"].map(is_auto)].value.sum())
    chk("T4 automation imports: total equal to the plain sum of matching import rows", f"{auto.value.sum():.0f}",
        f"{plain:.0f}", abs(auto.value.sum() - plain) < 1e-6 * max(plain, 1))
    sp_all = build.spikes(auto, cfg)
    sp = sp_all[sp_all.index.isin(set(truth.siren))]      # firms of the job files; customs-only firms are checked in T5
    ts = truth.dropna(subset=["spike_year"]).groupby("siren").spike_year.first().astype(int)
    common = ts.index.union(sp.index)
    diff = int(sum(ts.get(s, -1) != sp.get(s, -1) for s in common))
    chk("T4 spike year of each firm equal to the truth (firms that differ)", diff, 0, diff == 0)
    chk("T4 firms with a spike", len(sp), len(ts), len(sp) == len(ts))
    ties = [s for s in plant["tie_firms"] if sp.get(s, -1) == ts.get(s, -2)]
    chk("T4 tie firms resolved as the truth", len(ties), len(plant["tie_firms"]), len(ties) == len(plant["tie_firms"]))

    ape = build.firm_year_ape(jobs)
    mapping, _ = build.naf_mapping(ape, cfg)
    sector = build.permanent_sector(ape, mapping, cfg)
    tsec = truth.dropna(subset=["sector"]).groupby("siren").sector.first().astype(int)
    d = int(sum(sector.get(s, -1) != tsec.get(s, -1) for s in tsec.index.union(sector.index)))
    chk("T5 permanent sector equal to the truth (firms that differ)", d, 0, d == 0)
    imp = build.importers(customs, cfg)
    p, _, counts = build.panel(flows, sector, imp, auto, cfg)
    want = set(zip(truth.siren[truth.in_sample == 1], truth.year[truth.in_sample == 1]))
    got = set(zip(p.siren, p.year))
    chk("T5 sample rows equal to the truth (rows in one only)", len(want ^ got), 0, want == got)
    sy_ok = (p.sector_year == p.siren.map(tsec).astype(str) + "_" + p.year.astype(str)).all()
    out_dads = set(sp_all.index) - set(truth.siren)
    chk("T5 customs-only firms with a spike: none in the sample", len(out_dads & set(p.siren)), 0,
        len(out_dads) > 0 and not (out_dads & set(p.siren)))
    chk("T5 sector-year cell = permanent sector and year", bool(sy_ok), True, bool(sy_ok))
    es = p.year - p.siren.map(ts)
    bad = sum(int(((es == k).astype(float) != p[f"spike_{k:+d}"]).sum()) for k in range(-2, 3))
    chk("T5 spike dummies = year minus the true spike year (cells that differ)", bad, 0, bad == 0)

    # T6: within estimator against a dummy-variable regression on a small panel
    q = p[p.siren.isin(sorted(p.siren.unique())[:60])].reset_index(drop=True)
    fit = hdfe.fit(q.g.to_numpy(), q[run_all.DUMMIES].to_numpy(), np.ones(len(q)),
                   [q.siren.to_numpy(), q.sector_year.to_numpy()], q.siren.to_numpy(), run_all.DUMMIES,
                   dof_adjust="none", singletons=False)
    D = pd.get_dummies(q[["siren", "sector_year"]].astype(str), drop_first=False).to_numpy(float)
    X = np.column_stack([q[run_all.DUMMIES].to_numpy(), D])
    beta, *_ = np.linalg.lstsq(X, q.g.to_numpy(), rcond=None)
    gap = float(np.abs(beta[:5] - fit["beta"]).max())
    chk("T6 slopes: within estimator against dummy regression (largest gap)", f"{gap:.2e}", "< 1e-8", gap < 1e-8)
    Xp = np.linalg.pinv(X.T @ X)
    e = q.g.to_numpy() - X @ beta
    cl = pd.factorize(q.siren)[0]
    Sc = np.zeros((cl.max() + 1, X.shape[1]))
    np.add.at(Sc, cl, X * e[:, None])
    V = Xp @ Sc.T @ Sc @ Xp
    gap = float(np.abs(np.sqrt(np.diag(V)[:5]) - np.sqrt(np.diag(fit["V_raw"]))).max())
    chk("T6 clustered SE (no factor): within against dummy regression (largest gap)", f"{gap:.2e}", "< 1e-8", gap < 1e-8)

    # T7: full chain on the made-up panel
    run_all.main([fake, os.path.join(scratch, "out_test")] + (["--config", cfg_path] if cfg_path else []))
    t5 = pd.read_csv(os.path.join(scratch, "out_test", "table5.tsv"), sep="\t")
    g = t5[t5.dep_var == "Net growth rate"].set_index("term")
    for k in range(-2, 3):
        b, s = g.loc[f"spike_{k:+d}", "coef"], g.loc[f"spike_{k:+d}", "se_cluster_firm"]
        z = (b - plant["plant_g"][str(k)]) / s
        chk(f"T7 net growth, Spike k={k:+d}: estimate (SE) against planted value, |z| < 4",
            f"{b:.4f} ({s:.4f}), z={z:.2f}", plant["plant_g"][str(k)], abs(z) < 4)
    gap = float(np.abs(p.h - p.s - p.g).max())
    chk("T7 h - s = g on every row (largest gap)", f"{gap:.1e}", "< 1e-12", gap < 1e-12)
    hs = t5[t5.dep_var == "Hiring rate"].set_index("term").coef - t5[t5.dep_var == "Separation rate"].set_index("term").coef
    gap = float(np.abs(hs.loc[run_all.DUMMIES] - g.coef.loc[run_all.DUMMIES]).max())
    chk("T7 hiring minus separation slopes = net growth slopes (largest gap)", f"{gap:.1e}", "< 1e-5", gap < 1e-5)
    return res


def write(res, path):
    with open(path, "w") as f:
        for r in res:
            f.write("\t".join(str(x) for x in r) + "\n")
        n = sum(r[0] == "passed" for r in res)
        f.write(f"{n} of {len(res)} checks passed. Made-up data: no number of the paper.\n")
    return n == len(res)


if __name__ == "__main__":
    inputs, scratch = sys.argv[1], sys.argv[2]
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(HERE), "out", "checks.txt")
    pdf = glob.glob(os.path.join(inputs, "*2019-22*.pdf"))[0]
    ok = write(run_checks(pdf, scratch), out)
    print(open(out).read())
    sys.exit(0 if ok else 1)
