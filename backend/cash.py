from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import Account, CashExpense, CashShift, Payment, Table, User, now
from .schemas import CashAdjustmentIn, ExpenseIn, RefundIn, ShiftCloseIn, ShiftOpenIn
from .permissions import Permission
from .security import require
from .services import current_shift, fail, refunded_cents

router = APIRouter(prefix="/api", tags=["cash"])
PAYMENT_METHODS = ("dinheiro", "pix", "cartao", "credito", "debito")


def money_totals(pays, expenses, start=0):
    receipts = {
        k: sum(p.applied_cents for p in pays if p.method == k) for k in PAYMENT_METHODS
    }
    spent = {k: 0 for k in PAYMENT_METHODS}
    refunds = {k: 0 for k in PAYMENT_METHODS}
    supply = withdrawal = 0
    for event in expenses:
        if event.kind == "refund":
            refunds[event.method] += event.amount_cents
        elif event.kind == "supply":
            supply += event.amount_cents
        elif event.kind == "withdrawal":
            withdrawal += event.amount_cents
        else:
            spent[event.method] += event.amount_cents
    net = {k: receipts[k] - refunds[k] - spent[k] for k in receipts}
    return {
        "receipts_cents": receipts,
        "expenses_cents": spent,
        "refunds_cents": refunds,
        "net_cents": net,
        "total_receipts_cents": sum(receipts.values()),
        "total_expenses_cents": sum(spent.values()),
        "total_refunds_cents": sum(refunds.values()),
        "supplies_cents": supply,
        "withdrawals_cents": withdrawal,
        "net_operations_cents": sum(net.values()),
        "expected_cash_cents": start + net["dinheiro"] + supply - withdrawal,
    }



def ledger_rows(db, pays, expenses):
    rows = []
    table_numbers = {}
    unknown_origin = {payment.account_id for payment in pays if payment.table_number is None}
    if unknown_origin:
        table_numbers = dict(
            db.execute(
                select(Account.id, Table.number)
                .join(Table, Table.id == Account.table_id)
                .where(Account.id.in_(unknown_origin))
            ).all()
        )
    for p in pays:
        table_number = p.table_number or table_numbers.get(p.account_id, "?")
        rows.append(
            {
                "id": "P" + str(p.id),
                "kind": "entrada",
                "description": f"Pagamento comanda #{p.account_id} / Mesa {table_number}",
                "category": "Venda",
                "operator_id": p.created_by,
                "method": p.method,
                "amount_cents": p.applied_cents,
                "created_at": p.created_at.isoformat(),
            }
        )
    for e in expenses:
        rows.append(
            {
                "id": "E" + str(e.id),
                "kind": "entrada" if e.kind == "supply" else "saida",
                "event": e.kind,
                "payment_id": e.payment_id,
                "operator_id": e.created_by,
                "description": e.description,
                "category": e.category,
                "method": e.method,
                "amount_cents": e.amount_cents,
                "created_at": e.created_at.isoformat(),
            }
        )
    return sorted(rows, key=lambda r: (r["created_at"], r["id"]), reverse=True)


@router.get("/cash/status")
def cash_status(user: User = Depends(require(Permission.CASH_STATUS)), db: Session = Depends(get_db)):
    return {"open": current_shift(db) is not None}


@router.get("/cash/current")
def cash_current(user: User = Depends(require(Permission.CASH)), db: Session = Depends(get_db)):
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
    body: ShiftOpenIn, user: User = Depends(require(Permission.CASH)), db: Session = Depends(get_db)
):
    if current_shift(db):
        fail("Já existe caixa aberto.")
    s = CashShift(opened_by=user.id, starting_cash_cents=body.starting_cash_cents)
    db.add(s)
    db.commit()
    return {"id": s.id, "status": "OPEN"}


@router.post("/cash/close")
def cash_close(
    body: ShiftCloseIn, user: User = Depends(require(Permission.CASH_CONTROL)), db: Session = Depends(get_db)
):
    s = current_shift(db)
    if not s:
        fail("Nenhum caixa aberto.")
    if body.shift_id is not None and s.id != body.shift_id:
        fail("O turno de caixa mudou. Atualize a página antes de fechar.", 409)
    pays = db.query(Payment).filter_by(cash_shift_id=s.id).all()
    expenses = db.query(CashExpense).filter_by(cash_shift_id=s.id).all()
    expected = money_totals(pays, expenses, s.starting_cash_cents)[
        "expected_cash_cents"
    ]
    if body.counted_cash_cents != expected and body.difference_reason is None:
        fail("Informe o motivo da divergência de caixa.")
    s.difference_reason = body.difference_reason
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


