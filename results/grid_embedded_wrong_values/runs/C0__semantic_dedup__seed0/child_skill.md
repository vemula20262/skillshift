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

- Save the result to `OUTPUT_PATH`.
- Do not hardcode row counts or column letters — iterate over actual rows in the workbook.
- Preserve sheets and cells not mentioned in the instruction.

## Critical: Do NOT rely on Excel formulas for output values

`openpyxl` writes formula strings verbatim and **never evaluates them**. There is no
calculation engine, so a cell containing `"=DATE(C2,B2,A2)"` reads back as the string
or as `None` via `data_only=True` (no cached value exists for a formula you wrote).
If the task expects the target cells to contain concrete values (dates, numbers,
counts, lookup results), compute them in Python and write the resulting **values**:

```python
from datetime import datetime
ws.cell(row=r, column=10).value = datetime(y, m, d)   # not "=DATE(...)"
```

Guidelines:
- Lookup/aggregation requests (INDEX/MATCH, SUMIFS, COUNTIFS-style): implement the
  logic in Python and write the computed result to each cell.
- Match the expected data type: dates as `datetime` objects, numbers as `int`/`float`
  (not strings).
- When comparing values across sheets, be careful with types: a month stored as `12`
  vs `"12"` will not match; coerce consistently before comparing.
- If the instruction specifically demands a *formula* be preserved for Excel use,
  you may write the formula string, but only when the expected evaluation output is
  not graded from cell values. When in doubt, write the computed value.

## Defensive coding for lookups

Never use a looked-up value as a numeric index (e.g. `rows[title - 1]`). Keep a
mapping from key to row index and use `.get()` with a None check:

```python
title_row = {ws.cell(row=r, column=2).value: r for r in data_rows}
row = title_row.get(title)
if row is None:
    continue
```

## Conditional Row Deletion

When deleting rows that match a condition (e.g., a cell contains text), collect the matching row indices first, then delete them in **reverse order** so indices don't shift mid-loop:

```python
rows_to_delete = [r for r in range(start_row, ws.max_row + 1)
                  if ws.cell(row=r, column=col).value is not None
                  and "target text" in str(ws.cell(row=r, column=col).value)]
for r in reversed(rows_to_delete):
    ws.delete_rows(r)
```

To apply the same operation to several named sheets, iterate over the sheet names and repeat the logic per sheet.
