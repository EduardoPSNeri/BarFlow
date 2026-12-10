from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.dialects.sqlite import insert

from . import accounts, cash, health, inventory, reports, users
from .cloud import provision_cloud_admin
from .database import ROOT, SessionLocal
from .models import Setting, User
from .security import hash_password
from .setup import initialize_schema

initialize_schema()
with SessionLocal() as db:
    db.execute(
        insert(Setting)
        .values(key="allow_negative_stock", value="false")
        .on_conflict_do_nothing(index_elements=[Setting.key])
    )
    db.commit()
provision_cloud_admin(SessionLocal, User, hash_password)

app = FastAPI(
    title="BarFlow API",
    version="3.0.0-rc.1",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
FRONT = ROOT / "Frontend"
app.mount("/css", StaticFiles(directory=FRONT / "css"), name="css")
app.mount("/js", StaticFiles(directory=FRONT / "js"), name="js")


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    return response


@app.get("/")
def home():
    return RedirectResponse("/index.html")


@app.get("/{page}.html")
def page(page: str):
    if page not in {
        "index",
        "pedidos",
        "pagamentos",
        "estoque",
        "caixa",
        "relatorios",
        "usuarios",
        "login",
        "alterar-senha",
        "auditoria",
    }:
        raise HTTPException(404)
    return FileResponse(FRONT / (page + ".html"))


for module in (accounts, inventory, cash, reports, users, health):
    app.include_router(module.router)
