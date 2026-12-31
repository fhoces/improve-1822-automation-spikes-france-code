# Improvement of "Threats and opportunities in the digital era: automation spikes and employment dynamics" (Domini, Grazzi, Moschella and Treibich)

LEM Working Paper 2019/22, July 2019; journal version in Research Policy 50(7), 2021. The version used is the working paper.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

**31 December 2026.** The study as published: 2 of 6. With this improvement: 3 of 6. The code covers Table 5 of the working paper of 2019: net employment growth 3.8 percentage points higher in the year of an automation spike. The journal article of 2021 was read on that day in an open copy. Its main result is Table 6, 2.8 points, which also weights firms for the choice to automate. This code does not have that step, so the level rests on a second result. The levels do not change. See the note of that date at the end of the report.

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, for the regression of Table 5 of the working paper, which is a second result of the journal article (Table 5: net growth, hiring and separation rates around an automation spike).
**It holds code and no result.** The data are confidential French administrative files, so the code has been run only on made-up files, and no
result was compared with the paper. **It has never run on the authors' data.**
Everything is in `improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The paper**: http://www.lem.sssup.it/WPLem/files/2019-22.pdf (LEM Working Paper 2019/22). The code reads the list of automation goods
  from Table A1 of this PDF (Appendix A, printed page 29), so the PDF must be in the inputs folder. The journal version:
  https://doi.org/10.1016/j.respol.2020.104137. No code and no data of the authors were found. Section 2 of the report lists the places searched.
- **DADS Postes** (INSEE, job-level employer-employee records, 2002 to 2015): confidential, through the French secure data centre CASD after
  accreditation of a project.
- **Transaction-level customs records** (DGDDI, French customs, 8-digit product codes): confidential, through CASD in the same way.

## Running

Python 3 with numpy, pandas, scipy and PyMuPDF. Put the paper's PDF in a folder (here `pdf/`). From `improved/`:

    python3 test/test_all.py <folder with the PDF> <scratch folder> out/checks.txt    # made-up files, under a minute
    python3 test/planted.py <folder with the PDF> <scratch folder> out/planted.txt    # six errors planted in copies of the code

The command for a holder of the data is in `improved/README.md`.
