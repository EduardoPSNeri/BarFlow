import csv
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from .cash import PAYMENT_METHODS, ledger_rows, money_totals
from .database import get_db
from .models import (
    Account,
    CashExpense,
    CashShift,
    OrderItem,
    Payment,
    Table,
    User,
    now,
)
from .permissions import Permission
from .security import require
from .services import fail

router = APIRouter(prefix="/api", tags=["reports"])
TZ = ZoneInfo("America/Sao_Paulo")


def report_dates(start: str | None, end: str | None) -> tuple[date, date]:
    try:
        first = (
            datetime.strptime(start, "%Y-%m-%d").date()
            if start
            else now().astimezone(TZ).date()
        )
        last = datetime.strptime(end, "%Y-%m-%d").date() if end else first
    except ValueError:
        fail("Datas inválidas. Use AAAA-MM-DD.")
    if not first <= last < date.max or (last - first).days > 365:
        fail("Intervalo inválido: máximo de 366 dias.")
    return first, last


def utc_bounds(first: date, last: date) -> tuple[datetime, datetime]:
    # O SQLite armazena timestamps UTC sem o deslocamento.
    return tuple(
        datetime.combine(day, time.min, TZ)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
        for day in (first, last + timedelta(days=1))
    )


def within_period(column, bounds: tuple[datetime, datetime]):
    start, end = bounds
    return (column >= start, column < end)


def sales_totals(db: Session, *conditions) -> tuple[int, int]:
    count, total = db.execute(
        select(
            func.count(func.distinct(Account.id)),
            func.coalesce(func.sum(OrderItem.unit_price_cents * OrderItem.qty), 0),
        )
        .outerjoin(OrderItem, and_(OrderItem.account_id == Account.id, OrderItem.voided_at.is_(None)))
        .where(Account.status == "CLOSED", *conditions)
    ).one()
    return count, total


def open_account_count(db: Session) -> int:
    return db.scalar(select(func.count(Account.id)).where(Account.status == "OPEN"))


@router.get("/reports/summary")
def report(user: User = Depends(require(Permission.REPORTS)), db: Session = Depends(get_db)):
    total_count, gross_sales = sales_totals(db)
    today = now().astimezone(TZ).date()
    today_count, today_sales = sales_totals(
        db, *within_period(Account.closed_at, utc_bounds(today, today))
    )
    receipts = dict(
        db.execute(
            select(Payment.method, func.sum(Payment.applied_cents)).group_by(
                Payment.method
            )
        ).all()
    )
    recent = (
        select(Account.id, Account.closed_at, Account.table_id)
        .where(Account.status == "CLOSED")
        .order_by(Account.id.desc())
        .limit(100)
        .subquery()
    )
    history = db.execute(
        select(
            recent.c.id,
            recent.c.closed_at,
            Table.number,
            func.coalesce(func.sum(OrderItem.unit_price_cents * OrderItem.qty), 0),
        )
        .join(Table, Table.id == recent.c.table_id)
        .outerjoin(OrderItem, and_(OrderItem.account_id == recent.c.id, OrderItem.voided_at.is_(None)))
        .group_by(recent.c.id, recent.c.closed_at, Table.number)
        .order_by(recent.c.id.desc())
    )
    return {
        "closed_accounts": total_count,
        "gross_sales_cents": gross_sales,
        "today_sales_cents": today_sales,
        "today_closed_accounts": today_count,
        "payments_cents": {
            method: receipts.get(method, 0) for method in PAYMENT_METHODS
        },
        "open_accounts": open_account_count(db),
        "history": [
            {
                "id": account_id,
                "table_number": number,
                "closed_at": closed_at.isoformat() if closed_at else None,
                "total_cents": total,
            }
            for account_id, closed_at, number, total in history
        ],
    }


def period_movements(db: Session, bounds: tuple[datetime, datetime]):
    payments = db.scalars(
        select(Payment).where(*within_period(Payment.created_at, bounds))
    ).all()
    expenses = db.scalars(
        select(CashExpense).where(*within_period(CashExpense.created_at, bounds))
    ).all()
    return payments, expenses


