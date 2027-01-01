"""DEV-03 persistence schema. All identifiers are opaque UUIDs."""
from datetime import date
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger, CheckConstraint, Date, ForeignKey, ForeignKeyConstraint,
    Index, Integer, String, Text, UniqueConstraint, Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates

from app.parsers.contracts import MAX_SAFE_PAISE


class Base(DeclarativeBase):
    pass


def money_check(column: str, *, positive: bool = False) -> str:
    lower = 1 if positive else -MAX_SAFE_PAISE
    return (f"({column} IS NULL OR (typeof({column}) = 'integer' "
            f"AND {column} BETWEEN {lower} AND {MAX_SAFE_PAISE}))")


def choice_check(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(repr(value) for value in values) + ")"


class Owner(Base):
    """Local data partition, not a login or authentication mechanism."""
    __tablename__ = "owners"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("owner_id", "id", name="uq_account_owner_id"),
        UniqueConstraint("owner_id", "id", "bank", name="uq_account_owner_bank"),
        CheckConstraint(choice_check("bank", ("HDFC", "SBI", "PNB", "CANARA")), name="ck_account_bank"),
        CheckConstraint("length(trim(label)) > 0", name="ck_account_label"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("owners.id"), nullable=False)
    bank: Mapped[str] = mapped_column(String(10), nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    masked_account_number: Mapped[str | None] = mapped_column(String(32))


class Statement(Base):
    __tablename__ = "statements"
    __table_args__ = (
        ForeignKeyConstraint(["owner_id", "account_id", "bank"],
                             ["accounts.owner_id", "accounts.id", "accounts.bank"],
                             name="fk_statement_account"),
        UniqueConstraint("owner_id", "account_id", "id", name="uq_statement_scope"),
        CheckConstraint(choice_check("format", ("pdf", "csv", "xlsx")), name="ck_statement_format"),
        CheckConstraint(choice_check("status", ("queued", "processing", "needs_review", "ready", "committed", "failed")), name="ck_statement_status"),
        CheckConstraint(choice_check("reconciliation_status", ("pending", "pass", "fail", "unavailable")), name="ck_statement_reconciliation"),
        CheckConstraint("currency = 'INR'", name="ck_statement_currency"),
        CheckConstraint("period_start IS NULL OR period_end IS NULL OR period_start <= period_end", name="ck_statement_period"),
        CheckConstraint("length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'", name="ck_statement_hash"),
        CheckConstraint(money_check("opening_balance_paise"), name="ck_statement_opening_balance"),
        CheckConstraint(money_check("closing_balance_paise"), name="ck_statement_closing_balance"),
        CheckConstraint("revision >= 1 AND typeof(revision) = 'integer'", name="ck_statement_revision"),
        Index("ix_statement_account_hash", "owner_id", "account_id", "sha256"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    bank: Mapped[str] = mapped_column(String(10), nullable=False)
    format: Mapped[str] = mapped_column(String(4), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", server_default="INR")
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    opening_balance_paise: Mapped[int | None] = mapped_column(BigInteger)
    closing_balance_paise: Mapped[int | None] = mapped_column(BigInteger)
    parser_version: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16), default="queued", server_default="queued")
    reconciliation_status: Mapped[str] = mapped_column(String(12), default="pending", server_default="pending")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    @validates("opening_balance_paise", "closing_balance_paise")
    def validate_balance(self, _key, value):
        if value is not None and (type(value) is not int or abs(value) > MAX_SAFE_PAISE):
            raise ValueError("balance must be exact integer paise")
        return value


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(["owner_id", "account_id"],
                             ["accounts.owner_id", "accounts.id"], name="fk_transaction_account"),
        UniqueConstraint("owner_id", "account_id", "id", name="uq_transaction_scope"),
        CheckConstraint(choice_check("direction", ("debit", "credit")), name="ck_transaction_direction"),
        CheckConstraint(money_check("amount_paise", positive=True), name="ck_transaction_amount"),
        CheckConstraint(money_check("balance_paise"), name="ck_transaction_balance"),
        CheckConstraint("length(trim(raw_description)) > 0", name="ck_transaction_description"),
        CheckConstraint(choice_check("transaction_type", ("income", "expense", "internal_transfer", "investment", "refund", "loan_disbursement", "loan_principal", "withdrawal", "card_settlement", "unknown")), name="ck_transaction_type"),
        CheckConstraint(choice_check("review_status", ("pending", "reviewed")), name="ck_transaction_review"),
        CheckConstraint("revision >= 1 AND typeof(revision) = 'integer'", name="ck_transaction_revision"),
        Index("ix_transaction_account_date", "owner_id", "account_id", "transaction_date"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    value_date: Mapped[date | None] = mapped_column(Date)
    raw_description: Mapped[str] = mapped_column(Text, nullable=False)
    reference_number: Mapped[str | None] = mapped_column(Text)
    direction: Mapped[str] = mapped_column(String(6), nullable=False)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    balance_paise: Mapped[int | None] = mapped_column(BigInteger)
    transaction_type: Mapped[str] = mapped_column(String(20), default="unknown", server_default="unknown")
    review_status: Mapped[str] = mapped_column(String(8), default="pending", server_default="pending")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")

    @validates("amount_paise", "balance_paise")
    def validate_money(self, key, value):
        if value is None and key == "balance_paise":
            return value
        if type(value) is not int or abs(value) > MAX_SAFE_PAISE or (key == "amount_paise" and value <= 0):
            raise ValueError("invalid integer paise")
        return value


class SourceMapping(Base):
    """One detected source row maps to at most one canonical transaction."""
    __tablename__ = "source_mappings"
    __table_args__ = (
        ForeignKeyConstraint(["owner_id", "account_id", "statement_id"],
                             ["statements.owner_id", "statements.account_id", "statements.id"],
                             name="fk_source_statement"),
        ForeignKeyConstraint(["owner_id", "account_id", "transaction_id"],
                             ["transactions.owner_id", "transactions.account_id", "transactions.id"],
                             name="fk_source_transaction"),
        CheckConstraint("row_number >= 1 AND typeof(row_number) = 'integer'", name="ck_source_row"),
        CheckConstraint("page_number IS NULL OR (page_number >= 1 AND typeof(page_number) = 'integer')", name="ck_source_page"),
        Index("ix_source_transaction", "owner_id", "account_id", "transaction_id"),
    )

    statement_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    row_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    transaction_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer)
