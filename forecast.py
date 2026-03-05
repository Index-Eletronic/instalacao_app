from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from collections import defaultdict

from .calendar_utils import add_business_days, next_business_days


@dataclass
class DayRow:
    dia: date
    obra_id: int
    entradas_prontas: float
    capacidade_instal: float
    instalados: float
    fila_final: float


def _parse_ymd(s: str) -> date:
    y, m, d = map(int, s.split("-"))
    return date(y, m, d)


def build_forecast_30d(conn, start_day: date, horizon_bd: int = 30):
    dias = next_business_days(start_day, horizon_bd)

    # 1) Obras ativas
    obras = conn.execute("SELECT id, nome FROM obra WHERE status = 'ativa'").fetchall()
    obra_ids = [o["id"] for o in obras]

    # 2) Fila inicial: itens já prontos_instalar
    fila_inicial = {}
    for obra_id in obra_ids:
        q = conn.execute(
            """
            SELECT COUNT(*) AS n
            FROM item
            WHERE obra_id = ? AND status = 'pronto_instalar'
            """,
            (obra_id,),
        ).fetchone()["n"]
        fila_inicial[obra_id] = float(q)

    # 3) Entradas por dia (itens que ficam prontos por previsão)
    entradas = defaultdict(lambda: defaultdict(float))  # entradas[obra_id][dia] = qtd

    itens = conn.execute(
        """
        SELECT i.obra_id, i.status, i.data_inicio_producao, i.data_real_fim_producao,
               p.lead_time_uteis
        FROM item i
        JOIN produto p ON p.id = i.produto_id
        WHERE i.status IN ('a_produzir','em_producao')
          AND i.data_inicio_producao IS NOT NULL
        """
    ).fetchall()

    for r in itens:
        obra_id = r["obra_id"]
        di = _parse_ymd(r["data_inicio_producao"])
        lead = int(r["lead_time_uteis"] or 10)
        pronto_prev = add_business_days(di, lead)

        # Só contabiliza se cair dentro do horizonte
        for d in dias:
            if d == pronto_prev:
                entradas[obra_id][d] += 1.0
                break

    # 4) Capacidade por obra por dia
    def cap_obra_no_dia(obra_id: int, d: date) -> float:
        rows = conn.execute(
            """
            SELECT dias_por_item
            FROM equipe_obra
            WHERE obra_id = ?
              AND data_inicio <= ?
              AND (data_fim IS NULL OR data_fim >= ?)
            """,
            (obra_id, d.isoformat(), d.isoformat()),
        ).fetchall()

        cap = 0.0
        for rr in rows:
            dias_por_item = float(rr["dias_por_item"] or 3.5)
            cap += (1.0 / dias_por_item)
        return cap

    # 5) Simulação diária
    resultado: list[DayRow] = []
    fila_atual = {obra_id: fila_inicial.get(obra_id, 0.0) for obra_id in obra_ids}

    for d in dias:
        for obra_id in obra_ids:
            ent = entradas[obra_id].get(d, 0.0)
            fila = fila_atual[obra_id] + ent
            cap = cap_obra_no_dia(obra_id, d)
            inst = min(fila, cap)
            fila_final = fila - inst
            fila_atual[obra_id] = fila_final

            resultado.append(
                DayRow(
                    dia=d,
                    obra_id=obra_id,
                    entradas_prontas=ent,
                    capacidade_instal=cap,
                    instalados=inst,
                    fila_final=fila_final,
                )
            )

    return obras, resultado