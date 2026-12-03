"""Persistência de empréstimos e fila de espera no PostgreSQL."""

from difflib import SequenceMatcher
import unicodedata

from app.banco import conectar


def _normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFKD', texto.casefold()) if not unicodedata.combining(c)).strip()


def localizar_livro(conn, titulo):
    """Busca um título sem diferenciar maiúsculas ou acentos; não escolhe entre ambiguidades."""
    termo = titulo.strip()
    if not termo:
        return []
    normalizar = "translate(lower({}), 'áàâãäéèêëíìîïóòôõöúùûüç', 'aaaaaeeeeiiiiooooouuuuc')"
    coluna = normalizar.format('titulo')
    parametro = normalizar.format('%s')
    exatos = conn.execute(
        f"SELECT id, titulo, autor, genero, disponibilidade FROM acervo WHERE {coluna} = {parametro} ORDER BY titulo",
        (termo,),
    ).fetchall()
    if exatos:
        return exatos
    parciais = conn.execute(
        f"SELECT id, titulo, autor, genero, disponibilidade FROM acervo WHERE {coluna} LIKE {parametro} ORDER BY titulo LIMIT 11",
        (f"%{termo}%",),
    ).fetchall()
    if parciais:
        return parciais
    autores = conn.execute(
        f"SELECT id, titulo, autor, genero, disponibilidade FROM acervo WHERE {normalizar.format('autor')} LIKE {parametro} ORDER BY titulo LIMIT 11",
        (f"%{termo}%",),
    ).fetchall()
    if autores:
        return autores
    todos = conn.execute("SELECT id, titulo, autor, genero, disponibilidade FROM acervo ORDER BY titulo").fetchall()
    texto = _normalizar(termo)
    if len(texto) < 4:
        return []
    candidatos = []
    for livro in todos:
        nome = _normalizar(livro['titulo'])
        razao = max(SequenceMatcher(None, texto, nome).ratio(),
                    *(SequenceMatcher(None, texto, palavra).ratio() for palavra in nome.split()))
        if razao >= 0.75:
            candidatos.append((razao, livro))
    candidatos.sort(key=lambda item: (-item[0], item[1]['titulo']))
    if not candidatos:
        return []
    melhor = candidatos[0][0]
    return [livro for nota, livro in candidatos if nota >= melhor - 0.08][:10]


def posicao_fila(conn, livro_id, user_id):
    return conn.execute(
        """SELECT posicao FROM (
            SELECT user_id, row_number() OVER (ORDER BY id) AS posicao
            FROM fila_espera WHERE livro_id = %s
        ) fila WHERE user_id = %s""",
        (livro_id, user_id),
    ).fetchone()


def promover_proximo(conn, livro_id):
    """Empresta ao primeiro da fila com menos de três itens, preservando os demais."""
    proximo = conn.execute("""
        SELECT f.id, f.user_id FROM fila_espera f
        WHERE f.livro_id=%s AND
          (SELECT count(*) FROM emprestimos e WHERE e.user_id=f.user_id AND e.devolvido_em IS NULL) < 3
        ORDER BY f.id LIMIT 1
    """, (livro_id,)).fetchone()
    if not proximo:
        return None
    conn.execute("INSERT INTO emprestimos(livro_id,user_id) VALUES (%s,%s)", (livro_id, proximo['user_id']))
    conn.execute("DELETE FROM fila_espera WHERE id=%s", (proximo['id'],))
    conn.execute("UPDATE acervo SET disponibilidade='emprestado' WHERE id=%s", (livro_id,))
    return proximo['user_id']


def solicitar_livro(user_id, titulo, disponibilidade_esperada=None, livro_id_esperado=None):
    if user_id is None:
        return "Entre na sua conta para solicitar um livro."
    with conectar() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(4327811)")
        livros = localizar_livro(conn, titulo)
        if not livros:
            return "Não encontrei esse título no acervo."
        if len(livros) != 1:
            return "Encontrei mais de um título. Informe o título completo: " + "; ".join(l['titulo'] for l in livros[:10]) + "."
        livro = conn.execute("SELECT id, titulo, disponibilidade FROM acervo WHERE id=%s FOR UPDATE", (livros[0]['id'],)).fetchone()
        if livro_id_esperado is not None and livro['id'] != livro_id_esperado:
            return 'O livro encontrado mudou. Peça novamente para conferir antes de confirmar.'
        if livro['disponibilidade'] == 'disponivel':
            promovido = promover_proximo(conn, livro['id'])
            if promovido is not None:
                livro['disponibilidade'] = 'emprestado'
        atual = conn.execute("SELECT user_id FROM emprestimos WHERE livro_id=%s AND devolvido_em IS NULL", (livro['id'],)).fetchone()
        if atual and atual['user_id'] == user_id:
            return f"{livro['titulo']} já está emprestado para você."
        if disponibilidade_esperada is not None and livro['disponibilidade'] != disponibilidade_esperada:
            return f"A disponibilidade de {livro['titulo']} mudou. Peça novamente para conferir as opções antes de confirmar."
        if livro['disponibilidade'] == 'disponivel':
            quantidade = conn.execute("SELECT count(*) AS total FROM emprestimos WHERE user_id=%s AND devolvido_em IS NULL", (user_id,)).fetchone()['total']
            if quantidade >= 3:
                return "Você já tem 3 livros emprestados, que é o limite. Devolva um antes de solicitar outro."
            conn.execute("INSERT INTO emprestimos(livro_id,user_id) VALUES (%s,%s)", (livro['id'], user_id))
            conn.execute("UPDATE acervo SET disponibilidade='emprestado' WHERE id=%s", (livro['id'],))
            return f"{livro['titulo']} foi registrado como emprestado para você."
        existente = posicao_fila(conn, livro['id'], user_id)
        if existente:
            return f"Você já está na posição {existente['posicao']} da fila de {livro['titulo']}."
        conn.execute("INSERT INTO fila_espera(livro_id,user_id) VALUES (%s,%s)", (livro['id'], user_id))
        posicao = posicao_fila(conn, livro['id'], user_id)['posicao']
        return f"{livro['titulo']} está emprestado. Você entrou na fila de espera na posição {posicao}."


