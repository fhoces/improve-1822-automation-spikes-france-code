"""Read Table A1 (Appendix A) of the paper's PDF: the product codes of imports that embed automation technologies.

The list is read from the authors' own printed table at run time; nothing of it is typed here.
Each entry is a label and a list of items: an 8-digit code, a 6-digit code, or a range "a-b" of 6-digit codes.
"""
import re
import fitz

ITEM = re.compile(r"(\d{6,8})(?:\s*-\s*(\d{6,8}))?")


def read_table_a1(pdf_path):
    doc = fitz.open(pdf_path)
    page = None
    for p in doc:
        t = p.get_text()
        if "Table A1:" in t and "HS codes" in t:
            page = t
            break
    if page is None:
        raise SystemExit("STOP: Table A1 not found in the PDF given: is it LEM Working Paper 2019/22?")
    body = page.split("HS codes", 1)[1].split("Notes:", 1)[0]
    table, label = {}, None
    for line in [l.strip() for l in body.splitlines() if l.strip()]:
        if not re.search(r"\d{6}", line):
            label = line
            table[label] = []
            continue
        if label is None:
            raise SystemExit("STOP: codes before any label in Table A1")
        for a, b in ITEM.findall(line):
            table[label].append((a, b or None))
    return table


def matcher(table):
    """Return a function code8 -> True when the 8-digit CN code falls under any entry of Table A1 (switch hs_match)."""
    exact8, exact6, ranges = set(), set(), []
    for items in table.values():
        for a, b in items:
            if b is not None:
                if len(a) != 6 or len(b) != 6:
                    raise SystemExit(f"STOP: range {a}-{b} is not of 6-digit codes")
                ranges.append((int(a), int(b)))
            elif len(a) == 8:
                exact8.add(a)
            elif len(a) == 6:
                exact6.add(a)
            else:
                raise SystemExit(f"STOP: code {a} is neither 6 nor 8 digits")

    def is_automation(code8):
        c = str(code8).strip().zfill(8)
        if c in exact8 or c[:6] in exact6:
            return True
        h6 = int(c[:6])
        return any(lo <= h6 <= hi for lo, hi in ranges)
    return is_automation
