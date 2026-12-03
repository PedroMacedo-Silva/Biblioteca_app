"""Prepara uma solicitação e aguarda confirmação antes de alterar o SQL."""
from datetime import datetime, timedelta, timezone
import logging

from app.banco import conectar
from app.emprestimos import localizar_livro, solicitar_livro
from app.memoria import colecao


def _pendentes():
    return colecao().database['solicitacoes_pendentes']


def pendente(user_id):
    if user_id is None:
        return None
    return _pendentes().find_one({'_id': user_id, 'expira': {'$gt': datetime.now(timezone.utc)}})


def cancelar(user_id):
    if user_id is not None:
        _pendentes().delete_one({'_id': user_id})


def preparar(user_id, titulo):
    if user_id is None:
        return 'Entre na sua conta para solicitar um livro.'
    with conectar() as conn:
        livros = localizar_livro(conn, titulo)
    if not livros:
        return 'Não encontrei esse livro. Você pode tentar outro nome ou informar o autor?'
    if len(livros) > 1:
        opcoes = '; '.join(f"{livro['titulo']} — {livro['autor']}" for livro in livros[:10])
        return f'Encontrei mais de um livro: {opcoes}. Qual deles você quer?'
    livro = livros[0]
    _pendentes().replace_one({'_id': user_id}, {
        '_id': user_id, 'titulo': livro['titulo'], 'livro_id': livro['id'],
        'disponibilidade': livro['disponibilidade'],
        'expira': datetime.now(timezone.utc) + timedelta(minutes=15),
    }, upsert=True)
    if livro['disponibilidade'] == 'disponivel':
        explicacao = 'Está disponível. Se você confirmar, vou registrar o empréstimo, respeitando o limite de três livros.'
    else:
        explicacao = 'Está emprestado. Se você confirmar, vou verificar sua entrada na fila de espera.'
    return f"Encontrei {livro['titulo']}, de {livro['autor']}. {explicacao} Quer continuar? Responda sim ou não."


def confirmar(user_id):
    if user_id is None:
        return 'Entre na sua conta para solicitar um livro.'
    proposta = _pendentes().find_one_and_delete({'_id': user_id, 'expira': {'$gt': datetime.now(timezone.utc)}})
    if not proposta:
        return 'Não há solicitação aguardando confirmação. Qual livro você quer?'
    try:
        return solicitar_livro(user_id, proposta['titulo'], proposta['disponibilidade'], proposta['livro_id'])
    except Exception:
        logging.getLogger(__name__).exception('Falha ao registrar solicitação de livro')
        return 'Não consegui concluir a solicitação. Confira seus empréstimos e sua fila antes de tentar novamente.'
