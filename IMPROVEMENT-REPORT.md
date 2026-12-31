# Improvement report: Automation spikes and employment dynamics (Table 5)

| | |
|---|---|
| Study | Threats and opportunities in the digital era: automation spikes and employment dynamics |
| Authors | Giacomo Domini, Marco Grazzi, Daniele Moschella and Tania Treibich, 2019 (journal version: Research Policy 50(7), 2021) |
| Version used | LEM Working Paper 2019/22, July 2019, http://www.lem.sssup.it/WPLem/files/2019-22.pdf |
| Census score before | 2 of 6: method described in detail; no code or data published |
| Census score after | 3 of 6: code written from the paper for the regression of Table 5, tested on made-up files; that is a second result, and the main result is at level 2; mark "our code, never run on the authors' data" (reworded on 31 December 2026, see the note of that date). Before: 3 of 6: code written from the paper for the main result, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 28 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 6.18 dollars at API list prices: 2.80 for the searches, the code and its checks and 3.38 for the second check and this repository |

## 1. Summary
The authors published no code, and their data are confidential French administrative files. This repository adds code, written from the paper, that goes from the job records and the customs records the paper describes to the regressions of Table 5, whose headline in the working paper is that net employment growth is 3.8 percentage points higher in the year of an automation spike. The code was tested on made-up files only, so the new score says that the method can now be run by anyone with access to the data, not that the number was reproduced.

## 2. What the authors published
The working paper and the journal article. No code, no data, no supplement. Searched on 28 December 2026: GitHub (three repository searches on the title words and the authors' names: nothing of the study), DataCite (title words, authors and the article's DOI: no candidate), one web search for a replication package (none). The journal's page of the article, checked earlier for the census in a browser, lists no supplement and no data statement. The census intake of 11 December 2026 had also searched Zenodo, OSF, Harvard Dataverse and the data centre's project page: nothing.

## 3. What was improved
Code in `code/`, one command for the whole chain. It reads the list of product codes of automation goods from Table A1 of the paper's own PDF (nothing of the list is typed into the code). It builds principal jobs present on 31 December of each year and of the year before, firm employment, hirings and separations, and the three rates of the paper (net growth, hiring and separation, each over the average employment of the two years). It maps the 2002 to 2007 activity codes to the later classification by the majority rule of the paper and gives each firm a permanent sector. It keeps manufacturing firms that import at least once, and continuing firm-years. It sums each firm's imports of automation goods by year and takes the largest year as the firm's spike. It then estimates Equation 2 (five spike dummies, firm effects, sector-by-year effects, errors clustered by firm) for the three rates. It also writes the counts of firms by year (Table 2) and the means around a spike (Table 4), which a user with the data can compare with the paper first.

Tests in `test/`: a generator of made-up job and customs files shaped as the paper describes them, with known answers, and a set of planted errors.

## 4. How it was checked
All checks ran on made-up files; none uses a number of the paper.
- Table A1 is read as printed: 10 labels, 24 codes in the numerically controlled row, every code of 6 or 8 digits, every range upward. A hand list of 19 product codes (ends of ranges, near misses with the same first digits) is classified as expected.
- Firm employment, hirings and separations equal the generator's own count in every firm-year, with annexe jobs, short jobs, pay-shift jobs and several establishments per firm in the files.
- A firm number written without its leading zero still gives the right 9-digit firm number, and the automation imports of all firms sum to the plain total of the matching import rows (no row counted twice). These two checks were added at the second check.
- Spike years, permanent sectors, the sample rows and the spike dummies equal the generator's own answers, with ties, near-miss product codes, exports of automation goods, an import outside the period and firms that appear only in the customs files.
- The fixed-effects estimator gives the same slopes and clustered standard errors as a regression with all the dummies (gaps below 1e-13).
- On the full made-up panel, the five net-growth slopes lie within 4 standard errors of the planted values, and hiring minus separation equals net growth.
- Six planted errors were each caught by at least one check: annexe jobs kept, firms matched on 8 digits of the firm number, the first automation year taken in place of the largest, the event time read with the opposite sign, product codes matched on 4 digits, and year effects in place of sector-by-year effects.
- A second run from a clean copy gave identical outputs.
A second check by a new agent (28 December 2026) wrote its own version of the Table 5 regression from the paper and ran it on the same made-up files: the five net-growth slopes agree to six decimals and the standard errors within 0.1 percent (a different count of the sector-by-year effects in the small-sample factor). It planted seven more errors. Five were caught. Two were not: product codes matched on 6 digits where Table A1 gives 8, which changes nothing because every such code also falls in the machine tools range of the same table, and two errors (a firm number that loses its leading zero, import values counted once per establishment) that the made-up files could not show, because every made-up firm number starts with 3 and firms keep the same establishments. The two checks above were added for them; both errors are now caught.

