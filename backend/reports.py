from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .cash import ledger_rows, money_totals
from .database import get_db
from .models import Account, CashExpense, CashShift, Payment, Table, User, now
from .security import admin
from .services import account_total_cents, fail

router = APIRouter(prefix="/api", tags=["reports"])

TZ = ZoneInfo("America/Sao_Paulo")


@router.get("/reports/summary")
def report(user: User = Depends(admin), db: Session = Depends(get_db)):
    closed = db.query(Account).filter_by(status="CLOSED").order_by(Account.id).all()
    pays = db.query(Payment).all()
    from zoneinfo import ZoneInfo

    local_day = now().astimezone(ZoneInfo("America/Sao_Paulo")).date()
    today_accounts = [
        a
        for a in closed
        if a.closed_at
        and a.closed_at.replace(tzinfo=timezone.utc)
        .astimezone(ZoneInfo("America/Sao_Paulo"))
        .date()
        == local_day
    ]
    return {
        "closed_accounts": len(closed),
        "gross_sales_cents": sum(account_total_cents(a) for a in closed),
        "today_sales_cents": sum(account_total_cents(a) for a in today_accounts),
        "today_closed_accounts": len(today_accounts),
        "payments_cents": {
            m: sum(p.applied_cents for p in pays if p.method == m)
            for m in ["dinheiro", "pix", "cartao"]
        },
        "open_accounts": db.query(Account).filter_by(status="OPEN").count(),
        "history": [
            {
                "id": a.id,
                "table_number": db.get(Table, a.table_id).number,
                "closed_at": a.closed_at.isoformat() if a.closed_at else None,
                "total_cents": account_total_cents(a),
            }
            for a in closed[-100:][::-1]
        ],
    }


@router.get("/reports/finance")
def finance_report(
    start: str | None = None,
    end: str | None = None,
    user: User = Depends(admin),
    db: Session = Depends(get_db),
):
    try:
        d1 = (
            datetime.strptime(start, "%Y-%m-%d").date()
            if start
            else datetime.now(TZ).date()
        )
        d2 = datetime.strptime(end, "%Y-%m-%d").date() if end else d1
    except ValueError:
        fail("Datas inválidas. Use AAAA-MM-DD.")
    if d2 < d1 or (d2 - d1).days > 365:
        fail("Intervalo inválido: máximo de 366 dias.")

    def in_range(dt):
        if dt is None:
            return False
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return d1 <= dt.astimezone(TZ).date() <= d2

    pays = [p for p in db.query(Payment).all() if in_range(p.created_at)]
    expenses = [e for e in db.query(CashExpense).all() if in_range(e.created_at)]
    closed = [
        a for a in db.query(Account).filter_by(status="CLOSED") if in_range(a.closed_at)
    ]
    shifts = [s for s in db.query(CashShift).all() if in_range(s.opened_at)]
    summary = money_totals(pays, expenses)
    return {
        "start": str(d1),
        "end": str(d2),
        "closed_accounts": len(closed),
        "closed_sales_cents": sum(account_total_cents(a) for a in closed),
        "open_accounts": db.query(Account).filter_by(status="OPEN").count(),
        "shifts": len(shifts),
        "rows": ledger_rows(db, pays, expenses),
        **summary,
    }
