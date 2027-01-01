"""Synthetic integration tests exercise the actual migration, not create_all."""
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.parsers.contracts import MAX_SAFE_PAISE
from app.repositories.database import create_sqlite_engine, session_factory
from app.repositories.ledger import LedgerRepository
from app.repositories.models import Account, Owner, SourceMapping, Statement, Transaction


@pytest.fixture
def migrated(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPENSE_DB_PATH", str(tmp_path / "test.sqlite3"))
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(cfg, "head")
    engine = create_sqlite_engine()
    try:
        yield cfg, engine, session_factory(engine)
    finally:
        engine.dispose()


def seed(session):
    owner, other = Owner(id=uuid4()), Owner(id=uuid4())
    session.add_all([owner, other])
    session.flush()
    first = Account(id=uuid4(), owner_id=owner.id, bank="HDFC", label="Synthetic A")
    second = Account(id=uuid4(), owner_id=owner.id, bank="SBI", label="Synthetic B")
    foreign = Account(id=uuid4(), owner_id=other.id, bank="HDFC", label="Synthetic C")
    session.add_all([first, second, foreign])
    session.flush()
    stmt = Statement(id=uuid4(), owner_id=owner.id, account_id=first.id,
                     bank=first.bank, format="csv", sha256="a" * 64)
    session.add(stmt)
    session.flush()
    return owner, other, first, second, foreign, stmt


def transaction(account, **changes):
    values = dict(id=uuid4(), owner_id=account.owner_id, account_id=account.id,
                  transaction_date=date(2026, 1, 1), raw_description="Synthetic purchase",
                  direction="debit", amount_paise=12345, balance_paise=-50)
    values.update(changes)
    return Transaction(**values)


def mapping(stmt, txn, row=1):
    return SourceMapping(statement_id=stmt.id, row_number=row, owner_id=stmt.owner_id,
                         account_id=stmt.account_id, transaction_id=txn.id, page_number=1)


def test_migration_round_trip(migrated):
    cfg, engine, _ = migrated
    tables = {"owners", "accounts", "statements", "transactions", "source_mappings"}
    assert tables <= set(inspect(engine).get_table_names())
    command.check(cfg)
    command.downgrade(cfg, "base")
    assert not tables.intersection(inspect(engine).get_table_names())
    command.upgrade(cfg, "head")
    assert tables <= set(inspect(engine).get_table_names())


def test_exact_amount_provenance_and_owner_reads(migrated):
    _, _, sessions = migrated
    with sessions.begin() as session:
        owner, other, first, _, _, stmt = seed(session)
        txn = transaction(first, amount_paise=MAX_SAFE_PAISE)
        session.add(txn)
        session.flush()
        session.add(mapping(stmt, txn))
    with sessions() as session:
        ledger = LedgerRepository(session, owner.id)
        assert ledger.get_transaction(txn.id).amount_paise == MAX_SAFE_PAISE
        assert ledger.get_transaction(txn.id).balance_paise == -50
        assert ledger.get_transaction(txn.id).review_status == "pending"
        assert ledger.get_statement(stmt.id).status == "queued"
        assert session.get(SourceMapping, (stmt.id, 1)).transaction_id == txn.id
        outsider = LedgerRepository(session, other.id)
        assert outsider.get_account(first.id) is None
        assert outsider.get_statement(stmt.id) is None
        assert outsider.get_transaction(txn.id) is None


@pytest.mark.parametrize("amount", [0, -1, 1.5, True, MAX_SAFE_PAISE + 1])
def test_orm_rejects_invalid_money(migrated, amount):
    _, _, sessions = migrated
    with sessions.begin() as session:
        _, _, first, _, _, _ = seed(session)
        with pytest.raises(ValueError):
            transaction(first, amount_paise=amount)


def test_database_rejects_fractional_amount(migrated):
    _, _, sessions = migrated
    with sessions.begin() as session:
        _, _, first, _, _, _ = seed(session)
        txn = transaction(first)
        session.add(txn)
        session.flush()
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(text("UPDATE transactions SET amount_paise=1.5 WHERE id=:id"),
                            {"id": txn.id.hex})


@pytest.mark.parametrize("account_index", [3, 4])
def test_cross_account_and_owner_source_rejected(migrated, account_index):
    _, _, sessions = migrated
    with pytest.raises(IntegrityError), sessions.begin() as session:
        data = seed(session)
        txn = transaction(data[account_index])
        session.add(txn)
        session.flush()
        session.add(mapping(data[5], txn))


def test_duplicate_source_row_and_atomic_rollback(migrated):
    _, engine, sessions = migrated
    with pytest.raises(IntegrityError), sessions.begin() as session:
        _, _, first, _, _, stmt = seed(session)
        a, b = transaction(first), transaction(first)
        session.add_all([a, b])
        session.flush()
        session.add_all([mapping(stmt, a), mapping(stmt, b)])
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
        assert conn.execute(text("SELECT count(*) FROM owners")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM transactions")).scalar_one() == 0


def test_same_amount_same_day_not_automatically_deduplicated(migrated):
    _, engine, sessions = migrated
    with sessions.begin() as session:
        _, _, first, _, _, stmt = seed(session)
        a, b = transaction(first), transaction(first)
        session.add_all([a, b])
        session.flush()
        session.add_all([mapping(stmt, a, 1), mapping(stmt, b, 2)])
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM transactions")).scalar_one() == 2
