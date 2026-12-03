"""Sessões opacas persistidas no MongoDB."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Request, Response
from app.memoria import colecao

COOKIE = "biblioteca_sessao"

def sessoes():
    return colecao().database["sessoes"]

def criar(response: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    expira = datetime.now(timezone.utc) + timedelta(hours=12)
    sessoes().insert_one({"_id": hashlib.sha256(token.encode()).hexdigest(), "user_id": user_id, "expira": expira})
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=43200, path="/")

def atual(request: Request, obrigatoria=True):
    token = request.cookies.get(COOKIE)
    doc = None
    if token:
        doc = sessoes().find_one({"_id": hashlib.sha256(token.encode()).hexdigest(),
                                  "expira": {"$gt": datetime.now(timezone.utc)}})
    if not doc and obrigatoria:
        raise HTTPException(status_code=401, detail="Entre para acessar os dados do leitor.")
    return doc["user_id"] if doc else None

def encerrar(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        sessoes().delete_one({"_id": hashlib.sha256(token.encode()).hexdigest()})
    response.delete_cookie(COOKIE, path="/")
