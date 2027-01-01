"""Strictly synthetic fixtures, generated in memory. No bank records."""
import csv
import io
from uuid import UUID

import pytest
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle

from app.parsers.base import StatementParseError, StatementSource
from app.parsers.contracts import Bank, Direction, ParseErrorCode, StatementFormat
from app.parsers.hdfc_preview import parse_synthetic, preview_reconciles

ACCOUNT = UUID("00000000-0000-4000-8000-000000000001")
MARKER = "SYNTHETIC HDFC LAYOUT PREVIEW"
HEADERS = ["Date", "Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.",
           "Deposit Amt.", "Closing Balance"]
META = [["Account token", str(ACCOUNT)], ["Statement Period", "01/01/2026 to 31/01/2026"],
        ["Opening Balance", "1,000.00"], ["Closing Balance", "1,350.00"]]
ROWS = [
    ["01/01/26", "Synthetic purchase", "000001", "01/01/26", "150.00", "", "850.00"],
    ["03/01/26", "Synthetic receipt", "000002", "03/01/26", "", "500.00", "1,350.00"],
]


def csv_content(rows=ROWS, meta=META, headers=HEADERS, marker=MARKER):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerows([[marker], *meta, headers, *rows])
    return stream.getvalue().encode("utf-8")


def pdf_content(pages=None, *, password=None, headers=HEADERS, extra_text=False):
    stream = io.BytesIO()
    c = canvas.Canvas(stream, pagesize=landscape(A4), encrypt=password)
    for index, rows in enumerate(pages if pages is not None else [ROWS]):
        c.setFont("Helvetica", 10)
        c.drawString(30, 560, MARKER)
        y = 540
        if index == 0:
            for k, v in META:
                c.drawString(30, y, f"{k}: {v}")
                y -= 18
        table = Table([headers, *rows], colWidths=[68, 145, 82, 65, 100, 90, 95])
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.7, colors.black),
                                   ("FONT", (0, 0), (-1, -1), "Helvetica", 9)]))
        _, height = table.wrapOn(c, 760, 500)
        table.drawOn(c, 30, y - height - 15)
        if extra_text:
            c.drawString(30, 40, "Unexpected footer")
        c.showPage()
    c.save()
    return stream.getvalue()


def source(content, file_format=StatementFormat.CSV, password=None, account=ACCOUNT):
    return StatementSource(Bank.HDFC, account, file_format, content, password=password)


@pytest.mark.parametrize("format,content", [
    (StatementFormat.CSV, csv_content()),
    (StatementFormat.PDF, pdf_content([[ROWS[0]], [ROWS[1]]])),
])
def test_extract_and_reconcile(format, content):
    result = parse_synthetic(source(content, format))
    assert result.expected_row_count == 2
    assert not result.row_issues
    first, second = result.transactions
    assert first.direction == Direction.DEBIT and first.amount_paise == 15000
    assert second.direction == Direction.CREDIT and second.amount_paise == 50000
    assert first.reference_number == "000001"
    assert second.balance_paise == 135000
    assert first.source.row_number == 1 and second.source.row_number == 2
    assert second.source.page_number == (2 if format == StatementFormat.PDF else None)
    assert preview_reconciles(result)


@pytest.mark.parametrize("format,content", [
    (StatementFormat.CSV, csv_content(marker="HDFC BANK")),
    (StatementFormat.CSV, csv_content(headers=["Unknown"])),
    (StatementFormat.PDF, pdf_content(headers=["Unknown"])),
    (StatementFormat.PDF, pdf_content(extra_text=True)),
])
def test_reject_unverified_layout(format, content):
    with pytest.raises(StatementParseError) as err:
        parse_synthetic(source(content, format))
    assert err.value.code == ParseErrorCode.UNRECOGNIZED_LAYOUT


def test_account_mismatch():
    with pytest.raises(StatementParseError) as err:
        parse_synthetic(source(csv_content(), account=UUID(int=4)))
    assert err.value.code == ParseErrorCode.ACCOUNT_MISMATCH


@pytest.mark.parametrize("amount,credit,code", [
    ("", "", ParseErrorCode.AMBIGUOUS_ROW),
    ("1", "2", ParseErrorCode.AMBIGUOUS_ROW),
    ("-1", "", ParseErrorCode.INVALID_ROW),
    ("1.001", "", ParseErrorCode.INVALID_ROW),
    ("1e2", "", ParseErrorCode.INVALID_ROW),
    ("1,23", "", ParseErrorCode.INVALID_ROW),
    ("90071992547409.92", "", ParseErrorCode.INVALID_ROW),
])
def test_invalid_rows_retained(amount, credit, code):
    invalid = ROWS[0].copy()
    invalid[4:6] = [amount, credit]
    result = parse_synthetic(source(csv_content([invalid, ROWS[1]])))
    assert result.expected_row_count == 2 and len(result.transactions) == 1
    assert result.transactions[0].source.row_number == 2
    assert result.row_issues[0].source.row_number == 1
    assert result.row_issues[0].code == code
    assert not preview_reconciles(result)


def test_balance_mismatch_not_accepted():
    row = ROWS[1].copy()
    row[-1] = "1,351.00"
    result = parse_synthetic(source(csv_content([ROWS[0], row])))
    assert not result.row_issues
    assert not preview_reconciles(result)


def test_encrypted_pdf():
    password = "fictional-fixture-only"
    content = pdf_content(password=password)
    result = parse_synthetic(source(content, StatementFormat.PDF, password=password))
    assert preview_reconciles(result)
    for supplied, expected in [(None, ParseErrorCode.PASSWORD_REQUIRED),
                               ("incorrect", ParseErrorCode.WRONG_PASSWORD)]:
        with pytest.raises(StatementParseError) as err:
            parse_synthetic(source(content, StatementFormat.PDF, supplied))
        assert err.value.code == expected
        assert password not in str(err.value)


def test_corrupt_pdf():
    with pytest.raises(StatementParseError) as err:
        parse_synthetic(source(b"%PDF-broken", StatementFormat.PDF))
    assert err.value.code == ParseErrorCode.INVALID_DOCUMENT


def test_quoted_csv_and_indian_grouping():
    rows = [["01/01/2026", "Synthetic, quoted purchase", "", "", "1,00,000.00", "", "-99,000.00"]]
    meta = [*META[:3], ["Closing Balance", "-99,000.00"]]
    result = parse_synthetic(source(csv_content(rows, meta)))
    assert result.transactions[0].raw_description == "Synthetic, quoted purchase"
    assert result.transactions[0].amount_paise == 10000000
    assert preview_reconciles(result)


def test_short_row_preserved():
    result = parse_synthetic(source(csv_content([["01/01/26"], ROWS[1]])))
    assert result.expected_row_count == 2
    assert result.row_issues[0].source.row_number == 1
    assert result.transactions[0].source.row_number == 2


def test_pdf_row_issue_preserves_page():
    invalid = ROWS[1].copy()
    invalid[4:6] = ["100.00", "500.00"]
    result = parse_synthetic(source(pdf_content([[ROWS[0]], [invalid]]), StatementFormat.PDF))
    assert result.expected_row_count == 2
    assert result.row_issues[0].source.page_number == 2
    assert result.row_issues[0].source.row_number == 2
    assert not preview_reconciles(result)


def test_outside_period_and_blank_row_are_explicit():
    row = ROWS[0].copy()
    row[0] = "01/02/26"
    result = parse_synthetic(source(csv_content([row, [""] * 7])))
    assert result.expected_row_count == 2
    assert len(result.row_issues) == 2
    assert not result.transactions
