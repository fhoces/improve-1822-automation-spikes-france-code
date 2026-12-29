"""Made-up DADS Postes and customs files, shaped as the paper describes them, with a truth folder.

  python3 test/make_fake.py <out folder> [seed]

Writes <out>/dads/postes_YYYY.csv (2002-2015; one row per job = worker x establishment, values at t and t-1, blank when the
job is absent that year), <out>/customs/douanes_YYYY.csv (2001-2015; one row per transaction, 8-digit CN code, flow I or E,
value in euros), and <out>/truth/ (firm-year flows, sector, sample, spike year, planted effects). Nothing here is the
authors' data. The truth is computed here with plain Python, apart from code/.
Traps planted on purpose: annexe jobs, short jobs inside a year, pay-shift jobs, firms with several establishments,
NAF rev. 1 codes split between two rev. 2 classes, yearly noise in the activity code, entrants and exiters, non-importers,
importers that never buy automation goods, near-miss product codes with the same 4 digits, exports of automation goods,
a large automation import in 2001 (outside the period), ties between years, pairs of SIREN with the same first 8 digits,
customs rows of firms that are not in DADS.
"""
import json
import os
import sys
from collections import Counter, defaultdict
import numpy as np

YEARS = list(range(2002, 2016))
PLANT_G = {-2: 0.03, -1: 0.04, 0: 0.05, 1: -0.01, 2: -0.02}
PLANT_S = {-2: -0.02, -1: -0.02, 0: -0.02, 1: 0.0, 2: 0.0}
REV2 = ["1011", "1051", "2011", "2222", "2511", "2562", "2811", "2822", "2910", "3011", "4669", "4711"]
REV1_OF = {"1011": "151A", "1051": "155A", "2011": "241E", "2222": "252H", "2511": "281A", "2562": "285D",
           "2811": "291A", "2822": "294A", "2910": "341Z", "3011": "351B", "4669": "514N", "4711": "521A"}
SPLITS = {"295M": [("2822", 0.6), ("2562", 0.4)], "516K": [("4669", 0.55), ("2822", 0.45)]}
# made-up product codes (8-digit CN); the generator's own labels, not read from the paper
AUTO = ["84795000", "84798997", "84563011", "84581120", "84589100", "85152100", "84283100", "90328900",
        "82075030", "84471100", "84440010", "84629120", "84662098", "85151900"]
NEAR = ["84799020", "84282080", "90330000", "82130000", "84681000", "84439910", "84540010"]
OTHER = ["87089997", "39269097", "73181595", "84713000", "85444290", "40169300", "94036090"]


