from datetime import date
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

import database

TIPOS_SERVICO = (
    "Toldo de lona",
    "Cobertura de policarbonato",
    "Telha termoacústica",
    "Telha metálica",
    "Telhado colonial metálico",
    "Rufos e calhas",
    "Instalação",
    "Manutenção",
    "Outro",
)


class FinanceiroFrame(ttk.Frame):
    def __init__(self, master, db_path):
        super().__init__(master, padding=10)
        self.db_path = db_path
        self._criar_telas()
        self.refresh()

    def _criar_telas(self):
        self.paginas = ttk.Notebook(self)
        self.paginas.pack(fill="both", expand=True)

        self.aba_fluxo = ttk.Frame(self.paginas, padding=10)
        self.aba_vendas = ttk.Frame(self.paginas, padding=10)
        self.aba_despesas = ttk.Frame(self.paginas, padding=10)
        self.paginas.add(self.aba_fluxo, text="Fluxo de caixa")
        self.paginas.add(self.aba_vendas, text="Vendas e recebimentos")
        self.paginas.add(self.aba_despesas, text="Despesas e pagamentos")
        self._criar_fluxo()
        self._criar_vendas()
        self._criar_despesas()

    def _criar_fluxo(self):
        filtros = ttk.Frame(self.aba_fluxo)
        filtros.pack(fill="x", pady=(0, 8))
        hoje = date.today()
        inicio_mes = hoje.replace(day=1).strftime("%d/%m/%Y")
        ttk.Label(filtros, text="De:").pack(side="left")
        self.inicio_periodo = ttk.Entry(filtros, width=12)
        self.inicio_periodo.insert(0, inicio_mes)
        self.inicio_periodo.pack(side="left", padx=(5, 12))
        ttk.Label(filtros, text="Até:").pack(side="left")
        self.fim_periodo = ttk.Entry(filtros, width=12)
        self.fim_periodo.insert(0, hoje.strftime("%d/%m/%Y"))
        self.fim_periodo.pack(side="left", padx=5)
        ttk.Button(filtros, text="Aplicar período", command=self.atualizar_fluxo).pack(
            side="left", padx=8
        )
        ttk.Button(filtros, text="Fazer backup agora", command=self.fazer_backup).pack(
            side="right"
        )

        saldo_inicial = ttk.LabelFrame(
            self.aba_fluxo, text="Saldo inicial de caixa", padding=8
        )
        saldo_inicial.pack(fill="x", pady=(0, 10))
        ttk.Label(saldo_inicial, text="Valor disponível:").pack(side="left")
        self.valor_saldo_inicial = ttk.Entry(saldo_inicial, width=16)
        self.valor_saldo_inicial.insert(0, "0,00")
        self.valor_saldo_inicial.pack(side="left", padx=5)
        ttk.Label(saldo_inicial, text="Válido a partir de:").pack(side="left", padx=(12, 0))
        self.data_saldo_inicial = ttk.Entry(saldo_inicial, width=12)
        self.data_saldo_inicial.insert(0, hoje.strftime("%d/%m/%Y"))
        self.data_saldo_inicial.pack(side="left", padx=5)
        ttk.Button(
            saldo_inicial, text="Salvar saldo inicial", command=self.salvar_saldo_inicial
        ).pack(side="left", padx=8)

        quadro_indicadores = ttk.Frame(self.aba_fluxo)
        quadro_indicadores.pack(fill="x", pady=(0, 10))
        indicadores = (
            ("saldo_inicial_centavos", "Saldo inicial do período"),
            ("faturamento_centavos", "Faturamento no período"),
            ("recebido_centavos", "Recebido no período"),
            ("pago_centavos", "Pago no período"),
            ("movimento_liquido_centavos", "Movimento líquido"),
            ("saldo_final_centavos", "Saldo final"),
            ("a_receber_centavos", "A receber (vendas abertas)"),
            ("a_pagar_centavos", "A pagar (despesas abertas)"),
            ("vendas_quantidade", "Vendas no período"),
        )
        self.indicadores = {}
        for indice, (chave, titulo) in enumerate(indicadores):
            linha, coluna = divmod(indice, 3)
            cartao = ttk.LabelFrame(quadro_indicadores, text=titulo, padding=(10, 8))
            cartao.grid(row=linha, column=coluna, sticky="nsew", padx=4, pady=4)
            valor = ttk.Label(cartao, text="—", font=("Segoe UI", 12, "bold"))
            valor.pack(anchor="w")
            self.indicadores[chave] = valor
        for coluna in range(3):
            quadro_indicadores.columnconfigure(coluna, weight=1)

        ttk.Label(
            self.aba_fluxo,
            text="Somente recebimentos e pagamentos registrados afetam o caixa. "
            "Vendas e despesas em aberto aparecem separadamente.",
        ).pack(anchor="w", pady=(0, 5))
        colunas = ("data", "tipo", "referencia", "descricao", "valor", "forma")
        self.tabela_fluxo = ttk.Treeview(
            self.aba_fluxo, columns=colunas, show="headings", height=10
        )
        titulos = {
            "data": "Data",
            "tipo": "Movimento",
            "referencia": "Número",
            "descricao": "Descrição",
            "valor": "Valor",
            "forma": "Forma",
        }
        larguras = {"data": 95, "tipo": 110, "referencia": 100, "descricao": 350, "valor": 120, "forma": 130}
        for coluna in colunas:
            self.tabela_fluxo.heading(coluna, text=titulos[coluna])
            self.tabela_fluxo.column(
                coluna, width=larguras[coluna],
                anchor="e" if coluna == "valor" else "w",
                stretch=coluna == "descricao",
            )
        self._adicionar_scrollbars(self.aba_fluxo, self.tabela_fluxo)

    def _criar_vendas(self):
        formulario = ttk.LabelFrame(self.aba_vendas, text="Registrar venda ou serviço", padding=10)
        formulario.pack(fill="x", pady=(0, 8))
        ttk.Label(formulario, text="Cliente").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.cliente_venda = ttk.Combobox(formulario, state="readonly", width=34)
        self.cliente_venda.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Tipo de serviço").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.tipo_venda = ttk.Combobox(
            formulario, state="readonly", values=TIPOS_SERVICO, width=30
        )
        self.tipo_venda.grid(row=0, column=3, sticky="ew", padx=4, pady=4)
        self.tipo_venda.set(TIPOS_SERVICO[0])
        ttk.Label(formulario, text="Descrição").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.descricao_venda = ttk.Entry(formulario)
        self.descricao_venda.grid(row=1, column=1, columnspan=3, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Valor contratado (R$)").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        self.valor_venda = ttk.Entry(formulario, width=18)
        self.valor_venda.grid(row=2, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(formulario, text="Data da venda").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        self.data_venda = ttk.Entry(formulario, width=14)
        self.data_venda.insert(0, date.today().strftime("%d/%m/%Y"))
        self.data_venda.grid(row=2, column=3, sticky="w", padx=4, pady=4)
        ttk.Button(formulario, text="Registrar venda", command=self.salvar_venda).grid(
            row=3, column=0, columnspan=4, sticky="e", padx=4, pady=6
        )
        for coluna in (1, 3):
            formulario.columnconfigure(coluna, weight=1)

        recebimento = ttk.LabelFrame(self.aba_vendas, text="Registrar recebimento (total ou parcial)", padding=10)
        recebimento.pack(fill="x", pady=(0, 8))
        ttk.Label(recebimento, text="Venda em aberto").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.venda_recebimento = ttk.Combobox(recebimento, state="readonly", width=48)
        self.venda_recebimento.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(recebimento, text="Valor (R$)").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.valor_recebimento = ttk.Entry(recebimento, width=16)
        self.valor_recebimento.grid(row=0, column=3, padx=4, pady=4)
        ttk.Label(recebimento, text="Data").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.data_recebimento = ttk.Entry(recebimento, width=14)
        self.data_recebimento.insert(0, date.today().strftime("%d/%m/%Y"))
        self.data_recebimento.grid(row=1, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(recebimento, text="Forma de pagamento").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        self.forma_recebimento = ttk.Combobox(
            recebimento, state="readonly", values=database.PAYMENT_METHODS, width=18
        )
        self.forma_recebimento.grid(row=1, column=3, sticky="w", padx=4, pady=4)
        self.forma_recebimento.set(database.PAYMENT_METHODS[0])
        ttk.Button(
            recebimento, text="Confirmar recebimento", command=self.salvar_recebimento
        ).grid(row=2, column=0, columnspan=4, sticky="e", padx=4, pady=6)
        recebimento.columnconfigure(1, weight=1)

        colunas = ("numero", "cliente", "tipo", "total", "recebido", "pendente", "data")
        self.tabela_vendas = ttk.Treeview(
            self.aba_vendas, columns=colunas, show="headings", height=8
        )
        titulos = {
            "numero": "Venda", "cliente": "Cliente", "tipo": "Serviço",
            "total": "Contratado", "recebido": "Recebido", "pendente": "Pendente", "data": "Data",
        }
        for coluna in colunas:
            self.tabela_vendas.heading(coluna, text=titulos[coluna])
            self.tabela_vendas.column(
                coluna, width=135 if coluna in ("cliente", "tipo") else 110,
                anchor="e" if coluna in ("total", "recebido", "pendente") else "w",
                stretch=coluna in ("cliente", "tipo"),
            )
        self._adicionar_scrollbars(self.aba_vendas, self.tabela_vendas)

    def _criar_despesas(self):
        formulario = ttk.LabelFrame(self.aba_despesas, text="Registrar despesa ou conta", padding=10)
        formulario.pack(fill="x", pady=(0, 8))
        ttk.Label(formulario, text="Descrição").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.descricao_despesa = ttk.Entry(formulario)
        self.descricao_despesa.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Fornecedor").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.fornecedor_despesa = ttk.Entry(formulario)
        self.fornecedor_despesa.grid(row=0, column=3, sticky="ew", padx=4, pady=4)
        ttk.Label(formulario, text="Categoria").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.categoria_despesa = ttk.Combobox(
            formulario, state="readonly", values=database.EXPENSE_CATEGORIES, width=30
        )
        self.categoria_despesa.grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        self.categoria_despesa.set(database.EXPENSE_CATEGORIES[0])
        ttk.Label(formulario, text="Valor total (R$)").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        self.valor_despesa = ttk.Entry(formulario, width=18)
        self.valor_despesa.grid(row=1, column=3, sticky="w", padx=4, pady=4)
        ttk.Label(formulario, text="Data da compra").grid(row=2, column=0, sticky="w", padx=4, pady=4)
        self.data_compra = ttk.Entry(formulario, width=14)
        self.data_compra.insert(0, date.today().strftime("%d/%m/%Y"))
        self.data_compra.grid(row=2, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(formulario, text="Vencimento").grid(row=2, column=2, sticky="w", padx=4, pady=4)
        self.data_vencimento = ttk.Entry(formulario, width=14)
        self.data_vencimento.insert(0, date.today().strftime("%d/%m/%Y"))
        self.data_vencimento.grid(row=2, column=3, sticky="w", padx=4, pady=4)
        ttk.Button(formulario, text="Registrar despesa", command=self.salvar_despesa).grid(
            row=3, column=0, columnspan=4, sticky="e", padx=4, pady=6
        )
        for coluna in (1, 3):
            formulario.columnconfigure(coluna, weight=1)

        pagamento = ttk.LabelFrame(self.aba_despesas, text="Registrar pagamento (total ou parcial)", padding=10)
        pagamento.pack(fill="x", pady=(0, 8))
        ttk.Label(pagamento, text="Despesa em aberto").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        self.despesa_pagamento = ttk.Combobox(pagamento, state="readonly", width=48)
        self.despesa_pagamento.grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Label(pagamento, text="Valor (R$)").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        self.valor_pagamento = ttk.Entry(pagamento, width=16)
        self.valor_pagamento.grid(row=0, column=3, padx=4, pady=4)
        ttk.Label(pagamento, text="Data").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        self.data_pagamento = ttk.Entry(pagamento, width=14)
        self.data_pagamento.insert(0, date.today().strftime("%d/%m/%Y"))
        self.data_pagamento.grid(row=1, column=1, sticky="w", padx=4, pady=4)
        ttk.Label(pagamento, text="Forma de pagamento").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        self.forma_pagamento = ttk.Combobox(
            pagamento, state="readonly", values=database.PAYMENT_METHODS, width=18
        )
        self.forma_pagamento.grid(row=1, column=3, sticky="w", padx=4, pady=4)
        self.forma_pagamento.set(database.PAYMENT_METHODS[0])
        ttk.Button(
            pagamento, text="Confirmar pagamento", command=self.salvar_pagamento
        ).grid(row=2, column=0, columnspan=4, sticky="e", padx=4, pady=6)
        pagamento.columnconfigure(1, weight=1)

        colunas = ("descricao", "fornecedor", "categoria", "total", "pago", "pendente", "vencimento", "status")
        self.tabela_despesas = ttk.Treeview(
            self.aba_despesas, columns=colunas, show="headings", height=8
        )
        titulos = {
            "descricao": "Despesa", "fornecedor": "Fornecedor", "categoria": "Categoria",
            "total": "Total", "pago": "Pago", "pendente": "Pendente",
            "vencimento": "Vencimento", "status": "Status",
        }
        for coluna in colunas:
            self.tabela_despesas.heading(coluna, text=titulos[coluna])
            self.tabela_despesas.column(
                coluna, width=140 if coluna in ("descricao", "categoria", "fornecedor") else 110,
                anchor="e" if coluna in ("total", "pago", "pendente") else "w",
                stretch=coluna in ("descricao", "categoria"),
            )
        self._adicionar_scrollbars(self.aba_despesas, self.tabela_despesas)

    @staticmethod
    def _adicionar_scrollbars(parent, tree):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.pack(side="left", fill="both", expand=True)
        vertical.pack(side="right", fill="y")
        horizontal.pack(side="bottom", fill="x")

    @staticmethod
    def _selected_id(value):
        if not value:
            raise ValueError("Selecione um registro.")
        try:
            return int(value.split("|", 1)[0].strip())
        except ValueError as error:
            raise ValueError("Selecione um registro válido.") from error

    def _report_error(self, error):
        messagebox.showerror("Não foi possível concluir", str(error), parent=self)

    def _safe_refresh(self):
        try:
            self.refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def salvar_saldo_inicial(self):
        try:
            value = database.parse_money_cents(self.valor_saldo_inicial.get())
            starting_date = database.parse_br_date(self.data_saldo_inicial.get())
            database.set_opening_balance(self.db_path, value, starting_date)
            self.inicio_periodo.delete(0, tk.END)
            self.inicio_periodo.insert(0, self.data_saldo_inicial.get())
            messagebox.showinfo(
                "Saldo atualizado",
                "O saldo inicial e sua data de referência foram salvos.",
                parent=self,
            )
            self._safe_refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def fazer_backup(self):
        try:
            backup_path = database.create_backup(self.db_path)
            messagebox.showinfo(
                "Backup concluído",
                f"Cópia do banco salva em:\n{backup_path}",
                parent=self,
            )
        except (OSError, sqlite3.Error) as error:
            self._report_error(error)

    def salvar_venda(self):
        try:
            cliente_id = self._selected_id(self.cliente_venda.get())
            valor = database.parse_money_cents(self.valor_venda.get())
            data_venda = database.parse_br_date(self.data_venda.get())
            database.create_sale(
                self.db_path,
                cliente_id,
                self.tipo_venda.get(),
                self.descricao_venda.get(),
                valor,
                data_venda,
            )
            self.descricao_venda.delete(0, tk.END)
            self.valor_venda.delete(0, tk.END)
            messagebox.showinfo(
                "Venda registrada",
                "A venda foi registrada sem gerar recebimento automático.",
                parent=self,
            )
            self._safe_refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def salvar_recebimento(self):
        try:
            venda_id = self._selected_id(self.venda_recebimento.get())
            valor = database.parse_money_cents(self.valor_recebimento.get())
            data_recebimento = database.parse_br_date(self.data_recebimento.get())
            database.register_receipt(
                self.db_path,
                venda_id,
                valor,
                data_recebimento,
                self.forma_recebimento.get(),
            )
            self.valor_recebimento.delete(0, tk.END)
            messagebox.showinfo("Recebimento registrado", "O pagamento foi lançado no caixa.", parent=self)
            self._safe_refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def salvar_despesa(self):
        try:
            valor = database.parse_money_cents(self.valor_despesa.get())
            data_compra = database.parse_br_date(self.data_compra.get())
            data_vencimento = database.parse_br_date(self.data_vencimento.get())
            database.create_expense(
                self.db_path,
                self.descricao_despesa.get(),
                self.fornecedor_despesa.get(),
                self.categoria_despesa.get(),
                valor,
                data_compra,
                data_vencimento,
            )
            self.descricao_despesa.delete(0, tk.END)
            self.fornecedor_despesa.delete(0, tk.END)
            self.valor_despesa.delete(0, tk.END)
            messagebox.showinfo(
                "Despesa registrada",
                "A despesa foi registrada como obrigação. O caixa só muda ao registrar o pagamento.",
                parent=self,
            )
            self._safe_refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def salvar_pagamento(self):
        try:
            despesa_id = self._selected_id(self.despesa_pagamento.get())
            valor = database.parse_money_cents(self.valor_pagamento.get())
            data_pagamento = database.parse_br_date(self.data_pagamento.get())
            database.register_expense_payment(
                self.db_path,
                despesa_id,
                valor,
                data_pagamento,
                self.forma_pagamento.get(),
            )
            self.valor_pagamento.delete(0, tk.END)
            messagebox.showinfo("Pagamento registrado", "O pagamento foi lançado no caixa.", parent=self)
            self._safe_refresh()
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    def atualizar_fluxo(self):
        try:
            inicio = database.parse_br_date(self.inicio_periodo.get())
            fim = database.parse_br_date(self.fim_periodo.get())
            summary = database.get_cash_summary(self.db_path, inicio, fim)
            movements = database.list_cash_movements(self.db_path, inicio, fim)
            for key, label in self.indicadores.items():
                value = summary[key]
                label.config(
                    text=str(value) if key == "vendas_quantidade"
                    else database.format_money(value)
                )
            self._substituir_linhas(
                self.tabela_fluxo,
                [
                    (
                        database.format_br_date(row["data"]),
                        row["tipo"],
                        row["referencia"],
                        row["descricao"],
                        database.format_money(row["valor_centavos"] * row["sinal"]),
                        row["forma_pagamento"],
                    )
                    for row in movements
                ],
            )
        except (ValueError, sqlite3.Error) as error:
            self._report_error(error)

    @staticmethod
    def _substituir_linhas(tree, rows):
        for item in tree.get_children():
            tree.delete(item)
        for row in rows:
            tree.insert("", tk.END, values=row)

    def _atualizar_clientes(self):
        customers = database.list_customers(self.db_path)
        self.cliente_venda["values"] = [
            f"{row['id']} | {row['nome']}" for row in customers
        ]
        if self.cliente_venda.get() not in self.cliente_venda["values"]:
            self.cliente_venda.set("")

    def _atualizar_vendas(self):
        sales = database.list_sales(self.db_path)
        self._substituir_linhas(
            self.tabela_vendas,
            [
                (
                    row["numero"], row["cliente"], row["tipo_servico"],
                    database.format_money(row["valor_total_centavos"]),
                    database.format_money(row["recebido_centavos"]),
                    database.format_money(row["pendente_centavos"]),
                    database.format_br_date(row["data_venda"]),
                )
                for row in sales
            ],
        )
        open_sales = database.list_sales(self.db_path, only_open=True)
        values = [
            f"{row['id']} | {row['numero']} — {row['cliente']} — "
            f"pendente {database.format_money(row['pendente_centavos'])}"
            for row in open_sales
        ]
        self.venda_recebimento["values"] = values
        if self.venda_recebimento.get() not in values:
            self.venda_recebimento.set("")

    def _atualizar_despesas(self):
        expenses = database.list_expenses(self.db_path)
        self._substituir_linhas(
            self.tabela_despesas,
            [
                (
                    row["descricao"], row["fornecedor"] or "", row["categoria"],
                    database.format_money(row["valor_total_centavos"]),
                    database.format_money(row["pago_centavos"]),
                    database.format_money(row["pendente_centavos"]),
                    database.format_br_date(row["data_vencimento"]), row["status"],
                )
                for row in expenses
            ],
        )
        open_expenses = database.list_expenses(self.db_path, only_open=True)
        values = [
            f"{row['id']} | {row['descricao']} — pendente "
            f"{database.format_money(row['pendente_centavos'])}"
            for row in open_expenses
        ]
        self.despesa_pagamento["values"] = values
        if self.despesa_pagamento.get() not in values:
            self.despesa_pagamento.set("")

    def refresh(self):
        opening_balance = database.get_opening_balance(self.db_path)
        opening_date = opening_balance["data_saldo_inicial"]
        self.valor_saldo_inicial.delete(0, tk.END)
        self.valor_saldo_inicial.insert(
            0, database.format_money(opening_balance["saldo_inicial_centavos"]).replace("R$ ", "")
        )
        self.data_saldo_inicial.delete(0, tk.END)
        self.data_saldo_inicial.insert(
            0, database.format_br_date(opening_date)
        )
        if database.parse_br_date(self.inicio_periodo.get()) < opening_date:
            self.inicio_periodo.delete(0, tk.END)
            self.inicio_periodo.insert(0, database.format_br_date(opening_date))
        self._atualizar_clientes()
        self._atualizar_vendas()
        self._atualizar_despesas()
        self.atualizar_fluxo()
