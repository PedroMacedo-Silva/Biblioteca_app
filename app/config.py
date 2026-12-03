"""Ambiente da API carregado do .env da raiz do projeto."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")


def ler(nome: str, padrao: str = "") -> str:
    valor = os.getenv(nome)
    return valor if valor else padrao
