import os, sys, tempfile, importlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv('BARFLOW_DATA_DIR',str(tmp_path))
    for name in list(sys.modules):
        if name.startswith('backend.') or name=='backend':del sys.modules[name]
    from backend.database import SessionLocal
    from backend.models import User
    from backend.security import hash_password
    from backend.main import app
    with SessionLocal() as db:
        db.add(User(username='admin',password_hash=hash_password('SenhaMuitoForte2026!'),role='ADMINISTRADOR'))
        db.commit()
    client=TestClient(app)
    r=client.post('/api/auth/login',json={'username':'admin','password':'SenhaMuitoForte2026!'})
    assert r.status_code==200,r.text
    token=r.json()['csrf_token']
    # v2.1: mesas são cadastradas sob demanda. Pré-condição explícita para os testes legados.
    for number in (2, 3, 5, 6, 8):
        created = client.post('/api/tables', json={'number': number}, headers={'X-CSRF-Token': token})
        assert created.status_code == 201, created.text
    def req(method,url,body=None):
        return client.request(method,url,json=body,headers={'X-CSRF-Token':token})
    yield req, client
    client.close()


def test_open_orders_payments_stock_and_close(setup):
    req,client=setup
    r=req('POST','/api/products',{'name':'Refrigerante','price_cents':800,'stock_qty':10,'track_stock':True,'active':True});assert r.status_code==200,r.text
    pid=r.json()['id']
    assert req('POST','/api/cash/open',{'starting_cash_cents':10000}).status_code==200
    a=req('POST','/api/tables/5/open');assert a.status_code==200
    first=a.json()['id']
    assert req('POST','/api/tables/5/open').json()['id']==first
    assert req('POST','/api/tables/6/open').json()['id']!=first
    item={'product_id':pid,'qty':2,'request_id':'order-unique-01'}
    assert req('POST','/api/tables/5/items',item).status_code==200
    assert req('POST','/api/tables/5/items',item).status_code==200
    assert len(client.get('/api/tables/5/account').json()['items'])==1
    assert req('POST','/api/tables/5/close').status_code==400
    assert req('POST','/api/tables/5/payments',{'method':'pix','received_cents':1700,'request_id':'pay-invalid-pix'}).status_code==400
    r=req('POST','/api/tables/5/payments',{'method':'pix','received_cents':1000,'request_id':'pay-first-001'});assert r.status_code==200
    r=req('POST','/api/tables/5/payments',{'method':'dinheiro','received_cents':1000,'request_id':'pay-second-01'});assert r.status_code==200;assert r.json()['change_cents']==400
    assert client.get('/api/tables/5/account').json()['due_cents']==0
    assert req('POST','/api/tables/5/close').status_code==200
    assert next(p for p in client.get('/api/products').json() if p['id']==pid)['stock_qty']==8
    assert req('POST','/api/tables/5/open').json()['id']!=first
    assert client.get('/api/reports/summary').json()['gross_sales_cents']==1600


def test_auth_permissions_and_stock_policy(setup):
    req,client=setup
    u=req('POST','/api/users',{'username':'caixa1','password':'NovaSenhaBemForte!', 'role':'CAIXA'});assert u.status_code==200
    r=req('POST','/api/products',{'name':'Água','price_cents':500,'stock_qty':0,'track_stock':True,'active':True});assert r.status_code==200
    pid=r.json()['id']
    assert req('POST','/api/cash/open',{'starting_cash_cents':0}).status_code==200
    assert req('POST','/api/tables/2/open').status_code==200
    assert req('POST','/api/tables/2/items',{'product_id':pid,'qty':1,'request_id':'water-item-001'}).status_code==400
    assert req('PUT','/api/settings',{'allow_negative_stock':True}).status_code==200
    assert req('POST','/api/tables/2/items',{'product_id':pid,'qty':1,'request_id':'water-item-001'}).status_code==200
    assert req('POST','/api/tables/2/payments',{'method':'pix','received_cents':500,'request_id':'water-pay-001'}).status_code==200
    assert req('PUT','/api/settings',{'allow_negative_stock':False}).status_code==200
    assert req('POST','/api/tables/2/close').status_code==400
    assert req('PUT','/api/settings',{'allow_negative_stock':True}).status_code==200
    assert req('POST','/api/tables/2/close').status_code==200
    assert next(p for p in client.get('/api/products').json() if p['id']==pid)['stock_qty']==-1
    assert client.post('/api/tables/8/open').status_code==403
    operator=TestClient(client.app)
    login=operator.post('/api/auth/login',json={'username':'caixa1','password':'NovaSenhaBemForte!'})
    assert login.status_code==200
    csrf=login.json()['csrf_token']
    assert operator.get('/api/reports/summary').status_code==403
    assert operator.post('/api/products',json={'name':'Outra','price_cents':10,'stock_qty':1,'track_stock':True,'active':True},headers={'X-CSRF-Token':csrf}).status_code==403
    operator.close()


