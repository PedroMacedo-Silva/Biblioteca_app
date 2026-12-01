"""Preferências do leitor.

GET /leitores/{id}/preferencias
Lista as preferências daquele id. No seed a lista começa vazia.

PUT /leitores/{id}/preferencias
O front envia JSON:
{"preferencias": [{"tipo": "genero", "valor": "..."}, {"tipo": "livro", "valor": "..."}]}
tipo é genero ou livro. A tela grava no SQL.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["preferencias"])


@router.get("/leitores/{id}/preferencias")
def listar_preferencias(id: str):
    raise HTTPException(status_code=501, detail="Rota ainda não implementada.")


@router.put("/leitores/{id}/preferencias")
def gravar_preferencias(id: str):
    raise HTTPException(status_code=501, detail="Rota ainda não implementada.")
