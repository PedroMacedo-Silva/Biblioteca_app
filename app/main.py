"""API da biblioteca escolar.

Serve o front e as rotas. O corpo de login, preferências e chat
fica a cargo de quem implementa. GET /health responde.
"""

from pathlib import Path
from contextlib import asynccontextmanager

import app.config  # noqa: F401  carrega o .env, se existir
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routes.chat import router as chat_router
from app.routes.login import router as login_router
from app.routes.preferencias import router as preferencias_router
from app.banco import conectar

@asynccontextmanager
async def ciclo_vida(_app: FastAPI):
    migracao = Path(__file__).resolve().parents[1] / "sql" / "002_emprestimos_e_fila.sql"
    with conectar() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(4327811)")
        conn.execute(migracao.read_text(encoding="utf-8"))
    yield


app = FastAPI(title="Biblioteca Escolar", lifespan=ciclo_vida)

app.include_router(login_router)
app.include_router(preferencias_router)
app.include_router(chat_router)


@app.get("/health")
def health():
    return {"status": "ok"}


ESTATICO = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=ESTATICO, html=True), name="estatico")
