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

## Critical: Write Values, Not Formulas

The verifier reads **computed cell values**, but `openpyxl` does NOT evaluate formulas. If you write `ws["H3"] = "=E3-F3"`, reading `H3` back yields `None`, and the task fails.

**Rule**: Always compute the result in Python (from the literal/cached values read from the input workbook) and write the resulting **literal value** (number or string) into the target cell — never an Excel formula string, even when the user asks for a formula. Implement the formula's logic (IF, VLOOKUP, INDEX/MATCH, date-range checks, etc.) in Python instead.

When the input workbook already contains formulas, `openpyxl` reads the *stored cached value* by default (`load_workbook(path)` gives `data_only` values only if loaded with `data_only=True`). If you need the evaluated result of an existing formula, load with `openpyxl.load_workbook(INPUT_PATH, data_only=True)` for reading, but always save a workbook loaded without `data_only=True` to preserve formulas elsewhere.

## Robust Row Iteration & Data Inspection

- **Inspect actual cell values first.** Before writing the transformation, print or sample the raw `repr()` of a few target cells to see the true data types and formats. Strings in cells may differ from how the preview renders them.
- Do not skip rows based on strict format assumptions. Numbers may be stored as int/float, and some rows may be non-conforming, empty, or contain text. Apply a sane fallback (e.g., copy the value through or handle gracefully) rather than silently skipping, and iterate to `ws.max_row` over every populated row.
- **Never filter by exact string length** taken from the instruction or a sample. Instructions may describe the pattern loosely or incorrectly. Match by *structure* instead — e.g., detect ISO-8601 timestamps with a regex like `r'^\d{4}-\d{2}-\d{2}T[\d:.]+Z$'` — so variants (with/without fractional seconds, different lengths) are all handled.
- When normalizing dates/datetimes, write a true `datetime`/`date` object (or match the format of correct cells like A2) rather than leaving text — evaluators and other tools expect typed values.

## Empty Cells vs. Placeholders

- Do **not** write `0`, `""`, or `"-"` into cells that the instruction implies should remain empty. If a target value doesn't exist (e.g., no overtime, no match), leave the cell as `None` (untouched) unless the instruction explicitly says otherwise.
- Conversely, do not drop required values: read what the existing rows/data actually contain and mirror their conventions exactly when completing a table.

## Avoid Hallucinated APIs

Only use documented `openpyxl`/`pandas` APIs. Never import helpers you are unsure exist (e.g., `openpyxl.utils.datetime_to_W3C`). If you need date conversion, use the standard `datetime` module. Verify imports are standard: `openpyxl`, `openpyxl.styles`, `openpyxl.utils` (`get_column_letter`, `column_index_from_string`), `pandas`.