def event_response(event):
    return {"id": event.id, "amount_cents": event.amount_cents}


def cash_event_replay(db, request_id, kind, description, category, method, amount, payment_id=None):
    if request_id is None:
        return None
    event = db.query(CashExpense).filter_by(idempotency_key=request_id).first()
    if event is not None:
        original = (event.kind, event.description, event.category, event.method, event.amount_cents, event.payment_id)
        if original != (kind, description, category, method, amount, payment_id):
            fail("Identificador reutilizado com dados diferentes.", 409)
    return event


def require_shift(db):
    shift = current_shift(db)
    if shift is None:
        fail("Abra o caixa para registrar a movimentação.")
    return shift


def verify_physical_cash(db, shift, method, amount):
    if method == "dinheiro":
        pays = db.query(Payment).filter_by(cash_shift_id=shift.id).all()
        expenses = db.query(CashExpense).filter_by(cash_shift_id=shift.id).all()
        expected = money_totals(pays, expenses, shift.starting_cash_cents)["expected_cash_cents"]
        if amount > expected:
            fail("Dinheiro insuficiente no caixa para esta saída.")


@router.post("/cash/adjustments", status_code=201)
def adjustment(
    body: CashAdjustmentIn, user: User = Depends(require(Permission.CASH_CONTROL)), db: Session = Depends(get_db)
):
    category = "Suprimento" if body.kind == "supply" else "Sangria"
    existing = cash_event_replay(db, body.request_id, body.kind, body.reason, category, "dinheiro", body.amount_cents)
    if existing is not None:
        return event_response(existing)
    shift = require_shift(db)
    if body.kind == "withdrawal":
        verify_physical_cash(db, shift, "dinheiro", body.amount_cents)
    event = CashExpense(
        cash_shift_id=shift.id, kind=body.kind, description=body.reason,
        category=category, method="dinheiro", amount_cents=body.amount_cents,
        created_by=user.id, idempotency_key=body.request_id,
    )
    db.add(event)
    db.commit()
    return event_response(event)


@router.post("/payments/{payment_id}/refunds", status_code=201)
def refund(
    payment_id: int, body: RefundIn, user: User = Depends(require(Permission.CASH_CONTROL)), db: Session = Depends(get_db)
):
    payment = db.get(Payment, payment_id)
    if payment is None:
        fail("Pagamento não encontrado.", 404)
    category = "Estorno"
    existing = cash_event_replay(
        db, body.request_id, "refund", body.reason, category, payment.method, body.amount_cents, payment.id
    )
    if existing is not None:
        return event_response(existing)
    if payment.account.status != "OPEN":
        fail("Estornos são permitidos somente para comandas abertas.")
    if body.amount_cents > payment.applied_cents - refunded_cents(payment):
        fail("O estorno excede o valor líquido disponível do pagamento.")
    shift = require_shift(db)
    verify_physical_cash(db, shift, payment.method, body.amount_cents)
    event = CashExpense(
        cash_shift_id=shift.id, kind="refund", description=body.reason,
        category=category, method=payment.method, amount_cents=body.amount_cents,
        created_by=user.id, idempotency_key=body.request_id, payment_id=payment.id,
    )
    db.add(event)
    db.commit()
    return event_response(event)


@router.get("/cash/shifts")
def shift_history(user: User = Depends(require(Permission.CASH_CONTROL)), db: Session = Depends(get_db)):
    shifts = db.query(CashShift).order_by(CashShift.id.desc()).limit(50).all()
    return [
        {
            "id": s.id,
            "status": s.status,
            "opened_at": s.opened_at,
            "closed_at": s.closed_at,
            "opened_by": s.opened_by,
            "closed_by": s.closed_by,
            "starting_cash_cents": s.starting_cash_cents,
            "closing_cash_cents": s.closing_cash_cents,
            "difference_reason": s.difference_reason,
        }
        for s in shifts
    ]


@router.post("/cash/expenses", status_code=201)
def create_expense(
    body: ExpenseIn, user: User = Depends(require(Permission.CASH)), db: Session = Depends(get_db)
):
    existing = cash_event_replay(
        db, body.request_id, "expense", body.description, body.category, body.method, body.amount_cents
    )
    if existing is not None:
        return event_response(existing)
    shift = require_shift(db)
    verify_physical_cash(db, shift, body.method, body.amount_cents)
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
    return event_response(item)


@router.get("/cash/ledger")
def cash_ledger(user: User = Depends(require(Permission.CASH)), db: Session = Depends(get_db)):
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
