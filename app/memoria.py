"""Histórico durável, isolado pelo leitor autenticado."""

from datetime import datetime, timezone
from pymongo import MongoClient
from app.config import ler


def colecao():
    cliente = MongoClient(ler("MONGO_URI", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=5000)
    return cliente[ler("MONGO_DB", "biblioteca_rec")]["conversas"]


def ler_historico(user_id):
    if user_id is None:
        return []
    doc = colecao().find_one({"_id": user_id}, {"mensagens": {"$slice": -20}})
    return doc.get("mensagens", []) if doc else []


def salvar_turno(user_id, mensagem, resposta):
    if user_id is None:
        return
    agora = datetime.now(timezone.utc)
    colecao().update_one(
        {"_id": user_id},
        {"$setOnInsert": {"user_id": user_id}, "$push": {"mensagens": {"$each": [
            {"papel": "usuario", "conteudo": mensagem, "data": agora},
            {"papel": "assistente", "conteudo": resposta, "data": agora},
        ]}}},
        upsert=True,
    )
