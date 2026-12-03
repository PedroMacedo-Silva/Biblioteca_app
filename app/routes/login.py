"""POST /login

O front envia JSON: {"usuario": "...", "senha": "..."}.
A rota confere usuário e senha com o seed e devolve o id.
"""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from app.banco import conectar
from app import sessao

router = APIRouter(tags=["login"])


class Login(BaseModel):
    usuario: str
    senha: str

@router.post("/login")
def login(dados: Login, response: Response):
    with conectar() as conn:
        leitor = conn.execute("SELECT id, nome FROM usuarios WHERE usuario = %s AND senha = %s",
                              (dados.usuario, dados.senha)).fetchone()
    if leitor is None:
        raise HTTPException(status_code=401, detail="Usuário ou senha incorretos.")
    sessao.criar(response, leitor["id"])
    return leitor

@router.post("/logout")
def logout(request: Request, response: Response):
    sessao.encerrar(request, response)
    return {"ok": True}
