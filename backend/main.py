"""
FastAPI backend for the Credit Early-Warning System.

Run from the PROJECT ROOT so `features.py` is importable:
    uvicorn backend.main:app --reload --port 8000
"""
import os
import secrets
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.engine import Engine

HERE = os.path.dirname(__file__)
ROOT = os.path.dirname(HERE)

engine = Engine(
    panel_path=os.path.join(ROOT, "data", "panel.csv"),
    model_path=os.path.join(ROOT, "ml", "model.json"),
    meta_path=os.path.join(ROOT, "ml", "meta.json"),
)

app = FastAPI(title="Credit Early-Warning API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# --- trivial in-memory auth (demo). One analyst account. ---
ANALYST = {"username": "analyst", "password": "risk123"}
_tokens = set()


class Login(BaseModel):
    username: str
    password: str


def require_auth(authorization: str = Header(default="")):
    token = authorization[7:] if authorization.startswith("Bearer ") else ""
    if token not in _tokens:
        raise HTTPException(status_code=401, detail="Not authenticated")


@app.post("/api/login")
def login(body: Login):
    if body.username == ANALYST["username"] and body.password == ANALYST["password"]:
        tok = secrets.token_hex(16)
        _tokens.add(tok)
        return {"token": tok, "username": body.username, "role": "risk_analyst"}
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/api/portfolio")
def portfolio(_=Depends(require_auth)):
    return engine.portfolio()


@app.get("/api/accounts")
def accounts(flag: str = "all", _=Depends(require_auth)):
    return engine.accounts(flag=flag)


@app.get("/api/accounts/{account_id}")
def account_detail(account_id: int, _=Depends(require_auth)):
    d = engine.account_detail(account_id)
    if d is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return d


@app.get("/api/fairness")
def fairness(_=Depends(require_auth)):
    return engine.fairness()


@app.get("/api/health")
def health():
    return {"ok": True, "accounts": int(len(engine.now))}
