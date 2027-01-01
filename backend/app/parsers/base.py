"""Bank adapter interface; no bank layout is assumed by the base contract."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from uuid import UUID

from .contracts import Bank, ParseErrorCode, ParseResult, StatementFormat


@dataclass(frozen=True, slots=True)
class StatementSource:
    """An already validated upload; never log or persist the contents/password."""

    bank: Bank
    account_id: UUID
    format: StatementFormat
    content: bytes = field(repr=False)
    password: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.bank, Bank) or not isinstance(self.format, StatementFormat):
            raise TypeError("bank and format must be supported enum values")
        if not isinstance(self.account_id, UUID):
            raise TypeError("account_id must be an opaque UUID")
        if not isinstance(self.content, bytes) or not self.content:
            raise ValueError("statement must contain nonempty bytes")
        if self.password is not None and not isinstance(self.password, str):
            raise TypeError("password must be text")


class StatementParseError(Exception):
    """Public-safe, document-level failure; no original exception text or input data."""

    def __init__(self, code: ParseErrorCode) -> None:
        self.code = code
        super().__init__(code.value)


class BaseStatementParser(ABC):
    """Implement one verified bank/format adapter; do not persist or classify here."""

    bank: Bank
    supported_formats: frozenset[StatementFormat]

    def supports(self, bank: Bank, file_format: StatementFormat) -> bool:
        return bank == self.bank and file_format in self.supported_formats

    def parse(self, source: StatementSource) -> ParseResult:
        """Validate adapter routing and output metadata before returning extraction."""
        if not self.supports(source.bank, source.format):
            raise StatementParseError(ParseErrorCode.UNSUPPORTED_FORMAT)
        result = self.extract(source)
        if result.metadata.account_id != source.account_id:
            raise StatementParseError(ParseErrorCode.ACCOUNT_MISMATCH)
        if result.metadata.bank != source.bank or result.metadata.format != source.format:
            raise StatementParseError(ParseErrorCode.UNRECOGNIZED_LAYOUT)
        return result

    @abstractmethod
    def extract(self, source: StatementSource) -> ParseResult:
        """Extract metadata and account for every detected transaction row.

        Raise StatementParseError for document-level failures. Add RowIssue entries
        for rows that cannot be interpreted safely. Reconciliation is a later step.
        """
