"""Initial ledger persistence schema."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_ledger"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('owners',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('accounts',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('bank', sa.String(length=10), nullable=False),
    sa.Column('label', sa.String(length=100), nullable=False),
    sa.Column('masked_account_number', sa.String(length=32), nullable=True),
    sa.CheckConstraint("bank IN ('HDFC', 'SBI', 'PNB', 'CANARA')", name='ck_account_bank'),
    sa.CheckConstraint('length(trim(label)) > 0', name='ck_account_label'),
    sa.ForeignKeyConstraint(['owner_id'], ['owners.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_id', 'id', 'bank', name='uq_account_owner_bank'),
    sa.UniqueConstraint('owner_id', 'id', name='uq_account_owner_id')
    )
    op.create_table('statements',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('bank', sa.String(length=10), nullable=False),
    sa.Column('format', sa.String(length=4), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('currency', sa.String(length=3), server_default='INR', nullable=False),
    sa.Column('period_start', sa.Date(), nullable=True),
    sa.Column('period_end', sa.Date(), nullable=True),
    sa.Column('opening_balance_paise', sa.BigInteger(), nullable=True),
    sa.Column('closing_balance_paise', sa.BigInteger(), nullable=True),
    sa.Column('parser_version', sa.String(length=100), nullable=True),
    sa.Column('status', sa.String(length=16), server_default='queued', nullable=False),
    sa.Column('reconciliation_status', sa.String(length=12), server_default='pending', nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.CheckConstraint("(closing_balance_paise IS NULL OR (typeof(closing_balance_paise) = 'integer' AND closing_balance_paise BETWEEN -9007199254740991 AND 9007199254740991))", name='ck_statement_closing_balance'),
    sa.CheckConstraint("(opening_balance_paise IS NULL OR (typeof(opening_balance_paise) = 'integer' AND opening_balance_paise BETWEEN -9007199254740991 AND 9007199254740991))", name='ck_statement_opening_balance'),
    sa.CheckConstraint("currency = 'INR'", name='ck_statement_currency'),
    sa.CheckConstraint("format IN ('pdf', 'csv', 'xlsx')", name='ck_statement_format'),
    sa.CheckConstraint("length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'", name='ck_statement_hash'),
    sa.CheckConstraint("reconciliation_status IN ('pending', 'pass', 'fail', 'unavailable')", name='ck_statement_reconciliation'),
    sa.CheckConstraint("revision >= 1 AND typeof(revision) = 'integer'", name='ck_statement_revision'),
    sa.CheckConstraint("status IN ('queued', 'processing', 'needs_review', 'ready', 'committed', 'failed')", name='ck_statement_status'),
    sa.CheckConstraint('period_start IS NULL OR period_end IS NULL OR period_start <= period_end', name='ck_statement_period'),
    sa.ForeignKeyConstraint(['owner_id', 'account_id', 'bank'], ['accounts.owner_id', 'accounts.id', 'accounts.bank'], name='fk_statement_account'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_id', 'account_id', 'id', name='uq_statement_scope')
    )
    op.create_index('ix_statement_account_hash', 'statements', ['owner_id', 'account_id', 'sha256'], unique=False)
    op.create_table('transactions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('transaction_date', sa.Date(), nullable=False),
    sa.Column('value_date', sa.Date(), nullable=True),
    sa.Column('raw_description', sa.Text(), nullable=False),
    sa.Column('reference_number', sa.Text(), nullable=True),
    sa.Column('direction', sa.String(length=6), nullable=False),
    sa.Column('amount_paise', sa.BigInteger(), nullable=False),
    sa.Column('balance_paise', sa.BigInteger(), nullable=True),
    sa.Column('transaction_type', sa.String(length=20), server_default='unknown', nullable=False),
    sa.Column('review_status', sa.String(length=8), server_default='pending', nullable=False),
    sa.Column('revision', sa.Integer(), server_default='1', nullable=False),
    sa.CheckConstraint("(amount_paise IS NULL OR (typeof(amount_paise) = 'integer' AND amount_paise BETWEEN 1 AND 9007199254740991))", name='ck_transaction_amount'),
    sa.CheckConstraint("(balance_paise IS NULL OR (typeof(balance_paise) = 'integer' AND balance_paise BETWEEN -9007199254740991 AND 9007199254740991))", name='ck_transaction_balance'),
    sa.CheckConstraint("direction IN ('debit', 'credit')", name='ck_transaction_direction'),
    sa.CheckConstraint("review_status IN ('pending', 'reviewed')", name='ck_transaction_review'),
    sa.CheckConstraint("revision >= 1 AND typeof(revision) = 'integer'", name='ck_transaction_revision'),
    sa.CheckConstraint("transaction_type IN ('income', 'expense', 'internal_transfer', 'investment', 'refund', 'loan_disbursement', 'loan_principal', 'withdrawal', 'card_settlement', 'unknown')", name='ck_transaction_type'),
    sa.CheckConstraint('length(trim(raw_description)) > 0', name='ck_transaction_description'),
    sa.ForeignKeyConstraint(['owner_id', 'account_id'], ['accounts.owner_id', 'accounts.id'], name='fk_transaction_account'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('owner_id', 'account_id', 'id', name='uq_transaction_scope')
    )
    op.create_index('ix_transaction_account_date', 'transactions', ['owner_id', 'account_id', 'transaction_date'], unique=False)
    op.create_table('source_mappings',
    sa.Column('statement_id', sa.Uuid(), nullable=False),
    sa.Column('row_number', sa.Integer(), nullable=False),
    sa.Column('owner_id', sa.Uuid(), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('transaction_id', sa.Uuid(), nullable=False),
    sa.Column('page_number', sa.Integer(), nullable=True),
    sa.CheckConstraint("page_number IS NULL OR (page_number >= 1 AND typeof(page_number) = 'integer')", name='ck_source_page'),
    sa.CheckConstraint("row_number >= 1 AND typeof(row_number) = 'integer'", name='ck_source_row'),
    sa.ForeignKeyConstraint(['owner_id', 'account_id', 'statement_id'], ['statements.owner_id', 'statements.account_id', 'statements.id'], name='fk_source_statement'),
    sa.ForeignKeyConstraint(['owner_id', 'account_id', 'transaction_id'], ['transactions.owner_id', 'transactions.account_id', 'transactions.id'], name='fk_source_transaction'),
    sa.PrimaryKeyConstraint('statement_id', 'row_number')
    )
    op.create_index('ix_source_transaction', 'source_mappings', ['owner_id', 'account_id', 'transaction_id'], unique=False)

def downgrade():
    op.drop_index('ix_source_transaction', table_name='source_mappings')
    op.drop_table('source_mappings')
    op.drop_index('ix_transaction_account_date', table_name='transactions')
    op.drop_table('transactions')
    op.drop_index('ix_statement_account_hash', table_name='statements')
    op.drop_table('statements')
    op.drop_table('accounts')
    op.drop_table('owners')
