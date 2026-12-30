"""Canonical input records shared by bank statement adapters.

These records describe extraction only, not classified or persisted transactions.
"""
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

MAX_SAFE_PAISE = 2**53 - 1
PositivePaise = Annotated[int, Field(strict=True, gt=0, le=MAX_SAFE_PAISE)]
SignedPaise = Annotated[int, Field(strict=True, ge=-MAX_SAFE_PAISE, le=MAX_SAFE_PAISE)]
PositiveIndex = Annotated[int, Field(strict=True, ge=1)]
TransactionCount = Annotated[int, Field(strict=True, ge=0)]
def _non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("value must not be blank")
    return value


NonBlank = Annotated[str, Field(min_length=1), AfterValidator(_non_blank)]


class Bank(StrEnum):
    HDFC = "HDFC"
    SBI = "SBI"
    PNB = "PNB"
    CANARA = "CANARA"


class StatementFormat(StrEnum):
    PDF = "pdf"
    CSV = "csv"
    XLSX = "xlsx"


class Direction(StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


class ParseErrorCode(StrEnum):
    UNSUPPORTED_FORMAT = "unsupported_format"
    WRONG_PASSWORD = "wrong_password"
    PASSWORD_REQUIRED = "password_required"
    INVALID_DOCUMENT = "invalid_document"
    UNRECOGNIZED_LAYOUT = "unrecognized_layout"
    INVALID_ROW = "invalid_row"
    AMBIGUOUS_ROW = "ambiguous_row"
    ACCOUNT_MISMATCH = "account_mismatch"


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceRow(ContractModel):
    # Ordinal across the entire statement, not a per-page line number.
    row_number: PositiveIndex
    page_number: PositiveIndex | None = None


class StatementMetadata(ContractModel):
    bank: Bank
    account_id: UUID
    format: StatementFormat
    currency: Literal["INR"] = "INR"
    period_start: date = Field(strict=True)
    period_end: date = Field(strict=True)
    opening_balance_paise: SignedPaise | None = None
    closing_balance_paise: SignedPaise | None = None

    @model_validator(mode="after")
    def check_period(self) -> "StatementMetadata":
        if self.period_end < self.period_start:
            raise ValueError("period_end must not precede period_start")
        return self


class ParsedTransaction(ContractModel):
    account_id: UUID
    transaction_date: date = Field(strict=True)
    value_date: date | None = Field(default=None, strict=True)
    raw_description: NonBlank
    reference_number: NonBlank | None = None
    direction: Direction
    amount_paise: PositivePaise
    balance_paise: SignedPaise | None = None
    source: SourceRow

    @property
    def signed_amount_paise(self) -> int:
        return self.amount_paise if self.direction == Direction.CREDIT else -self.amount_paise


class RowIssue(ContractModel):
    source: SourceRow
    code: Literal[ParseErrorCode.INVALID_ROW, ParseErrorCode.AMBIGUOUS_ROW]
    # Supply a sanitized explanation; never include raw narration, account data or password.
    message: NonBlank


class ParseResult(ContractModel):
    metadata: StatementMetadata
    parser_version: NonBlank
    expected_row_count: TransactionCount
    transactions: tuple[ParsedTransaction, ...] = ()
    row_issues: tuple[RowIssue, ...] = ()

    @model_validator(mode="after")
    def check_rows(self) -> "ParseResult":
        if any(t.account_id != self.metadata.account_id for t in self.transactions):
            raise ValueError("transaction account does not match statement account")

        ordinals = [t.source.row_number for t in self.transactions]
        ordinals.extend(issue.source.row_number for issue in self.row_issues)
        if len(ordinals) != self.expected_row_count:
            raise ValueError("extracted and rejected rows must account for every detected row")
        if any(ordinal > self.expected_row_count for ordinal in ordinals):
            raise ValueError("row ordinal exceeds expected row count")
        if len(set(ordinals)) != len(ordinals):
            raise ValueError("row ordinals must be unique across transactions and issues")
        return self

    @property
    def requires_review(self) -> bool:
        """Row-level review only; reconciliation and duplicate review are separate."""
        return bool(self.row_issues)
