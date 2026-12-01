"""POST /login

O front envia JSON: {"usuario": "...", "senha": "..."}.
A rota confere usuário e senha com o seed e devolve o id.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["login"])


@router.post("/login")
def login():
    raise HTTPException(status_code=501, detail="Rota ainda não implementada.")