def test_cancel_empty_and_must_have_reason(setup):
    req,client=setup
    assert req('POST','/api/tables/3/open').status_code==200
    assert req('POST','/api/tables/3/cancel',{'reason':'Cliente trocou de mesa'}).status_code==200
    assert client.get('/api/tables/3/account').status_code==404
    assert req('POST','/api/tables/3/open').status_code==200


def test_table_number_and_idempotency_conflicts(setup):
    req, client = setup
    account = req("POST", "/api/tables/8/open").json()
    assert account["table_number"] == 8
    assert client.get("/api/tables/8/account").json() == account
    table = next(row for row in client.get("/api/tables").json() if row["number"] == 8)
    assert table["account"] == account

    product = req("POST", "/api/products", {
        "name": "Cerveja", "price_cents": 800, "stock_qty": 4,
    }).json()
    item = {"product_id": product["id"], "qty": 1, "request_id": "pedido-0001"}
    first = req("POST", "/api/tables/8/items", item)
    assert first.status_code == 200
    assert req("POST", "/api/tables/8/items", item).json() == first.json()
    assert req("POST", "/api/tables/8/items", {**item, "qty": 2}).status_code == 409

    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    payment = {"method": "pix", "received_cents": 800, "request_id": "pagamento-0001"}
    first = req("POST", "/api/tables/8/payments", payment)
    assert first.status_code == 200
    assert req("POST", "/api/tables/8/payments", payment).json() == first.json()
    assert req("POST", "/api/tables/8/payments", {
        **payment, "method": "cartao",
    }).status_code == 409


def test_simultaneous_cash_opening_and_payments(setup):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    req, client = setup
    gate = Barrier(2)

    def open_cash(_):
        gate.wait(timeout=5)
        return req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(open_cash, range(2))) == [200, 400]

    product = req("POST", "/api/products", {
        "name": "Suco", "price_cents": 800, "stock_qty": 4,
    }).json()
    assert req("POST", "/api/tables/6/open").status_code == 200
    assert req("POST", "/api/tables/6/items", {
        "product_id": product["id"], "qty": 1, "request_id": "suco-0001",
    }).status_code == 200

    def pay(index):
        gate.wait(timeout=5)
        return req("POST", "/api/tables/6/payments", {
            "method": "pix", "received_cents": 800, "request_id": f"pix-turno-{index}",
        }).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(pay, range(2))) == [200, 400]

    account = client.get("/api/tables/6/account").json()
    assert account["due_cents"] == 0
    assert len(account["payments"]) == 1
    assert account["paid_cents"] == 800


def test_product_metadata_conflict_preserves_stock_audit(setup):
    req, client = setup
    first = {"name": "Primeiro", "price_cents": 400, "stock_qty": 3}
    second = {**first, "name": "Segundo", "stock_qty": 0}
    created = req("POST", "/api/products", first)
    assert created.status_code == 200
    other = req("POST", "/api/products", second)
    assert other.status_code == 200
    product_id = other.json()["id"]
    assert req("PUT", f"/api/products/{product_id}", {
        **second, "name": first["name"],
    }).status_code == 409
    assert req("POST", "/api/products", first).status_code == 409
    movements = client.get("/api/stock/movements").json()
    assert [(row["product"], row["delta"]) for row in movements] == [("Primeiro", 3)]


