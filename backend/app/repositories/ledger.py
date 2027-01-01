"""Owner-scoped reads. Caller must supply a trusted owner scope."""
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Account, Statement, Transaction


class LedgerRepository:
    def __init__(self, session: Session, owner_id: UUID):
        self.session = session
        self.owner_id = owner_id

    def get_account(self, account_id: UUID) -> Account | None:
        return self.session.scalar(select(Account).where(
            Account.owner_id == self.owner_id, Account.id == account_id))

    def get_statement(self, statement_id: UUID) -> Statement | None:
        return self.session.scalar(select(Statement).where(
            Statement.owner_id == self.owner_id, Statement.id == statement_id))

    def get_transaction(self, transaction_id: UUID) -> Transaction | None:
        return self.session.scalar(select(Transaction).where(
            Transaction.owner_id == self.owner_id, Transaction.id == transaction_id))
