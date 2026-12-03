-- Estruturas adicionais para empréstimos e fila; preserva o acervo existente.
CREATE TABLE IF NOT EXISTS emprestimos (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    livro_id INTEGER NOT NULL REFERENCES acervo(id),
    user_id INTEGER NOT NULL REFERENCES usuarios(id),
    emprestado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    devolvido_em TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS emprestimos_livro_ativo_idx
    ON emprestimos(livro_id) WHERE devolvido_em IS NULL;

CREATE TABLE IF NOT EXISTS fila_espera (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    livro_id INTEGER NOT NULL REFERENCES acervo(id),
    user_id INTEGER NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (livro_id, user_id)
);

CREATE INDEX IF NOT EXISTS fila_espera_ordem_idx ON fila_espera(livro_id, id);
