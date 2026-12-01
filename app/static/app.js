/* Telas da biblioteca. Cada ação chama a rota e mostra o erro se ela ainda não responde. */

const CHAVE = "biblioteca.leitor";

const telas = {
  login: document.querySelector("#tela-login"),
  chat: document.querySelector("#tela-chat"),
  preferencias: document.querySelector("#tela-preferencias"),
};

const botoes = [...document.querySelectorAll("[data-abre]")];
const leitorAtual = document.querySelector("#leitor-atual");
const botaoSair = document.querySelector("#sair");
const conversa = document.querySelector("#conversa");
const prefLista = document.querySelector("#pref-lista");
const prefVazio = document.querySelector("#pref-vazio");

let itens = [];

function leitor() {
  try {
    return JSON.parse(sessionStorage.getItem(CHAVE) || "null");
  } catch (_erro) {
    return null;
  }
}

function guardarLeitor(dados) {
  sessionStorage.setItem(CHAVE, JSON.stringify(dados));
  pintarSessao();
}

function pintarSessao() {
  const atual = leitor();
  if (!atual) {
    leitorAtual.textContent = "Ninguém entrou";
    botaoSair.hidden = true;
    return;
  }
  const nome = atual.nome || atual.usuario || "Leitor";
  leitorAtual.textContent = `${nome} · id ${atual.id}`;
  botaoSair.hidden = false;
  document.querySelector("#pref-id").value = atual.id;
}

function mostrar(nome) {
  for (const [chave, secao] of Object.entries(telas)) {
    secao.hidden = chave !== nome;
  }
  for (const botao of botoes) {
    if (botao.dataset.abre === nome) botao.setAttribute("aria-current", "page");
    else botao.removeAttribute("aria-current");
  }
  const titulo = telas[nome].querySelector("h1");
  if (titulo) titulo.focus();
}

function mostrarErro(id, mensagem) {
  const caixa = document.querySelector(id);
  caixa.hidden = false;
  caixa.textContent = mensagem;
}

function limparErro(id) {
  const caixa = document.querySelector(id);
  caixa.hidden = true;
  caixa.textContent = "";
}

function textoDoErro(status, corpo) {
  if (corpo && typeof corpo === "object" && "detail" in corpo) {
    const detalhe = corpo.detail;
    const texto = typeof detalhe === "string" ? detalhe : JSON.stringify(detalhe);
    return `Erro ${status}: ${texto}`;
  }
  if (typeof corpo === "string" && corpo.trim()) return `Erro ${status}: ${corpo}`;
  return `Erro ${status}`;
}

async function chamar(url, opcoes) {
  const resposta = await fetch(url, {
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    ...opcoes,
  });
  const texto = await resposta.text();
  let corpo = texto;
  if (texto) {
    try {
      corpo = JSON.parse(texto);
    } catch (_erro) {
      corpo = texto;
    }
  }
  if (!resposta.ok) {
    throw new Error(textoDoErro(resposta.status, corpo));
  }
  return corpo;
}

function desenharItens() {
  prefLista.replaceChildren();
  prefVazio.hidden = itens.length > 0;
  itens.forEach((item, indice) => {
    const li = document.createElement("li");
    const texto = document.createElement("span");
    texto.textContent = `${item.tipo}: ${item.valor}`;
    const remover = document.createElement("button");
    remover.type = "button";
    remover.textContent = "Remover";
    remover.addEventListener("click", () => {
      itens.splice(indice, 1);
      desenharItens();
    });
    li.append(texto, remover);
    prefLista.append(li);
  });
}

function balao(classe, texto) {
  const vazio = conversa.querySelector(".vazio");
  if (vazio) vazio.remove();
  const p = document.createElement("p");
  p.className = `balao ${classe}`;
  p.textContent = texto;
  conversa.append(p);
  conversa.scrollTop = conversa.scrollHeight;
}

botoes.forEach((botao) => {
  botao.addEventListener("click", () => mostrar(botao.dataset.abre));
});

botaoSair.addEventListener("click", () => {
  sessionStorage.removeItem(CHAVE);
  pintarSessao();
  mostrar("login");
});