def test_stale_account_action_cannot_cancel_a_reopened_table(setup):
    req, client = setup
    old = req("POST", "/api/tables/5/open").json()["id"]
    assert req("POST", f"/api/tables/5/cancel?account_id={old}", {
        "reason": "Abertura por engano",
    }).status_code == 200
    current = req("POST", "/api/tables/5/open").json()["id"]
    assert old != current
    assert req("POST", f"/api/tables/5/cancel?account_id={old}", {
        "reason": "Abertura por engano",
    }).status_code == 409
    assert client.get("/api/tables/5/account").json()["id"] == current


def test_finance_dates_and_csv_match_local_business_day(setup):
    import csv
    from datetime import datetime, timezone
    from io import StringIO

    from backend.database import SessionLocal
    from backend.models import CashExpense, CashShift, User

    req, client = setup
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    with SessionLocal() as db:
        shift = db.query(CashShift).one()
        user = db.query(User).one()
        for hour, minute, day, description in [
            (2, 59, 3, "Dia anterior"),
            (3, 0, 3, '=1+1;"Despesa"'),
            (3, 0, 4, "Dia seguinte"),
        ]:
            db.add(CashExpense(
                cash_shift_id=shift.id, created_by=user.id,
                created_at=datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc),
                category="Operação", description=description, amount_cents=1250, method="pix",
            ))
        db.commit()

    dates = {"start": "2026-12-03", "end": "2026-12-03"}
    report = client.get("/api/reports/finance", params=dates)
    assert report.status_code == 200
    assert report.json()["total_expenses_cents"] == 1250
    assert len(report.json()["rows"]) == 1
    response = client.get("/api/reports/finance/csv", params=dates)
    assert response.status_code == 200
    assert response.headers["content-disposition"] == (
        'attachment; filename="barflow-caixa-2026-12-03-2026-12-03.csv"'
    )
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
    assert len(rows) == 2
    assert rows[1] == [
        "03/12/2026 00:00:00", "Saída", "'=1+1;\"Despesa\"",
        "Operação", "Pix", "-12,50",
    ]
    assert client.get("/api/reports/finance/csv", params={
        **dates, "end": "2026-12-02",
    }).status_code == 400

    operator = TestClient(client.app)
    with operator:
        assert operator.get("/api/reports/finance/csv", params=dates).status_code == 401
        assert req("POST", "/api/users", {
            "username": "operador", "password": "senha-teste-123", "role": "CAIXA",
        }).status_code == 200
        assert operator.post("/api/auth/login", json={
            "username": "operador", "password": "senha-teste-123",
        }).status_code == 200
        assert operator.get("/api/reports/finance/csv", params=dates).status_code == 403


def test_expense_retry_is_atomic_and_survives_shift_close(setup):
    from concurrent.futures import ThreadPoolExecutor

    req, client = setup
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 1000}).status_code == 200
    payload = {
        "description": "Compra de gelo",
        "category": "Insumos",
        "method": "dinheiro",
        "amount_cents": 600,
        "request_id": "expense-retry-001",
    }
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: req("POST", "/api/cash/expenses", payload), range(2)))
    assert [result.status_code for result in results] == [201, 201]
    assert results[0].json() == results[1].json()
    assert client.get("/api/cash/current").json()["expected_cash_cents"] == 400
    assert req("POST", "/api/cash/close", {"counted_cash_cents": 400}).status_code == 200
    assert req("POST", "/api/cash/expenses", payload).json() == results[0].json()
    assert req("POST", "/api/cash/expenses", {**payload, "amount_cents": 100}).status_code == 409


