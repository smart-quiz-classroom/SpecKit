"""Structural comparisons for Guided Notes workbook round trips."""
from io import BytesIO

from openpyxl import load_workbook


def _normalized_value(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return ("number", float(value))
    return value


def workbook_snapshot(workbook_bytes, *, ignore_values=()):
    ignored = set(ignore_values)
    workbook = load_workbook(
        BytesIO(workbook_bytes), data_only=False, read_only=False, keep_links=False
    )
    snapshot = {"sheetnames": tuple(workbook.sheetnames), "sheets": {}}
    for worksheet in workbook.worksheets:
        cells = {}
        for row in worksheet.iter_rows(
            min_row=1,
            max_row=worksheet.max_row,
            min_col=1,
            max_col=worksheet.max_column,
        ):
            for cell in row:
                cells[cell.coordinate] = {
                    "value": None if cell.coordinate in ignored else _normalized_value(cell.value),
                    "data_type": None if cell.coordinate in ignored else cell.data_type,
                    "style_id": cell.style_id,
                    "number_format": cell.number_format,
                }
        snapshot["sheets"][worksheet.title] = {
            "state": worksheet.sheet_state,
            "dimension": worksheet.calculate_dimension(),
            "merged": tuple(sorted(str(rng) for rng in worksheet.merged_cells.ranges)),
            "cells": cells,
            "row_dimensions": {
                index: (
                    dimension.height,
                    dimension.hidden,
                    dimension.outlineLevel,
                    dimension.collapsed,
                    dimension.style,
                )
                for index, dimension in worksheet.row_dimensions.items()
            },
            "column_dimensions": {
                key: (
                    dimension.width,
                    dimension.hidden,
                    dimension.outlineLevel,
                    dimension.collapsed,
                    dimension.style,
                )
                for key, dimension in worksheet.column_dimensions.items()
            },
            "freeze_panes": str(worksheet.freeze_panes),
            "show_grid_lines": worksheet.sheet_view.showGridLines,
            "auto_filter": worksheet.auto_filter.ref,
        }
    return snapshot


def assert_workbook_preserved(test_case, original_bytes, result_bytes, target_cells=()):
    before = workbook_snapshot(original_bytes, ignore_values=target_cells)
    after = workbook_snapshot(result_bytes, ignore_values=target_cells)
    test_case.assertEqual(after, before)