document.querySelector("#form-login").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  limparErro("#erro-login");
  const botao = evento.target.querySelector("button");
  botao.disabled = true;
  try {
    const corpo = await chamar("/login", {
      method: "POST",
      body: JSON.stringify({
        usuario: document.querySelector("#usuario").value.trim(),
        senha: document.querySelector("#senha").value,
      }),
    });
    if (!corpo || typeof corpo.id === "undefined" || corpo.id === null) {
      mostrarErro("#erro-login", "A rota não devolveu o id.");
      return;
    }
    guardarLeitor({
      id: corpo.id,
      nome: corpo.nome || "",
      usuario: document.querySelector("#usuario").value.trim(),
    });
    mostrar("chat");
  } catch (erro) {
    mostrarErro("#erro-login", erro.message || "Falha ao chamar POST /login.");
  } finally {
    botao.disabled = false;
  }
});

document.querySelector("#form-chat").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  limparErro("#erro-chat");
  const botao = evento.target.querySelector("button");
  const campo = document.querySelector("#mensagem");
  const mensagem = campo.value.trim();
  const atual = leitor();
  botao.disabled = true;
  balao("balao-usuario", mensagem);
  try {
    const corpo = await chamar("/chat", {
      method: "POST",
      body: JSON.stringify({
        user_id: atual ? atual.id : null,
        mensagem,
      }),
    });
    const resposta = corpo && typeof corpo.resposta === "string" ? corpo.resposta : "";
    if (!resposta) {
      mostrarErro("#erro-chat", "A rota não devolveu o campo resposta.");
      return;
    }
    balao("balao-resposta", resposta);
    campo.value = "";
  } catch (erro) {
    mostrarErro("#erro-chat", erro.message || "Falha ao chamar POST /chat.");
  } finally {
    botao.disabled = false;
  }
});

document.querySelector("#form-carregar").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  limparErro("#erro-preferencias");
  mostrarStatus("");
  const id = document.querySelector("#pref-id").value.trim();
  const botao = evento.target.querySelector("button");
  botao.disabled = true;
  try {
    const corpo = await chamar(`/leitores/${encodeURIComponent(id)}/preferencias`);
    if (!corpo || !Array.isArray(corpo.preferencias)) {
      mostrarErro("#erro-preferencias", "A rota não devolveu a lista preferencias.");
      return;
    }
    itens = corpo.preferencias.map((item) => ({
      tipo: item.tipo,
      valor: item.valor,
    }));
    desenharItens();
  } catch (erro) {
    mostrarErro("#erro-preferencias", erro.message || "Falha ao chamar GET /leitores/{id}/preferencias.");
  } finally {
    botao.disabled = false;
  }
});

document.querySelector("#form-item").addEventListener("submit", (evento) => {
  evento.preventDefault();
  limparErro("#erro-preferencias");
  const tipo = document.querySelector("#pref-tipo").value;
  const valor = document.querySelector("#pref-valor").value.trim();
  if (!valor) return;
  const repetido = itens.some((item) => item.tipo === tipo && item.valor === valor);
  if (!repetido) itens.push({ tipo, valor });
  document.querySelector("#pref-valor").value = "";
  desenharItens();
});

function mostrarStatus(mensagem) {
  const caixa = document.querySelector("#status-preferencias");
  caixa.hidden = !mensagem;
  caixa.textContent = mensagem || "";
}

document.querySelector("#pref-salvar").addEventListener("click", async () => {
  limparErro("#erro-preferencias");
  mostrarStatus("");
  const id = document.querySelector("#pref-id").value.trim();
  if (!id) {
    mostrarErro("#erro-preferencias", "Informe o id do leitor.");
    return;
  }
  const botao = document.querySelector("#pref-salvar");
  botao.disabled = true;
  try {
    await chamar(`/leitores/${encodeURIComponent(id)}/preferencias`, {
      method: "PUT",
      body: JSON.stringify({ preferencias: itens }),
    });
    mostrarStatus("Preferências gravadas.");
  } catch (erro) {
    mostrarErro("#erro-preferencias", erro.message || "Falha ao chamar PUT /leitores/{id}/preferencias.");
  } finally {
    botao.disabled = false;
  }
});

pintarSessao();
desenharItens();