def main(out, seed=7):
    rng = np.random.default_rng(seed)
    for sub in ("dads", "customs", "truth"):
        os.makedirs(os.path.join(out, sub), exist_ok=True)
    nfirm = 400
    # SIREN: 30% of firms come in pairs that share the first 8 digits
    sirens, base = [], 31200000
    while len(sirens) < nfirm:
        base += int(rng.integers(3, 40))
        if rng.random() < 0.3 and len(sirens) < nfirm - 1:
            sirens += [f"{base}{d}" for d in rng.choice(10, 2, replace=False)]
        else:
            sirens.append(f"{base}{int(rng.integers(10))}")
    firms = []
    for i, sn in enumerate(sirens):
        r = rng.random()
        if r < 0.08:
            rev1 = "295M"
            rev2 = "2822" if rng.random() < 0.6 else "2562"
        elif r < 0.16:
            rev1 = "516K"
            rev2 = "4669" if rng.random() < 0.55 else "2822"
        else:
            rev2 = REV2[int(rng.integers(len(REV2)))]
            rev1 = REV1_OF[rev2]
        u = rng.random()
        if u < 0.1:
            first, last = int(rng.integers(2003, 2013)), 2015
        elif u < 0.2:
            first, last = 2001, int(rng.integers(2004, 2014))
        else:
            first, last = 2001, 2015
        importer = rng.random() < 0.88
        auto = importer and rng.random() < 0.52
        active = [y for y in YEARS if first <= y <= last]
        spike = int(rng.choice(active)) if auto and active else None
        nest = int(rng.integers(1, 4))
        sirets = [sn + f"{int(rng.integers(10000, 99999)):05d}" for _ in range(nest)]
        firms.append(dict(siren=sn, rev1=rev1, rev2=rev2, first=first, last=last, importer=importer,
                          auto=auto, spike=spike, sirets=sirets, fe=rng.normal(0, 0.03)))
    sy = {(d, y): rng.normal(0, 0.02) for d in range(10, 48) for y in YEARS}

    dads = defaultdict(list)          # year -> rows
    truth_flows, ape_written = [], {}
    wid = 0
    for f in firms:
        div = int(f["rev2"][:2])
        jobs = {}                     # job key -> pay shift flag (principal jobs present at Dec 31)
        annexe = []

        def new_job(ps=False):
            nonlocal wid
            wid += 1
            key = (f["sirets"][int(rng.integers(len(f["sirets"])))], f"W{wid:09d}")
            jobs[key] = ps
            return key
        E = 0
        if f["first"] == 2001:
            E0 = max(5, int(rng.lognormal(3.8, 0.6)))
            for _ in range(E0):
                new_job(ps=rng.random() < 0.05)
            E = E0
            for _ in range(max(1, E0 // 10)):
                wid += 1
                annexe.append((f["sirets"][0], f"W{wid:09d}"))
        for t in YEARS:
            if t < f["first"] or (t > f["last"] + 1):
                continue
            Ep = E
            prev = dict(jobs)
            if t > f["last"]:
                Et = 0
            elif Ep == 0:
                Et = max(5, int(rng.lognormal(3.6, 0.5)))
            else:
                es = t - f["spike"] if f["spike"] else None
                g = f["fe"] + sy[(div, t)] + PLANT_G.get(es, 0.0) + rng.normal(0, 0.08)
                g = float(np.clip(g, -1.5, 1.5))
                Et = max(1, int(round(Ep * (2 + g) / (2 - g))))
            if Ep > 0 and Et > 0:
                es = t - f["spike"] if f["spike"] else None
                srate = float(np.clip(0.15 + PLANT_S.get(es, 0.0) + rng.normal(0, 0.03), 0.02, 0.6))
                S = min(Ep, int(round(srate * (Ep + Et) / 2)))
            else:
                S = Ep
            H = Et - Ep + S
            if H < 0:
                S, H = S - H, 0
            leavers = list(prev)
            rng.shuffle(leavers)
            leavers = leavers[:S]
            for k in leavers:
                del jobs[k]
            hires = [new_job(ps=False) for _ in range(H)]
            E = Et
            # APE written this year, with noise in 5% of firm-years
            code = (f["rev1"] if t <= 2007 else f["rev2"] + "Z")
            if rng.random() < 0.05:
                code = REV1_OF[REV2[int(rng.integers(len(REV2)))]] if t <= 2007 else REV2[int(rng.integers(len(REV2)))] + "Z"
            ape_written[(f["siren"], t)] = code
            rows = dads[t]
            for k, ps in jobs.items():
                if k in prev:            # stayer
                    a, b = (-30, 330) if ps else (0, 360)
                    rows.append((t, k[0], k[1], code, 1, a, b, 1, a, b))
            for k in hires:
                rows.append((t, k[0], k[1], code, 1, int(rng.integers(1, 300)), 360, "", "", ""))
            for k in leavers:
                ps = prev[k]
                a, b = (-30, 330) if ps else (0, 360)
                if rng.random() < 0.5:
                    rows.append((t, k[0], k[1], code, 1, 0, int(rng.integers(30, 330)), 1, a, b))
                else:
                    rows.append((t, k[0], k[1], code, "", "", "", 1, a, b))
            if Et > 0:
                for k in annexe:
                    rows.append((t, k[0], k[1], code, 0, 0, 360, 0, 0, 360))
                for _ in range(int(rng.integers(0, 3))):
                    wid += 1
                    rows.append((t, f["sirets"][0], f"W{wid:09d}", code, 1, 100, 200, "", "", ""))
                if rng.random() < 0.1:   # job not present at Dec 31 t-1, present at t: a hiring
                    k = new_job()
                    rows.append((t, k[0], k[1], code, 1, 0, 360, 1, 0, 200))
                    H += 1
                    E += 1
                    Et += 1
            truth_flows.append((f["siren"], t, Et, Ep, H, S))
    cols = "an,siret,nninouv,apen,filtre,debremu,finremu,filtre_1,debremu_1,finremu_1"
    for t, rows in dads.items():
        order = rng.permutation(len(rows))
        with open(os.path.join(out, "dads", f"postes_{t}.csv"), "w") as fh:
            fh.write(cols + "\n")
            for i in order:
                fh.write(",".join(str(v) for v in rows[i]) + "\n")

    # customs
    cust = defaultdict(list)
    auto_val = defaultdict(float)
    imp_any = set()

    def tx(y, sn, flow, code, val):
        cust[y].append((sn, y, int(rng.integers(1, 13)), flow, code, ["DE", "IT", "CN", "US", "ES"][int(rng.integers(5))],
                        int(round(val))))
        if flow == "I" and 2002 <= y <= 2015:
            imp_any.add(sn)
            if code in AUTO:
                auto_val[(sn, y)] += int(round(val))
    tie_firms = set()
    for f in firms:
        sn = f["siren"]
        active = [y for y in YEARS if f["first"] <= y <= f["last"]]
        if f["importer"]:
            for y in active:
                if rng.random() < 0.7:
                    for _ in range(int(rng.integers(1, 6))):
                        tx(y, sn, "I", OTHER[int(rng.integers(len(OTHER)))], rng.lognormal(9.5, 1.0))
            if sn not in imp_any and active:
                tx(active[0], sn, "I", OTHER[0], 1000.0)
        else:
            for y in active[:3]:
                tx(y, sn, "E", OTHER[1], rng.lognormal(9, 1))
        if f["auto"]:
            sp = f["spike"]
            big = float(rng.uniform(200000, 600000))
            parts = int(rng.integers(1, 4))
            for _ in range(parts):
                tx(sp, sn, "I", AUTO[int(rng.integers(len(AUTO)))], big / parts)
            others = [y for y in active if y != sp]
            for y in others:
                if rng.random() < 0.35:
                    tx(y, sn, "I", AUTO[int(rng.integers(len(AUTO)))], float(rng.uniform(5000, 60000)))
            if others and len(tie_firms) < 6 and rng.random() < 0.2:
                y = others[0]
                tie_firms.add(sn)
                rest = auto_val[(sn, y)]
                tx(y, sn, "I", AUTO[0], auto_val[(sn, sp)] - rest)
            if others:
                y = others[int(rng.integers(len(others)))]
                tx(y, sn, "I", NEAR[int(rng.integers(len(NEAR)))], big * 1.5)
                y = others[int(rng.integers(len(others)))]
                tx(y, sn, "E", AUTO[1], big * 2)
            tx(2001, sn, "I", AUTO[2], big * 3)
    for k in range(25):                    # firms not in DADS
        tx(2005 + k % 10, f"99{k:07d}", "I", AUTO[3], 50000.0)
    for y, rows in cust.items():
        with open(os.path.join(out, "customs", f"douanes_{y}.csv"), "w") as fh:
            fh.write("siren,annee,mois,flux,nc8,pays,valeur\n")
            for r in rows:
                fh.write(",".join(str(v) for v in r) + "\n")

    # truth: spike (largest automation value in 2002-2015, earliest on ties)
    spike = {}
    for (sn, y), v in sorted(auto_val.items()):
        if v > 0 and (sn not in spike or v > auto_val[(sn, spike[sn])]):
            spike[sn] = y
    # truth: sector, by plain dictionaries (footnotes 6 and 7)
    by_r1 = defaultdict(Counter)
    for f in firms:
        sn = f["siren"]
        if (sn, 2007) in ape_written and (sn, 2008) in ape_written:
            by_r1[ape_written[(sn, 2007)][:4]][ape_written[(sn, 2008)][:4]] += 1
    mapping = {}
    for r1, c in by_r1.items():
        top = max(c.values())
        mapping[r1] = min(k for k, v in c.items() if v == top)
    sector = {}
    for f in firms:
        sn = f["siren"]
        yrs = sorted(y for (s, y) in ape_written if s == sn)
        divs = []
        for y in yrs:
            code = ape_written[(sn, y)][:4]
            r2 = mapping.get(code) if y <= 2007 else code
            if r2 is not None:
                divs.append((y, int(r2[:2])))
        if not divs:
            continue
        c = Counter(d for _, d in divs)
        top = max(c.values())
        modes = {d for d, n in c.items() if n == top}
        sector[sn] = [d for y, d in divs if d in modes][-1]
    with open(os.path.join(out, "truth", "flows.tsv"), "w") as fh:
        fh.write("siren\tyear\temp\temp_1\tH\tS\tsector\timporter\tin_sample\tspike_year\n")
        for sn, t, Et, Ep, H, S in truth_flows:
            sec = sector.get(sn, "")
            ins = int(sec != "" and 10 <= sec <= 33 and sn in imp_any and Et > 0 and Ep > 0)
            fh.write(f"{sn}\t{t}\t{Et}\t{Ep}\t{H}\t{S}\t{sec}\t{int(sn in imp_any)}\t{ins}\t{spike.get(sn, '')}\n")
    json.dump({"plant_g": PLANT_G, "plant_s": PLANT_S, "seed": seed, "firms": nfirm, "tie_firms": sorted(tie_firms),
               "spike_firms": len(spike)}, open(os.path.join(out, "truth", "plant.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 7)