## 5. What it does not do
It has never run on the authors' data, so it gives no number of the paper. It does not cover the journal version's added step that controls for firms' selection into automation, which is not in the working paper. It does not build the results by occupational group or by routine intensity (Tables 6 to 10), nor the comparison with physical investment, which needs two further confidential tax files. The column names of the real files are not printed in the paper; a user must set them.

## 6. Choices the paper does not state
Each is a named switch in `code/config.json`, with the page of the paper, and is listed in `out/choices.tsv`. The ones that may matter most:
- Event time: the dummy for "t-2" is read as two years before the spike, as the text and Table 4 read it. The subscript of Equation 2 taken literally would mean the reverse; that reading is an option.
- No minimum size for a spike: the largest automation import year of every firm that has one. The paper sets a threshold only for its physical investment spike. Its robustness paragraph (pp. 22 and 23) also equates "firms with a spike" with "firms that import automated intermediate goods at least once".
- Import values are not deflated; a deflator file can be given.
- Ties go to the earliest year. The spike can fall in any year 2002 to 2015 (the years of the analysis, p. 13), whether or not that firm-year is in the regression sample; customs records of other years are dropped when read.
- Presence on 31 December: the end day of the pay period is 360, and jobs with a negative start day (pay shifts) are moved 30 days forward. The paper builds its own indicator but does not print these values.
- Continuing firm-year: positive employment on both 31 December dates.
- The manual part of the mapping of activity codes: no strict majority goes to the largest group, a tie to the lowest code.
- No weights, no trimming, singletons kept; standard errors with the usual small-sample factor of a within estimator.

## 7. How to get the data
DADS Postes (INSEE) and the transaction-level customs file (DGDDI) are confidential. Access is through the French secure data centre CASD, after accreditation of a project. Nothing was obtained in this improvement. The paper's PDF, which holds Table A1, is public at the address above.

## 8. How to run it
Python 3.11 with pandas 2.2, numpy 1.26, scipy 1.13 and PyMuPDF 1.27. From the folder `improved/`:
- With the data: put the paper's PDF, `dads/postes_YYYY.csv` and `customs/douanes_YYYY.csv` in one folder, set the column names in `code/config.json`, then `python3 code/run_all.py <folder> <output folder>`.
- Tests: `python3 test/test_all.py <folder with the PDF> <scratch folder> out/checks.txt` and `python3 test/planted.py <folder with the PDF> <scratch folder> out/planted.txt`.
- On real data, check first the 518,108 firm-years and 55,043 firms of Table 5 and the yearly counts of Table 2.

## 9. Files
- `README.md` (this repository) and `improved/README.md`.
- `improved/code/`: `run_all.py` (one command), `build.py` (the chain), `table_a1.py` (reads Table A1 from the paper's PDF), `hdfe.py` (fixed-effects regression with clustered errors, the census project's own code from an earlier improvement), `config.json` (every switch).
- `improved/test/`: `make_fake.py` (made-up files with known answers), `test_all.py` (the checks), `planted.py` (the planted errors).
- `improved/out/`: `checks.txt`, `planted.txt`, `choices.tsv`, and `made-up-run/` (outputs on made-up files, not results of the study).
- `improved/inputs/SOURCES.tsv`: the inputs and where they are; none is in the repository.

## Note of 29 December 2026: the 10 percent match rule

On 29 December 2026 the project lead changed the census project's match rule: a re-run number matches when it is within 10 percent of the printed number and in the same direction. The condition that it also round to the printed digits was dropped, and a printed bound is compared as the printed number. The rules for a match stated in this file are those in force when it was written (within 4 percent, and in some cases rounding to the printed digits). Under the new rule the level of this study, 3 of 6, does not change.

## Note of 31 December 2026: what the code covers

Nothing in the code or the results of this repository changed. The journal article of 2021 was behind a paywall when this code was written, so the code follows the working paper of 2019. An open copy of the article was read on 31 December 2026. Its Table 5, without weights, gives 3.3 points where the working paper gives 3.8. Its main result is Table 6: 2.8 points, after weighting firms for the choice to automate. The code of this repository has no step for that weighting. The level with this improvement stays at 3 and rests on Table 5, a second result. The main result stays at level 2.

31 December 2026: levels unchanged.
