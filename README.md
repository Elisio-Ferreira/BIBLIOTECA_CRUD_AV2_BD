# 📚 Sistema de Biblioteca — CRUD + Relatório Personalizado

Projeto Final de **Banco de Dados 2** (Projeto 2: CRUD + Pesquisas interativas).

**Autor(es):** Elisio Ferreira
**Professor:** Wuldson Franco

---

## 🎯 Sobre o projeto

Aplicação web para gerenciar uma biblioteca: cadastro de livros, controle de empréstimos
e devoluções, e um **construtor de relatórios personalizados** em que o usuário escolhe a
tabela/view, os campos, filtros e ordenação, e exporta o resultado para **CSV ou Excel**.

## 🧩 Assuntos de banco de dados utilizados

| Assunto | Onde aparece |
|---|---|
| **Views** (obrigatório) | `vw_emprestimos_detalhados`, `vw_livros_disponiveis`, `vw_resumo_categoria` |
| **Triggers** | Controle automático de estoque de exemplares (4 triggers) |
| **Stored Procedures** | `sp_registrar_emprestimo` e `sp_devolver_livro` |
| Também: constraints (`CHECK`, `FK`), índices e transações | Script `sql/banco.sql` |

## 🗂️ Modelo de dados

```
┌────────────────────────┐          ┌──────────────────────────┐
│        livros          │          │       emprestimos        │
├────────────────────────┤          ├──────────────────────────┤
│ id (PK)                │◄────────┐│ id (PK)                  │
│ titulo                 │         └│ livro_id (FK)            │
│ autor                  │ 1     N  │ nome_leitor              │
│ categoria              │          │ data_emprestimo          │
│ ano_publicacao         │          │ data_prevista            │
│ quantidade_total       │          │ data_devolucao           │
│ quantidade_disponivel  │          │ status (ATIVO/DEVOLVIDO) │
└────────────────────────┘          └──────────────────────────┘
```

### Views
- **`vw_emprestimos_detalhados`** — junta `emprestimos` + `livros` e calcula a `situacao`
  (EM DIA / ATRASADO / DEVOLVIDO) e os `dias_atraso`.
- **`vw_livros_disponiveis`** — somente livros com exemplares disponíveis (alimenta a tela de empréstimo).
- **`vw_resumo_categoria`** — agregação por categoria (títulos, exemplares, disponíveis, emprestados). Alimenta os indicadores do topo da aplicação.

### Triggers
| Trigger | Evento | O que faz |
|---|---|---|
| `trg_livros_estoque` | `BEFORE INSERT/UPDATE` em `livros` | Novo livro: disponível = total. Ao mudar o total, ajusta o disponível (e impede total menor que o emprestado). |
| `trg_emprestimo_saida` | `BEFORE INSERT` em `emprestimos` | Valida se há exemplar e **diminui** o estoque. |
| `trg_emprestimo_retorno` | `AFTER UPDATE` em `emprestimos` | Quando o status vira `DEVOLVIDO`, **devolve** o exemplar ao estoque. |
| `trg_emprestimo_exclusao` | `AFTER DELETE` em `emprestimos` | Se o empréstimo excluído estava ativo, repõe o exemplar. |

### Procedures
- **`CALL sp_registrar_emprestimo(livro_id, nome_leitor, dias)`** — valida os dados e insere o empréstimo (o trigger baixa o estoque).
- **`CALL sp_devolver_livro(emprestimo_id)`** — marca como devolvido com a data atual (o trigger repõe o estoque).

## ✨ Funcionalidades do app

- **Livros (CRUD):** listar com busca, cadastrar, editar e excluir.
- **Empréstimos (CRUD):** listar com filtro de situação, registrar (procedure), devolver (procedure), editar e excluir.
- **Relatório personalizado:** escolha a fonte (tabela ou view), os campos, até 3 filtros, ordenação e limite; veja o **SQL gerado**; exporte em **CSV** ou **Excel**.
- Indicadores no topo (títulos, disponíveis, ativos, atrasados) vindos das views.
- Mensagens de erro das regras do banco (ex.: "Não há exemplares disponíveis") exibidas na tela.

## 🛠️ Tecnologias

Python 3.9+ · Streamlit · psycopg2 · pandas · openpyxl · PostgreSQL 11+

## 📁 Estrutura

```
biblioteca-crud/
├── sql/
│   └── banco.sql        # tabelas, triggers, procedures, views e dados de exemplo
├── app.py               # interface Streamlit (CRUD + relatório)
├── db.py                # conexão e funções de acesso ao PostgreSQL
├── requirements.txt     # dependências Python
├── .env.example         # modelo de configuração do banco
└── README.md
```

## 🚀 Como executar

### 1) Criar o banco
No pgAdmin (ou psql), conectado ao banco `postgres`, execute:
```sql
CREATE DATABASE biblioteca;
```

### 2) Criar tabelas, triggers, procedures, views e dados
Conecte no banco **biblioteca**, abra o *Query Tool*, copie e cole todo o conteúdo de
[`sql/banco.sql`](sql/banco.sql) e execute. (O script pode ser rodado várias vezes: ele recria tudo.)

### 3) Instalar as dependências
```bash
python -m venv venv
# Windows:  venv\Scripts\activate
# Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
```

### 4) Configurar a conexão
Copie `.env.example` para `.env` e preencha com os seus dados:
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=biblioteca
DB_USER=postgres
DB_PASSWORD=sua_senha
```

### 5) Rodar o app
```bash
streamlit run app.py
```
O navegador abrirá em `http://localhost:8501`.

## 🧪 Roteiro de demonstração (apresentação)

1. Mostrar o `banco.sql`: tabelas → triggers → procedures → views.
2. No app, aba **Empréstimos > Registrar**: emprestar o livro *Estruturas de Dados e Algoritmos em Java* (já está sem estoque) e mostrar o erro do **trigger**.
3. Devolver um empréstimo e mostrar na aba **Livros** que o estoque subiu sozinho (**trigger**).
4. Mostrar o empréstimo **ATRASADO** na listagem (calculado pela **view**).
5. Aba **Relatório personalizado**: escolher `vw_emprestimos_detalhados`, selecionar campos, filtrar por situação e exportar para Excel.
6. Tentar excluir um livro com empréstimos e explicar a `FOREIGN KEY ... ON DELETE RESTRICT`.

## 📤 Publicar no GitHub

```bash
git init
git add .
git commit -m "Projeto final BD2 - Sistema de Biblioteca"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/biblioteca-crud.git
git push -u origin main
```
> O arquivo `.env` (com a sua senha) está no `.gitignore` e **não** é enviado.
