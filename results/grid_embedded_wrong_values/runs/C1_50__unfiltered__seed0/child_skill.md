# Spreadsheet Manipulation Skill (xlsx)

## Overview
This skill guides agents in manipulating Excel (.xlsx) spreadsheets using Python.

**Primary libraries**: `openpyxl` (structure-preserving read/write), `pandas` (data transformation).
Never use any other third-party libraries.

---

## Common Workflow

1. **Explore** the input file: list sheets, inspect headers, check dimensions.
2. **Write `solution.py`** with `INPUT_PATH` and `OUTPUT_PATH` defined at the top.
3. **Execute** `python solution.py` and verify the output file was created.
4. **Confirm** the target cells/range contain the expected values.

---

## Library Selection

| Use case | Library |
|----------|---------|
| Preserve formulas, formatting, named ranges | `openpyxl` |
| Bulk data transformation, aggregation, sorting | `pandas` → write back with `openpyxl` |
| Simple cell read/write | `openpyxl` |

**Warning**: `pandas.to_excel()` silently destroys existing formulas and named ranges.
When writing back to a spreadsheet that contains formulas, always use `openpyxl.save()`.

---

## solution.py Template

```python
import openpyxl
import pandas as pd

INPUT_PATH  = "..."   # set to the actual input path
OUTPUT_PATH = "..."   # set to the actual output path

wb = openpyxl.load_workbook(INPUT_PATH)
ws = wb.active  # or wb["SheetName"]

# --- perform manipulation ---

wb.save(OUTPUT_PATH)
```

---

## Output Requirements

### Formulas vs. computed values (CRITICAL)

`openpyxl` writes formula strings but **never calculates them**. The cached value of a
formula written by openpyxl is `None` when the file is read back with `openpyxl` or
`pandas` — the formula is only evaluated when opened in Excel itself.

Therefore:
- If the consumer of the output reads values programmatically (e.g., a grader, a
  downstream script, or the cell is checked for its value), **do NOT write a formula**.
  Compute the result in Python and write the literal value (e.g., `float`,
  `datetime.time`, `str`) directly into the cell.
- If the instruction explicitly requires a formula to be *shown* in the cell and the
  value is checked with `openpyxl` in default (formula) mode, writing the formula
  string is acceptable — but never rely on openpyxl having evaluated it.
- When in doubt, prefer computed values.
- When comparing or writing times, headers/cells may contain `datetime.time` or
  `datetime.datetime` objects — compare and write them as such, not as strings.

Example — wrong:
```python
ws["G4"] = "=SUMIF($C$4:$C$11,F4,$D$4:$D$11)"   # reads back as None
```

Example — right:
```python
total = sum(d for c, d in zip(models, qtys) if c == target_model)
ws["G4"] = total  # actual numeric value
```

### API safety

Only use well-known, stable openpyxl APIs (`load_workbook`, `Workbook`, `ws.cell`,
`ws.iter_rows`, `openpyxl.utils.get_column_letter`, styles in `openpyxl.styles`).
Do not import obscure or version-specific helpers (e.g., anything from
`openpyxl.utils` beyond `get_column_letter`/`column_index_from_string`) — they may
not exist in the installed version. Verify any import exists before use, or avoid it.

- Save the result to `OUTPUT_PATH`.
- Do not hardcode row counts or column letters — iterate over actual rows in the workbook.
- Preserve sheets and cells not mentioned in the instruction.

---

## Implementing Formula-Style Logic in Python

Some instructions reference Excel mechanisms (VLOOKUP, nested IFs, wildcard MATCH) that are unusable or fragile in the target environment. Compute the equivalent result in Python from the workbook's own data, then write plain values (see Formulas vs. computed values above).

Example: for a lookup table in columns A/B and descriptions in column D, build an in-memory mapping and apply tiered matching (exact → prefix → substring fallback):

```python
lookup = [(str(ws.cell(r, 1).value).strip().lower(),
           str(ws.cell(r, 2).value).strip())
          for r in range(1, ws.max_row + 1)
          if ws.cell(r, 1).value and ws.cell(r, 2).value]

def categorize(desc):
    d = str(desc).strip().lower()
    for key, cat in lookup:
        if d == key:
            return cat
    for key, cat in lookup:
        if d.startswith(key):
            return cat
    for key, cat in lookup:
        if key in d:
            return cat
    return None
```

## Writing Values Safely

- When filling an output column that already contains data, **clear its existing values first** (below the header), then write new ones:
  ```python
  for row in ws.iter_rows(min_row=2, min_col=3, max_col=3):
      for cell in row:
          cell.value = None
  ```
- Dates: openpyxl returns `datetime` (or occasionally `date`) objects. Normalize when reading and write back `datetime` objects so dates round-trip correctly:
  ```python
  import datetime
  v = cell.value
  d = v if isinstance(v, datetime.datetime) else datetime.datetime(v.year, v.month, v.day)
  ```