def test_audited_cash_adjustments_refunds_and_item_void(setup):
    req, client = setup
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 500}).status_code == 200
    for kind, amount in [("supply", 500), ("withdrawal", 200)]:
        body = {"kind": kind, "amount_cents": amount, "reason": "Conferência local", "request_id": "cash-" + kind}
        event = req("POST", "/api/cash/adjustments", body)
        assert event.status_code == 201
        assert req("POST", "/api/cash/adjustments", body).json() == event.json()
    product_id = req("POST", "/api/products", {
        "name": "Suco", "price_cents": 600, "stock_qty": 3,
    }).json()["id"]
    assert req("POST", "/api/tables/5/open").status_code == 200
    item = req("POST", "/api/tables/5/items", {
        "product_id": product_id, "qty": 1, "request_id": "order-refund",
    }).json()
    payment = req("POST", "/api/tables/5/payments", {
        "method": "dinheiro", "received_cents": 1000, "request_id": "payment-refund",
    }).json()
    assert payment["change_cents"] == 400
    refund_url = f"/api/payments/{payment['id']}/refunds"
    void_url = f"/api/tables/5/items/{item['id']}/void"
    reason = {"reason": "Pedido devolvido"}
    assert req("POST", void_url, reason).status_code == 400
    refund = {**reason, "amount_cents": 600, "request_id": "refund-original"}
    assert req("POST", refund_url, {**refund, "amount_cents": 601}).status_code == 400
    reversal = req("POST", refund_url, refund)
    assert reversal.status_code == 201
    assert req("POST", refund_url, refund).json() == reversal.json()
    assert req("POST", refund_url, {**refund, "request_id": "refund-again"}).status_code == 400
    assert req("POST", void_url, reason).status_code == 200
    assert client.get("/api/tables/5/account").json()["voided_items"][0]["reason"] == reason["reason"]
    assert req("POST", "/api/tables/5/cancel", reason).status_code == 200
    assert client.get("/api/products").json()[0]["stock_qty"] == 3
    ledger = client.get("/api/cash/ledger").json()
    assert ledger["expected_cash_cents"] == 800
    assert ledger["total_receipts_cents"] == ledger["total_refunds_cents"] == 600
    assert ledger["total_expenses_cents"] == ledger["net_operations_cents"] == 0
    assert req("POST", "/api/cash/close", {"counted_cash_cents": 799}).status_code == 400
    result = req("POST", "/api/cash/close", {"counted_cash_cents": 799, "difference_reason": "Diferença de contagem"})
    assert result.json()["difference_cents"] == -1
    assert client.get("/api/cash/shifts").json()[0]["difference_reason"] == "Diferença de contagem"


def test_stock_reservation_blocks_removal_and_stock_retries_are_idempotent(setup):
    req, client = setup
    product_id = req("POST", "/api/products", {"name": "Chá", "price_cents": 500, "stock_qty": 3}).json()["id"]
    stock_url = f"/api/products/{product_id}/stock"
    assert req("POST", "/api/tables/5/open").status_code == 200
    assert req("POST", "/api/tables/5/items", {
        "product_id": product_id, "qty": 2, "request_id": "reserve-order-1"
    }).status_code == 200
    movement = {"delta": -2, "reason": "Avaria", "request_id": "reserve-stock-1"}
    assert req("POST", stock_url, movement).status_code == 400
    allowed = {**movement, "delta": -1}
    assert req("POST", stock_url, allowed).json()["stock_qty"] == 2
    assert req("POST", stock_url, allowed).json()["stock_qty"] == 2
    assert req("POST", stock_url, movement).status_code == 409
    assert client.get("/api/products").json()[0]["stock_qty"] == 2


def test_waiter_permission_and_history_snapshot(setup):
    req, client = setup
    product_id = req("POST", "/api/products", {"name": "Torta", "price_cents": 1400, "stock_qty": 6}).json()["id"]
    password = "senha-teste-garcom"
    assert req("POST", "/api/users", {"username": "garcom", "password": password, "role": "GARCOM"}).status_code == 200
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    with TestClient(client.app) as waiter:
        token = waiter.post("/api/auth/login", json={"username": "garcom", "password": password}).json()["csrf_token"]
        headers = {"X-CSRF-Token": token}
        assert waiter.get("/api/cash/status").json() == {"open": True}
        assert waiter.get("/api/cash/current").status_code == 403
        assert waiter.get("/api/audit").status_code == 403
        assert waiter.post("/api/tables/2/open", headers=headers).status_code == 200
        assert waiter.post("/api/tables/2/items", headers=headers, json={
            "product_id": product_id, "qty": 1, "request_id": "waiter-item-1",
        }).status_code == 200
        assert waiter.post("/api/tables/2/payments", headers=headers, json={
            "method": "credito", "received_cents": 1400, "request_id": "waiter-pay-1",
        }).status_code == 403
    assert req("PUT", f"/api/products/{product_id}", {
        "name": "Torta", "price_cents": 2600, "stock_qty": 6,
    }).status_code == 200
    assert client.get("/api/tables/2/account").json()["total_cents"] == 1400
    assert req("POST", "/api/tables/2/payments", {
        "method": "credito", "received_cents": 1400, "request_id": "cash-credit-1",
    }).status_code == 200
    assert client.get("/api/cash/current").json()["receipts_cents"]["credito"] == 1400
    assert client.get("/api/audit").json()[0]["action"] == "product.price"