def devolver_livro(user_id, titulo):
    if user_id is None:
        return "Entre na sua conta para registrar a devolução."
    with conectar() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(4327811)")
        livros = localizar_livro(conn, titulo)
        if not livros:
            return "Não encontrei esse título no acervo."
        if len(livros) != 1:
            return "Encontrei mais de um título. Informe o título completo: " + "; ".join(l['titulo'] for l in livros[:10]) + "."
        livro = conn.execute("SELECT id, titulo, disponibilidade FROM acervo WHERE id=%s FOR UPDATE", (livros[0]['id'],)).fetchone()
        emprestimo = conn.execute("SELECT id FROM emprestimos WHERE livro_id=%s AND user_id=%s AND devolvido_em IS NULL", (livro['id'],user_id)).fetchone()
        if not emprestimo:
            if livro['disponibilidade'] == 'emprestado' and not conn.execute(
                "SELECT 1 FROM emprestimos WHERE livro_id=%s AND devolvido_em IS NULL", (livro['id'],)
            ).fetchone():
                return f"{livro['titulo']} consta como emprestado, mas não há vínculo de empréstimo registrado no sistema. Procure a biblioteca para regularizar a devolução."
            return f"{livro['titulo']} não consta como emprestado para você; nenhuma devolução foi registrada."
        conn.execute("UPDATE emprestimos SET devolvido_em=now() WHERE id=%s", (emprestimo['id'],))
        conn.execute("UPDATE acervo SET disponibilidade='disponivel' WHERE id=%s", (livro['id'],))
        promovido = promover_proximo(conn, livro['id'])
        novos_para_leitor = []
        disponiveis = conn.execute("""
            SELECT a.id, a.titulo FROM acervo a
            WHERE a.disponibilidade='disponivel' AND EXISTS
                (SELECT 1 FROM fila_espera f WHERE f.livro_id=a.id)
            ORDER BY a.id FOR UPDATE OF a
        """).fetchall()
        for disponivel in disponiveis:
            if promover_proximo(conn, disponivel['id']) == user_id:
                novos_para_leitor.append(disponivel['titulo'])
        adicional = (" Você também recebeu da fila: " + "; ".join(novos_para_leitor) + ".") if novos_para_leitor else ""
        if promovido is not None:
            return f"A devolução de {livro['titulo']} foi registrada. O livro foi emprestado automaticamente ao próximo aluno elegível da fila." + adicional
        return f"A devolução de {livro['titulo']} foi registrada. O livro está disponível." + adicional


def consultar_posicao(user_id, titulo):
    if user_id is None:
        return "Entre na sua conta para consultar sua posição na fila."
    with conectar() as conn:
        livros = localizar_livro(conn, titulo)
        if not livros:
            return "Não encontrei esse título no acervo."
        if len(livros) != 1:
            return "Encontrei mais de um título. Informe o título completo: " + "; ".join(l['titulo'] for l in livros[:10]) + "."
        livro = livros[0]
        posicao = posicao_fila(conn, livro['id'], user_id)
        if posicao:
            return f"Você está na posição {posicao['posicao']} da fila de {livro['titulo']}."
        ativo = conn.execute("SELECT 1 FROM emprestimos WHERE livro_id=%s AND user_id=%s AND devolvido_em IS NULL", (livro['id'], user_id)).fetchone()
        if ativo:
            return f"{livro['titulo']} está emprestado para você; você não está na fila."
        return f"Você não está na fila de {livro['titulo']}."


def minhas_solicitacoes(user_id):
    if user_id is None:
        return "Entre na sua conta para consultar seus empréstimos e sua fila."
    with conectar() as conn:
        livros = conn.execute("""SELECT a.titulo FROM emprestimos e JOIN acervo a ON a.id=e.livro_id
                                WHERE e.user_id=%s AND e.devolvido_em IS NULL ORDER BY e.id""", (user_id,)).fetchall()
        fila = conn.execute("""SELECT titulo, posicao FROM (
            SELECT f.user_id, a.titulo, row_number() OVER (PARTITION BY f.livro_id ORDER BY f.id) AS posicao
            FROM fila_espera f JOIN acervo a ON a.id=f.livro_id
        ) posicoes WHERE user_id=%s ORDER BY titulo""", (user_id,)).fetchall()
    emprestimos = "; ".join(x['titulo'] for x in livros) or "nenhum"
    espera = "; ".join(f"{x['titulo']} (posição {x['posicao']})" for x in fila) or "nenhuma"
    return f"Seus empréstimos: {emprestimos}. Suas posições em filas: {espera}."
