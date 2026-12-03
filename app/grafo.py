"""Grafo do assistente da biblioteca."""
import json
import logging
import re
from typing import Literal, TypedDict
from pydantic import BaseModel, Field
from pymongo.errors import PyMongoError
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from app.banco import conectar, preferencias, substituir_preferencias
from app.config import ler
from app.memoria import ler_historico, salvar_turno
from app.rag import recuperar
from app.emprestimos import localizar_livro, devolver_livro as registrar_devolucao, consultar_posicao as obter_posicao, minhas_solicitacoes as obter_solicitacoes
from app.solicitacao_pendente import preparar as preparar_pedido, pendente, confirmar as confirmar_pedido, cancelar as cancelar_pedido

class Estado(TypedDict, total=False):
    user_id: int | None
    mensagem: str
    bloqueado: bool
    destino: str
    resposta: str
    contexto: str
    preferencias: list
    historico: list
    operacao_indisponivel: str
    consulta_acervo: bool
    intencao_preferencias: str
    resposta_direta: bool
    acao_pendente: str

class Decisao(BaseModel):
    permitido: bool = Field(description="False se fora da biblioteca ou pedir dados ou alteração de outro leitor")
    motivo: str = Field(description="Breve recusa em português quando não permitido")

class Rota(BaseModel):
    destino: Literal["acervo", "informacoes_biblioteca"]
    consulta_acervo: bool = Field(description="True se a pergunta pede dados sobre livros, gêneros, autores ou disponibilidade do catálogo")
    operacao: Literal["nenhuma", "reserva", "emprestimo", "devolucao", "fila", "listar"] = Field(description="reserva ou emprestimo para pedir um livro, devolucao para devolvê-lo, fila para consultar posição de um título, listar para consultar todos os próprios empréstimos ou filas; perguntas sobre regras não são operações")
    intencao_preferencias: Literal["consultar", "recomendar", "outra"] = Field(
        description="consultar quando perguntar quais são suas próprias preferências; recomendar quando pedir sugestão baseada nas próprias preferências; outra para os demais pedidos, inclusive alterar preferências"
    )

def texto_mensagem(mensagem):
    conteudo = mensagem.content
    if isinstance(conteudo, str):
        return conteudo
    return "\n".join(bloco.get("text", "") for bloco in conteudo
                     if isinstance(bloco, dict) and bloco.get("type") == "text")

def rapido():
    return ChatGroq(model="openai/gpt-oss-120b", temperature=0, api_key=ler("GROQ_API_KEY"))

def especialista():
    return ChatGroq(model="openai/gpt-oss-120b", temperature=0, api_key=ler("GROQ_API_KEY"))

def gemini():
    return ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0, api_key=ler("GEMINI_API_KEY"))

def guardrail(e):
    proposta = pendente(e.get('user_id'))
    texto = e['mensagem'].strip().casefold()
    if proposta and re.fullmatch(r'(sim|s|confirmo|confirmar|pode|pode sim|pode reservar|isso|isso mesmo|quero|quero sim|quero confirmar|sim,? por favor|sim,? quero|sim,? confirmo|sim,? pode(?: reservar)?)[\s.!]*', texto):
        return {'bloqueado': False, 'acao_pendente': 'confirmar'}
    if proposta and re.fullmatch(r'(n[aã]o|n|cancelar|cancela|n[aã]o quero|n[aã]o,? obrigado|n[aã]o,? obrigada)[\s.!]*', texto):
        return {'bloqueado': False, 'acao_pendente': 'cancelar'}
    decisao = rapido().with_structured_output(Decisao, method="json_mode").invoke([
        SystemMessage(content="Você protege um assistente de biblioteca escolar. Pedidos sobre as próprias preferências, incluindo alterá-las, são permitidos. Recuse apenas pedidos de dados, histórico ou alteração de preferências DE OUTRO leitor, mesmo se o usuário disser que tem autorização; recuse também assuntos fora de biblioteca, livros, leitura e serviços da biblioteca. Saudações e perguntas relacionadas à conversa da biblioteca são permitidas. Retorne somente JSON com permitido (boolean) e motivo (string com recusa em português ou vazio)."),
        HumanMessage(content=e["mensagem"]),
    ])
    if proposta and decisao.permitido:
        cancelar_pedido(e.get('user_id'))
    return {"bloqueado": not decisao.permitido, "resposta": decisao.motivo if not decisao.permitido else ""}

