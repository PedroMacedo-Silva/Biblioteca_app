"""Acesso ao PostgreSQL e operações compartilhadas de preferências."""

import psycopg
from psycopg.rows import dict_row
from app.config import ler


def conectar():
    url = ler("DATABASE_URL")
    if url:
        return psycopg.connect(url, row_factory=dict_row)
    return psycopg.connect(
        host=ler("POSTGRES_HOST", "localhost"),
        port=int(ler("POSTGRES_PORT", "5432")),
        dbname=ler("POSTGRES_DB", "biblioteca"),
        user=ler("POSTGRES_USER"),
        password=ler("POSTGRES_PASSWORD"),
        row_factory=dict_row,
    )


def leitor_existe(conn, user_id):
    return conn.execute("SELECT 1 FROM usuarios WHERE id = %s", (user_id,)).fetchone() is not None


def preferencias(conn, user_id):
    return conn.execute(
        "SELECT tipo, valor FROM preferencias WHERE user_id = %s ORDER BY id", (user_id,)
    ).fetchall()


def substituir_preferencias(conn, user_id, itens, esperadas=None):
    """Valida todos os itens antes de substituir as preferências em uma transação."""
    if not conn.execute("SELECT id FROM usuarios WHERE id = %s FOR UPDATE", (user_id,)).fetchone():
        raise LookupError("Leitor não encontrado.")
    if esperadas is not None and preferencias(conn, user_id) != esperadas:
        raise RuntimeError("As preferências mudaram desde o carregamento. Carregue novamente antes de salvar.")
    normalizados = []
    for item in itens:
        tipo, valor = item["tipo"], item["valor"].strip()
        if tipo not in ("genero", "livro") or not valor:
            raise ValueError("Informe um tipo válido e um valor não vazio.")
        coluna = "genero" if tipo == "genero" else "titulo"
        resultado = conn.execute(
            f"SELECT {coluna} AS valor FROM acervo WHERE lower({coluna}) = lower(%s) LIMIT 1", (valor,)
        ).fetchone()
        if not resultado:
            raise ValueError("O valor informado não existe no acervo.")
        item_validado = {"tipo": tipo, "valor": resultado["valor"]}
        if item_validado in normalizados:
            raise ValueError("Preferência duplicada.")
        normalizados.append(item_validado)
    conn.execute("DELETE FROM preferencias WHERE user_id = %s", (user_id,))
    for item in normalizados:
        conn.execute("INSERT INTO preferencias (user_id, tipo, valor) VALUES (%s, %s, %s)",
                     (user_id, item["tipo"], item["valor"]))
    return normalizados
