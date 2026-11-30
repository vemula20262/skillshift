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

## Formula Handling and Computed Values (CRITICAL)

- `openpyxl` does **not** evaluate formulas — a cell assigned a formula string (e.g. `ws["C6"] = "=VLOOKUP(...)"`) stores only the text. Reading that cell back (or grading it) yields `None`, not the computed result.
- **Never write formula strings into output cells when the deliverable is a computed value.** Even when the user asks for "a formula" (lookups, computed rates, filled columns), the expected output is the computed value: read the needed inputs with openpyxl/pandas, compute the result in Python, and write the plain value (number, string, or `datetime`).
- If the task explicitly requires a live formula to be present in the output, you may write the formula string — but only when the instruction itself demands it, and never as a substitute for the computed value.
- Cells in the INPUT that contain formulas must also be resolved manually: `load_workbook` returns the formula string, not the value. Either recompute the referenced value in Python from the underlying data in other sheets, or load with `openpyxl.load_workbook(INPUT_PATH, data_only=True)` if a cached result exists (it only does if the file was last saved by Excel). Prefer recomputing from source data.
- Never rely on undocumented/private `openpyxl` symbols (anything not in the public API such as `load_workbook`, `Workbook`, `cell`, `ws.iter_rows`, `openpyxl.utils.get_column_letter`). These do not exist across versions and cause ImportErrors. Perform date/number handling with the standard library (`datetime`) instead.
- Dates: write `datetime`/`date` objects (e.g. `datetime(year, month, day)`), not text like `"2021-01-01"`.
- When applying formatting (bold, borders, wrap text, number format, alignment), set the corresponding openpyxl style attributes on the target cells; do not change unrelated cells.

---

## Conditional Row Deletion
Never delete rows while iterating forward. Collect matching row indices first, then delete in reverse order so earlier indices remain valid:

```python
rows_to_delete = [r for r in range(start_row, ws.max_row + 1)
                  if matches(ws.cell(row=r, column=col).value)]
for r in reversed(rows_to_delete):
    ws.delete_rows(r)
```

---

## Locating Headers and Data Ranges
Do not hardcode column letters or header rows. Scan the sheet for known header labels to find the header row and column indices, then process from `header_row + 1` to `ws.max_row`:

```python
for row in ws.iter_rows():
    for cell in row:
        if cell.value == "Mat Doc":
            mat_col, header_row = cell.column, cell.row
```

---

## Clearing / Reapplying Formatting
Use `openpyxl.styles` to modify styles in place; other attributes (fonts, number formats) are preserved when you only assign `fill` or `border`:

```python
from openpyxl.styles import Border, Side

# Clear all fills and borders
cell.fill = openpyxl.styles.PatternFill(fill_type=None)
cell.border = Border()

# Apply thin borders to all sides
thin = Side(style="thin")
cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
```

Skip empty cells (`cell.value is None` or blank strings) when re-applying borders to populated cells only.

---

## Extracting Numbers from Text (currency strings, etc.)

```python
import re

def extract_number(text):
    s = str(text).strip()
    m = re.search(r'-?\d[\d\s.,]*\d|-?\d', s)
    if not m:
        return None
    num = m.group(0).replace(" ", "").replace("\u00a0", "")
    if "," in num and "." in num:
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")  # comma is decimal
        else:
            num = num.replace(",", "")                     # dot is decimal
    elif "," in num:
        num = num.replace(",", ".")
    try:
        return float(num)
    except ValueError:
        return None
```

This handles thousand separators, both decimal conventions, leading/trailing currency symbols, and negative values.
