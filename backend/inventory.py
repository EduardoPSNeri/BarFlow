from fastapi import APIRouter, Depends
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import Product, Setting, StockMovement, User
from .schemas import MovementIn, ProductIn, SettingIn
from .security import admin, auth
from .services import fail

router = APIRouter(prefix="/api", tags=["inventory"])


@router.get("/products")
def products(user: User = Depends(auth), db: Session = Depends(get_db)):
    return [
        {
            "id": p.id,
            "name": p.name,
            "price_cents": p.price_cents,
            "stock_qty": p.stock_qty,
            "track_stock": p.track_stock,
            "active": p.active,
        }
        for p in db.query(Product).order_by(Product.name).all()
    ]


@router.post("/products")
def create_product(
    body: ProductIn, user: User = Depends(admin), db: Session = Depends(get_db)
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
    id: int, body: ProductIn, user: User = Depends(admin), db: Session = Depends(get_db)
):
    p = db.get(Product, id)
    if not p:
        fail("Produto não encontrado.", 404)
    # No direct stock edits after creation: use audited movements.
    if p.stock_qty != body.stock_qty:
        fail("Altere o estoque utilizando movimentação de estoque.")
    for field in ("name", "price_cents", "track_stock", "active"):
        setattr(p, field, getattr(body, field))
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
    user: User = Depends(admin),
    db: Session = Depends(get_db),
):
    p = db.get(Product, id)
    if not p:
        fail("Produto não encontrado.", 404)
    new_qty = p.stock_qty + body.delta
    if new_qty < 0 and db.get(Setting, "allow_negative_stock").value != "true":
        fail("Estoque negativo não permitido.")
    p.stock_qty = new_qty
    db.add(
        StockMovement(
            product_id=id, delta=body.delta, reason=body.reason, created_by=user.id
        )
    )
    db.commit()
    return {"product_id": id, "stock_qty": p.stock_qty}


@router.get("/stock/movements")
def movements(user: User = Depends(auth), db: Session = Depends(get_db)):
    out = []
    for m in db.query(StockMovement).order_by(StockMovement.id.desc()).limit(100):
        p = db.get(Product, m.product_id)
        out.append(
            {
                "id": m.id,
                "product": p.name if p else str(m.product_id),
                "delta": m.delta,
                "reason": m.reason,
                "created_at": m.created_at.isoformat(),
            }
        )
    return out


@router.get("/settings")
def settings(user: User = Depends(auth), db: Session = Depends(get_db)):
    return {
        "allow_negative_stock": db.get(Setting, "allow_negative_stock").value == "true"
    }


@router.put("/settings")
def update_settings(
    body: SettingIn, user: User = Depends(admin), db: Session = Depends(get_db)
):
    db.get(Setting, "allow_negative_stock").value = (
        "true" if body.allow_negative_stock else "false"
    )
    db.commit()
    return body
