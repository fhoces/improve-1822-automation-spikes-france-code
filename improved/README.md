# Code for Table 5, written from the paper

The study is "Threats and opportunities in the digital era: automation spikes and employment dynamics" (Domini, Grazzi, Moschella and Treibich,
LEM Working Paper 2019/22, 2019). The code goes from the DADS Postes job files and the customs transaction files to the three regressions of
Table 5, with the counts of Table 2 and the means of Table 4. **It has never been run on the authors' data. It has no result.** What was done
and checked: [the report](../IMPROVEMENT-REPORT.md).

## The chain
1. `code/table_a1.py`: reads the product codes of automation goods from Table A1 of the paper's PDF at run time.
2. `code/build.py`: principal jobs present on 31 December of t and t-1, firm employment, hirings, separations and rates; activity codes mapped
   to one classification and a permanent sector; manufacturing importers and continuing firm-years; each firm's spike (its largest year of
   automation imports); the five spike dummies.
3. `code/hdfe.py`: least squares with firm and sector-by-year effects, errors clustered by firm.
4. `code/run_all.py`: runs all and writes `table5.tsv`, `table2_firms_by_year.tsv`, `table4.tsv` and `run_summary.txt`.

`code/config.json` holds every setting; `out/choices.tsv` gives each one its place in the paper.

## How to run it on the real files

    python3 code/run_all.py <inputs folder> <output folder>

The inputs folder holds the paper's PDF, `dads/postes_YYYY.csv` and `customs/douanes_YYYY.csv`. Set the column names of the real files in
`code/config.json` first: the paper does not print them. Check first the 518,108 firm-years and 55,043 firms of Table 5.

## The tests, on made-up files

    python3 test/test_all.py <folder with the PDF> <scratch folder> out/checks.txt
    python3 test/planted.py <folder with the PDF> <scratch folder> out/planted.txt

The made-up files are written into the scratch folder. Their firms, jobs and imports are invented and say nothing about the study.
`out/made-up-run/` holds the outputs of the code on them, not results of the study.
