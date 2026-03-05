from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

from ..db import get_conn
from ..calendar_utils import add_business_days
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


STATUS_LABEL = {
    "a_produzir": "A PRODUZIR",
    "em_producao": "EM PRODUÇÃO",
    "pronto_instalar": "PRONTO P/ INSTALAR",
    "instalado": "INSTALADO",
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Produção & Instalação (QR + Admin)")
        self.resizable(False, False)

        self.conn = get_conn()
        self.current_item = None

        self._build_ui()
        self._bind_keys()
        self._focus_qr()

    def _build_ui(self):
        pad = 10
        root = ttk.Frame(self, padding=pad)
        root.grid(row=0, column=0, sticky="nsew")

        self.nb = ttk.Notebook(root)
        self.nb.grid(row=0, column=0, sticky="nsew")

        self.tab_oper = ttk.Frame(self.nb, padding=pad)
        self.tab_admin = ttk.Frame(self.nb, padding=pad)

        self.nb.add(self.tab_oper, text="Operação (QR)")
        self.nb.add(self.tab_admin, text="Admin")

        self._build_operacao(self.tab_oper)
        self._build_admin(self.tab_admin)

    # -----------------------
    # OPERAÇÃO (QR)
    # -----------------------
    def _build_operacao(self, frm):
        ttk.Label(frm, text="Leitura do QR:").grid(row=0, column=0, sticky="w")
        self.qr_var = tk.StringVar()
        self.qr_entry = ttk.Entry(frm, textvariable=self.qr_var, width=40)
        self.qr_entry.grid(row=0, column=1, sticky="w")
        ttk.Button(frm, text="Buscar", command=self.on_search).grid(row=0, column=2, padx=(8, 0))

        card = ttk.Labelframe(frm, text="Item", padding=10)
        card.grid(row=1, column=0, columnspan=3, pady=(10, 0), sticky="ew")

        self.lbl_title = ttk.Label(card, text="Nenhum item carregado", font=("Segoe UI", 11, "bold"))
        self.lbl_title.grid(row=0, column=0, columnspan=2, sticky="w")

        self.info = {}
        fields = [
            ("Obra", "obra_nome"),
            ("Produto", "produto"),
            ("Status", "status"),
            ("Início produção", "data_inicio_producao"),
            ("Fim produção", "data_real_fim_producao"),
            ("Previsto pronto em", "data_prev_pronto"),
            ("Instalado em", "data_real_instalado"),
        ]
        for i, (label, key) in enumerate(fields, start=1):
            ttk.Label(card, text=f"{label}:").grid(row=i, column=0, sticky="w")
            v = ttk.Label(card, text="—")
            v.grid(row=i, column=1, sticky="w")
            self.info[key] = v

        actions = ttk.Labelframe(frm, text="Ações rápidas", padding=10)
        actions.grid(row=2, column=0, columnspan=3, pady=(10, 0), sticky="ew")

        self.btn_iniciar = ttk.Button(actions, text="Iniciar produção", command=self.on_iniciar_producao, state="disabled")
        self.btn_pronto = ttk.Button(actions, text="Marcar pronto p/ instalar", command=self.on_pronto, state="disabled")
        self.btn_inst = ttk.Button(actions, text="Marcar instalado", command=self.on_instalado, state="disabled")
        self.btn_cad = ttk.Button(actions, text="Cadastrar item (se não existir)", command=self.on_cadastrar_popup)

        self.btn_iniciar.grid(row=0, column=0, padx=(0, 8))
        self.btn_pronto.grid(row=0, column=1, padx=(0, 8))
        self.btn_inst.grid(row=0, column=2, padx=(0, 8))
        self.btn_cad.grid(row=0, column=3)

        prev = ttk.Labelframe(frm, text="Previsão (30 dias úteis)", padding=10)
        prev.grid(row=3, column=0, columnspan=3, pady=(10, 0), sticky="ew")

        ttk.Button(prev, text="Gerar resumo por obra", command=self.on_forecast).grid(row=0, column=0, sticky="w")

        self.tree_prev = ttk.Treeview(prev, columns=("obra", "ent", "cap", "inst", "fila"), show="headings", height=8)
        for col, txt, w in [
            ("obra", "Obra", 220),
            ("ent", "Entradas (prontos)", 130),
            ("cap", "Capacidade", 100),
            ("inst", "Instalados", 100),
            ("fila", "Fila final", 100),
        ]:
            self.tree_prev.heading(col, text=txt)
            self.tree_prev.column(col, width=w, anchor="w")
        self.tree_prev.grid(row=1, column=0, pady=(8, 0), sticky="ew")

        self.statusbar = ttk.Label(
            frm,
            text="Enter=Buscar | F1=Iniciar | F2=Pronto | F3=Instalado",
            foreground="#333",
        )
        self.statusbar.grid(row=4, column=0, columnspan=3, pady=(10, 0), sticky="w")

    def _bind_keys(self):
        self.bind("<Return>", lambda e: self.on_search())
        self.bind("<F1>", lambda e: self.on_iniciar_producao())
        self.bind("<F2>", lambda e: self.on_pronto())
        self.bind("<F3>", lambda e: self.on_instalado())

    def _focus_qr(self):
        self.after(120, lambda: self.qr_entry.focus_set())

    def _set_message(self, msg: str):
        self.statusbar.config(text=msg)

    def on_search(self):
        qr = (self.qr_var.get() or "").strip()
        if not qr:
            self._set_message("Digite/Leia um QR.")
            self._focus_qr()
            return

        row = get_item_by_qr(self.conn, qr)
        if not row:
            self.current_item = None
            self.lbl_title.config(text=f"QR {qr} não encontrado")
            for v in self.info.values():
                v.config(text="—")
            self._set_buttons_state(False)
            self._set_message("Não existe no banco. Se for item novo, use 'Cadastrar item'.")
            return

        self.current_item = row
        self._render_item(row)
        self._set_buttons_state(True)
        self._set_message("Item carregado. Use F1/F2/F3 ou botões.")
        self._focus_qr()

    def _set_buttons_state(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.btn_iniciar.config(state=state)
        self.btn_pronto.config(state=state)
        self.btn_inst.config(state=state)

    def _render_item(self, row):
        produto = f"{row['produto_sku']} - {row['produto_desc'] or ''}".strip()
        st = row["status"]
        self.lbl_title.config(text=f"Item #{row['id']} | QR: {row['qr_code']}")

        self.info["obra_nome"].config(text=row["obra_nome"])
        self.info["produto"].config(text=produto)
        self.info["status"].config(text=STATUS_LABEL.get(st, st))
        self.info["data_inicio_producao"].config(text=row["data_inicio_producao"] or "—")
        self.info["data_real_fim_producao"].config(text=row["data_real_fim_producao"] or "—")
        self.info["data_real_instalado"].config(text=row["data_real_instalado"] or "—")

        # Previsto pronto em = data_inicio_producao + lead_time_uteis (dias úteis)
        prev = "—"
        try:
            if row["data_inicio_producao"]:
                y, m, d = map(int, row["data_inicio_producao"].split("-"))
                di = date(y, m, d)
                lead = int(row["lead_time_uteis"] or 10)
                dp = add_business_days(di, lead)
                prev = dp.isoformat()
        except Exception:
            prev = "—"
        self.info["data_prev_pronto"].config(text=prev)

        # Botões por status (evita “pulos”)
        self.btn_iniciar.config(state="normal" if st in ("a_produzir",) else "disabled")
        self.btn_pronto.config(state="normal" if st in ("a_produzir", "em_producao") else "disabled")
        self.btn_inst.config(state="normal" if st in ("pronto_instalar",) else "disabled")

    def _reload_current(self):
        if not self.current_item:
            return
        qr = self.current_item["qr_code"]
        row = get_item_by_qr(self.conn, qr)
        if row:
            self.current_item = row
            self._render_item(row)

    def on_iniciar_producao(self):
        if not self.current_item:
            return
        set_status_iniciar_producao(self.conn, self.current_item["id"])
        self._set_message("Status atualizado: EM PRODUÇÃO.")
        self._reload_current()
        self._focus_qr()

    def on_pronto(self):
        if not self.current_item:
            return
        set_status_pronto_instalar(self.conn, self.current_item["id"])
        self._set_message("Status atualizado: PRONTO P/ INSTALAR.")
        self._reload_current()
        self._focus_qr()

    def on_instalado(self):
        if not self.current_item:
            return
        set_status_instalado(self.conn, self.current_item["id"])
        self._set_message("Status atualizado: INSTALADO.")
        self._reload_current()
        self._focus_qr()

    def on_cadastrar_popup(self):
        qr = (self.qr_var.get() or "").strip()

        pop = tk.Toplevel(self)
        pop.title("Cadastrar item")
        pop.resizable(False, False)
        pad = 10
        f = ttk.Frame(pop, padding=pad)
        f.grid(row=0, column=0)

        ttk.Label(f, text="QR:").grid(row=0, column=0, sticky="w")
        e_qr = ttk.Entry(f, width=45)
        e_qr.grid(row=0, column=1, sticky="w")
        e_qr.insert(0, qr)

        obras = list_obras(self.conn)
        produtos = list_produtos(self.conn)

        ttk.Label(f, text="Obra:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        obra_var = tk.StringVar()
        cb_obra = ttk.Combobox(
            f, textvariable=obra_var, state="readonly", width=42,
            values=[f"{o['id']} - {o['nome']}" for o in obras]
        )
        cb_obra.grid(row=1, column=1, sticky="w", pady=(8, 0))

        ttk.Label(f, text="Produto:").grid(row=2, column=0, sticky="w", pady=(8, 0))
        prod_var = tk.StringVar()
        cb_prod = ttk.Combobox(
            f, textvariable=prod_var, state="readonly", width=42,
            values=[f"{p['id']} - {p['sku']}" for p in produtos]
        )
        cb_prod.grid(row=2, column=1, sticky="w", pady=(8, 0))

        ttk.Label(f, text="Obs:").grid(row=3, column=0, sticky="w", pady=(8, 0))
        obs = ttk.Entry(f, width=45)
        obs.grid(row=3, column=1, sticky="w", pady=(8, 0))

        def parse_id(s: str) -> int:
            return int(s.split("-", 1)[0].strip())

        def salvar():
            try:
                qr2 = e_qr.get().strip()
                if not qr2:
                    messagebox.showerror("Erro", "QR vazio.")
                    return
                if not obra_var.get() or not prod_var.get():
                    messagebox.showerror("Erro", "Selecione obra e produto.")
                    return
                obra_id = parse_id(obra_var.get())
                prod_id = parse_id(prod_var.get())
                create_item_minimal(self.conn, qr2, obra_id, prod_id, obs.get().strip())
                messagebox.showinfo("OK", "Item cadastrado como A PRODUZIR.")
                pop.destroy()
                self.qr_var.set(qr2)
                self.on_search()
            except Exception as ex:
                messagebox.showerror("Erro", str(ex))

        ttk.Button(f, text="Salvar", command=salvar).grid(row=4, column=1, sticky="e", pady=(10, 0))

        pop.transient(self)
        pop.grab_set()
        self.after(80, lambda: e_qr.focus_set())

    def on_forecast(self):
        for iid in self.tree_prev.get_children():
            self.tree_prev.delete(iid)

        obras, rows = build_forecast_30d(self.conn, start_day=date.today(), horizon_bd=30)

        from collections import defaultdict
        entradas = defaultdict(float)
        capacidade = defaultdict(float)
        instalados = defaultdict(float)
        fila_end = {}

        for r in rows:
            entradas[r.obra_id] += r.entradas_prontas
            capacidade[r.obra_id] += r.capacidade_instal
            instalados[r.obra_id] += r.instalados
            fila_end[r.obra_id] = r.fila_final

        for o in obras:
            oid = o["id"]
            self.tree_prev.insert("", "end", values=(
                o["nome"],
                f"{entradas[oid]:.1f}",
                f"{capacidade[oid]:.1f}",
                f"{instalados[oid]:.1f}",
                f"{fila_end.get(oid, 0.0):.1f}",
            ))

        self._set_message("Previsão gerada (30 dias úteis).")

    # -----------------------
    # ADMIN (Obra/Produto/Equipe/Alocação)
    # -----------------------
    def _build_admin(self, frm):
        nb2 = ttk.Notebook(frm)
        nb2.grid(row=0, column=0, sticky="nsew")

        t_obras = ttk.Frame(nb2, padding=10)
        t_prod = ttk.Frame(nb2, padding=10)
        t_eqp = ttk.Frame(nb2, padding=10)
        t_aloc = ttk.Frame(nb2, padding=10)

        nb2.add(t_obras, text="Obras")
        nb2.add(t_prod, text="Produtos")
        nb2.add(t_eqp, text="Equipes")
        nb2.add(t_aloc, text="Alocações")

        self._admin_obras(t_obras)
        self._admin_produtos(t_prod)
        self._admin_equipes(t_eqp)
        self._admin_alocacoes(t_aloc)

    def _admin_obras(self, frm):
        row = 0
        ttk.Label(frm, text="Nome:").grid(row=row, column=0, sticky="w")
        self.adm_obra_nome = ttk.Entry(frm, width=35)
        self.adm_obra_nome.grid(row=row, column=1, sticky="w")

        ttk.Label(frm, text="Local:").grid(row=row, column=2, sticky="w", padx=(10, 0))
        self.adm_obra_local = ttk.Entry(frm, width=25)
        self.adm_obra_local.grid(row=row, column=3, sticky="w")

        row += 1
        ttk.Label(frm, text="Prioridade:").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.adm_obra_prio = ttk.Entry(frm, width=10)
        self.adm_obra_prio.grid(row=row, column=1, sticky="w", pady=(8, 0))
        self.adm_obra_prio.insert(0, "0")

        ttk.Button(frm, text="Cadastrar obra", command=self._obra_add).grid(row=row, column=3, sticky="e", pady=(8, 0))

        row += 1
        self.tree_obras = ttk.Treeview(frm, columns=("id", "nome", "local", "status", "prio"), show="headings", height=10)
        for col, txt, w in [
            ("id", "ID", 60),
            ("nome", "Nome", 220),
            ("local", "Local", 160),
            ("status", "Status", 90),
            ("prio", "Prior.", 60),
        ]:
            self.tree_obras.heading(col, text=txt)
            self.tree_obras.column(col, width=w, anchor="w")
        self.tree_obras.grid(row=row, column=0, columnspan=4, pady=(10, 0), sticky="ew")

        row += 1
        btns = ttk.Frame(frm)
        btns.grid(row=row, column=0, columnspan=4, pady=(8, 0), sticky="ew")
        ttk.Button(btns, text="Atualizar lista", command=self._obra_refresh).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btns, text="Marcar concluída", command=lambda: self._obra_set_status("concluida")).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(btns, text="Marcar ativa", command=lambda: self._obra_set_status("ativa")).grid(row=0, column=2)

        self._obra_refresh()

    def _obra_add(self):
        try:
            nome = self.adm_obra_nome.get().strip()
            if not nome:
                messagebox.showerror("Erro", "Nome da obra é obrigatório.")
                return
            local = self.adm_obra_local.get().strip()
            prio = int(self.adm_obra_prio.get().strip() or "0")
            create_obra(self.conn, nome, local, prio)

            self.adm_obra_nome.delete(0, tk.END)
            self.adm_obra_local.delete(0, tk.END)
            self.adm_obra_prio.delete(0, tk.END)
            self.adm_obra_prio.insert(0, "0")

            self._obra_refresh()
            messagebox.showinfo("OK", "Obra cadastrada.")
        except Exception as ex:
            messagebox.showerror("Erro", str(ex))

    def _obra_refresh(self):
        for iid in self.tree_obras.get_children():
            self.tree_obras.delete(iid)
        for o in list_obras_all(self.conn):
            self.tree_obras.insert("", "end", values=(o["id"], o["nome"], o["local"] or "", o["status"], o["prioridade"]))

    def _obra_set_status(self, status: str):
        sel = self.tree_obras.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma obra na lista.")
            return
        obra_id = int(self.tree_obras.item(sel[0])["values"][0])
        set_obra_status(self.conn, obra_id, status)
        self._obra_refresh()

    def _admin_produtos(self, frm):
        row = 0
        ttk.Label(frm, text="SKU:").grid(row=row, column=0, sticky="w")
        self.adm_prod_sku = ttk.Entry(frm, width=20)
        self.adm_prod_sku.grid(row=row, column=1, sticky="w")

        ttk.Label(frm, text="Lead time (úteis):").grid(row=row, column=2, sticky="w", padx=(10, 0))
        self.adm_prod_lt = ttk.Entry(frm, width=10)
        self.adm_prod_lt.grid(row=row, column=3, sticky="w")
        self.adm_prod_lt.insert(0, "10")

        row += 1
        ttk.Label(frm, text="Descrição:").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.adm_prod_desc = ttk.Entry(frm, width=55)
        self.adm_prod_desc.grid(row=row, column=1, columnspan=3, sticky="w", pady=(8, 0))

        row += 1
        ttk.Button(frm, text="Cadastrar produto", command=self._prod_add).grid(row=row, column=3, sticky="e", pady=(8, 0))

        row += 1
        self.tree_prod = ttk.Treeview(frm, columns=("id", "sku", "desc", "lt"), show="headings", height=10)
        for col, txt, w in [
            ("id", "ID", 60),
            ("sku", "SKU", 120),
            ("desc", "Descrição", 280),
            ("lt", "LT úteis", 80),
        ]:
            self.tree_prod.heading(col, text=txt)
            self.tree_prod.column(col, width=w, anchor="w")
        self.tree_prod.grid(row=row, column=0, columnspan=4, pady=(10, 0), sticky="ew")

        row += 1
        ttk.Button(frm, text="Atualizar lista", command=self._prod_refresh).grid(row=row, column=0, pady=(8, 0), sticky="w")
        self._prod_refresh()

    def _prod_add(self):
        try:
            sku = self.adm_prod_sku.get().strip()
            if not sku:
                messagebox.showerror("Erro", "SKU é obrigatório.")
                return
            desc = self.adm_prod_desc.get().strip()
            lt = int(self.adm_prod_lt.get().strip() or "10")
            create_produto(self.conn, sku, desc, lt)

            self.adm_prod_sku.delete(0, tk.END)
            self.adm_prod_desc.delete(0, tk.END)
            self.adm_prod_lt.delete(0, tk.END)
            self.adm_prod_lt.insert(0, "10")

            self._prod_refresh()
            messagebox.showinfo("OK", "Produto cadastrado.")
        except Exception as ex:
            messagebox.showerror("Erro", str(ex))

    def _prod_refresh(self):
        for iid in self.tree_prod.get_children():
            self.tree_prod.delete(iid)
        for p in list_produtos_all(self.conn):
            self.tree_prod.insert("", "end", values=(p["id"], p["sku"], p["descricao"] or "", p["lead_time_uteis"]))

    def _admin_equipes(self, frm):
        row = 0
        ttk.Label(frm, text="Nome equipe:").grid(row=row, column=0, sticky="w")
        self.adm_eq_nome = ttk.Entry(frm, width=30)
        self.adm_eq_nome.grid(row=row, column=1, sticky="w")
        ttk.Button(frm, text="Cadastrar equipe", command=self._eq_add).grid(row=row, column=3, sticky="e")

        row += 1
        self.tree_eq = ttk.Treeview(frm, columns=("id", "nome", "ativa"), show="headings", height=10)
        for col, txt, w in [
            ("id", "ID", 60),
            ("nome", "Nome", 260),
            ("ativa", "Ativa", 80),
        ]:
            self.tree_eq.heading(col, text=txt)
            self.tree_eq.column(col, width=w, anchor="w")
        self.tree_eq.grid(row=row, column=0, columnspan=4, pady=(10, 0), sticky="ew")

        row += 1
        btns = ttk.Frame(frm)
        btns.grid(row=row, column=0, columnspan=4, pady=(8, 0), sticky="ew")
        ttk.Button(btns, text="Atualizar lista", command=self._eq_refresh).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btns, text="Desativar", command=lambda: self._eq_set(0)).grid(row=0, column=1, padx=(0, 8))
        ttk.Button(btns, text="Ativar", command=lambda: self._eq_set(1)).grid(row=0, column=2)

        self._eq_refresh()

    def _eq_add(self):
        try:
            nome = self.adm_eq_nome.get().strip()
            if not nome:
                messagebox.showerror("Erro", "Nome da equipe é obrigatório.")
                return
            create_equipe(self.conn, nome)
            self.adm_eq_nome.delete(0, tk.END)
            self._eq_refresh()
            messagebox.showinfo("OK", "Equipe cadastrada.")
        except Exception as ex:
            messagebox.showerror("Erro", str(ex))

    def _eq_refresh(self):
        for iid in self.tree_eq.get_children():
            self.tree_eq.delete(iid)
        for e in list_equipes_all(self.conn):
            self.tree_eq.insert("", "end", values=(e["id"], e["nome"], "Sim" if e["ativa"] else "Não"))

    def _eq_set(self, ativa: int):
        sel = self.tree_eq.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma equipe na lista.")
            return
        equipe_id = int(self.tree_eq.item(sel[0])["values"][0])
        set_equipe_ativa(self.conn, equipe_id, ativa)
        self._eq_refresh()

    def _admin_alocacoes(self, frm):
        row = 0
        ttk.Label(frm, text="Equipe:").grid(row=row, column=0, sticky="w")
        self.aloc_eq_var = tk.StringVar()
        self.cb_aloc_eq = ttk.Combobox(frm, textvariable=self.aloc_eq_var, state="readonly", width=35)
        self.cb_aloc_eq.grid(row=row, column=1, sticky="w")

        ttk.Label(frm, text="Obra:").grid(row=row, column=2, sticky="w", padx=(10, 0))
        self.aloc_obra_var = tk.StringVar()
        self.cb_aloc_obra = ttk.Combobox(frm, textvariable=self.aloc_obra_var, state="readonly", width=35)
        self.cb_aloc_obra.grid(row=row, column=3, sticky="w")

        row += 1
        ttk.Label(frm, text="Data início (YYYY-MM-DD):").grid(row=row, column=0, sticky="w", pady=(8, 0))
        self.aloc_ini = ttk.Entry(frm, width=18)
        self.aloc_ini.grid(row=row, column=1, sticky="w", pady=(8, 0))
        self.aloc_ini.insert(0, today_ymd())

        ttk.Label(frm, text="Dias por item:").grid(row=row, column=2, sticky="w", padx=(10, 0), pady=(8, 0))
        self.aloc_dpi = ttk.Entry(frm, width=10)
        self.aloc_dpi.grid(row=row, column=3, sticky="w", pady=(8, 0))
        self.aloc_dpi.insert(0, "3.5")

        row += 1
        ttk.Button(frm, text="Alocar equipe na obra", command=self._aloc_add).grid(row=row, column=3, sticky="e", pady=(8, 0))

        row += 1
        self.tree_aloc = ttk.Treeview(frm, columns=("id", "equipe", "obra", "ini", "fim", "dpi"), show="headings", height=10)
        for col, txt, w in [
            ("id", "ID", 60),
            ("equipe", "Equipe", 160),
            ("obra", "Obra", 200),
            ("ini", "Início", 90),
            ("fim", "Fim", 90),
            ("dpi", "Dias/Item", 80),
        ]:
            self.tree_aloc.heading(col, text=txt)
            self.tree_aloc.column(col, width=w, anchor="w")
        self.tree_aloc.grid(row=row, column=0, columnspan=4, pady=(10, 0), sticky="ew")

        row += 1
        btns = ttk.Frame(frm)
        btns.grid(row=row, column=0, columnspan=4, pady=(8, 0), sticky="ew")
        ttk.Button(btns, text="Atualizar listas", command=self._aloc_refresh_all).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(btns, text="Encerrar alocação", command=self._aloc_end).grid(row=0, column=1)

        self._aloc_refresh_all()

    def _aloc_refresh_all(self):
        equipes = [e for e in list_equipes_all(self.conn) if e["ativa"]]
        obras = [o for o in list_obras_all(self.conn) if o["status"] == "ativa"]

        self.cb_aloc_eq["values"] = [f"{e['id']} - {e['nome']}" for e in equipes]
        self.cb_aloc_obra["values"] = [f"{o['id']} - {o['nome']}" for o in obras]

        for iid in self.tree_aloc.get_children():
            self.tree_aloc.delete(iid)
        for a in list_alocacoes(self.conn):
            self.tree_aloc.insert("", "end", values=(
                a["id"],
                a["equipe"],
                a["obra"],
                a["data_inicio"],
                a["data_fim"] or "",
                f"{float(a['dias_por_item']):.2f}",
            ))

    def _aloc_add(self):
        try:
            if not self.aloc_eq_var.get() or not self.aloc_obra_var.get():
                messagebox.showerror("Erro", "Selecione equipe e obra.")
                return
            equipe_id = int(self.aloc_eq_var.get().split("-", 1)[0].strip())
            obra_id = int(self.aloc_obra_var.get().split("-", 1)[0].strip())
            di = self.aloc_ini.get().strip()
            dpi = float(self.aloc_dpi.get().strip() or "3.5")
            create_alocacao(self.conn, equipe_id, obra_id, di, dpi)
            self._aloc_refresh_all()
            messagebox.showinfo("OK", "Equipe alocada.")
        except Exception as ex:
            messagebox.showerror("Erro", str(ex))

    def _aloc_end(self):
        sel = self.tree_aloc.selection()
        if not sel:
            messagebox.showwarning("Atenção", "Selecione uma alocação na lista.")
            return
        aloc_id = int(self.tree_aloc.item(sel[0])["values"][0])
        encerrar_alocacao(self.conn, aloc_id, today_ymd())
        self._aloc_refresh_all()


def run():
    App().mainloop()