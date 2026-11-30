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

- Before finalizing, sanity-check that the transformation rule actually fires on every cell it should: after running, re-read the output and assert no cell in the target range still matches the original "dirty" pattern. Do not rely solely on preview snippets or on string-length claims in the instruction — inspect the real cell values first (e.g. print `repr` of a few target cells) to confirm the actual pattern being handled.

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

## Value Mapping & Lookup Patterns

- For value replacement (e.g., full names → codes), build a plain `dict` mapping and use `mapping.get(value, value)` so unmatched values pass through unchanged.
- For cross-sheet lookups, build a lookup dict from the source sheet first (key → values), then iterate the target sheet and match keys. Apply `.strip()` to strings and skip `None`/header rows to avoid whitespace or metadata mismatches.
- If the destination range may already contain stale values, clear it (set cells to `None`) before writing new data.

## Dates and Cell Types

- Read dates with `isinstance(cell.value, datetime.datetime)` / `datetime.date`; normalize `date` → `datetime` when comparing or building sets.
- Write results back as `datetime.datetime` objects (not strings or `date`) so cell types match the source data and evaluators.

### Formulas vs. computed values
- openpyxl **does not evaluate formulas**. A cell set to a formula string (e.g. `"=IF(...)"`) will read back as `None` or a stale cached value until opened in Excel.
- When the instruction asks for a formula-driven result, **compute the value in Python** (mirroring the formula's logic) and write the resulting literal value into the target cell. Only write a formula string if the task explicitly requires the formula itself to be visible in the cell and evaluation is not expected.

### Empty cells and placeholders
- Do not write `0`, `-`, or other placeholder values into cells unless the instruction explicitly asks for that placeholder. If a result is empty/not applicable, leave the cell as `None` (do not touch it).

### API safety
- Stick to well-known, stable openpyxl APIs (`load_workbook`, `ws.cell`, `iter_rows`, `ws.save`, `openpyxl.styles`). Avoid obscure helpers from `openpyxl.utils` or other submodules — importing a non-existent name crashes the script. Verify any non-obvious import exists before using it.

- Save the result to `OUTPUT_PATH`.
- Do not hardcode row counts or column letters — iterate over actual rows in the workbook.
- Preserve sheets and cells not mentioned in the instruction.

---

## Pre-Save Checklist
1. Every target cell contains a **computed literal value**, not an unevaluated formula string.
2. Cells that should stay empty are `None` — no `0` or placeholder written.
3. Script runs with no import errors and writes `OUTPUT_PATH`.
