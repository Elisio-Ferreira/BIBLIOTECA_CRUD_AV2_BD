--- LIMPEZA (permite rodar o script várias vezes)
-- ---------------------------------------------------------------------
DROP VIEW IF EXISTS vw_emprestimos_detalhados CASCADE;
DROP VIEW IF EXISTS vw_livros_disponiveis CASCADE;
DROP VIEW IF EXISTS vw_resumo_categoria CASCADE;
DROP PROCEDURE IF EXISTS sp_registrar_emprestimo(INT, VARCHAR, INT);
DROP PROCEDURE IF EXISTS sp_devolver_livro(INT);
DROP TABLE IF EXISTS emprestimos CASCADE;
DROP TABLE IF EXISTS livros CASCADE;
DROP FUNCTION IF EXISTS fn_livros_estoque() CASCADE;
DROP FUNCTION IF EXISTS fn_emprestimo_saida() CASCADE;
DROP FUNCTION IF EXISTS fn_emprestimo_retorno() CASCADE;
DROP FUNCTION IF EXISTS fn_emprestimo_exclusao() CASCADE;


--- TABELAS ---

CREATE TABLE livros (
    id                    SERIAL PRIMARY KEY,
    titulo                VARCHAR(150) NOT NULL,
    autor                 VARCHAR(100) NOT NULL,
    categoria             VARCHAR(50)  NOT NULL,
    ano_publicacao        INT CHECK (ano_publicacao BETWEEN 1000 AND 2100),
    quantidade_total      INT NOT NULL CHECK (quantidade_total >= 0),
    quantidade_disponivel INT NOT NULL DEFAULT 0 CHECK (quantidade_disponivel >= 0),
    CONSTRAINT ck_disponivel_menor_total CHECK (quantidade_disponivel <= quantidade_total)
);

CREATE TABLE emprestimos (
    id              SERIAL PRIMARY KEY,
    livro_id        INT NOT NULL REFERENCES livros(id) ON DELETE RESTRICT,
    nome_leitor     VARCHAR(100) NOT NULL,
    data_emprestimo DATE NOT NULL DEFAULT CURRENT_DATE,
    data_prevista   DATE NOT NULL,
    data_devolucao  DATE,
    status          VARCHAR(15) NOT NULL DEFAULT 'ATIVO'
                    CHECK (status IN ('ATIVO', 'DEVOLVIDO'))
);

CREATE INDEX idx_emprestimos_livro  ON emprestimos(livro_id);
CREATE INDEX idx_emprestimos_status ON emprestimos(status);


--- TRIGGERS (controle automático de estoque) ---

--- Livros: ao inserir, disponível = total ---
---  Ao alterar o total, o disponível acompanha a diferença ---
CREATE OR REPLACE FUNCTION fn_livros_estoque() RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        NEW.quantidade_disponivel := NEW.quantidade_total;
    ELSIF NEW.quantidade_total <> OLD.quantidade_total THEN
        NEW.quantidade_disponivel := OLD.quantidade_disponivel
                                     + (NEW.quantidade_total - OLD.quantidade_total);
        IF NEW.quantidade_disponivel < 0 THEN
            RAISE EXCEPTION 'A quantidade total não pode ser menor que o número de exemplares emprestados.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_livros_estoque
BEFORE INSERT OR UPDATE ON livros
FOR EACH ROW EXECUTE FUNCTION fn_livros_estoque();

--- Empréstimo criado: valida estoque e diminui 1 exemplar ---

CREATE OR REPLACE FUNCTION fn_emprestimo_saida() RETURNS TRIGGER AS $$
DECLARE
    v_disp INT;
BEGIN
    SELECT quantidade_disponivel INTO v_disp
      FROM livros WHERE id = NEW.livro_id FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Livro % não existe.', NEW.livro_id;
    END IF;
    IF v_disp <= 0 THEN
        RAISE EXCEPTION 'Não há exemplares disponíveis deste livro.';
    END IF;

    UPDATE livros SET quantidade_disponivel = quantidade_disponivel - 1
     WHERE id = NEW.livro_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emprestimo_saida
BEFORE INSERT ON emprestimos
FOR EACH ROW EXECUTE FUNCTION fn_emprestimo_saida();

--- Empréstimo devolvido: devolve 1 exemplar ao estoque ---

CREATE OR REPLACE FUNCTION fn_emprestimo_retorno() RETURNS TRIGGER AS $$
BEGIN
    UPDATE livros SET quantidade_disponivel = quantidade_disponivel + 1
     WHERE id = NEW.livro_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emprestimo_retorno
AFTER UPDATE OF status ON emprestimos
FOR EACH ROW
WHEN (OLD.status = 'ATIVO' AND NEW.status = 'DEVOLVIDO')
EXECUTE FUNCTION fn_emprestimo_retorno();

--- Empréstimo ativo excluído: devolve 1 exemplar ao estoque ---

CREATE OR REPLACE FUNCTION fn_emprestimo_exclusao() RETURNS TRIGGER AS $$
BEGIN
    UPDATE livros SET quantidade_disponivel = quantidade_disponivel + 1
     WHERE id = OLD.livro_id;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emprestimo_exclusao
AFTER DELETE ON emprestimos
FOR EACH ROW
WHEN (OLD.status = 'ATIVO')
EXECUTE FUNCTION fn_emprestimo_exclusao();


--- PROCEDURES ---

--- REGISTRA UM EMPRESTIMO ESTOQUE É BAIXADO PELO TRIGGER ---


