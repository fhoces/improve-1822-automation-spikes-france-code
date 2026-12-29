"""Planted errors: each is put into a copy of the running code (by replacing one function) and must make a check fail.

  python3 test/planted.py <inputs folder holding the paper's PDF> <scratch folder> [<out file>]
"""
import glob
import json
import os
import sys
import tempfile
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_all   # noqa: E402  (puts code/ on the path)
import build      # noqa: E402
import table_a1   # noqa: E402

ORIG = {n: getattr(build, n) for n in ("present", "read_jobs", "read_customs", "spikes", "panel")}
ORIG_MATCHER = table_a1.matcher


def a_annexe_kept(filt, start, end, cfg):
    end_adj = end + np.where(start < 0, build.sw(cfg, "payshift_days"), 0)
    return (filt.notna() & (end_adj >= build.sw(cfg, "dec31_day"))).fillna(False).to_numpy(bool)


def b_jobs8(inputs, cfg):
    d = ORIG["read_jobs"](inputs, cfg)
    d["siren"] = d["siren"].str[:8]
    return d


def b_customs8(inputs, cfg):
    d = ORIG["read_customs"](inputs, cfg)
    d["siren"] = d["siren"].str[:8]
    return d


def c_first_year(auto, cfg, sample_keys=None):
    a = auto[auto.value > build.sw(cfg, "spike_threshold")].sort_values(["siren", "year"])
    return a.groupby("siren").first()["year"].rename("spike_year")


def e_matcher4(table):
    pre, ranges = set(), []
    for items in table.values():
        for a, b in items:
            if b:
                ranges.append((int(a[:4]), int(b[:4])))
            else:
                pre.add(a[:4])
    return lambda c: str(c).zfill(8)[:4] in pre or any(lo <= int(str(c).zfill(8)[:4]) <= hi for lo, hi in ranges)


def f_year_fe(*args, **kw):
    p, sp, counts = ORIG["panel"](*args, **kw)
    p["sector_year"] = p.year.astype(str)
    return p, sp, counts


PLANTS = [
    ("a annexe jobs kept (wrong filter)", [(build, "present", a_annexe_kept)], None),
    ("b firms matched on the first 8 digits of SIREN (wrong merge key)",
     [(build, "read_jobs", b_jobs8), (build, "read_customs", b_customs8)], None),
    ("c spike = first automation year, not the largest (wrong aggregation)", [(build, "spikes", c_first_year)], None),
    ("d event time with the wrong sign (literal subscript)", [], ("event_time", "literal_subscript")),
    ("e product codes matched on 4 digits", [(table_a1, "matcher", e_matcher4)], None),
    ("f year effects in place of sector-year effects", [(build, "panel", f_year_fe)], None),
]


def main(inputs, scratch, out):
    pdf = glob.glob(os.path.join(inputs, "*2019-22*.pdf"))[0]
    lines, all_caught = [], True
    for name, patches, switch in PLANTS:
        for mod, attr, fn in patches:
            setattr(mod, attr, fn)
        cfg_path = None
        if switch:
            cfg = json.load(open(os.path.join(os.path.dirname(HERE), "code", "config.json")))
            cfg["switches"][switch[0]]["value"] = switch[1]
            cfg_path = os.path.join(tempfile.mkdtemp(dir=scratch), "config.json")
            json.dump(cfg, open(cfg_path, "w"))
        try:
            res = test_all.run_checks(pdf, scratch, cfg_path)
            failed = [r[1] for r in res if r[0] != "passed"]
        except SystemExit as e:
            failed = [f"the run stopped: {e}"]
        finally:
            for n, f in ORIG.items():
                setattr(build, n, f)
            table_a1.matcher = ORIG_MATCHER
        caught = bool(failed)
        all_caught &= caught
        lines.append(f"{'caught' if caught else 'NOT CAUGHT'}\t{name}\t{len(failed)} checks failed: " + "; ".join(failed[:4]))
    lines.append(f"{sum(l.startswith('caught') for l in lines)} of {len(PLANTS)} planted errors caught.")
    open(out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return all_caught


if __name__ == "__main__":
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(HERE), "out", "planted.txt")
    sys.exit(0 if main(sys.argv[1], sys.argv[2], out) else 1)
