from collections import Counter
from typing import NoReturn

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import (
    Account,
    AuditEvent,
    CashShift,
    OrderItem,
    Payment,
    Product,
    Setting,
    StockMovement,
    Table,
    now,
)
from .schemas import ItemIn, PayIn, TransferIn


def fail(msg: str, code: int = 400) -> NoReturn:
    raise HTTPException(code, msg)


def active_account(db: Session, number: int) -> Account | None:
    return (
        db.query(Account)
        .join(Table)
        .filter(Table.number == number, Account.status == "OPEN")
        .first()
    )


def require_account(db: Session, number: int, account_id: int | None = None) -> Account:
    a = active_account(db, number)
    if not a:
        fail("Mesa sem comanda aberta.", 404)
    if account_id is not None and a.id != account_id:
        fail("A comanda da mesa mudou. Atualize a página.", 409)
    return a


def check_replay_account(db: Session, original_id: int, number: int, expected_id: int | None):
    if expected_id is None:
        matches = require_account(db, number).id == original_id
    else:
        original = db.get(Account, original_id)
        table = db.get(Table, original.table_id)
        matches = original_id == expected_id and table.number == number
    if not matches:
        fail("Identificador reutilizado em outra comanda.", 409)


def account_total_cents(account: Account) -> int:
    return sum(item.unit_price_cents * item.qty for item in account.items if item.voided_at is None)


def refunded_cents(payment: Payment) -> int:
    return sum(refund.amount_cents for refund in payment.refunds)


def paid_cents(account: Account) -> int:
    return sum(payment.applied_cents - refunded_cents(payment) for payment in account.payments)


def unpaid_cents(account: Account) -> int:
    return max(0, account_total_cents(account) - paid_cents(account))


def serialize_account(a: Account, number: int) -> dict:
    items = [
        {
            "id": i.id,
            "product_id": i.product_id,
            "name": i.product_name,
            "price_cents": i.unit_price_cents,
            "qty": i.qty,
        }
        for i in a.items if i.voided_at is None
    ]
    pays = [
        {
            "id": p.id,
            "method": p.method,
            "received_cents": p.received_cents,
            "applied_cents": p.applied_cents,
            "change_cents": p.change_cents,
            "refunded_cents": refunded_cents(p),
            "created_at": p.created_at.isoformat(),
        }
        for p in a.payments
    ]
    total = account_total_cents(a)
    paid = paid_cents(a)
    return {
        "id": a.id,
        "table_number": number,
        "status": a.status,
        "items": items,
        "voided_items": [
            {"id": i.id, "name": i.product_name, "qty": i.qty, "reason": i.void_reason}
            for i in a.items if i.voided_at is not None
        ],
        "payments": pays,
        "total_cents": total,
        "paid_cents": paid,
        "due_cents": max(0, total - paid),
        "opened_at": a.opened_at.replace(tzinfo=None).isoformat(),
        "closed_at": a.closed_at.isoformat() if a.closed_at else None,
    }


def open_account(db: Session, number: int, user_id: int, *, register_table: bool = False) -> Account:
    table = db.query(Table).filter_by(number=number).first()
    if not register_table and (table is None or not table.active):
        fail("Mesa inexistente ou inativa.", 404)
    if table is None:
        table = Table(number=number, active=True)
        db.add(table)
        db.flush()
    existing = active_account(db, number)
    if existing and table.active:
        return existing
    table.active = True
    account = existing or Account(table_id=table.id, opened_by=user_id)
    db.add(account)
    db.commit()
    return account


def audit(db: Session, user_id: int, action: str, subject: str, details: str) -> None:
    db.add(AuditEvent(actor_id=user_id, action=action, subject=subject, details=details))


def transfer_account(db: Session, number: int, account_id: int, body: TransferIn, user_id: int) -> dict:
    destination_number = body.destination_number
    if number == destination_number:
        fail("Informe um número diferente da mesa de origem.")

    subject = str(account_id)
    details = f"Mesa {number} → Mesa {destination_number}"
    receipt = {"id": account_id, "table_number": destination_number}
    previous = db.query(AuditEvent).filter_by(request_id=body.request_id).first()
    if previous:
        if (previous.action, previous.subject, previous.details, previous.actor_id) != (
            "account.transfer", subject, details, user_id,
        ):
            fail("Identificador de transferência já usado com outros dados.", 409)
        return receipt

    account = require_account(db, number, account_id)
    if active_account(db, destination_number):
        fail(f"A mesa {destination_number} já tem uma comanda aberta.")
    destination = db.query(Table).filter_by(number=destination_number).first()
    if destination is None:
        destination = Table(number=destination_number, active=True)
        db.add(destination)
        db.flush()
    else:
        destination.active = True

    account.table_id = destination.id
    db.add(AuditEvent(
        actor_id=user_id,
        action="account.transfer",
        subject=subject,
        details=details,
        request_id=body.request_id,
    ))
    db.commit()
    return receipt