CREATE OR REPLACE PROCEDURE sp_registrar_emprestimo(
    p_livro_id    INT,
    p_nome_leitor VARCHAR,
    p_dias        INT DEFAULT 7
)
LANGUAGE plpgsql AS $$
BEGIN
    IF p_nome_leitor IS NULL OR TRIM(p_nome_leitor) = '' THEN
        RAISE EXCEPTION 'Informe o nome do leitor.';
    END IF;
    IF p_dias IS NULL OR p_dias <= 0 THEN
        RAISE EXCEPTION 'O prazo de empréstimo deve ser maior que zero.';
    END IF;

    INSERT INTO emprestimos (livro_id, nome_leitor, data_emprestimo, data_prevista)
    VALUES (p_livro_id, TRIM(p_nome_leitor), CURRENT_DATE, CURRENT_DATE + p_dias);
END;
$$;



--- REGISTRA A DEVOLUCAO ( ESTOQUE E RESPOSTO PELO TRIGGER ) ---

CREATE OR REPLACE PROCEDURE sp_devolver_livro(p_emprestimo_id INT)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE emprestimos
       SET status = 'DEVOLVIDO', data_devolucao = CURRENT_DATE
     WHERE id = p_emprestimo_id AND status = 'ATIVO';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Empréstimo % não encontrado ou já devolvido.', p_emprestimo_id;
    END IF;
END;
$$;


--- VIEWS ----

--- EMPRESTIMO COM DADOS DO LIVRO , SITUACAO E DIAS DE ATRASOS ---
CREATE OR REPLACE VIEW vw_emprestimos_detalhados AS
SELECT
    e.id              AS emprestimo_id,
    l.id              AS livro_id,
	l.titulo,
    l.autor,
    l.categoria,
    e.nome_leitor,
    e.data_emprestimo,
    e.data_prevista,
    e.data_devolucao,
    e.status,
    CASE
        WHEN e.status = 'DEVOLVIDO'        THEN 'DEVOLVIDO'
        WHEN CURRENT_DATE > e.data_prevista THEN 'ATRASADO'
        ELSE 'EM DIA'
    END AS situacao,
    CASE
        WHEN e.status = 'ATIVO' AND CURRENT_DATE > e.data_prevista
        THEN CURRENT_DATE - e.data_prevista
        ELSE 0
    END AS dias_atraso
FROM emprestimos e
JOIN livros l ON l.id = e.livro_id;

--- APENAS LIVROS COM EXEMPLARES PARA EMPRESTAR ---
CREATE OR REPLACE VIEW vw_livros_disponiveis AS
SELECT id, titulo, autor, categoria, ano_publicacao, quantidade_disponivel
FROM livros
WHERE quantidade_disponivel > 0;



--- RESUMO POR CATEGORIA ---


CREATE OR REPLACE VIEW vw_resumo_categoria AS
SELECT
    l.categoria,
    COUNT(DISTINCT l.id)                                   AS total_titulos,
    SUM(l.quantidade_total)                                AS total_exemplares,
    SUM(l.quantidade_disponivel)                           AS exemplares_disponiveis,
    SUM(l.quantidade_total - l.quantidade_disponivel)      AS exemplares_emprestados
FROM livros l
GROUP BY l.categoria
ORDER BY l.categoria;


---  DADOS DE EXEMPLOS ---


INSERT INTO livros (titulo, autor, categoria, ano_publicacao, quantidade_total) VALUES
('Dom Casmurro',                     'Machado de Assis',      'Romance',   1899, 3),
('O Cortiço',                        'Aluísio Azevedo',       'Romance',   1890, 2),
('Capitães da Areia',                'Jorge Amado',           'Romance',   1937, 2),
('Clean Code',                       'Robert C. Martin',      'Tecnologia',2008, 2),
('Introdução a Sistemas de Banco de Dados', 'C. J. Date',     'Tecnologia',2003, 3),
('Sapiens',                          'Yuval Noah Harari',     'História',  2011, 2),
('1984',                             'George Orwell',         'Ficção',    1949, 4),
('O Hobbit',                         'J. R. R. Tolkien',      'Fantasia',  1937, 3),
('Harry Potter e a Pedra Filosofal', 'J. K. Rowling',         'Fantasia',  1997, 1),
('Pequeno Príncipe',                 'Antoine de Saint-Exupéry','Infantil',1943, 2);

CALL sp_registrar_emprestimo(1, 'Wuldson Franco', 7);
CALL sp_registrar_emprestimo(4, 'Messias Batista', 14);
CALL sp_registrar_emprestimo(9, 'Niston Morais', 7);   ------ esgota o único exemplar   ------
CALL sp_registrar_emprestimo(7, 'Priscila Almeida', 7);
CALL sp_registrar_emprestimo(8, 'Fernanda Nobrega', 10);



--- DEIXA UM EMPRESTIMOS ATRASADO E OUTRO DEVOLVIDO PARA DEMOSTRACAO ---

UPDATE emprestimos SET data_emprestimo = CURRENT_DATE - 20,
                       data_prevista   = CURRENT_DATE - 6
 WHERE id = 1;
CALL sp_devolver_livro(5);


--- CONSULTAS DE TESTE (opcional) ---

SELECT * FROM vw_emprestimos_detalhados;
SELECT * FROM vw_livros_disponiveis;
SELECT * FROM vw_resumo_categoria;
CALL sp_registrar_emprestimo(9, 'Teste', 7);
--- SEM ESTOQUE GERA UM ERRO ---
