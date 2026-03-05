from __future__ import annotations
from datetime import date
import sqlite3

# -----------------
# Util
# -----------------
def today_ymd() -> str:
    return date.today().isoformat()

# -----------------
# OPERAÇÃO (QR)
# -----------------
def get_item_by_qr(conn: sqlite3.Connection, qr: str):
    return conn.execute("""
        SELECT
            i.id, i.qr_code, i.status, i.obs,
            i.obra_id, o.nome AS obra_nome,
            i.produto_id, p.sku AS produto_sku, p.descricao AS produto_desc, p.lead_time_uteis,
            i.data_inicio_producao, i.data_real_fim_producao, i.data_real_instalado
        FROM item i
        JOIN obra o ON o.id = i.obra_id
        JOIN produto p ON p.id = i.produto_id
        WHERE i.qr_code = ?
    """, (qr,)).fetchone()

def set_status_iniciar_producao(conn: sqlite3.Connection, item_id: int):
    conn.execute("""
        UPDATE item
        SET status = 'em_producao',
            data_inicio_producao = COALESCE(data_inicio_producao, ?)
        WHERE id = ?
    """, (today_ymd(), int(item_id)))
    conn.commit()

def set_status_pronto_instalar(conn: sqlite3.Connection, item_id: int):
    conn.execute("""
        UPDATE item
        SET status = 'pronto_instalar',
            data_real_fim_producao = COALESCE(data_real_fim_producao, ?)
        WHERE id = ?
    """, (today_ymd(), int(item_id)))
    conn.commit()

def set_status_instalado(conn: sqlite3.Connection, item_id: int):
    conn.execute("""
        UPDATE item
        SET status = 'instalado',
            data_real_instalado = COALESCE(data_real_instalado, ?)
        WHERE id = ?
    """, (today_ymd(), int(item_id)))
    conn.commit()

def create_item_minimal(conn: sqlite3.Connection, qr: str, obra_id: int, produto_id: int, obs: str = ""):
    conn.execute("""
        INSERT INTO item (qr_code, obra_id, produto_id, status, obs)
        VALUES (?, ?, ?, 'a_produzir', ?)
    """, (qr.strip(), int(obra_id), int(produto_id), (obs or "").strip()))
    conn.commit()

def list_obras(conn: sqlite3.Connection):
    return conn.execute(
        "SELECT id, nome FROM obra WHERE status = 'ativa' ORDER BY prioridade DESC, nome"
    ).fetchall()

def list_produtos(conn: sqlite3.Connection):
    return conn.execute(
        "SELECT id, sku, descricao FROM produto ORDER BY sku"
    ).fetchall()

# -----------------
# ADMIN - OBRAS
# -----------------
def create_obra(conn: sqlite3.Connection, nome: str, local: str = "", prioridade: int = 0):
    conn.execute(
        "INSERT INTO obra (nome, local, status, prioridade) VALUES (?, ?, 'ativa', ?)",
        (nome.strip(), (local or "").strip(), int(prioridade)),
    )
    conn.commit()

def list_obras_all(conn: sqlite3.Connection):
    return conn.execute(
        "SELECT id, nome, local, status, prioridade FROM obra ORDER BY status, prioridade DESC, nome"
    ).fetchall()

def set_obra_status(conn: sqlite3.Connection, obra_id: int, status: str):
    conn.execute("UPDATE obra SET status = ? WHERE id = ?", (status, int(obra_id)))
    conn.commit()

# -----------------
# ADMIN - PRODUTOS
# -----------------
def create_produto(conn: sqlite3.Connection, sku: str, descricao: str = "", lead_time_uteis: int = 10):
    conn.execute(
        "INSERT INTO produto (sku, descricao, lead_time_uteis) VALUES (?, ?, ?)",
        (sku.strip(), (descricao or "").strip(), int(lead_time_uteis)),
    )
    conn.commit()

def list_produtos_all(conn: sqlite3.Connection):
    return conn.execute(
        "SELECT id, sku, descricao, lead_time_uteis FROM produto ORDER BY sku"
    ).fetchall()

# -----------------
# ADMIN - EQUIPES
# -----------------
def create_equipe(conn: sqlite3.Connection, nome: str):
    conn.execute("INSERT INTO equipe (nome, ativa) VALUES (?, 1)", (nome.strip(),))
    conn.commit()

def list_equipes_all(conn: sqlite3.Connection):
    return conn.execute(
        "SELECT id, nome, ativa FROM equipe ORDER BY ativa DESC, nome"
    ).fetchall()

def set_equipe_ativa(conn: sqlite3.Connection, equipe_id: int, ativa: int):
    conn.execute("UPDATE equipe SET ativa = ? WHERE id = ?", (int(ativa), int(equipe_id)))
    conn.commit()

# -----------------
# ADMIN - ALOCAÇÃO
# -----------------
def create_alocacao(conn: sqlite3.Connection, equipe_id: int, obra_id: int, data_inicio: str, dias_por_item: float = 3.5):
    conn.execute(
        """
        INSERT INTO equipe_obra (equipe_id, obra_id, data_inicio, data_fim, dias_por_item)
        VALUES (?, ?, ?, NULL, ?)
        """,
        (int(equipe_id), int(obra_id), data_inicio.strip(), float(dias_por_item)),
    )
    conn.commit()

def encerrar_alocacao(conn: sqlite3.Connection, aloc_id: int, data_fim: str):
    conn.execute("UPDATE equipe_obra SET data_fim = ? WHERE id = ?", (data_fim.strip(), int(aloc_id)))
    conn.commit()

def list_alocacoes(conn: sqlite3.Connection):
    return conn.execute(
        """
        SELECT eo.id, e.nome AS equipe, o.nome AS obra, eo.data_inicio, eo.data_fim, eo.dias_por_item
        FROM equipe_obra eo
        JOIN equipe e ON e.id = eo.equipe_id
        JOIN obra o ON o.id = eo.obra_id
        ORDER BY (eo.data_fim IS NULL) DESC, o.nome, e.nome
        """
    ).fetchall()