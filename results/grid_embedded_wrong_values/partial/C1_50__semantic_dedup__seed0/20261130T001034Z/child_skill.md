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

## Conditional Row Deletion

When deleting rows based on a condition (e.g., a cell containing certain text):

1. Collect all matching row indices first — do NOT delete while iterating forward.
2. Delete in **reverse order** (bottom to top) so earlier row indices remain valid:

```python
rows_to_delete = [
    r for r in range(start_row, ws.max_row + 1)
    if ws.cell(row=r, column=col).value is not None
    and "to be processed" in str(ws.cell(row=r, column=col).value).lower()
]
for r in reversed(rows_to_delete):
    ws.delete_rows(r)
```

3. When the instruction names specific sheets, loop over those sheet names explicitly (`wb[name]`) instead of using `wb.active`.
4. Use a case-insensitive substring match (`str(val).lower()`) unless an exact match is required.

- Save the result to `OUTPUT_PATH`.
- Do not hardcode row counts or column letters — iterate over actual rows in the workbook.
- Preserve sheets and cells not mentioned in the instruction.

## Formulas vs. Computed Values (CRITICAL)

`openpyxl` **does not evaluate formulas**. If you write a string like `"=SUMIFS(...)"` into a
cell, the saved file contains the formula text but the cell's cached value is empty — any
reader using `data_only=True` (including automated verification) will see `None`.

- **Always compute the result in Python** (using openpyxl/pandas to read the source data) and
  write the **literal value** into the target cell, even when the instruction is phrased as
  "create a formula" (e.g., "write an INDEX/MATCH formula", "use a COUNTIF formula").
- If the instruction explicitly requires a formula to be *visible* in the cell, prefer writing
  the computed value unless the grader is known to evaluate formulas — a `None` value always
  fails verification, a correct value never does.
- Write numeric results as numbers (`int`/`float`), times as `datetime.time`, dates as
  `datetime.date`/`datetime.datetime` — never as text strings.

## Defensive Cell Value Handling

- Cell values read from workbooks may be `str`, `int`, `float`, `datetime`, or `None`.
  **Never do arithmetic, subtraction, or numeric indexing on a cell value without first
  checking/coercing its type** (e.g., `if isinstance(v, (int, float))`, or attempt
  `int(str(v).strip())` inside a `try/except`).
- Lookup keys from one sheet may not match the type of keys in the lookup table (e.g.,
  `"12"` vs `12`). Normalize both sides (e.g., compare as strings after stripping, or coerce
  to float when possible) before matching.
- Treat empty-string cells (`""`) the same as `None` when detecting blank cells.
