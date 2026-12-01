"""API da biblioteca escolar.

Serve o front e as rotas. O corpo de login, preferências e chat
fica a cargo de quem implementa. GET /health responde.
"""

from pathlib import Path

import app.config  # noqa: F401  carrega o .env, se existir
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routes.chat import router as chat_router
from app.routes.login import router as login_router
from app.routes.preferencias import router as preferencias_router

app = FastAPI(title="Biblioteca Escolar")

app.include_router(login_router)
app.include_router(preferencias_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok"}


ESTATICO = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=ESTATICO, html=True), name="estatico")
