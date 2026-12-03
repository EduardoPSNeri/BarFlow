"""Inicialização compartilhada pela aplicação e pelo instalador Windows."""

from sqlalchemy import inspect, text

from .database import Base, engine


def initialize_schema() -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        # Bancos instalados antes da troca obrigatória preservam seus usuários.
        inspector = inspect(connection)
        if inspector.has_table("users"):
            columns = {column["name"] for column in inspector.get_columns("users")}
            if "must_change_password" not in columns:
                connection.execute(
                    text(
                        "ALTER TABLE users ADD COLUMN must_change_password "
                        "BOOLEAN NOT NULL DEFAULT 0"
                    )
                )
        Base.metadata.create_all(connection)
        # create_all não adiciona índices às tabelas que já existem.
        for statement in (
            "CREATE INDEX IF NOT EXISTS ix_accounts_closed_at ON accounts (status, closed_at)",
            "CREATE INDEX IF NOT EXISTS ix_payments_created_at ON payments (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_cash_expenses_created_at ON cash_expenses (created_at)",
            "CREATE INDEX IF NOT EXISTS ix_cash_shifts_opened_at ON cash_shifts (opened_at)",
        ):
            connection.exec_driver_sql(statement)
