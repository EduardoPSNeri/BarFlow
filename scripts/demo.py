"""Gera uma base sintética em um diretório novo e separado."""

import argparse
import os
import secrets
import sys
from datetime import timedelta
from getpass import getpass
from pathlib import Path

CATALOG = {
    "Bebidas": "Água mineral|Água com gás|Cola|Cola zero|Guaraná|Ginger ale|Suco de laranja|Suco de uva|Limonada|Chá gelado|Café coado|Espresso|Mate|Tônica|Cerveja Pilsen",
    "Petiscos": "Batata rústica|Mandioca frita|Pastel de queijo|Pastel de carne|Bolinho de bacalhau|Dadinho de tapioca|Isca de frango|Anéis de cebola|Croquete|Tábua de queijos|Azeitonas|Amendoim|Bruschetta|Torresmo|Calabresa acebolada",
    "Cozinha": "Hambúrguer da casa|Hambúrguer vegetal|Frango grelhado|Tilápia grelhada|Sanduíche de pernil|Sanduíche de caprese|Bife acebolado|Salada da casa|Salada de grãos|Omelete|Risoto de cogumelos|Arroz de carreteiro|Escondidinho|Macarrão ao sugo|Feijoada",
    "Sobremesas": "Pudim|Brownie|Sorvete de baunilha|Sorvete de chocolate|Mousse de limão|Mousse de maracujá|Torta de maçã|Torta de limão|Banana caramelada|Bolo de cenoura|Bolo de coco|Doce de leite|Cocada|Creme de frutas|Frutas da estação",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destino", type=Path, required=True)
    args = parser.parse_args()
    password = os.environ.get("BARFLOW_DEMO_SEED_PASSWORD") or getpass("Senha da demonstração: ")
    if not 12 <= len(password) <= 128:
        parser.error("A senha da demonstração deve ter entre 12 e 128 caracteres.")
    folder = args.destino.resolve()
    try:
        folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    except FileExistsError:
        parser.error("O diretório já existe. Informe um novo destino.")

    os.environ["BARFLOW_DATA_DIR"] = str(folder)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from backend.database import SessionLocal
    from backend.models import CashExpense, CashShift, Product, Setting, StockMovement, Table, User, now
    from backend.schemas import ItemIn, PayIn
    from backend.security import hash_password
    from backend.services import add_item, close_account, open_account, pay
    from backend.setup import initialize_schema

    initialize_schema()
    with SessionLocal() as db:
        operator = User(username="demonstracao", password_hash=hash_password(password), role="ADMINISTRADOR")
        cashier = User(username="caixa.demo", password_hash=hash_password(secrets.token_urlsafe(18)), role="CAIXA", must_change_password=True)
        db.add_all([operator, cashier, Setting(key="synthetic_demo", value="true"), Setting(key="allow_negative_stock", value="false")])
        db.add_all(Table(number=n) for n in range(1, 16))
        products = [
            Product(name=name, category=category, price_cents=600 + group * 420 + index * 90, stock_qty=60)
            for group, (category, names) in enumerate(CATALOG.items())
            for index, name in enumerate(names.split("|"))
        ]
        db.add_all(products)
        db.flush()
        db.add_all(
            StockMovement(product_id=p.id, delta=60, reason="Estoque inicial sintético", created_by=operator.id)
            for p in products
        )
        db.commit()
        for day in range(14, 0, -1):
            when = now() - timedelta(days=day, hours=2)
            shift = CashShift(opened_by=operator.id, opened_at=when, starting_cash_cents=5000)
            db.add(shift)
            db.commit()
            cash_received = 0
            for n in range(1, 5):
                account = open_account(db, n, operator.id)
                account.opened_at = when + timedelta(minutes=n * 8)
                method = "dinheiro" if n == 1 else "pix" if n == 2 else "cartao"
                p = products[(day * 4 + n) % len(products)]
                item = add_item(db, n, ItemIn(product_id=p.id, qty=2, request_id=f"demo-item-{day}-{n}"), operator.id)
                item.created_at = account.opened_at + timedelta(minutes=3)
                payment = pay(db, n, PayIn(method=method, received_cents=p.price_cents * 2, request_id=f"demo-pay-{day}-{n}"), operator.id)
                payment.created_at = item.created_at + timedelta(minutes=18)
                if method == "dinheiro":
                    cash_received += payment.applied_cents
                close_account(db, n, operator.id).closed_at = payment.created_at + timedelta(minutes=1)
                movement = db.query(StockMovement).filter_by(account_id=account.id).one()
                movement.created_at = account.closed_at
                db.commit()
            db.add(CashExpense(cash_shift_id=shift.id, description="Compra de insumos", category="Compras", method="dinheiro", amount_cents=1100, created_by=operator.id, created_at=when+timedelta(minutes=50)))
            shift.status = "CLOSED"
            shift.closed_at = when + timedelta(hours=2)
            shift.closed_by = operator.id
            shift.closing_cash_cents = 5000 + cash_received - 1100
            db.commit()

        db.add(CashShift(opened_by=operator.id, starting_cash_cents=20000))
        db.commit()
        for number, minutes in ((2, 72), (4, 48), (6, 27), (10, 17), (12, 11), (15, 3)):
            account = open_account(db, number, operator.id)
            account.opened_at = now() - timedelta(minutes=minutes)
            for index, quantity in ((number, 2), (number + 15, 1)):
                add_item(db, number, ItemIn(product_id=products[index].id, qty=quantity, request_id=f"demo-current-{index}"), operator.id)
            total = sum(item.unit_price_cents * item.qty for item in account.items)
            if number in (4, 10):
                pay(db, number, PayIn(method="pix", received_cents=total if number == 10 else total // 2, request_id=f"demo-current-pay-{number}"), operator.id)
        db.commit()
    print("Dados sintéticos criados em", folder)
    print("Usuário administrador da demonstração: demonstracao")


if __name__ == "__main__":
    main()
