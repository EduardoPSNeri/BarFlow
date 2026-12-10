from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Account, CashExpense, CashShift, Payment, Table, User, now
from .schemas import ExpenseIn, ShiftCloseIn, ShiftOpenIn
from .security import admin, auth
from .services import current_shift, fail

router = APIRouter(prefix="/api", tags=["cash"])
PAYMENT_METHODS = ("dinheiro", "pix", "cartao")


def money_totals(pays, expenses, start=0):
    receipts = {
        k: sum(p.applied_cents for p in pays if p.method == k) for k in PAYMENT_METHODS
    }
    spent = {
        k: sum(e.amount_cents for e in expenses if e.method == k)
        for k in PAYMENT_METHODS
    }
    return {
        "receipts_cents": receipts,
        "expenses_cents": spent,
        "net_cents": {k: receipts[k] - spent[k] for k in receipts},
        "total_receipts_cents": sum(receipts.values()),
        "total_expenses_cents": sum(spent.values()),
        "net_operations_cents": sum(receipts.values()) - sum(spent.values()),
        "expected_cash_cents": start + receipts["dinheiro"] - spent["dinheiro"],
    }


def ledger_rows(db, pays, expenses):
    rows = []
    table_numbers = {}
    if pays:
        table_numbers = dict(
            db.execute(
                select(Account.id, Table.number)
                .join(Table, Table.id == Account.table_id)
                .where(Account.id.in_({payment.account_id for payment in pays}))
            ).all()
        )
    for p in pays:
        table_number = table_numbers.get(p.account_id, "?")
        rows.append(
            {
                "id": "P" + str(p.id),
                "kind": "entrada",
                "description": f"Pagamento comanda #{p.account_id} / Mesa {table_number}",
                "category": "Venda",
                "method": p.method,
                "amount_cents": p.applied_cents,
                "created_at": p.created_at.isoformat(),
            }
        )
    for e in expenses:
        rows.append(
            {
                "id": "E" + str(e.id),
                "kind": "saida",
                "description": e.description,
                "category": e.category,
                "method": e.method,
                "amount_cents": e.amount_cents,
                "created_at": e.created_at.isoformat(),
            }
        )
    return sorted(rows, key=lambda r: (r["created_at"], r["id"]), reverse=True)


@router.get("/cash/current")
def cash_current(user: User = Depends(auth), db: Session = Depends(get_db)):
    s = current_shift(db)
    if not s:
        return {"open": False}
    pays = db.query(Payment).filter_by(cash_shift_id=s.id).all()
    expenses = db.query(CashExpense).filter_by(cash_shift_id=s.id).all()
    totals = money_totals(pays, expenses, s.starting_cash_cents)
    return {
        "open": True,
        "id": s.id,
        "starting_cash_cents": s.starting_cash_cents,
        "totals": totals["receipts_cents"],
        "opened_at": s.opened_at.isoformat(),
        **totals,
    }


@router.post("/cash/open")
def cash_open(
    body: ShiftOpenIn, user: User = Depends(auth), db: Session = Depends(get_db)
):
    if current_shift(db):
        fail("Já existe caixa aberto.")
    s = CashShift(opened_by=user.id, starting_cash_cents=body.starting_cash_cents)
    db.add(s)
    db.commit()
    return {"id": s.id, "status": "OPEN"}


@router.post("/cash/close")
def cash_close(
    body: ShiftCloseIn, user: User = Depends(admin), db: Session = Depends(get_db)
):
    s = current_shift(db)
    if not s:
        fail("Nenhum caixa aberto.")
    pays = db.query(Payment).filter_by(cash_shift_id=s.id).all()
    expenses = db.query(CashExpense).filter_by(cash_shift_id=s.id).all()
    expected = money_totals(pays, expenses, s.starting_cash_cents)[
        "expected_cash_cents"
    ]
    s.status = "CLOSED"
    s.closed_at = now()
    s.closed_by = user.id
    s.closing_cash_cents = body.counted_cash_cents
    db.commit()
    return {
        "expected_cents": expected,
        "counted_cents": body.counted_cash_cents,
        "difference_cents": body.counted_cash_cents - expected,
    }


@router.post("/cash/expenses", status_code=201)
def create_expense(
    body: ExpenseIn, user: User = Depends(auth), db: Session = Depends(get_db)
):
    if body.request_id is not None:
        existing = db.query(CashExpense).filter_by(idempotency_key=body.request_id).first()
        if existing:
            original = (existing.description, existing.category, existing.method, existing.amount_cents)
            submitted = (body.description, body.category, body.method, body.amount_cents)
            if original != submitted:
                fail("Identificador reutilizado com dados diferentes.", 409)
            return {"id": existing.id, "amount_cents": existing.amount_cents}

    shift = current_shift(db)
    if shift is None:
        fail("Abra o caixa para registrar uma saída.")
    if body.method == "dinheiro":
        pays = db.query(Payment).filter_by(cash_shift_id=shift.id).all()
        expenses = db.query(CashExpense).filter_by(cash_shift_id=shift.id).all()
        expected = money_totals(pays, expenses, shift.starting_cash_cents)[
            "expected_cash_cents"
        ]
        if body.amount_cents > expected:
            fail("Dinheiro insuficiente no caixa para esta saída.")
    item = CashExpense(
        cash_shift_id=shift.id,
        description=body.description.strip(),
        category=body.category.strip(),
        method=body.method,
        amount_cents=body.amount_cents,
        created_by=user.id,
        idempotency_key=body.request_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "amount_cents": item.amount_cents}


@router.get("/cash/ledger")
def cash_ledger(user: User = Depends(auth), db: Session = Depends(get_db)):
    shift = current_shift(db)
    if not shift:
        return {"open": False, "rows": []}
    pays = db.query(Payment).filter_by(cash_shift_id=shift.id).all()
    expenses = db.query(CashExpense).filter_by(cash_shift_id=shift.id).all()
    return {
        "open": True,
        "shift_id": shift.id,
        "rows": ledger_rows(db, pays, expenses),
        **money_totals(pays, expenses, shift.starting_cash_cents),
    }
