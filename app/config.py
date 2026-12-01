"""Ambiente da API. Os valores vêm do .env, quando o arquivo existe."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
load_dotenv(RAIZ / ".env")


def ler(nome: str, padrao: str = "") -> str:
    valor = os.getenv(nome)
    if valor is None or valor == "":
        return padrao
    return valor
