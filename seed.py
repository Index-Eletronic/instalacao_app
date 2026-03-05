from __future__ import annotations
from datetime import date, timedelta
from instalacao_app.db import init_db, get_conn

def ymd(d: date) -> str:
    return d.isoformat()

def main():
    init_db()
    today = date.today()

    with get_conn() as conn:
        # Limpa dados (opcional, mas bom pra teste sempre igual)
        conn.execute("DELETE FROM item")
        conn.execute("DELETE FROM equipe_obra")
        conn.execute("DELETE FROM equipe")
        conn.execute("DELETE FROM produto")
        conn.execute("DELETE FROM obra")
        conn.commit()

        # Obras
        conn.execute("INSERT INTO obra (nome, local, status, prioridade) VALUES (?,?, 'ativa', ?)",
                     ("Obra Alpha", "Cliente A", 2))
        conn.execute("INSERT INTO obra (nome, local, status, prioridade) VALUES (?,?, 'ativa', ?)",
                     ("Obra Beta", "Cliente B", 1))
        conn.commit()

        obra_alpha = conn.execute("SELECT id FROM obra WHERE nome='Obra Alpha'").fetchone()["id"]
        obra_beta  = conn.execute("SELECT id FROM obra WHERE nome='Obra Beta'").fetchone()["id"]

        # Produtos (lead time padrão 10 úteis)
        conn.execute("INSERT INTO produto (sku, descricao, lead_time_uteis) VALUES (?,?,?)",
                     ("P001", "Armário Cozinha", 10))
        conn.execute("INSERT INTO produto (sku, descricao, lead_time_uteis) VALUES (?,?,?)",
                     ("P002", "Painel Sala", 10))
        conn.execute("INSERT INTO produto (sku, descricao, lead_time_uteis) VALUES (?,?,?)",
                     ("P003", "Closet Quarto", 10))
        conn.commit()

        p1 = conn.execute("SELECT id FROM produto WHERE sku='P001'").fetchone()["id"]
        p2 = conn.execute("SELECT id FROM produto WHERE sku='P002'").fetchone()["id"]
        p3 = conn.execute("SELECT id FROM produto WHERE sku='P003'").fetchone()["id"]

        # Equipes
        conn.execute("INSERT INTO equipe (nome, ativa) VALUES (?,1)", ("Equipe 1",))
        conn.execute("INSERT INTO equipe (nome, ativa) VALUES (?,1)", ("Equipe 2",))
        conn.execute("INSERT INTO equipe (nome, ativa) VALUES (?,1)", ("Equipe 3",))
        conn.commit()

        e1 = conn.execute("SELECT id FROM equipe WHERE nome='Equipe 1'").fetchone()["id"]
        e2 = conn.execute("SELECT id FROM equipe WHERE nome='Equipe 2'").fetchone()["id"]
        e3 = conn.execute("SELECT id FROM equipe WHERE nome='Equipe 3'").fetchone()["id"]

        # Alocações (Alpha com 1 equipe, Beta com 2 equipes)
        conn.execute("""
            INSERT INTO equipe_obra (equipe_id, obra_id, data_inicio, data_fim, dias_por_item)
            VALUES (?,?,?,NULL,?)
        """, (e1, obra_alpha, ymd(today - timedelta(days=7)), 3.5))
        conn.execute("""
            INSERT INTO equipe_obra (equipe_id, obra_id, data_inicio, data_fim, dias_por_item)
            VALUES (?,?,?,NULL,?)
        """, (e2, obra_beta, ymd(today - timedelta(days=7)), 3.5))
        conn.execute("""
            INSERT INTO equipe_obra (equipe_id, obra_id, data_inicio, data_fim, dias_por_item)
            VALUES (?,?,?,NULL,?)
        """, (e3, obra_beta, ymd(today - timedelta(days=7)), 3.5))
        conn.commit()

        # Itens (QR) - mistura de status
        # Alpha: 1 pronto, 2 em produção, 2 a produzir (mas com data_inicio setada pra entrar na previsão)
        items = [
            ("QR-ALPHA-001", obra_alpha, p1, "pronto_instalar", None, ymd(today - timedelta(days=1)), None, "Pronto para instalar"),
            ("QR-ALPHA-002", obra_alpha, p1, "em_producao", ymd(today), None, None, "Em produção hoje"),
            ("QR-ALPHA-003", obra_alpha, p2, "em_producao", ymd(today - timedelta(days=2)), None, None, "Em produção há 2 dias"),
            ("QR-ALPHA-004", obra_alpha, p3, "a_produzir", ymd(today), None, None, "Liberado p/ produção hoje"),
            ("QR-ALPHA-005", obra_alpha, p2, "a_produzir", ymd(today - timedelta(days=1)), None, None, "Liberado ontem"),
        ]

        # Beta: 0 pronto, 4 em produção
        items += [
            ("QR-BETA-001", obra_beta, p1, "em_producao", ymd(today - timedelta(days=1)), None, None, "Em produção"),
            ("QR-BETA-002", obra_beta, p1, "em_producao", ymd(today - timedelta(days=3)), None, None, "Em produção"),
            ("QR-BETA-003", obra_beta, p2, "em_producao", ymd(today), None, None, "Em produção hoje"),
            ("QR-BETA-004", obra_beta, p3, "em_producao", ymd(today - timedelta(days=4)), None, None, "Em produção"),
        ]

        conn.executemany("""
            INSERT INTO item (
              qr_code, obra_id, produto_id, status,
              data_inicio_producao, data_real_fim_producao, data_real_instalado, obs
            ) VALUES (?,?,?,?,?,?,?,?)
        """, items)
        conn.commit()

    # Abre o app
    from instalacao_app.ui.main_window import run
    run()

if __name__ == "__main__":
    main()