"""Synthetic-only HDFC-shaped CSV/PDF parser prototype.

Not a registered bank adapter: DEV-04 requires a faithful, anonymized export
before either real format can be advertised. This module accepts only newly
created fixtures with an explicit synthetic marker and internal UUID token.
"""
import csv
import io
import re
from datetime import date
from uuid import UUID

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException
from pydantic import ValidationError

from .base import StatementParseError, StatementSource
from .contracts import (
    Bank, Direction, MAX_SAFE_PAISE, ParseErrorCode, ParseResult,
    ParsedTransaction, RowIssue, SourceRow, StatementFormat, StatementMetadata,
)

MARKER = "SYNTHETIC HDFC LAYOUT PREVIEW"
HEADERS = (
    "Date", "Narration", "Chq./Ref.No.", "Value Dt",
    "Withdrawal Amt.", "Deposit Amt.", "Closing Balance",
)
META_KEYS = ("Account token", "Statement Period", "Opening Balance", "Closing Balance")
MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
MAX_ROWS = 100_000
PARSER_VERSION = "hdfc-synthetic-preview-1"
# Ungrouped, western, or Indian thousands separators. No rounding or exponent syntax.
MONEY = re.compile(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?")
DATE = re.compile(r"([0-9]{2})/([0-9]{2})/([0-9]{2}|[0-9]{4})")


def _fail(code=ParseErrorCode.UNRECOGNIZED_LAYOUT):
    raise StatementParseError(code) from None


def _money(value: str) -> int:
    value = value.strip()
    if not MONEY.fullmatch(value):
        raise ValueError("invalid amount")
    whole, _, decimal = value.lstrip("-").replace(",", "").partition(".")
    # Bound string size before integer conversion; leading zeroes are harmless.
    whole = whole.lstrip("0") or "0"
    if len(whole) > 14:
        raise ValueError("amount outside safe range")
    amount = int(whole) * 100 + int(decimal.ljust(2, "0"))
    if amount > MAX_SAFE_PAISE:
        raise ValueError("amount outside safe range")
    return -amount if value.startswith("-") else amount


def _date(value: str, *, full_year=False) -> date:
    match = DATE.fullmatch(value.strip())
    if match is None or (full_year and len(match[3]) != 4):
        raise ValueError("invalid date")
    year = int(match[3]) + (2000 if len(match[3]) == 2 else 0)
    return date(year, int(match[2]), int(match[1]))


def _metadata(source: StatementSource, pairs: list[list[str]]) -> StatementMetadata:
    if len(pairs) != len(META_KEYS) or any(len(p) != 2 for p in pairs):
        _fail()
    if tuple(p[0] for p in pairs) != META_KEYS:
        _fail()
    token, period, opening, closing = (p[1] for p in pairs)
    try:
        if UUID(token) != source.account_id:
            _fail(ParseErrorCode.ACCOUNT_MISMATCH)
        start, end = period.split(" to ")
        return StatementMetadata(
            bank=Bank.HDFC, account_id=source.account_id, format=source.format,
            period_start=_date(start, full_year=True), period_end=_date(end, full_year=True),
            opening_balance_paise=_money(opening), closing_balance_paise=_money(closing),
        )
    except (ValueError, ValidationError):
        _fail()


def _csv_rows(source: StatementSource):
    if source.password is not None:
        _fail(ParseErrorCode.UNSUPPORTED_FORMAT)
    try:
        stream = io.StringIO(source.content.decode("utf-8-sig"), newline="")
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != [MARKER]:
            _fail()
        pairs = [next(reader, []) for _ in META_KEYS]
        meta = _metadata(source, pairs)
        if tuple(next(reader, [])) != HEADERS:
            _fail()
        rows = []
        for row in reader:
            if row == []:  # physical blank separator, not a detected table row
                continue
            if len(rows) >= MAX_ROWS:
                _fail(ParseErrorCode.INVALID_DOCUMENT)
            rows.append((None, row))
        return meta, rows
    except (UnicodeDecodeError, csv.Error):
        _fail(ParseErrorCode.INVALID_DOCUMENT)


def _pdf_rows(source: StatementSource):
    if not source.content.startswith(b"%PDF-"):
        _fail(ParseErrorCode.INVALID_DOCUMENT)
    try:
        with pdfplumber.open(io.BytesIO(source.content), password=source.password) as pdf:
            if not pdf.pages or len(pdf.pages) > MAX_PAGES:
                _fail(ParseErrorCode.INVALID_DOCUMENT)
            meta = None
            rows = []
            for page_number, page in enumerate(pdf.pages, 1):
                tables = page.find_tables()
                if len(tables) != 1:
                    _fail()
                table = tables[0]
                x0, top, x1, bottom = table.bbox
                above = page.crop((page.bbox[0], page.bbox[1], page.bbox[2], top)).extract_text() or ""
                lines = above.splitlines()
                if not lines or lines[0] != MARKER:
                    _fail()
                if page_number == 1:
                    pairs = [line.split(": ", 1) for line in lines[1:]]
                    meta = _metadata(source, pairs)
                elif lines != [MARKER]:
                    _fail()
                # Unsupported footers, side columns and extra text must be reviewed,
                # not silently dropped. Only the synthetic grid layout is supported.
                outside = page.filter(lambda obj: obj.get("object_type") == "char"
                                      and obj["top"] >= top
                                      and (obj["top"] >= bottom or obj["x0"] < x0 or obj["x1"] > x1))
                if (outside.extract_text() or "").strip():
                    _fail()
                extracted = table.extract()
                if not extracted or tuple(extracted[0]) != HEADERS:
                    _fail()
                for row in extracted[1:]:
                    if len(rows) >= MAX_ROWS:
                        _fail(ParseErrorCode.INVALID_DOCUMENT)
                    rows.append((page_number, [cell or "" for cell in row]))
            return meta, rows
    except (PDFPasswordIncorrect, PdfminerException) as exc:
        if isinstance(exc, PDFPasswordIncorrect) or (
            exc.args and isinstance(exc.args[0], PDFPasswordIncorrect)
        ):
            _fail(ParseErrorCode.PASSWORD_REQUIRED if source.password is None else ParseErrorCode.WRONG_PASSWORD)
        _fail(ParseErrorCode.INVALID_DOCUMENT)
    except StatementParseError:
        raise
    except Exception:
        # PDF decoding errors must not leak original document text/passwords.
        raise StatementParseError(ParseErrorCode.INVALID_DOCUMENT) from None


def parse_synthetic(source: StatementSource) -> ParseResult:
    """Decode the preview format, retaining an issue for each rejected row."""
    if source.bank != Bank.HDFC or source.format not in (StatementFormat.CSV, StatementFormat.PDF):
        _fail(ParseErrorCode.UNSUPPORTED_FORMAT)
    if len(source.content) > MAX_BYTES:
        _fail(ParseErrorCode.INVALID_DOCUMENT)
    metadata, rows = (_csv_rows(source) if source.format == StatementFormat.CSV else _pdf_rows(source))
    transactions, issues = [], []
    for ordinal, (page, row) in enumerate(rows, 1):
        provenance = SourceRow(row_number=ordinal, page_number=page)
        try:
            if len(row) != len(HEADERS):
                raise ValueError("invalid column count")
            transaction_date, narration, ref, value_date, debit, credit, balance = row
            debit_value = _money(debit) if debit.strip() else 0
            credit_value = _money(credit) if credit.strip() else 0
            if debit_value < 0 or credit_value < 0:
                raise ValueError("negative debit or credit")
            if (debit_value > 0) == (credit_value > 0):
                issues.append(RowIssue(source=provenance, code=ParseErrorCode.AMBIGUOUS_ROW,
                                       message="Exactly one positive debit or credit is required"))
                continue
            day = _date(transaction_date)
            if not metadata.period_start <= day <= metadata.period_end:
                raise ValueError("date outside statement period")
            transactions.append(ParsedTransaction(
                account_id=source.account_id, transaction_date=day,
                raw_description=narration, reference_number=ref.strip() or None,
                value_date=_date(value_date) if value_date.strip() else None,
                direction=Direction.DEBIT if debit_value else Direction.CREDIT,
                amount_paise=debit_value or credit_value,
                balance_paise=_money(balance) if balance.strip() else None,
                source=provenance,
            ))
        except (ValueError, ValidationError):
            issues.append(RowIssue(source=provenance, code=ParseErrorCode.INVALID_ROW,
                                   message="Invalid transaction fields"))
    return ParseResult(metadata=metadata, parser_version=PARSER_VERSION,
                       expected_row_count=len(rows), transactions=tuple(transactions),
                       row_issues=tuple(issues))


def preview_reconciles(result: ParseResult) -> bool:
    """Synthetic chronological fixture check; not DEV-09 reconciliation."""
    if result.parser_version != PARSER_VERSION or result.row_issues:
        return False
    running = result.metadata.opening_balance_paise
    if running is None or result.metadata.closing_balance_paise is None:
        return False
    previous = result.metadata.period_start
    for txn in result.transactions:
        if txn.transaction_date < previous:
            return False
        previous = txn.transaction_date
        running += txn.signed_amount_paise
        if running != txn.balance_paise:
            return False
    return running == result.metadata.closing_balance_paise
