from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import Product, Setting, StockMovement, User
from .schemas import MovementIn, ProductIn, ProductUpdateIn, SettingIn
from .permissions import Permission
from .security import require
from .services import allow_negative_stock, audit, fail, reserved_stock

router = APIRouter(prefix="/api", tags=["inventory"])


@router.get("/products")
def products(user: User = Depends(require(Permission.CATALOG)), db: Session = Depends(get_db)):
    return [
        {
            "id": p.id,
            "name": p.name,
            "category": p.category,
            "price_cents": p.price_cents,
            "stock_qty": p.stock_qty,
            "track_stock": p.track_stock,
            "active": p.active,
        }
        for p in db.query(Product).order_by(Product.name).all()
    ]


@router.post("/products")
def create_product(
    body: ProductIn, user: User = Depends(require(Permission.INVENTORY_MANAGE)), db: Session = Depends(get_db)
):
    product = Product(**body.model_dump())
    db.add(product)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        fail("Já existe produto com esse nome.", 409)
    if product.stock_qty:
        db.add(
            StockMovement(
                product_id=product.id,
                delta=product.stock_qty,
                reason="Estoque inicial",
                created_by=user.id,
            )
        )
    db.commit()
    return {"id": product.id}


@router.put("/products/{id}")
def update_product(
    id: int, body: ProductUpdateIn, user: User = Depends(require(Permission.INVENTORY_MANAGE)), db: Session = Depends(get_db)
):
    p = db.get(Product, id)
    if not p:
        fail("Produto não encontrado.", 404)
    # No direct stock edits after creation: use audited movements.
    if p.stock_qty != body.stock_qty:
        fail("Altere o estoque utilizando movimentação de estoque.")
    if p.track_stock != body.track_stock and reserved_stock(db, p.id):
        fail("O controle de estoque só pode mudar após a resolução dos pedidos abertos.", 409)
    if p.price_cents != body.price_cents:
        audit(db, user.id, "product.price", str(p.id), f"{p.price_cents} -> {body.price_cents} centavos")
    for field in ("name", "price_cents", "track_stock", "active"):
        setattr(p, field, getattr(body, field))
    if "category" in body.model_fields_set:
        p.category = body.category
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("Já existe produto com esse nome.", 409)
    return {"id": p.id}


@router.post("/products/{id}/stock")
def movement(
    id: int,
    body: MovementIn,
    user: User = Depends(require(Permission.INVENTORY_MANAGE)),
    db: Session = Depends(get_db),
):
    if body.request_id is not None:
        previous = db.query(StockMovement).filter_by(idempotency_key=body.request_id).first()
        if previous is not None:
            if (previous.product_id, previous.delta, previous.reason) != (id, body.delta, body.reason):
                fail("Identificador reutilizado com dados diferentes.", 409)
            return {"product_id": id, "stock_qty": previous.resulting_qty}
    p = db.get(Product, id)
    if not p:
        fail("Produto não encontrado.", 404)
    new_qty = p.stock_qty + body.delta
    if body.delta == 0:
        fail("Informe uma movimentação diferente de zero.")
    if body.delta < 0 and not allow_negative_stock(db):
        reserved = reserved_stock(db, p.id) if p.track_stock else 0
        if new_qty < reserved:
            fail("A saída reduziria o estoque abaixo da quantidade reservada nas comandas abertas.")
    p.stock_qty = new_qty
    db.add(
        StockMovement(
            product_id=id, delta=body.delta, reason=body.reason, created_by=user.id,
            idempotency_key=body.request_id, resulting_qty=new_qty
        )
    )
    db.commit()
    return {"product_id": id, "stock_qty": p.stock_qty}


@router.get("/stock/movements")
def movements(user: User = Depends(require(Permission.INVENTORY)), db: Session = Depends(get_db)):
    out = []
    for m in db.query(StockMovement).order_by(StockMovement.id.desc()).limit(100):
        p = db.get(Product, m.product_id)
        out.append(
            {
                "id": m.id,
                "product": p.name if p else str(m.product_id),
                "delta": m.delta,
                "reason": m.reason,
                "operator_id": m.created_by,
                "account_id": m.account_id,
                "created_at": m.created_at.isoformat(),
            }
        )
    return out


@router.get("/settings")
def settings(user: User = Depends(require(Permission.INVENTORY)), db: Session = Depends(get_db)):
    return {
        "allow_negative_stock": db.get(Setting, "allow_negative_stock").value == "true"
    }


@router.put("/settings")
def update_settings(
    body: SettingIn, user: User = Depends(require(Permission.SETTINGS)), db: Session = Depends(get_db)
):
    setting = db.get(Setting, "allow_negative_stock")
    value = "true" if body.allow_negative_stock else "false"
    if setting.value != value:
        audit(db, user.id, "setting.update", setting.key, f"{setting.value} -> {value}")
        setting.value = value
    db.commit()
    return body
