# Arquivos do banco de dados

- `001_schema.sql` é o esquema e o conjunto de dados iniciais fornecidos na atividade. Ele cria as tabelas de usuários, preferências e acervo, além dos dois leitores e dos livros. Execute-o apenas ao preparar um banco novo e vazio: ele não foi feito para ser executado novamente sobre as tabelas existentes.
- `002_emprestimos_e_fila.sql` acrescenta as tabelas de empréstimos e fila de espera e seus índices. Ele preserva as tabelas e os dados do arquivo 001 e pode ser executado mais de uma vez. A aplicação também o executa automaticamente na inicialização; o usuário PostgreSQL configurado precisa ter permissão para criar tabelas e índices.

Para preparar a base, crie o banco `biblioteca`, execute o arquivo 001 nesse banco e configure a conexão local da aplicação. Ao iniciar a API, o arquivo 002 será aplicado. Caso a conta da aplicação não tenha permissão para criar as estruturas, um responsável pelo banco pode executar o 002 depois do 001.

Os livros que já estão marcados como emprestados no arquivo 001 não têm um leitor associado. O arquivo 002 mantém esses registros como estão: não sorteia leitores nem altera a disponibilidade. Para esses exemplares, uma devolução sem vínculo deve ser regularizada pela biblioteca.