def test_closed_cash_replay_payment_and_single_stock_debit(setup):
    from concurrent.futures import ThreadPoolExecutor

    req, client = setup
    product_id = req("POST", "/api/products", {"name": "Pizza", "price_cents": 2500, "stock_qty": 3}).json()["id"]
    account_id = req("POST", "/api/tables/3/open").json()["id"]
    assert req("POST", "/api/tables/3/items", {
        "product_id": product_id, "qty": 1, "request_id": "single-sale-item",
    }).status_code == 200
    payment_url = f"/api/tables/3/payments?account_id={account_id}"
    payload = {"method": "debito", "received_cents": 2500, "request_id": "original-sale-pay"}
    assert req("POST", payment_url, payload).status_code == 400
    assert client.get("/api/tables/3/account").json()["payments"] == []
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    assert req("POST", payment_url, {**payload, "received_cents": 2501}).status_code == 400
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, replay = pool.map(lambda _: req("POST", payment_url, payload), range(2))
    assert first.status_code == replay.status_code == 200
    assert first.json() == replay.json()

    close_url = f"/api/tables/3/close?account_id={account_id}"
    with ThreadPoolExecutor(max_workers=2) as pool:
        closures = list(pool.map(lambda _: req("POST", close_url), range(2)))
    assert sorted(response.status_code for response in closures) == [200, 404]
    assert req("POST", payment_url, payload).json() == first.json()
    assert client.get("/api/products").json()[0]["stock_qty"] == 2
    movements = client.get("/api/stock/movements").json()
    assert [row["delta"] for row in movements if row["account_id"] == account_id] == [-1]


def test_operational_open_registers_or_reopens_table_atomically(setup):
    req, client = setup
    assert client.get("/api/tables?open_only=true").json() == []
    payload = {"number": 17}
    opened = req("POST", "/api/tables/open", payload)
    assert opened.status_code == 200
    first = opened.json()["id"]
    assert req("POST", "/api/tables/open", payload).json()["id"] == first
    assert [table["number"] for table in client.get("/api/tables?open_only=true").json()] == [17]

    assert req("POST", f"/api/tables/17/cancel?account_id={first}", {"reason": "Abertura por engano"}).status_code == 200
    assert client.get("/api/tables?open_only=true").json() == []
    assert req("DELETE", "/api/tables/17").status_code == 200
    second = req("POST", "/api/tables/open", payload).json()["id"]
    assert second != first

    product_id = req("POST", "/api/products", {
        "name": "Cortesia", "price_cents": 0, "stock_qty": 1,
    }).json()["id"]
    assert req("POST", f"/api/tables/17/items?account_id={second}", {
        "product_id": product_id, "qty": 1, "request_id": "mesa-cortesia",
    }).status_code == 200
    assert req("POST", f"/api/tables/17/close?account_id={second}").status_code == 200
    assert client.get("/api/tables?open_only=true").json() == []
    assert client.get("/api/reports/summary").json()["history"][0]["table_number"] == 17


