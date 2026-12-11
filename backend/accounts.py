from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from .database import get_db
from .models import Account, OrderItem, Payment, Table, User, now
from .schemas import CancelIn, ItemIn, PayIn, TableIn, TransferIn
from .permissions import Permission
from .security import require
from .services import (
    account_total_cents,
    active_account,
    add_item,
    close_account,
    fail,
    open_account,
    pay,
    paid_cents,
    require_account,
    serialize_account,
    transfer_account,
)

router = APIRouter(prefix="/api", tags=["accounts"])
ExpectedAccount = Annotated[int | None, Query(gt=0)]


@router.get("/tables")
def tables(
    open_only: bool = False,
    user: User = Depends(require(Permission.TABLES)),
    db: Session = Depends(get_db),
):
    query = (
        select(Table, Account)
        .outerjoin(
            Account, and_(Account.table_id == Table.id, Account.status == "OPEN")
        )
        .options(selectinload(Account.items), selectinload(Account.payments).selectinload(Payment.refunds))
        .order_by(Table.number)
    )
    if open_only:
        query = query.where(Account.id.is_not(None))
    return [
        {
            "number": table.number,
            "active": table.active,
            "account": serialize_account(account, table.number) if account else None,
        }
        for table, account in db.execute(query)
    ]


@router.post("/tables/open")
def register_and_open_table(
    body: TableIn,
    user: User = Depends(require(Permission.SERVICE)),
    db: Session = Depends(get_db),
):
    account = open_account(db, body.number, user.id, register_table=True)
    return serialize_account(account, body.number)


@router.post("/tables/{number}/open")
def open_table(number: int, user: User = Depends(require(Permission.SERVICE)), db: Session = Depends(get_db)):
    return serialize_account(open_account(db, number, user.id), number)


@router.get("/tables/{number}/account")
def account(number: int, user: User = Depends(require(Permission.TABLES)), db: Session = Depends(get_db)):
    return serialize_account(require_account(db, number), number)


@router.post("/tables/{number}/items")
def item(
    number: int,
    body: ItemIn,
    user: User = Depends(require(Permission.SERVICE)),
    db: Session = Depends(get_db),
    account_id: ExpectedAccount = None,
):
    i = add_item(db, number, body, user.id, account_id)
    return {"id": i.id, "qty": i.qty, "name": i.product_name}


@router.post("/tables/{number}/payments")
def payment(
    number: int,
    body: PayIn,
    user: User = Depends(require(Permission.PAYMENT)),
    db: Session = Depends(get_db),
    account_id: ExpectedAccount = None,
):
    p = pay(db, number, body, user.id, account_id)
    return {
        "id": p.id,
        "applied_cents": p.applied_cents,
        "change_cents": p.change_cents,
    }


@router.post("/tables/{number}/transfer")
def transfer(
    number: int,
    body: TransferIn,
    account_id: Annotated[int, Query(gt=0)],
    user: User = Depends(require(Permission.SERVICE)),
    db: Session = Depends(get_db),
):
    return transfer_account(db, number, account_id, body, user.id)


@router.post("/tables/{number}/close")
def close(
    number: int,
    user: User = Depends(require(Permission.PAYMENT)),
    db: Session = Depends(get_db),
    account_id: ExpectedAccount = None,
):
    a = close_account(db, number, user.id, account_id)
    return {"id": a.id, "status": a.status, "table_number": number}


@router.post("/tables/{number}/items/{item_id}/void")
def void_item(
    number: int,
    item_id: int,
    body: CancelIn,
    user: User = Depends(require(Permission.SERVICE_ADMIN)),
    db: Session = Depends(get_db),
    account_id: ExpectedAccount = None,
):
    account = require_account(db, number, account_id)
    item = db.get(OrderItem, item_id)
    if not item or item.account_id != account.id:
        fail("Item não encontrado nesta comanda.", 404)
    if item.voided_at is not None:
        return {"id": item.id, "voided": True}
    remaining = account_total_cents(account) - item.unit_price_cents * item.qty
    if remaining < paid_cents(account):
        fail("Estorne o valor excedente antes de cancelar o item.")
    item.voided_at = now()
    item.voided_by = user.id
    item.void_reason = body.reason
    db.commit()
    return {"id": item.id, "voided": True}


@router.post("/tables/{number}/cancel")
def cancel(
    number: int,
    body: CancelIn,
    user: User = Depends(require(Permission.SERVICE_ADMIN)),
    db: Session = Depends(get_db),
    account_id: ExpectedAccount = None,
):
    a = require_account(db, number, account_id)
    if any(i.voided_at is None for i in a.items) or paid_cents(a):
        fail("Cancele os itens ativos e estorne os pagamentos antes de cancelar a comanda.")
    a.status = "CANCELLED"
    a.cancel_reason = body.reason
    a.closed_at = now()
    a.closed_by = user.id
    db.commit()
    return {"id": a.id, "status": a.status}


@router.post("/tables", status_code=201)
def create_table(
    body: TableIn, user: User = Depends(require(Permission.SERVICE_ADMIN)), db: Session = Depends(get_db)
):
    t = db.query(Table).filter_by(number=body.number).first()
    if t:
        if t.active:
            fail("Essa mesa já está cadastrada.", 409)
        t.active = True
    else:
        t = Table(number=body.number, active=True)
        db.add(t)
    db.commit()
    return {"number": body.number, "active": True}


@router.delete("/tables/{number}")
def deactivate_table(
    number: int, user: User = Depends(require(Permission.SERVICE_ADMIN)), db: Session = Depends(get_db)
):
    t = db.query(Table).filter_by(number=number, active=True).first()
    if not t:
        fail("Mesa não encontrada.", 404)
    if active_account(db, number):
        fail("Encerre a comanda antes de ocultar a mesa.", 409)
    t.active = False
    db.commit()
    return {"number": number, "active": False}