def daily_metrics(db: Session, day: date, bounds: tuple[datetime, datetime]) -> dict:
    closed, sales = sales_totals(db, *within_period(Account.closed_at, bounds))
    payments, expenses = period_movements(db, bounds)
    totals = money_totals(payments, expenses)
    return {
        "date": day.isoformat(),
        "sales_cents": sales,
        "closed_accounts": closed,
        "receipts_cents": totals["total_receipts_cents"],
        "expenses_cents": totals["total_expenses_cents"],
        "average_ticket_cents": (sales + closed // 2) // closed if closed else 0,
    }


@router.get("/reports/daily")
def daily_report(
    requested_day: Annotated[str | None, Query(alias="date")] = None,
    user: User = Depends(require(Permission.REPORTS)),
    db: Session = Depends(get_db),
):
    local_now = now().astimezone(TZ)
    day, _ = report_dates(requested_day or local_now.date().isoformat(), None)
    if not date.min + timedelta(days=6) <= day <= local_now.date():
        fail("Selecione uma data de referência válida até hoje.")
    previous = day - timedelta(days=1)
    current_bounds = utc_bounds(day, day)
    previous_bounds = utc_bounds(previous, previous)
    same_hour = day == local_now.date()
    if same_hour:
        previous_cutoff = datetime.combine(previous, local_now.time(), TZ)
        current_bounds = (current_bounds[0], local_now.astimezone(timezone.utc).replace(tzinfo=None))
        previous_bounds = (previous_bounds[0], previous_cutoff.astimezone(timezone.utc).replace(tzinfo=None))

    current = daily_metrics(db, day, current_bounds)
    history = []
    for offset in range(6, 0, -1):
        historical_day = day - timedelta(days=offset)
        count, sales = sales_totals(db, *within_period(Account.closed_at, utc_bounds(historical_day, historical_day)))
        history.append({"date": historical_day.isoformat(), "sales_cents": sales, "closed_accounts": count})
    history.append({key: current[key] for key in ("date", "sales_cents", "closed_accounts")})
    return {
        "current": current,
        "previous": daily_metrics(db, previous, previous_bounds),
        "cutoff_local": local_now.strftime("%H:%M") if same_hour else None,
        "sales_history": history,
    }


@router.get("/reports/finance")
def finance_report(
    start: str | None = None,
    end: str | None = None,
    user: User = Depends(require(Permission.REPORTS)),
    db: Session = Depends(get_db),
):
    first, last = report_dates(start, end)
    bounds = utc_bounds(first, last)
    payments, expenses = period_movements(db, bounds)
    account_count, sales = sales_totals(db, *within_period(Account.closed_at, bounds))
    shifts = db.scalar(
        select(func.count(CashShift.id)).where(
            *within_period(CashShift.opened_at, bounds)
        )
    )
    leaders = db.execute(
        select(OrderItem.product_name, func.sum(OrderItem.qty).label("quantity"))
        .join(Account, Account.id == OrderItem.account_id)
        .where(Account.status == "CLOSED", OrderItem.voided_at.is_(None),
               *within_period(Account.closed_at, bounds))
        .group_by(OrderItem.product_name)
        .order_by(func.sum(OrderItem.qty).desc(), OrderItem.product_name)
        .limit(8)
    ).all()
    return {
        "top_products": [{"name": name, "qty": qty} for name, qty in leaders],
        "average_ticket_cents": (sales + account_count // 2) // account_count if account_count else 0,
        "start": str(first),
        "end": str(last),
        "closed_accounts": account_count,
        "closed_sales_cents": sales,
        "open_accounts": open_account_count(db),
        "shifts": shifts,
        "rows": ledger_rows(db, payments, expenses),
        **money_totals(payments, expenses),
    }


def spreadsheet_text(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(
        ("\t", "\r", "\n")
    ):
        return "'" + value
    return value


@router.get("/reports/finance/csv")
def export_finance(
    start: str | None = None,
    end: str | None = None,
    user: User = Depends(require(Permission.REPORTS)),
    db: Session = Depends(get_db),
):
    first, last = report_dates(start, end)
    payments, expenses = period_movements(db, utc_bounds(first, last))
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(
        (
            "Data e hora (Brasília)",
            "Tipo",
            "Descrição",
            "Categoria",
            "Forma",
            "Valor (R$)",
        )
    )
    for row in ledger_rows(db, payments, expenses):
        local_time = (
            datetime.fromisoformat(row["created_at"])
            .replace(tzinfo=timezone.utc)
            .astimezone(TZ)
        )
        outgoing = row["kind"] == "saida"
        reais, cents = divmod(row["amount_cents"], 100)
        writer.writerow(
            (
                local_time.strftime("%d/%m/%Y %H:%M:%S"),
                "Saída" if outgoing else "Entrada",
                spreadsheet_text(row["description"]),
                spreadsheet_text(row["category"]),
                {"dinheiro": "Dinheiro", "pix": "Pix", "cartao": "Cartão", "credito": "Crédito", "debito": "Débito"}[
                    row["method"]
                ],
                f"{'-' if outgoing else ''}{reais},{cents:02d}",
            )
        )
    return Response(
        content=output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="barflow-caixa-{first}-{last}.csv"'
        },
    )