def allow_negative_stock(db: Session) -> bool:
    setting = db.get(Setting, "allow_negative_stock")
    return setting is not None and setting.value == "true"


def reserved_stock(db: Session, product_id: int) -> int:
    return db.scalar(
        select(func.coalesce(func.sum(OrderItem.qty), 0))
        .join(Account, OrderItem.account_id == Account.id)
        .where(
            Account.status == "OPEN",
            OrderItem.product_id == product_id,
            OrderItem.voided_at.is_(None),
        )
    )


def verify_stock(db: Session, product: Product, additional: int = 0) -> None:
    needed = reserved_stock(db, product.id) + additional
    if product.stock_qty < needed:
        fail(f"Estoque disponível insuficiente para {product.name}.")


def add_item(
    db: Session, number: int, data: ItemIn, user_id: int, account_id: int | None = None
) -> OrderItem:
    existing = db.query(OrderItem).filter_by(idempotency_key=data.request_id).first()
    if existing:
        check_replay_account(db, existing.account_id, number, account_id)
        if (existing.product_id, existing.qty) != (data.product_id, data.qty):
            fail("Identificador reutilizado com dados diferentes.", 409)
        return existing
    a = require_account(db, number, account_id)
    product = db.get(Product, data.product_id)
    if not product or not product.active:
        fail("Produto indisponível.", 404)
    if product.track_stock and not allow_negative_stock(db):
        verify_stock(db, product, data.qty)
    item = OrderItem(
        account_id=a.id,
        product_id=product.id,
        product_name=product.name,
        unit_price_cents=product.price_cents,
        qty=data.qty,
        idempotency_key=data.request_id,
        created_by=user_id,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("Pedido duplicado, consulte a comanda.", 409)
    db.expire(a, ["items"])
    return item


def current_shift(db: Session) -> CashShift | None:
    return db.query(CashShift).filter_by(status="OPEN").first()


def pay(
    db: Session, number: int, data: PayIn, user_id: int, account_id: int | None = None
) -> Payment:
    existing = db.query(Payment).filter_by(idempotency_key=data.request_id).first()
    if existing:
        check_replay_account(db, existing.account_id, number, account_id)
        if (existing.method, existing.received_cents) != (
            data.method,
            data.received_cents,
        ):
            fail("Identificador reutilizado com dados diferentes.", 409)
        return existing
    shift = current_shift(db)
    if not shift:
        fail("Abra o caixa antes de registrar pagamentos.")
    a = require_account(db, number, account_id)
    due = unpaid_cents(a)
    if due <= 0:
        fail("Comanda sem saldo pendente.")
    if data.method != "dinheiro" and data.received_cents > due:
        fail("Pix ou cartão não pode exceder o saldo.")
    if not allow_negative_stock(db):
        product_ids = {item.product_id for item in a.items if item.voided_at is None}
        for product in db.query(Product).filter(Product.id.in_(product_ids), Product.track_stock.is_(True)):
            verify_stock(db, product)
    applied = min(data.received_cents, due)
    change = data.received_cents - applied if data.method == "dinheiro" else 0
    p = Payment(
        account_id=a.id,
        table_number=number,
        cash_shift_id=shift.id,
        method=data.method,
        received_cents=data.received_cents,
        applied_cents=applied,
        change_cents=change,
        idempotency_key=data.request_id,
        created_by=user_id,
    )
    db.add(p)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("Pagamento duplicado, atualize a página.", 409)
    db.expire(a, ["payments"])
    return p


def close_account(
    db: Session, number: int, user_id: int, account_id: int | None = None
) -> Account:
    a = require_account(db, number, account_id)
    active_items = [item for item in a.items if item.voided_at is None]
    if not active_items:
        fail("Não é possível encerrar uma comanda vazia.")
    if unpaid_cents(a) > 0:
        fail("Não é possível encerrar uma comanda com saldo pendente.")
    allow_negative = allow_negative_stock(db)
    quantities = Counter()
    for item in active_items:
        quantities[item.product_id] += item.qty
    tracked_products = db.query(Product).filter(
        Product.id.in_(quantities), Product.track_stock.is_(True)
    )
    for product in tracked_products:
        quantity = quantities[product.id]
        if not allow_negative and product.stock_qty < quantity:
            fail(
                f"Estoque insuficiente para {product.name}. Ajuste o estoque ou a configuração."
            )
        product.stock_qty -= quantity
        db.add(
            StockMovement(
                product_id=product.id,
                delta=-quantity,
                reason="Baixa por encerramento da comanda",
                account_id=a.id,
                created_by=user_id,
            )
        )
    a.status = "CLOSED"
    a.closed_at = now()
    a.closed_by = user_id
    db.commit()
    return a
