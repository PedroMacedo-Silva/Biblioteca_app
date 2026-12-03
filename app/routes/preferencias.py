"""Preferências do leitor.

GET /leitores/{id}/preferencias
Lista as preferências daquele id. No seed a lista começa vazia.

PUT /leitores/{id}/preferencias
O front envia JSON:
{"preferencias": [{"tipo": "genero", "valor": "..."}, {"tipo": "livro", "valor": "..."}]}
tipo é genero ou livro. A tela grava no SQL.
"""

from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from app.banco import conectar, leitor_existe, preferencias, substituir_preferencias
from app.sessao import atual

router = APIRouter(tags=["preferencias"])


class Preferencia(BaseModel):
    tipo: Literal["genero", "livro"]
    valor: str = Field(min_length=1)

class ListaPreferencias(BaseModel):
    preferencias: list[Preferencia]
    preferencias_originais: list[Preferencia] | None = None

@router.get("/acervo/generos")
def listar_generos():
    with conectar() as conn:
        linhas = conn.execute("SELECT DISTINCT genero FROM acervo ORDER BY genero").fetchall()
    return {"generos": [linha["genero"] for linha in linhas]}

def autorizar(request, user_id):
    if atual(request) != user_id:
        raise HTTPException(status_code=403, detail="Não é permitido acessar outro leitor.")

@router.get("/leitores/{id}/preferencias")
def listar_preferencias(id: int, request: Request):
    autorizar(request, id)
    with conectar() as conn:
        if not leitor_existe(conn, id):
            raise HTTPException(status_code=404, detail="Leitor não encontrado.")
        return {"preferencias": preferencias(conn, id)}


@router.put("/leitores/{id}/preferencias")
def gravar_preferencias(id: int, dados: ListaPreferencias, request: Request):
    autorizar(request, id)
    try:
        with conectar() as conn:
            originais = None if dados.preferencias_originais is None else [p.model_dump() for p in dados.preferencias_originais]
            resultado = substituir_preferencias(conn, id, [p.model_dump() for p in dados.preferencias], originais)
        return {"preferencias": resultado}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
