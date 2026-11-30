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

## Formulas vs. Values — CRITICAL

`openpyxl` writes formula strings but **never evaluates them**. A cell set to `'=VLOOKUP(...)'`, `'=INDEX(...)'`, `'=SUMPRODUCT(...)'`, etc. will read back as `None` (no cached value) and will fail any value-based verification.

- **Default rule**: implement the requested logic in Python (lookups, aggregations, string extraction, MAX+1, conditional logic) and write the **computed literal value** into the target cell.
- Only write a formula string if the instruction explicitly requires the cell to *contain a formula* rather than the result.
- Example: to fill a lookup column, read the source range with Python, build a dict, and write the matched value — do not write `=VLOOKUP(...)`.
- When reading cells that already contain formulas, use `openpyxl.load_workbook(INPUT_PATH, data_only=True)` to get cached values (a second workbook with default `data_only=False` may be needed to preserve existing formulas when saving).

## Data Typing and Cleaning

- Cells may hold values as strings even when they look like dates/numbers (e.g. `'2021-01-18T20:57:45.962Z'`, `'2021-04-21 00:00:00'`). When the instruction says to convert/normalize such cells, parse them with `datetime.fromisoformat` (or explicit `strptime` after stripping variable-length suffixes) and write a real `datetime`/`date` object, plus the requested `number_format`.
- When removing the time component, write `datetime(y, m, d)` (midnight datetime) or a `date` as appropriate; verify against how existing correctly-formatted cells in the same column are typed.
- Match the existing number format of a correct reference cell (e.g. A2's format) when instructed to "adhere to the existing format".
- When deleting/inserting rows, recompute target positions after each shift and double-check that blank-row detection considers *all* columns a row spans.

---

## Dynamic Column Detection

Find columns by header text rather than hardcoded letters:

```python
headers = {ws.cell(row=1, column=c).value: c
           for c in range(1, ws.max_column + 1)
           if ws.cell(row=1, column=c).value is not None}
col = headers["Task"]
```

---

## Row Rewriting (Sorting / Reordering)

To sort or reorder rows: read all data rows into a list of value-lists, sort with a key that handles `None` safely (e.g., `key=lambda r: (r[i] is None, r[i])`), then write values back cell by cell starting after the header row.