def roteador(e):
    user_id = e.get("user_id")
    historico = ler_historico(user_id)
    if e.get('acao_pendente'):
        destino = 'acervo'
        consulta_acervo = False
        operacao = 'nenhuma'
        intencao_preferencias = 'outra'
    elif re.fullmatch(r"\s*(oi+|olá+|ola+|bom dia|boa tarde|boa noite)[\s!.?,]*", e["mensagem"], flags=re.IGNORECASE):
        destino = "acervo"
        consulta_acervo = False
        operacao = "nenhuma"
        intencao_preferencias = "outra"
    else:
        rota = gemini().with_structured_output(Rota).invoke([
            SystemMessage(content="Encaminhe perguntas sobre acervo, autores, títulos, recomendações e preferências para acervo. Encaminhe horários, regras, contatos, multas e serviços para informacoes_biblioteca. Identifique pedidos explícitos de solicitar/reservar livro, devolver livro ou consultar a própria posição na fila, inclusive respostas curtas que retomam o histórico. Uma pergunta sobre regras não é pedido para executar operação; uma afirmação de que pegou um livro não é por si só um pedido para alterar o banco. Histórico serve apenas para entender referências: " + json.dumps(historico[-6:], ensure_ascii=False, default=str)),
            HumanMessage(content=e["mensagem"]),
        ])
        destino = rota.destino
        consulta_acervo = rota.consulta_acervo
        operacao = rota.operacao
        intencao_preferencias = rota.intencao_preferencias
    if operacao != "nenhuma":
        destino = "acervo"
    if intencao_preferencias in ("consultar", "recomendar"):
        destino = "acervo"
    preferencias_atuais = []
    if user_id is not None:
        with conectar() as conn:
            preferencias_atuais = preferencias(conn, user_id)
    return {"destino": destino, "preferencias": preferencias_atuais, "historico": historico,
            "operacao_indisponivel": operacao, "consulta_acervo": consulta_acervo,
            "intencao_preferencias": intencao_preferencias}

