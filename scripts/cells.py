"""
Small helpers for the cells of the client's workbooks, shared by the scripts that read or write them.

Why:       several scripts read the questionnaire and write the profiles; reading a cell as text, matching a workbook
           to its run, and writing a client's text so Excel never runs it as a formula must be done the same way in
           each.
Called by: check_answers.py, prefill.py, score.py, roadmap.py (imported, never run)
Input:     -
Output:    -
"""

def text(value) -> str:
    """A cell's value as stripped text; "" for an empty cell."""
    return str(value).strip() if value is not None else ""


def run_folder(wb, sheet: str) -> str | None:
    """The run folder named on the workbook's hidden Run sheet (its run_folder line); None if there is none."""
    if sheet not in wb.sheetnames:
        return None
    for row in wb[sheet].iter_rows(values_only=True):
        if len(row) >= 2 and row[0] == "run_folder":
            return row[1]
    return None


def put_text(cell, value) -> None:
    """Write `value` into the cell; text is always stored as text, never as a formula, even when it starts with "="
    (a client's answer or an SoA cell copied into a workbook we hand back). Empty values clear the cell."""
    cell.value = value if value not in ("", None) else None
    if isinstance(cell.value, str) and cell.data_type == "f":   # openpyxl takes text starting with "=" as a formula
        cell.data_type = "s"
