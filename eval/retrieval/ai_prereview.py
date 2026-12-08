"""Add an explicitly non-human AI pre-review to a copy of the review workbook."""

from collections import Counter
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "review_sheet.xlsx"
OUTPUT = ROOT / "review_sheet_ai_prereview.xlsx"

# These are suggestions based on the query and the result title/metadata only.
YES = {
    "card_1d935bda": "Open-source map hosting directly matches.",
    "card_7d144dd2": "Visual editor explicitly targets React.",
    "card_38e73cea": "Startup funding simulator directly matches.",
    "card_0004695b": "Meme creator directly matches.",
    "card_227027a7": "Searchable magazine archive directly matches.",
    "card_3852ad24": "API request logging supports web-request debugging.",
    "card_a01af5fe": "API request logging supports web-request debugging.",
    "card_85e3536c": "Explicit Goodreads alternative.",
    "card_80063a30": "Command-line argument parser component.",
    "card_3e230128": "Terminal-tree command-line utility.",
    "card_50510683": "Command-line argument parser component.",
    "card_20628ded": "Command-line argument parser.",
    "card_9e213f18": "Command-line argument parser component.",
    "card_037694e7": "Privacy-first analytics directly matches.",
    "card_0f8652e5": "Web-app authentication service.",
    "card_c52958cc": "Software built for an embroidery machine.",
}

# Broad or underspecified matches need a human to inspect the linked page.
CHECK = {
    "card_d7f6cd51": "Local note-taking; offline and researcher fit need checking.",
    "card_eb7987f2": "Standalone note; researcher workflow and offline use need checking.",
    "card_52da5f8a": "Note-taking app; offline use and researcher fit need checking.",
    "card_77d44893": "Email designer; confirm it supports newsletter publishing.",
    "card_ebbff31b": "Mailchimp API client; confirm it is a newsletter publishing result.",
    "card_98571d4b": "Log-based analytics; confirm privacy features.",
    "card_dacf5de0": "Image library; confirm compression/encoding is in scope.",
    "card_2df6b3a4": "API guard; confirm it provides authentication for web apps.",
    "card_55c737f0": "API guard for Grape; confirm authentication behavior.",
    "card_6305b54f": "API guardian; confirm authentication behavior.",
    "card_fd38cc23": "Project management tool; confirm local-first support.",
    "card_030a7f09": "Analytics API; confirm privacy features.",
}

QUERY_SCOPE = {
    "card_a01af5fe": "debugging web requests",
    "card_0f8652e5": "authentication for web applications",
    "card_030a7f09": "privacy focused analytics",
}


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite review copy: {OUTPUT}")
    workbook = load_workbook(SOURCE)
    review = workbook["Review"]
    review["A1"] = (
        "Human review: fill yellow C/D. AI suggestions in H/I are provisional; "
        "verify each link yourself."
    )
    review["A2"] = (
        "AI judged titles/metadata only. 'Check link' means unclear. "
        "These suggestions are not human labels or a retrieval baseline."
    )
    review["H4"] = "AI suggestion"
    review["I4"] = "AI reason (title/metadata only)"
    for column in (8, 9):
        cell = review.cell(4, column)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="50616D")
        cell.alignment = Alignment(wrap_text=True)
    counts = Counter()
    queries = set()
    yes_queries = set()
    for row in range(5, review.max_row + 1):
        query = review.cell(row, 1).value
        card_id = review.cell(row, 6).value
        queries.add(query)
        if card_id in YES and QUERY_SCOPE.get(card_id, query) == query:
            label, reason = "Likely Yes", YES[card_id]
            yes_queries.add(query)
        elif card_id in CHECK and QUERY_SCOPE.get(card_id, query) == query:
            label, reason = "Check link", CHECK[card_id]
        else:
            label = "Likely No"
            reason = "Title/metadata does not show a direct match to this query."
        review.cell(row, 8, label)
        review.cell(row, 9, reason)
        review.cell(row, 8).fill = PatternFill(
            "solid",
            fgColor={"Likely Yes": "DDF3DF", "Check link": "FFF0B3", "Likely No": "E6EBEE"}[label],
        )
        counts[label] += 1
    review.column_dimensions["H"].width = 18
    review.column_dimensions["I"].width = 65
    review.auto_filter.ref = f"A4:I{review.max_row}"

    summary = workbook.create_sheet("Read me first", 0)
    notes = [
        ("Purpose", "AI pre-review for your final human check; only C/D on Review are your labels."),
        ("Method", "I compared each query with result title and available metadata; linked pages were not independently verified."),
        ("Rows", len(queries) * 8),
        ("Queries", len(queries)),
        ("Likely Yes", counts["Likely Yes"]),
        ("Likely No", counts["Likely No"]),
        ("Check link", counts["Check link"]),
        ("No clear result in top 8", len(queries - yes_queries)),
        ("Important", "The 20 queries were AI-drafted; rules require 20 human-written queries and human relevance labels."),
        ("Next step", "Both members revise/write queries, open links, enter Yes/No in C and reviewer name in D, then import labels and create baseline."),
    ]
    for row, (key, value) in enumerate(notes, 1):
        summary.cell(row, 1, key).font = Font(bold=True)
        summary.cell(row, 2, value)
        summary.cell(row, 2).alignment = Alignment(wrap_text=True, vertical="center")
        summary.row_dimensions[row].height = 34 if isinstance(value, str) and len(value) > 75 else 24
    summary.column_dimensions["A"].width = 29
    summary.column_dimensions["B"].width = 105
    summary.freeze_panes = "B2"
    workbook.save(OUTPUT)
    print(dict(counts), f"queries={len(queries)}", f"without_clear_top8={len(queries - yes_queries)}")


if __name__ == "__main__":
    main()
