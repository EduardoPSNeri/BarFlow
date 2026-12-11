"""Migrações transacionais para o SQLite do BarFlow."""

from datetime import datetime, timezone

from sqlalchemy import inspect

from .backup import backup_database
from .database import Base, DB_PATH, engine
from . import models  # Registra os modelos também quando iniciado por scripts.

SCHEMA_VERSION = 5


def initialize_schema() -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        version = connection.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version > SCHEMA_VERSION:
            raise RuntimeError("Banco de uma versão mais recente do BarFlow.")
        if version == SCHEMA_VERSION:
            return

        inspector = inspect(connection)
        if inspector.get_table_names():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
            backup_database(DB_PATH, DB_PATH.parent / "backups" / f"pre-v{version}-{stamp}.db")

        additions = {
            "audit_events": {"request_id": "VARCHAR(100)"},
            "payments": {"table_number": "INTEGER"},
            "users": {"must_change_password": "BOOLEAN NOT NULL DEFAULT 0"},
            "cash_expenses": {
                "idempotency_key": "VARCHAR(100)",
                "kind": "VARCHAR(12) NOT NULL DEFAULT 'expense'",
                "payment_id": "INTEGER REFERENCES payments(id)",
            },
            "stock_movements": {"idempotency_key": "VARCHAR(100)", "resulting_qty": "INTEGER"},
            "products": {"category": "VARCHAR(80) NOT NULL DEFAULT 'Geral'"},
            "cash_shifts": {"difference_reason": "VARCHAR(250)"},
            "order_items": {
                "voided_by": "INTEGER REFERENCES users(id)",
                "voided_at": "DATETIME",
                "void_reason": "VARCHAR(250)",
            },
        }
        for table, fields in additions.items():
            if inspector.has_table(table):
                columns = {column["name"] for column in inspector.get_columns(table)}
                for column, definition in fields.items():
                    if column not in columns:
                        connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

        Base.metadata.create_all(connection)
        connection.exec_driver_sql("""
            UPDATE payments
               SET table_number = (
                   SELECT tables.number FROM accounts
                   JOIN tables ON tables.id = accounts.table_id
                   WHERE accounts.id = payments.account_id
               )
             WHERE table_number IS NULL
        """)
        for statement in (
            "CREATE INDEX IF NOT EXISTS ix_accounts_closed_at ON accounts (status, closed_at)",
            "CREATE INDEX IF NOT EXISTS ix_payments_created_at ON payments (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_cash_expenses_created_at ON cash_expenses (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_cash_shifts_opened_at ON cash_shifts (opened_at)",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_open_cash_shift ON cash_shifts (status) WHERE status = 'OPEN'",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_audit_request ON audit_events (request_id)",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_stock_request ON stock_movements (idempotency_key)",
            "CREATE INDEX IF NOT EXISTS ix_order_items_product ON order_items (product_id)",
            "CREATE INDEX IF NOT EXISTS ix_cash_expenses_payment_id ON cash_expenses (payment_id)",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_expense_request ON cash_expenses (idempotency_key)",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_open_account_per_table ON accounts (table_id) WHERE status = 'OPEN'",
        ):
            connection.exec_driver_sql(statement)
        connection.exec_driver_sql(f"PRAGMA user_version={SCHEMA_VERSION}")
