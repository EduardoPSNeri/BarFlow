import time
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditEvent, AuthSession, Setting, User
from .schemas import ChangePasswordIn, LoginIn, UserIn
from .permissions import Permission, permitted
from .security import require, auth, hash_password, login_session, verify_password
from .services import audit, fail

router = APIRouter(prefix="/api", tags=["users"])

# Brute-force throttle per username+remote address (per process)
FAILURES = defaultdict(list)


@router.post("/auth/login")
def login(
    body: LoginIn, response: Response, request: Request, db: Session = Depends(get_db)
):
    key = (request.client.host if request.client else "local", body.username.lower())
    now_s = time.monotonic()
    FAILURES[key] = [t for t in FAILURES[key] if now_s - t < 300]
    if len(FAILURES[key]) >= 5:
        raise HTTPException(429, "Muitas tentativas. Aguarde cinco minutos.")
    user = db.query(User).filter(User.username == body.username).first()
    if (
        not user
        or not user.active
        or (user.role == "ADMINISTRADOR" and body.password == "admin")
        or not verify_password(user.password_hash, body.password)
    ):
        FAILURES[key].append(now_s)
        raise HTTPException(401, "Usuário ou senha inválidos.")
    FAILURES.pop(key, None)
    csrf = login_session(db, response, user)
    return {
        "user": {
            "username": user.username,
            "role": user.role,
            "must_change_password": user.must_change_password,
        },
        "csrf_token": csrf,
    }


@router.get("/auth/me")
def me(user: User = Depends(auth), db: Session = Depends(get_db)):
    demo = db.get(Setting, "synthetic_demo")
    return {
        "username": user.username,
        "demo": demo is not None and demo.value == "true",
        "permissions": sorted(permitted(user.role)),
        "role": user.role,
        "must_change_password": user.must_change_password,
    }


@router.post("/auth/change-password")
def change_password(
    body: ChangePasswordIn, user: User = Depends(auth), db: Session = Depends(get_db)
):
    if not verify_password(user.password_hash, body.current_password):
        raise HTTPException(400, "Senha atual incorreta.")
    if (
        body.new_password == body.current_password
        or body.new_password.lower() == "admin"
    ):
        raise HTTPException(
            400, "Escolha uma senha nova e diferente da senha provisória."
        )
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    # Invalidate every session after rotating the password, including the current one.
    for session in db.query(AuthSession).filter_by(user_id=user.id, revoked=False):
        session.revoked = True
    db.commit()
    return {"ok": True, "message": "Senha alterada. Entre novamente."}


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(auth),
    db: Session = Depends(get_db),
):
    request.state.auth_session.revoked = True
    db.commit()
    response.delete_cookie("barflow_session", path="/")
    return {"ok": True}


@router.get("/users")
def users(user: User = Depends(require(Permission.USERS)), db: Session = Depends(get_db)):
    return [
        {"id": u.id, "username": u.username, "role": u.role, "active": u.active}
        for u in db.query(User).all()
    ]


@router.post("/users")
def create_user(
    body: UserIn, user: User = Depends(require(Permission.USERS)), db: Session = Depends(get_db)
):
    u = User(
        username=body.username,
        role=body.role,
        password_hash=hash_password(body.password),
    )
    db.add(u)
    try:
        db.flush()
        audit(db, user.id, "user.create", str(u.id), u.role)
        db.commit()
    except IntegrityError:
        db.rollback()
        fail("Usuário já cadastrado.", 409)
    return {"id": u.id, "username": u.username}

@router.get("/audit")
def audit_history(user: User = Depends(require(Permission.AUDIT)), db: Session = Depends(get_db)):
    events = db.query(AuditEvent).order_by(AuditEvent.id.desc()).limit(100).all()
    return [
        {
            "id": event.id, "actor_id": event.actor_id, "action": event.action,
            "subject": event.subject, "details": event.details, "created_at": event.created_at,
        }
        for event in events
    ]
