"""Camada de acesso ao PostgreSQL."""
import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()


def get_conn():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "biblioteca"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
    )


def fetch_all(query, params=None):
    """SELECT -> lista de dicionários (tipos nativos do Python)."""
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def execute(query, params=None):
    """INSERT / UPDATE / DELETE / CALL com commit (rollback em caso de erro)."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def as_string(composed):
    """Converte uma consulta composta em texto (para exibir ao usuário)."""
    conn = get_conn()
    try:
        return composed.as_string(conn)
    finally:
        conn.close()


def error_message(exc):
    """Extrai a mensagem limpa de um RAISE EXCEPTION / erro do PostgreSQL."""
    diag = getattr(exc, "diag", None)
    msg = getattr(diag, "message_primary", None)
    detail = getattr(diag, "message_detail", None)
    if msg:
        return f"{msg} ({detail})" if detail else msg
    return str(exc)
