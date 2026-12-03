# Pacote do aluno — Biblioteca Escolar

O contrato da prova está em `enunciado.html`. Abra esse arquivo no navegador: as setas passam os slides. Este pacote é uma base. Você pode completá-lo ou montar o sistema do zero, com as mesmas rotas, o mesmo seed e o mesmo PDF.

O RAG do PDF é o da aula: chunks, embeddings e similaridade de cosseno, com FAISS ou Qdrant.

## Subir

Na raiz do projeto, com Docker e Python 3.11 ou mais novo:

```powershell
docker compose up -d
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Se a política do PowerShell bloquear o `Activate.ps1`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Preencha o `.env` com as conexões dos bancos, `GEMINI_API_KEY`, `GROQ_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY` e `LANGSMITH_API_KEY`. Para o PostgreSQL do Compose, o usuário e a senha de exemplo estão no `docker-compose.yml`. As tabelas adicionais são criadas na inicialização; veja `sql/README.md`.

```powershell
uvicorn app.main:app --reload
```

Abra http://127.0.0.1:8000

Preencha `LANGSMITH_API_KEY` no `.env` quando for observar um turno. O arquivo `.env` fica na sua máquina.

Se as tabelas iniciais não estiverem presentes, consulte `sql/README.md` antes de alterar dados do banco.

## Funcionalidades

- Login dos leitores do seed e preferências individuais.
- Chat com consulta ao acervo, informações do PDF e memória no MongoDB.
- Empréstimos e fila de espera; estruturas adicionais descritas em `sql/README.md`.
