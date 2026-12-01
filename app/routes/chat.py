"""POST /chat

O front envia JSON: {"user_id": <id de quem entrou>, "mensagem": "..."}.
Sem sessão, user_id vai nulo para a chamada ainda acontecer.
Quando a rota estiver pronta, a resposta traz o campo resposta.
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["chat"])


@router.post("/chat")
def chat():
    raise HTTPException(status_code=501, detail="Rota ainda não implementada.")
