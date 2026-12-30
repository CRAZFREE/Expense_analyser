"""Synthetic-only tests. No bank documents or identifiers."""
import unittest
from datetime import date
from uuid import UUID

from pydantic import ValidationError

from app.parsers.base import BaseStatementParser, StatementParseError, StatementSource
from app.parsers.contracts import (
    Bank, Direction, MAX_SAFE_PAISE, ParseErrorCode, ParseResult,
    ParsedTransaction, RowIssue, SourceRow, StatementFormat, StatementMetadata,
)

ACCOUNT = UUID("00000000-0000-4000-8000-000000000001")
OTHER_ACCOUNT = UUID("00000000-0000-4000-8000-000000000002")


def metadata(**overrides):
    return StatementMetadata(**{
        "bank": Bank.HDFC, "account_id": ACCOUNT, "format": StatementFormat.CSV,
        "period_start": date(2026, 1, 1), "period_end": date(2026, 1, 31),
        "opening_balance_paise": 100000, "closing_balance_paise": 55000,
        **overrides,
    })


def transaction(**overrides):
    return ParsedTransaction(**{
        "account_id": ACCOUNT, "transaction_date": date(2026, 1, 1),
        "raw_description": "Synthetic purchase", "amount_paise": 45000,
        "direction": Direction.DEBIT, "balance_paise": 55000,
        "source": SourceRow(row_number=1), **overrides,
    })


def result(**overrides):
    return ParseResult(**{
        "metadata": metadata(), "parser_version": "test-1",
        "expected_row_count": 1, "transactions": (transaction(),), **overrides,
    })


class SyntheticParser(BaseStatementParser):
    bank = Bank.HDFC
    supported_formats = frozenset({StatementFormat.CSV})

    def extract(self, source):
        return result()


class ContractTests(unittest.TestCase):
    def test_exact_amount_and_direction(self):
        self.assertEqual(transaction().signed_amount_paise, -45000)
        self.assertEqual(transaction(direction=Direction.CREDIT).signed_amount_paise, 45000)

    def test_invalid_amounts(self):
        for value in (0, -1, 4.25, "45000", True, MAX_SAFE_PAISE + 1):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                transaction(amount_paise=value)

    def test_negative_balance_is_permitted(self):
        self.assertEqual(transaction(balance_paise=-1).balance_paise, -1)

    def test_blank_narration_rejected(self):
        with self.assertRaises(ValidationError):
            transaction(raw_description="   ")

    def test_original_narration_preserved(self):
        self.assertEqual(transaction(raw_description="  Synthetic purchase  ").raw_description,
                         "  Synthetic purchase  ")

    def test_invalid_date_period(self):
        with self.assertRaises(ValidationError):
            metadata(period_end=date(2025, 12, 31))

    def test_numeric_date_rejected(self):
        with self.assertRaises(ValidationError):
            transaction(transaction_date=123)

    def test_complete_result(self):
        self.assertFalse(result().requires_review)

    def test_review_result_preserves_row(self):
        issue = RowIssue(source=SourceRow(row_number=2), code=ParseErrorCode.INVALID_ROW,
                         message="Amount could not be interpreted")
        parsed = result(expected_row_count=2, row_issues=(issue,))
        self.assertTrue(parsed.requires_review)
        self.assertEqual(len(parsed.transactions) + len(parsed.row_issues), 2)

    def test_missing_row_rejected(self):
        with self.assertRaises(ValidationError):
            result(expected_row_count=2)

    def test_duplicate_row_rejected(self):
        with self.assertRaises(ValidationError):
            result(expected_row_count=2, transactions=(transaction(), transaction()))

    def test_out_of_range_row_rejected(self):
        with self.assertRaises(ValidationError):
            result(transactions=(transaction(source=SourceRow(row_number=2)),))

    def test_mismatched_account_rejected(self):
        with self.assertRaises(ValidationError):
            result(transactions=(transaction(account_id=OTHER_ACCOUNT),))

    def test_empty_statement(self):
        self.assertFalse(result(expected_row_count=0, transactions=()).requires_review)

    def test_parser_supported_and_unsupported(self):
        parser = SyntheticParser()
        source = StatementSource(Bank.HDFC, ACCOUNT, StatementFormat.CSV, b"synthetic")
        self.assertEqual(parser.parse(source).expected_row_count, 1)
        unsupported = StatementSource(Bank.SBI, ACCOUNT, StatementFormat.CSV, b"synthetic")
        with self.assertRaises(StatementParseError) as ctx:
            parser.parse(unsupported)
        self.assertEqual(ctx.exception.code, ParseErrorCode.UNSUPPORTED_FORMAT)

    def test_parser_rejects_account_mismatch(self):
        source = StatementSource(Bank.HDFC, OTHER_ACCOUNT, StatementFormat.CSV, b"synthetic")
        with self.assertRaises(StatementParseError) as ctx:
            SyntheticParser().parse(source)
        self.assertEqual(ctx.exception.code, ParseErrorCode.ACCOUNT_MISMATCH)

    def test_source_repr_does_not_expose_contents_or_password(self):
        source = StatementSource(Bank.HDFC, ACCOUNT, StatementFormat.CSV,
                                 b"private-payload", password="test-secret")
        self.assertNotIn("private-payload", repr(source))
        self.assertNotIn("test-secret", repr(source))

    def test_empty_file_rejected(self):
        with self.assertRaises(ValueError):
            StatementSource(Bank.HDFC, ACCOUNT, StatementFormat.CSV, b"")
