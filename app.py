"""
Sistema de Biblioteca - CRUD + Relatório Personalizado
Banco de Dados 2 | Streamlit + PostgreSQL
"""
from datetime import date
from io import BytesIO

import pandas as pd
import streamlit as st
from psycopg2 import sql

import db

st.set_page_config(page_title="Biblioteca", page_icon="📚", layout="wide")


def mostrar_erro(exc):
    st.error(f"⚠️ {db.error_message(exc)}")


def tabela(rows, **kw):
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, **kw)
    else:
        st.info("Nenhum registro encontrado.")


# ----------------------------------------------------------------------
# Cabeçalho com indicadores (vindos das VIEWS)
# ----------------------------------------------------------------------
st.title("📚 BIBLIOTECA TECNOLOGICA")

try:
    resumo = db.fetch_all("SELECT * FROM vw_resumo_categoria")
    atrasados = db.fetch_all(
        "SELECT COUNT(*) AS n FROM vw_emprestimos_detalhados WHERE situacao = 'ATRASADO'"
    )[0]["n"]
    ativos = db.fetch_all(
        "SELECT COUNT(*) AS n FROM vw_emprestimos_detalhados WHERE status = 'ATIVO'"
    )[0]["n"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Títulos", sum(r["total_titulos"] for r in resumo))
    c2.metric("Exemplares disponíveis", sum(r["exemplares_disponiveis"] or 0 for r in resumo))
    c3.metric("Empréstimos ativos", ativos)
    c4.metric("Atrasados", atrasados)
except Exception as e:
    st.error(
        "Não foi possível conectar ao banco. Verifique o arquivo .env e se o script "
        "sql/banco.sql foi executado.\n\n" + db.error_message(e)
    )
    st.stop()

aba_livros, aba_emp, aba_rel = st.tabs(
    ["📖 LIVROS", "🔄 EMPRESTIMO", "🔎 RELATORIO"]
)


## LIVROS

with aba_livros:
    acao = st.radio("Ação", ["Listar", "Cadastrar", "Editar", "Excluir"],
                    horizontal=True, key="acao_livros")

    if acao == "Listar":
        busca = st.text_input("Buscar por título, autor ou categoria")
        if busca:
            rows = db.fetch_all(
                "SELECT * FROM livros WHERE titulo ILIKE %s OR autor ILIKE %s "
                "OR categoria ILIKE %s ORDER BY id",
                (f"%{busca}%",) * 3,
            )
        else:
            rows = db.fetch_all("SELECT * FROM livros ORDER BY id")
        tabela(rows)

    elif acao == "Cadastrar":
        with st.form("form_novo_livro", clear_on_submit=True):
            titulo = st.text_input("Título")
            autor = st.text_input("Autor")
            categoria = st.text_input("Categoria")
            ano = st.number_input("Ano de publicação", 1000, 2100, 2000)
            qtd = st.number_input("Quantidade de exemplares", 0, 1000, 1)
            if st.form_submit_button("Cadastrar"):
                if not (titulo.strip() and autor.strip() and categoria.strip()):
                    st.warning("Preencha título, autor e categoria.")
                else:
                    try:
                        db.execute(
                            "INSERT INTO livros (titulo, autor, categoria, ano_publicacao, "
                            "quantidade_total) VALUES (%s, %s, %s, %s, %s)",
                            (titulo.strip(), autor.strip(), categoria.strip(), int(ano), int(qtd)),
                        )
                        st.success("Livro cadastrado!")
                    except Exception as e:
                        mostrar_erro(e)

    elif acao == "Editar":
        livros = db.fetch_all("SELECT * FROM livros ORDER BY id")
        if not livros:
            st.info("Nenhum livro cadastrado.")
        else:
            escolhido = st.selectbox("Livro", livros,
                                     format_func=lambda r: f"{r['id']} - {r['titulo']}")
            k = escolhido["id"]
            with st.form(f"form_editar_livro_{k}"):
                titulo = st.text_input("Título", escolhido["titulo"])
                autor = st.text_input("Autor", escolhido["autor"])
                categoria = st.text_input("Categoria", escolhido["categoria"])
                ano = st.number_input("Ano de publicação", 1000, 2100,
                                      int(escolhido["ano_publicacao"] or 2000))
                qtd = st.number_input("Quantidade total", 0, 1000,
                                      int(escolhido["quantidade_total"]))
                st.caption(f"Disponíveis agora: {escolhido['quantidade_disponivel']} "
                           "(ajustado automaticamente por trigger)")
                if st.form_submit_button("Salvar alterações"):
                    try:
                        db.execute(
                            "UPDATE livros SET titulo=%s, autor=%s, categoria=%s, "
                            "ano_publicacao=%s, quantidade_total=%s WHERE id=%s",
                            (titulo.strip(), autor.strip(), categoria.strip(),
                             int(ano), int(qtd), k),
                        )
                        st.success("Livro atualizado! Recarregue a página para ver os números.")
                    except Exception as e:
                        mostrar_erro(e)

    else:  # Excluir
        livros = db.fetch_all("SELECT id, titulo FROM livros ORDER BY id")
        if not livros:
            st.info("Nenhum livro cadastrado.")
        else:
            escolhido = st.selectbox("Livro a excluir", livros,
                                     format_func=lambda r: f"{r['id']} - {r['titulo']}")
            if st.button("🗑️ Excluir livro", type="primary"):
                try:
                    db.execute("DELETE FROM livros WHERE id = %s", (escolhido["id"],))
                    st.success("Livro excluído!")
                except Exception as e:
                    st.error("Não é possível excluir: o livro possui empréstimos registrados.")
                    st.caption(db.error_message(e))

# ======================================================================
# ABA 2 - EMPRÉSTIMOS
# ======================================================================
with aba_emp:
    acao = st.radio("Ação", ["Listar", "Registrar", "Devolver", "Editar", "Excluir"],
                    horizontal=True, key="acao_emp")

    if acao == "Listar":
        filtro = st.selectbox("Situação", ["Todas", "EM DIA", "ATRASADO", "DEVOLVIDO"])
        if filtro == "Todas":
            rows = db.fetch_all("SELECT * FROM vw_emprestimos_detalhados ORDER BY emprestimo_id")
        else:
            rows = db.fetch_all(
                "SELECT * FROM vw_emprestimos_detalhados WHERE situacao = %s "
                "ORDER BY emprestimo_id", (filtro,))
        tabela(rows)

    elif acao == "Registrar":
        disponiveis = db.fetch_all("SELECT * FROM vw_livros_disponiveis ORDER BY titulo")
        if not disponiveis:
            st.warning("Nenhum livro disponível no momento.")
        else:
            with st.form("form_registrar_emp", clear_on_submit=True):
                livro = st.selectbox(
                    "Livro", disponiveis,
                    format_func=lambda r: f"{r['titulo']} ({r['quantidade_disponivel']} disp.)")
                leitor = st.text_input("Nome do leitor")
                dias = st.number_input("Prazo (dias)", 1, 60, 7)
                if st.form_submit_button("Registrar empréstimo"):
                    try:
                        db.execute("CALL sp_registrar_emprestimo(%s, %s, %s)",
                                   (livro["id"], leitor, int(dias)))
                        st.success("Empréstimo registrado (procedure + trigger)!")
                    except Exception as e:
                        mostrar_erro(e)

    elif acao == "Devolver":
        ativos = db.fetch_all(
            "SELECT emprestimo_id, titulo, nome_leitor, situacao "
            "FROM vw_emprestimos_detalhados WHERE status = 'ATIVO' ORDER BY emprestimo_id")
        if not ativos:
            st.info("Não há empréstimos ativos.")
        else:
            emp = st.selectbox(
                "Empréstimo", ativos,
                format_func=lambda r: f"#{r['emprestimo_id']} - {r['titulo']} "
                                      f"({r['nome_leitor']}) [{r['situacao']}]")
            if st.button("✅ Registrar devolução", type="primary"):
                try:
                    db.execute("CALL sp_devolver_livro(%s)", (emp["emprestimo_id"],))
                    st.success("Devolução registrada! O estoque foi reposto pelo trigger.")
                except Exception as e:
                    mostrar_erro(e)

    elif acao == "Editar":
        ativos = db.fetch_all("SELECT * FROM emprestimos WHERE status = 'ATIVO' ORDER BY id")
        if not ativos:
            st.info("Não há empréstimos ativos para editar.")
        else:
            emp = st.selectbox("Empréstimo ativo", ativos,
                               format_func=lambda r: f"#{r['id']} - {r['nome_leitor']}")
            with st.form(f"form_editar_emp_{emp['id']}"):
                leitor = st.text_input("Nome do leitor", emp["nome_leitor"])
                prevista = st.date_input("Data prevista de devolução", emp["data_prevista"])
                if st.form_submit_button("Salvar"):
                    try:
                        db.execute(
                            "UPDATE emprestimos SET nome_leitor=%s, data_prevista=%s WHERE id=%s",
                            (leitor.strip(), prevista, emp["id"]))
                        st.success("Empréstimo atualizado!")
                    except Exception as e:
                        mostrar_erro(e)

    else:  # Excluir
        todos = db.fetch_all(
            "SELECT emprestimo_id, titulo, nome_leitor, status "
            "FROM vw_emprestimos_detalhados ORDER BY emprestimo_id")
        if not todos:
            st.info("Nenhum empréstimo cadastrado.")
        else:
            emp = st.selectbox(
                "Empréstimo a excluir", todos,
                format_func=lambda r: f"#{r['emprestimo_id']} - {r['titulo']} "
                                      f"({r['nome_leitor']}) [{r['status']}]")
            if st.button("🗑️ Excluir empréstimo", type="primary"):
                try:
                    db.execute("DELETE FROM emprestimos WHERE id = %s", (emp["emprestimo_id"],))
                    st.success("Empréstimo excluído!")
                except Exception as e:
                    mostrar_erro(e)

# ======================================================================
# ABA 3 - RELATÓRIO PERSONALIZADO
# ======================================================================
with aba_rel:
    st.subheader("Monte seu relatório")
    st.caption("Escolha a tabela/view, os campos, filtros e ordenação. A consulta é "
               "montada dinamicamente e pode ser exportada.")

    fontes = db.fetch_all(
        "SELECT table_name, table_type FROM information_schema.tables "
        "WHERE table_schema = 'public' ORDER BY table_type, table_name")
    nomes = [f["table_name"] for f in fontes]
    tipo = {f["table_name"]: ("VIEW" if f["table_type"] == "VIEW" else "TABELA") for f in fontes}

    fonte = st.selectbox("1) Fonte de dados", nomes,
                         format_func=lambda n: f"{n}  ({tipo[n]})")

    colunas_info = db.fetch_all(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
        (fonte,))
    colunas = [c["column_name"] for c in colunas_info]

    escolhidas = st.multiselect("2) Campos do relatório", colunas, default=colunas,
                                key=f"cols_{fonte}")

    st.markdown("**3) Filtros (opcional)**")
    n_filtros = st.number_input("Quantidade de filtros", 0, 3, 0, key=f"nf_{fonte}")
    operadores = ["=", "<>", ">", "<", ">=", "<=", "contém"]
    where_parts, params = [], []
    for i in range(int(n_filtros)):
        a, b, c = st.columns([2, 1, 2])
        col = a.selectbox("Campo", colunas, key=f"fc_{fonte}_{i}")
        op = b.selectbox("Operador", operadores, key=f"fo_{fonte}_{i}")
        val = c.text_input("Valor", key=f"fv_{fonte}_{i}")
        if val != "":
            if op == "contém":
                where_parts.append(sql.SQL("{}::text ILIKE %s").format(sql.Identifier(col)))
                params.append(f"%{val}%")
            else:
                where_parts.append(sql.SQL("{} {} %s").format(sql.Identifier(col), sql.SQL(op)))
                params.append(val)

    o1, o2, o3 = st.columns([2, 1, 1])
    ordem_col = o1.selectbox("4) Ordenar por", ["(nenhum)"] + colunas, key=f"oc_{fonte}")
    ordem_dir = o2.selectbox("Direção", ["ASC", "DESC"], key=f"od_{fonte}")
    limite = o3.number_input("Limite de linhas", 1, 10000, 500, key=f"lim_{fonte}")

    if not escolhidas:
        st.warning("Selecione pelo menos um campo.")
    else:
        q = sql.SQL("SELECT {cols} FROM {rel}").format(
            cols=sql.SQL(", ").join(sql.Identifier(c) for c in escolhidas),
            rel=sql.Identifier(fonte))
        if where_parts:
            q += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(where_parts)
        if ordem_col != "(nenhum)":
            q += sql.SQL(" ORDER BY {} ").format(sql.Identifier(ordem_col)) + sql.SQL(ordem_dir)
        q += sql.SQL(" LIMIT {}").format(sql.Literal(int(limite)))

        with st.expander("Ver SQL gerado"):
            st.code(db.as_string(q), language="sql")
            if params:
                st.caption(f"Parâmetros dos filtros: {params}")

        try:
            rows = db.fetch_all(q, params or None)
            df = pd.DataFrame(rows, columns=escolhidas)
            st.write(f"**{len(df)} linha(s)**")
            st.dataframe(df, width="stretch", hide_index=True)

            if not df.empty:
                d1, d2 = st.columns(2)
                d1.download_button(
                    "⬇️ Exportar CSV",
                    df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"relatorio_{fonte}_{date.today()}.csv",
                    mime="text/csv")
                buf = BytesIO()
                with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                    df.to_excel(writer, index=False, sheet_name="Relatorio")
                d2.download_button(
                    "⬇️ Exportar Excel",
                    buf.getvalue(),
                    file_name=f"relatorio_{fonte}_{date.today()}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except Exception as e:
            mostrar_erro(e)