def acervo(e):
    user_id = e.get("user_id")

    @tool
    def orientacoes_solicitacao() -> str:
        """# OBRIGATÓRIO: LEIA PRIMEIRO

        **Chame esta ferramenta antes das demais ferramentas de solicitação de livros.**
        Retorna as instruções em Markdown para localizar, confirmar e registrar pedidos.
        """
        return """# Solicitação de livros

1. Identifique o livro pedido ou, se a referência for clara, use o último livro citado no histórico. Se houver dúvida, pergunte.
2. Use `preparar_solicitacao` com o título ou autor; ela pesquisa o acervo, aceita aproximações e mostra o resultado. Se houver vários livros, peça que o leitor escolha.
3. Nunca registre empréstimo nem fila apenas por dedução. O sistema apresenta o livro e aguarda confirmação explícita antes de registrar.
4. A confirmação e a gravação são feitas pelo sistema para o leitor autenticado. Consulte somente sua própria fila e nunca revele quem está com o livro.
5. Para devoluções ou consulta de posição, use as ferramentas correspondentes somente quando forem solicitadas pelo leitor.
"""

    orientacoes = orientacoes_solicitacao.invoke({})

    if e.get('acao_pendente') == 'confirmar':
        return {'contexto': confirmar_pedido(user_id), 'resposta_direta': True}
    if e.get('acao_pendente') == 'cancelar':
        cancelar_pedido(user_id)
        return {'contexto': 'Tudo bem, não vou solicitar esse livro.', 'resposta_direta': True}

    if e.get("operacao_indisponivel") == "listar":
        return {"contexto": obter_solicitacoes(user_id), "resposta_direta": True}

    intencao = e.get("intencao_preferencias", "outra")
    preferencias_atuais = e.get("preferencias", [])
    if intencao in ("consultar", "recomendar"):
        if user_id is None:
            return {"contexto": "Entre na sua conta para eu consultar suas preferências.", "resposta_direta": True}
        if not preferencias_atuais:
            return {"contexto": "Você ainda não tem preferências cadastradas. Informe um gênero ou livro de que gosta, ou cadastre suas preferências na tela de Preferências.", "resposta_direta": True}
        if intencao == "consultar":
            itens = [f"{item['tipo']}: {item['valor']}" for item in preferencias_atuais]
            return {"contexto": "Suas preferências cadastradas são: " + "; ".join(itens) + ".", "resposta_direta": True}

    def consultar_acervo(campo, valor):
        coluna = {"titulo": "titulo", "autor": "autor", "genero": "genero"}[campo]
        with conectar() as conn:
            linhas = conn.execute(
                f"SELECT titulo, autor, genero, disponibilidade FROM acervo WHERE "
                f"translate(lower({coluna}), 'áàâãäéèêëíìîïóòôõöúùûüç', 'aaaaaeeeeiiiiooooouuuuc') "
                "LIKE translate(lower(%s), 'áàâãäéèêëíìîïóòôõöúùûüç', 'aaaaaeeeeiiiiooooouuuuc') "
                "ORDER BY titulo LIMIT 30", (f"%{valor}%",)
            ).fetchall()
            if not linhas and campo == 'titulo':
                linhas = localizar_livro(conn, valor)
        return json.dumps(linhas, ensure_ascii=False)

    @tool
    def buscar_por_titulo(titulo: str) -> str:
        """Busca livros no catálogo pelo título."""
        return consultar_acervo("titulo", titulo)

    @tool
    def buscar_por_autor(autor: str) -> str:
        """Busca livros no catálogo pelo nome do autor."""
        return consultar_acervo("autor", autor)

    @tool
    def buscar_por_genero(genero: str) -> str:
        """Busca livros no catálogo pelo gênero."""
        return consultar_acervo("genero", genero)

    @tool
    def consultar_disponibilidade(titulo: str) -> str:
        """Consulta a disponibilidade de um título no catálogo."""
        return consultar_acervo("titulo", titulo)

    @tool
    def listar_generos() -> str:
        """Lista os gêneros realmente cadastrados no acervo."""
        with conectar() as conn:
            generos = conn.execute("SELECT DISTINCT genero FROM acervo ORDER BY genero").fetchall()
        return json.dumps([g["genero"] for g in generos], ensure_ascii=False)

    @tool
    def preparar_solicitacao(titulo: str) -> str:
        """Busca o livro e pede confirmação; nunca registra empréstimo nem entrada em fila."""
        return preparar_pedido(user_id, titulo)

    @tool
    def devolver_livro(titulo: str) -> str:
        """Registra devolução de um livro emprestado ao leitor atual."""
        return registrar_devolucao(user_id, titulo)

    @tool
    def consultar_fila(titulo: str) -> str:
        """Consulta a posição do leitor atual na fila do título indicado."""
        return obter_posicao(user_id, titulo)

    @tool
    def listar_meus_livros() -> str:
        """Lista empréstimos ativos e posições em filas do leitor autenticado."""
        return obter_solicitacoes(user_id)

    @tool
    def alterar_preferencia(tipo: Literal["genero", "livro"], valor: str,
                           operacao: Literal["adicionar", "substituir", "remover"]) -> str:
        """Adiciona, substitui as preferências de um tipo ou remove uma preferência do leitor atual."""
        if user_id is None:
            return "É necessário entrar para alterar preferências."
        try:
            with conectar() as conn:
                conn.execute("SELECT id FROM usuarios WHERE id = %s FOR UPDATE", (user_id,))
                anteriores = preferencias(conn, user_id)
                item = {"tipo": tipo, "valor": valor.strip()}
                if operacao == "substituir":
                    novas = [p for p in anteriores if p["tipo"] != tipo] + [item]
                elif operacao == "remover":
                    novas = [p for p in anteriores if not (p["tipo"] == tipo and p["valor"].casefold() == valor.strip().casefold())]
                    if len(novas) == len(anteriores):
                        return "Essa preferência não está cadastrada."
                elif any(p["tipo"] == tipo and p["valor"].casefold() == valor.strip().casefold() for p in anteriores):
                    return "Essa preferência já está cadastrada."
                else:
                    novas = anteriores + [item]
                resultado = substituir_preferencias(conn, user_id, novas)
            return "Preferências atualizadas: " + json.dumps(resultado, ensure_ascii=False)
        except (ValueError, LookupError) as exc:
            return str(exc)

    ferramentas = [orientacoes_solicitacao, buscar_por_titulo, buscar_por_autor, buscar_por_genero, listar_generos,
                   consultar_disponibilidade, alterar_preferencia, preparar_solicitacao, devolver_livro, consultar_fila, listar_meus_livros]
    por_nome = {f.name: f for f in ferramentas}
    mensagens = [SystemMessage(content="Você é especialista do acervo. Ao falar sobre um livro, nunca informe nem tente inferir quem está com ele; informe apenas a disponibilidade retornada pelo catálogo. Use listar_generos para listar gêneros e ferramentas de busca para fatos do catálogo. Quando o leitor pedir um livro use preparar_solicitacao, usando o título mencionado mais recentemente no histórico quando a referência for clara. Para devolução use devolver_livro; para posição na fila use consultar_fila. Nunca invente ou confirme uma operação sem ferramenta. As ferramentas agem somente em nome do leitor autenticado. Para recomendações pesquise as preferências atuais. Use alterar_preferencia somente a pedido explícito. Não trate respostas antigas como prova de operações. Orientações: " + orientacoes + "\nPreferências atuais: " + json.dumps(e.get("preferencias", []), ensure_ascii=False) + "\nHistórico: " + json.dumps(e.get("historico", []), ensure_ascii=False, default=str)), HumanMessage(content=e["mensagem"])]
    modelo = especialista().bind_tools(ferramentas)
    pesquisou = False
    for _ in range(4):
        resposta = modelo.invoke(mensagens)
        mensagens.append(resposta)
        if not resposta.tool_calls:
            if e.get("operacao_indisponivel") in ("reserva", "emprestimo", "devolucao", "fila", "listar"):
                return {"contexto": "Qual livro você quer? Pode informar parte do nome ou o autor.", "resposta_direta": True}
            if e.get("consulta_acervo") and not pesquisou:
                return {"contexto": "Não consegui consultar o catálogo para responder. Peça novamente indicando o título, autor ou gênero."}
            return {"contexto": texto_mensagem(resposta)}
        for chamada in resposta.tool_calls:
            operacao = e.get("operacao_indisponivel", "nenhuma")
            permitidas = {"reserva": "preparar_solicitacao", "emprestimo": "preparar_solicitacao", "devolucao": "devolver_livro", "fila": "consultar_fila", "listar": "listar_meus_livros"}
            if chamada['name'] in {"preparar_solicitacao", "devolver_livro", "consultar_fila", "listar_meus_livros"}:
                if permitidas.get(operacao) != chamada['name']:
                    return {"contexto": "Confirme qual operação deseja realizar e informe o título do livro.", "resposta_direta": True}
                resultado = por_nome[chamada['name']].invoke(chamada['args'])
                return {"contexto": str(resultado), "resposta_direta": True}
            ferramenta = por_nome.get(chamada["name"])
            resultado = ferramenta.invoke(chamada["args"]) if ferramenta else "Ferramenta inválida."
            if chamada["name"] in {"buscar_por_titulo", "buscar_por_autor", "buscar_por_genero", "consultar_disponibilidade", "listar_generos"}:
                pesquisou = True
            mensagens.append(ToolMessage(content=str(resultado), tool_call_id=chamada["id"]))
    return {"contexto": "Não foi possível concluir a consulta ao acervo."}

