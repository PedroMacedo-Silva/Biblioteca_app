# Pacote do aluno — Biblioteca Escolar

O contrato da prova está em `enunciado.html`. Abra esse arquivo no navegador: as setas passam os slides. Este pacote é uma base. Você pode completá-lo ou montar o sistema do zero, com as mesmas rotas, o mesmo seed e o mesmo PDF.

O RAG do PDF é o da aula: chunks, embeddings e similaridade de cosseno, com FAISS ou Qdrant.

## Subir

Na pasta `pacote_aluno`, com Docker e Python 3.11 ou mais novo:

```powershell
docker compose up -d
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

Se a política do PowerShell bloquear o `Activate.ps1`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Abra http://127.0.0.1:8000

Preencha `LANGSMITH_API_KEY` no `.env` quando for observar um turno. O arquivo `.env` fica na sua máquina.

Se o Postgres subir sem as tabelas, recrie o volume local e suba de novo:

```powershell
docker compose down -v
docker compose up -d
```

## O que já responde

- `GET /health` devolve `{"status": "ok"}`.
- As três telas abrem pelo menu: Entrar, Chat, Preferências.
- Login, chat e preferências chamam as rotas. Enquanto o corpo não existir, a tela mostra `Erro 501: Rota ainda não implementada.`

Para ver esse erro: entre com usuário e senha; no chat, escreva uma mensagem e envie; em preferências, informe um id (1 ou 2), carregue, e use Salvar. Sem sessão, o chat envia `user_id` nulo e a rota também responde 501.

O Mongo sobe sem coleção. As tabelas e os dois leitores estão em `sql/001_schema.sql`. O PDF da biblioteca está em `material/informacoes_biblioteca.pdf`.
