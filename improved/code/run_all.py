"""One command for the whole chain of Table 5 of Domini, Grazzi, Moschella and Treibich (LEM WP 2019/22).

  python3 code/run_all.py <inputs folder> [<output folder>] [--config <file>]

The inputs folder holds the paper's PDF (for Table A1), the DADS Postes files and the customs files, named as in
code/config.json. Our code, never run on the authors' data.
"""
import glob
import json
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build      # noqa: E402
import hdfe       # noqa: E402
import table_a1   # noqa: E402

DUMMIES = [f"spike_{k:+d}" for k in range(-2, 3)]


def regress(p, dep, cfg):
    fit = hdfe.fit(p[dep].to_numpy(), p[DUMMIES].to_numpy(), np.ones(len(p)),
                   [p.siren.to_numpy(), p.sector_year.to_numpy()], p.siren.to_numpy(), DUMMIES,
                   dof_adjust={"within_nested": "reghdfe", "none": "none"}[build.sw(cfg, "se_factor")],
                   singletons=build.sw(cfg, "singletons") == "drop")
    keep = fit["keep"]
    X = p[DUMMIES].to_numpy()[keep]
    y = p[dep].to_numpy()[keep]
    const = float(y.mean() - X.mean(axis=0) @ fit["beta"])   # effects normalised to mean zero over the sample
    return fit, const


def table4(p):
    """Table 4: mean rates by years since spike, firms observed from two years before to three after the spike."""
    q = p.dropna(subset=["spike_year"]).assign(es=lambda d: d.year - d.spike_year)
    need = set(range(-2, 4))
    ok = q[q.es.isin(need)].groupby("siren").es.apply(lambda s: need <= set(s))
    q = q[q.siren.isin(ok[ok].index) & q.es.isin(need)]
    t = q.groupby("es").agg(g=("g", "mean"), h=("h", "mean"), s=("s", "mean"), firms=("siren", "nunique"))
    return t.reset_index()


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    cfg_path = os.path.join(HERE, "config.json")
    if "--config" in argv:
        cfg_path = argv[argv.index("--config") + 1]
        args.remove(cfg_path)
    if not args:
        raise SystemExit(__doc__)
    inputs = args[0]
    out = args[1] if len(args) > 1 else os.path.join(os.path.dirname(HERE), "out")
    os.makedirs(out, exist_ok=True)
    cfg = json.load(open(cfg_path))
    pdfs = glob.glob(os.path.join(inputs, "*2019-22*.pdf"))
    if len(pdfs) != 1:
        raise SystemExit("STOP: put the paper's PDF (LEM Working Paper 2019/22) in the inputs folder")
    tab = table_a1.read_table_a1(pdfs[0])
    is_auto = table_a1.matcher(tab)

    jobs = build.read_jobs(inputs, cfg)
    flows = build.firm_flows(jobs, cfg)
    ape = build.firm_year_ape(jobs)
    mapping, naf_notes = build.naf_mapping(ape, cfg)
    sector = build.permanent_sector(ape, mapping, cfg)
    customs = build.read_customs(inputs, cfg)
    imp = build.importers(customs, cfg)
    auto = build.automation_imports(customs, is_auto, cfg, inputs)
    p, sp, counts = build.panel(flows, sector, imp, auto, cfg)

    rows = []
    for dep, name in [("g", "Net growth rate"), ("h", "Hiring rate"), ("s", "Separation rate")]:
        fit, const = regress(p, dep, cfg)
        se = np.sqrt(np.diag(fit["V"]))
        for n, b, s in zip(DUMMIES, fit["beta"], se):
            rows.append([name, n, f"{b:.6f}", f"{s:.6f}", fit["N"], fit["clusters"], f"{fit['r2_within']:.4f}"])
        rows.append([name, "constant", f"{const:.6f}", "", fit["N"], fit["clusters"], f"{fit['r2_within']:.4f}"])
    pd.DataFrame(rows, columns=["dep_var", "term", "coef", "se_cluster_firm", "n_obs", "n_firms", "r2_within"]) \
        .to_csv(os.path.join(out, "table5.tsv"), sep="\t", index=False)
    p.groupby("year").siren.nunique().rename("firms").to_csv(os.path.join(out, "table2_firms_by_year.tsv"), sep="\t")
    table4(p).to_csv(os.path.join(out, "table4.tsv"), sep="\t", index=False, float_format="%.6f")
    with open(os.path.join(out, "run_summary.txt"), "w") as f:
        f.write("Our code, never run on the authors' data.\n")
        f.write(f"Table A1 entries read: {sum(len(v) for v in tab.values())} in {len(tab)} labels\n")
        for k, v in counts.items():
            f.write(f"{k}\t{v}\n")
        f.write(f"firms with a spike (all firms in the files)\t{len(sp)}\n")
        f.write(f"sample firms with a spike\t{p.dropna(subset=['spike_year']).siren.nunique()}\n")
        f.write("NAF rev. 1 classes without a strict majority:\n" + "".join(f"  {n}\n" for n in naf_notes))
    return p


if __name__ == "__main__":
    main(sys.argv[1:])