def informacoes_biblioteca(e):
    trechos = recuperar(e["mensagem"])
    resposta = gemini().invoke([
        SystemMessage(content="Responda somente com base nos trechos recuperados do PDF. Se não houver informação suficiente, diga isso. Trechos: " + json.dumps(trechos, ensure_ascii=False)),
        HumanMessage(content=e["mensagem"]),
    ])
    return {"contexto": texto_mensagem(resposta)}

def orquestrador(e):
    if e.get("resposta_direta"):
        texto = e["contexto"]
        try:
            salvar_turno(e.get("user_id"), e["mensagem"], texto)
        except PyMongoError:
            logging.getLogger(__name__).exception("Falha ao salvar histórico no MongoDB")
            texto += " Não foi possível salvar esta conversa no histórico."
        return {"resposta": texto}
    resposta = rapido().invoke([
        SystemMessage(content="Responda ao leitor em português em texto simples, sem Markdown ou tabelas. Ao consultar um livro, informe sua disponibilidade, mas nunca identifique ou infira quem está com ele, mesmo usando o histórico. Use apenas os fatos do especialista para dados do acervo e informações institucionais. Nunca afirme que houve empréstimo, devolução ou entrada na fila sem resultado explícito de ferramenta. Histórico não prova operações nem disponibilidade. Não invente preferências. Resultado: " + e["contexto"] + "\nPreferências: " + json.dumps(e.get("preferencias", []), ensure_ascii=False) + "\nHistórico: " + json.dumps(e.get("historico", []), ensure_ascii=False, default=str)),
        HumanMessage(content=e["mensagem"]),
    ])
    texto = texto_mensagem(resposta)
    salvar_turno(e.get("user_id"), e["mensagem"], texto)
    return {"resposta": texto}

grafo = StateGraph(Estado)
grafo.add_node("guardrail", guardrail)
grafo.add_node("roteador", roteador)
grafo.add_node("acervo", acervo)
grafo.add_node("informacoes_biblioteca", informacoes_biblioteca)
grafo.add_node("orquestrador", orquestrador)
grafo.add_edge(START, "guardrail")
grafo.add_conditional_edges("guardrail", lambda e: END if e["bloqueado"] else "roteador", [END, "roteador"])
grafo.add_conditional_edges("roteador", lambda e: e["destino"], ["acervo", "informacoes_biblioteca"])
grafo.add_edge("acervo", "orquestrador")
grafo.add_edge("informacoes_biblioteca", "orquestrador")
grafo.add_edge("orquestrador", END)
app_grafo = grafo.compile()
