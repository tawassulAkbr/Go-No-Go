"""Create an Excel review form without altering human-entered answers."""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

SOURCE = Path(__file__).with_name("review_sheet_readable.csv")
OUTPUT = Path(__file__).with_name("review_sheet.xlsx")
HEADERS = [
    "Search query",
    "Possible result",
    "Your answer: Yes/No",
    "Your name",
    "Open result",
    "Card ID",
    "Notes",
    "Human query",
    "Query author",
    "Link works Yes/No",
]


def main():
    if OUTPUT.exists():
        raise FileExistsError(
            f"Workbook already exists; refusing to overwrite answers: {OUTPUT}"
        )
    with SOURCE.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Review"
    sheet.merge_cells("A1:G1")
    sheet["A1"] = (
        f"{len(rows)} candidate rows. Complete relevance, reviewer, human query, author and link status in the yellow columns."
    )
    sheet["A1"].font = Font(bold=True, color="FFFFFF", size=14)
    sheet["A1"].fill = PatternFill("solid", fgColor="173E35")
    sheet["A1"].alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 34
    sheet.merge_cells("A2:G2")
    sheet["A2"] = (
        "Example: OpenFreeMap matches 'open source map hosting' = Yes; Open Logos = No. Rows with pending_ IDs need snapshot ingestion."
    )
    sheet["A2"].font = Font(color="365D4F", italic=True)
    sheet.row_dimensions[2].height = 27
    for column, label in enumerate(HEADERS, 1):
        cell = sheet.cell(4, column, label)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="245E4B")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.row_dimensions[4].height = 30
    previous_query = None
    for row_number, row in enumerate(rows, 5):
        values = [
            row["search_query"],
            row["result_title"],
            "",
            "",
            "Open link",
            row["card_id"],
            "",
            "",
            "",
            "",
        ]
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row_number, column, value)
            cell.alignment = Alignment(vertical="center", wrap_text=column in (1, 2, 7))
            if column in (3, 4, 8, 9, 10):
                cell.fill = PatternFill("solid", fgColor="FFF2B8")
            elif row["search_query"] != previous_query:
                cell.fill = PatternFill("solid", fgColor="E8F4EE")
        sheet.cell(row_number, 5).hyperlink = row["result_link"]
        sheet.cell(row_number, 5).font = Font(color="0563C1", underline="single")
        if row["search_query"] != previous_query:
            sheet.cell(row_number, 1).font = Font(bold=True)
        sheet.row_dimensions[row_number].height = 32
        previous_query = row["search_query"]
    validation = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    validation.promptTitle = "Is this result relevant?"
    validation.prompt = (
        "Select Yes if this result answers the search query, otherwise No."
    )
    validation.showInputMessage = True
    validation.error = "Choose Yes or No from the list."
    validation.showErrorMessage = True
    sheet.add_data_validation(validation)
    validation.add(f"C5:C{len(rows) + 4}")
    sheet.conditional_formatting.add(
        f"C5:C{len(rows) + 4}",
        CellIsRule(
            operator="equal",
            formula=['"Yes"'],
            fill=PatternFill("solid", fgColor="C6EFCE"),
        ),
    )
    sheet.conditional_formatting.add(
        f"C5:C{len(rows) + 4}",
        CellIsRule(
            operator="equal",
            formula=['"No"'],
            fill=PatternFill("solid", fgColor="FCE8E6"),
        ),
    )
    for column, width in {
        "A": 39,
        "B": 58,
        "C": 23,
        "D": 23,
        "E": 17,
        "F": 18,
        "G": 35,
        "H": 50,
        "I": 22,
        "J": 20,
    }.items():
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "C5"
    sheet.auto_filter.ref = f"A4:J{len(rows) + 4}"
    workbook.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