def test_daily_comparison_uses_same_local_hour_and_full_historical_days(setup, monkeypatch):
    from datetime import datetime, timezone

    from backend import reports
    from backend.database import SessionLocal
    from backend.models import CashExpense, CashShift, User

    req, client = setup
    monkeypatch.setattr(reports, "now", lambda: datetime(2026, 12, 8, 14, 0, tzinfo=timezone.utc))
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    with SessionLocal.begin() as db:
        shift = db.query(CashShift).one()
        user = db.query(User).one()
        for day, hour, amount in [(6, 23, 100), (7, 2, 150), (7, 13, 250), (7, 16, 800), (8, 13, 600)]:
            db.add(CashExpense(
                cash_shift_id=shift.id, created_by=user.id,
                created_at=datetime(2026, 12, day, hour, tzinfo=timezone.utc),
                category="Compras", description="Despesa de teste", amount_cents=amount, method="pix",
            ))

    current = client.get("/api/reports/daily").json()
    assert current["cutoff_local"] == "11:00"
    assert current["current"]["date"] == "2026-12-08"
    assert current["current"]["expenses_cents"] == 600
    assert current["previous"]["date"] == "2026-12-07"
    assert current["previous"]["expenses_cents"] == 250
    assert len(current["sales_history"]) == 7

    past = client.get("/api/reports/daily", params={"date": "2026-12-07"}).json()
    assert past["cutoff_local"] is None
    assert past["current"]["expenses_cents"] == 1050
    assert past["previous"]["expenses_cents"] == 250
    assert client.get("/api/reports/daily", params={"date": "2026-12-09"}).status_code == 400


def test_transfer_keeps_partial_payment_and_original_ledger_table(setup):
    req, client = setup
    assert req("POST", "/api/cash/open", {"starting_cash_cents": 0}).status_code == 200
    product_id = req("POST", "/api/products", {
        "name": "Suco", "price_cents": 1800, "stock_qty": 2,
    }).json()["id"]
    account_id = req("POST", "/api/tables/open", {"number": 2}).json()["id"]
    assert req("POST", "/api/tables/2/items", {
        "product_id": product_id, "qty": 1, "request_id": "pedido-transferir",
    }).status_code == 200
    assert req("POST", "/api/tables/2/payments", {
        "method": "pix", "received_cents": 700, "request_id": "pix-na-origem",
    }).status_code == 200
    previous = client.get("/api/tables/2/account").json()

    occupied = req("POST", "/api/tables/open", {"number": 3}).json()
    path = f"/api/tables/2/transfer?account_id={account_id}"
    transfer = {"destination_number": 3, "request_id": "transferencia-bloqueada"}
    assert req("POST", path, transfer).status_code == 400
    assert client.get("/api/tables/2/account").json() == previous
    assert client.get("/api/tables/3/account").json()["id"] == occupied["id"]

    transfer = {"destination_number": 42, "request_id": "transferencia-confirmada"}
    response = req("POST", path, transfer)
    assert response.status_code == 200
    assert response.json() == {"id": account_id, "table_number": 42}
    assert req("POST", path, transfer).json() == response.json()
    assert req("POST", path, {**transfer, "destination_number": 43}).status_code == 409
    assert client.get("/api/tables/2/account").status_code == 404
    assert client.get("/api/tables/42/account").json() == {**previous, "table_number": 42}

    assert req("POST", "/api/tables/42/payments", {
        "method": "pix", "received_cents": 1100, "request_id": "pix-no-destino",
    }).status_code == 200
    ledger = client.get("/api/cash/ledger").json()
    assert ledger["total_receipts_cents"] == 1800
    descriptions = {line["amount_cents"]: line["description"] for line in ledger["rows"]}
    assert descriptions[700].endswith("Mesa 2")
    assert descriptions[1100].endswith("Mesa 42")
    events = [event for event in client.get("/api/audit").json() if event["action"] == "account.transfer"]
    assert len(events) == 1
    assert events[0]["subject"] == str(account_id)
    assert events[0]["details"] == "Mesa 2 → Mesa 42"
    assert events[0]["actor_id"] > 0
    assert req("POST", f"/api/tables/42/close?account_id={account_id}").status_code == 200
    assert client.get("/api/reports/summary").json()["gross_sales_cents"] == 1800
    assert client.get("/api/products").json()[0]["stock_qty"] == 1
