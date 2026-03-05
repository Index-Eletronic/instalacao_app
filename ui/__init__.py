from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

from ..db import get_conn
from ..services import (
    # Operação
    get_item_by_qr,
    set_status_iniciar_producao,
    set_status_pronto_instalar,
    set_status_instalado,
    create_item_minimal,
    list_obras,
    list_produtos,
    # Admin
    create_obra,
    list_obras_all,
    set_obra_status,
    create_produto,
    list_produtos_all,
    create_equipe,
    list_equipes_all,
    set_equipe_ativa,
    create_alocacao,
    encerrar_alocacao,
    list_alocacoes,
    today_ymd,
)
from ..forecast import build_forecast_30d