"""POST /chat

O front envia JSON: {"user_id": <id de quem entrou>, "mensagem": "..."}.
Sem sessão, user_id vai nulo para a chamada ainda acontecer.
Quando a rota estiver pronta, a resposta traz o campo resposta.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from app.sessao import atual
from app.grafo import app_grafo
from qdrant_client.http.exceptions import ResponseHandlingException

router = APIRouter(tags=["chat"])


class Mensagem(BaseModel):
    user_id: int | None = None
    mensagem: str = Field(min_length=1)

@router.post("/chat")
def chat(dados: Mensagem, request: Request):
    user_id = atual(request, obrigatoria=False)
    if dados.user_id != user_id:
        raise HTTPException(status_code=403, detail="O leitor informado não corresponde à sessão.")
    if not dados.mensagem.strip():
        raise HTTPException(status_code=422, detail="Informe uma mensagem.")
    try:
        resultado = app_grafo.invoke({"user_id": user_id, "mensagem": dados.mensagem.strip()})
    except ResponseHandlingException as exc:
        raise HTTPException(status_code=503, detail="Não foi possível conectar ao serviço de informações da biblioteca. Tente novamente em instantes.") from exc
    return {"resposta": resultado["resposta"]}
