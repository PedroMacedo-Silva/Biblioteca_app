-- Schema e dados mocados da biblioteca escolar.
-- Os dois leitores nascem sem linha em preferencias.

SET client_encoding = 'UTF8';

CREATE TABLE usuarios (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario TEXT NOT NULL UNIQUE,
    senha TEXT NOT NULL,
    nome TEXT NOT NULL
);

CREATE TABLE preferencias (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES usuarios (id),
    tipo TEXT NOT NULL CHECK (tipo IN ('genero', 'livro')),
    valor TEXT NOT NULL,
    UNIQUE (user_id, tipo, valor)
);

CREATE TABLE acervo (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    titulo TEXT NOT NULL,
    autor TEXT NOT NULL,
    genero TEXT NOT NULL,
    disponibilidade TEXT NOT NULL CHECK (disponibilidade IN ('disponivel', 'emprestado'))
);

CREATE INDEX preferencias_user_id_idx ON preferencias (user_id);
CREATE INDEX acervo_genero_idx ON acervo (genero);

INSERT INTO usuarios (usuario, senha, nome) VALUES
    ('ana', 'ana123', 'Ana'),
    ('bruno', 'bruno123', 'Bruno');

INSERT INTO acervo (titulo, autor, genero, disponibilidade) VALUES
    ('Dom Casmurro', 'Machado de Assis', 'clássico', 'disponivel'),
    ('Memórias Póstumas de Brás Cubas', 'Machado de Assis', 'clássico', 'emprestado'),
    ('O Cortiço', 'Aluísio Azevedo', 'clássico', 'disponivel'),
    ('Vidas Secas', 'Graciliano Ramos', 'clássico', 'emprestado'),
    ('Capitães da Areia', 'Jorge Amado', 'romance', 'disponivel'),
    ('Extraordinário', 'R. J. Palacio', 'romance', 'disponivel'),
    ('A Culpa é das Estrelas', 'John Green', 'romance', 'emprestado'),
    ('A Menina que Roubava Livros', 'Markus Zusak', 'romance', 'disponivel'),
    ('O Pequeno Príncipe', 'Antoine de Saint-Exupéry', 'fantasia', 'disponivel'),
    ('O Hobbit', 'J. R. R. Tolkien', 'fantasia', 'disponivel'),
    ('Harry Potter e a Pedra Filosofal', 'J. K. Rowling', 'fantasia', 'emprestado'),
    ('Coraline', 'Neil Gaiman', 'fantasia', 'disponivel'),
    ('Percy Jackson e o Ladrão de Raios', 'Rick Riordan', 'fantasia', 'emprestado'),
    ('Duna', 'Frank Herbert', 'ficção científica', 'disponivel'),
    ('Fundação', 'Isaac Asimov', 'ficção científica', 'disponivel'),
    ('Neuromancer', 'William Gibson', 'ficção científica', 'emprestado'),
    ('Kindred', 'Octavia E. Butler', 'ficção científica', 'disponivel'),
    ('Turma da Mônica: Uma Aventura no Tempo', 'Mauricio de Sousa', 'quadrinhos', 'disponivel'),
    ('Sandman: Prelúdios e Noturnos', 'Neil Gaiman', 'quadrinhos', 'disponivel'),
    ('Watchmen', 'Alan Moore', 'quadrinhos', 'emprestado'),
    ('O Diário de Anne Frank', 'Anne Frank', 'biografia', 'disponivel'),
    ('Eu sou Malala', 'Malala Yousafzai', 'biografia', 'disponivel'),
    ('Sapiens', 'Yuval Noah Harari', 'divulgação', 'disponivel');
