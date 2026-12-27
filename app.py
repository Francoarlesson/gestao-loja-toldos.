import csv
import math
import os
import sqlite3
from datetime import date, datetime
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import database
from financeiro_ui import FinanceiroFrame

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gestao_toldos.db")


def formatar_moeda(valor):
    return f"R$ {valor:,.2f}".replace(".", "v").replace(",", ".").replace("v", ",")


def converter_valor(texto):
    texto = texto.strip().replace("R$", "").replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    valor = float(texto)
    if not math.isfinite(valor):
        raise ValueError("O valor deve ser um número finito.")
    return valor

# --- BANCO DE DADOS ---
def conectar_bd():
    return database.initialize_database(DB_PATH)

# --- FUNÇÕES ---
def salvar_cliente():
    nome = entry_nome.get().strip()
    tel = entry_tel.get()
    end = entry_end.get()
    detalhes = entry_detalhes.get()
    entrada_str = entry_entrada.get()

    if not nome:
        messagebox.showwarning("Aviso", "O nome do cliente é obrigatório!")
        return

    try:
        entrada_val = converter_valor(entrada_str) if entrada_str else 0.0
        if entrada_val < 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Erro", "Valor de entrada inválido!")
        return

    conn = database.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO clientes (nome, telefone, endereco, detalhes, entrada) VALUES (?, ?, ?, ?, ?)",
        (nome, tel, end, detalhes, entrada_val)
    )
    conn.commit()
    conn.close()

    messagebox.showinfo("Sucesso", "Cliente registrado com sucesso!")
    limpar_campos_cliente()
    carregar_clientes()
    atualizar_combobox_clientes()
    atualizar_resumo_geral()

def zerar_banco_de_dados():
    confirmacao = simpledialog.askstring(
        "Confirmar manutenção",
        "Digite ZERAR para confirmar que deseja excluir todos os dados:",
    )
    if confirmacao != "ZERAR":
        return

    confirmar = messagebox.askyesno(
        "Atenção!",
        "Deseja realmente apagar TODOS os dados do sistema?\n"
        "Será criado um backup antes da exclusão."
    )
    if confirmar:
        try:
            backup_path = database.clear_all_data(DB_PATH)
        except (OSError, sqlite3.Error) as erro:
            messagebox.showerror("Erro", f"Não foi possível zerar os dados:\n{erro}")
            return

        messagebox.showinfo(
            "Sistema Zerado",
            f"Todos os dados foram apagados.\nBackup salvo em:\n{backup_path}",
        )
        
        # Atualiza a tela
        carregar_clientes()
        atualizar_combobox_clientes()
        atualizar_resumo_geral()
        
        combo_filtro_cliente.set('')
        for linha in tabela_gastos_obra.get_children():
            tabela_gastos_obra.delete(linha)
        lbl_obra_entrada.config(text="R$ 0,00")
        lbl_obra_gastos.config(text="R$ 0,00")
        lbl_obra_saldo.config(text="R$ 0,00")

def excluir_cliente():
    item_selecionado = tabela_clientes.selection()
    if not item_selecionado:
        messagebox.showwarning("Aviso", "Selecione um cliente na tabela para excluir!")
        return

    cliente_valores = tabela_clientes.item(item_selecionado, "values")
    cliente_id = cliente_valores[0]
    cliente_nome = cliente_valores[1]

    confirmar = messagebox.askyesno(
        "Confirmar Exclusão", 
        f"Tem certeza que deseja excluir o cliente '{cliente_nome}' e todos os gastos vinculados a ele?"
    )

    if confirmar:
        try:
            database.delete_customer(DB_PATH, cliente_id)
        except (ValueError, sqlite3.Error) as erro:
            messagebox.showerror("Não foi possível excluir", str(erro))
            return

        messagebox.showinfo("Sucesso", "Cliente e seus gastos foram excluídos com sucesso!")
        carregar_clientes()
        atualizar_combobox_clientes()
        atualizar_resumo_geral()
        
        combo_filtro_cliente.set('')
        for linha in tabela_gastos_obra.get_children():
            tabela_gastos_obra.delete(linha)
        lbl_obra_entrada.config(text="R$ 0,00")
        lbl_obra_gastos.config(text="R$ 0,00")
        lbl_obra_saldo.config(text="R$ 0,00")

def ver_gastos_cliente_selecionado():
    item_selecionado = tabela_clientes.selection()
    if not item_selecionado:
        messagebox.showwarning("Aviso", "Selecione um cliente na tabela primeiro!")
        return

    cliente_valores = tabela_clientes.item(item_selecionado, "values")
    cliente_id = cliente_valores[0]
    cliente_nome = cliente_valores[1]

    combo_filtro_cliente.set(f"{cliente_id} - {cliente_nome}")
    filtrar_gastos_por_cliente()
    notebook.select(aba_gastos_obra)

def salvar_gasto():
    cliente_selecionado = combo_gasto_cliente.get()
    desc = entry_gasto_desc.get().strip()
    valor_str = entry_gasto_valor.get()
    data = entry_gasto_data.get().strip()

    if not cliente_selecionado:
        messagebox.showwarning("Aviso", "Selecione o cliente/obra referente ao gasto!")
        return

    if not desc or not valor_str:
        messagebox.showwarning("Aviso", "Descrição e Valor são obrigatórios!")
        return

    try:
        valor_float = converter_valor(valor_str)
        if valor_float <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Erro", "Valor de gasto inválido!")
        return

    if not data:
        data = date.today().strftime("%d/%m/%Y")
    try:
        datetime.strptime(data, "%d/%m/%Y")
    except ValueError:
        messagebox.showerror("Erro", "Data inválida. Use o formato DD/MM/AAAA.")
        return

    try:
        cliente_id = int(cliente_selecionado.split(" - ", 1)[0])
    except ValueError:
        messagebox.showerror("Erro", "Selecione um cliente válido.")
        return

    conn = database.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO gastos (cliente_id, descricao, valor, data) VALUES (?, ?, ?, ?)",
        (cliente_id, desc, valor_float, data)
    )
    conn.commit()
    conn.close()

    messagebox.showinfo("Sucesso", "Gasto registrado com sucesso para a obra!")
    limpar_campos_gasto()
    atualizar_resumo_geral()
    filtrar_gastos_por_cliente()

def carregar_clientes():
    for linha in tabela_clientes.get_children():
        tabela_clientes.delete(linha)

    conn = database.connect(DB_PATH)
    cursor = conn.cursor()
    termo = entry_busca_cliente.get().strip()
    cursor.execute(
        """SELECT id, nome, telefone, endereco, detalhes, entrada
           FROM clientes
           WHERE nome LIKE ? OR telefone LIKE ?
           ORDER BY nome COLLATE NOCASE""",
        (f"%{termo}%", f"%{termo}%"),
    )
    registros = cursor.fetchall()
    conn.close()

    for r in registros:
        tabela_clientes.insert(
            "", tk.END, iid=str(r[0]),
            values=(r[0], r[1], r[2], r[3], r[4], formatar_moeda(r[5] or 0)),
        )

def atualizar_combobox_clientes():
    conn = database.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, nome FROM clientes ORDER BY nome COLLATE NOCASE")
    clientes = cursor.fetchall()
    conn.close()

    lista_formatada = [f"{c[0]} - {c[1]}" for c in clientes]
    combo_gasto_cliente['values'] = lista_formatada
    combo_filtro_cliente['values'] = lista_formatada

def filtrar_gastos_por_cliente(_=None):
    cliente_selecionado = combo_filtro_cliente.get()
    if not cliente_selecionado:
        return

    try:
        cliente_id = int(cliente_selecionado.split(" - ", 1)[0])
    except ValueError:
        return

    for linha in tabela_gastos_obra.get_children():
        tabela_gastos_obra.delete(linha)

    conn = database.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT entrada FROM clientes WHERE id = ?", (cliente_id,))
    res_cliente = cursor.fetchone()
    entrada = res_cliente[0] if res_cliente else 0.0

    cursor.execute(
        "SELECT id, descricao, valor, data FROM gastos WHERE cliente_id = ? ORDER BY id DESC",
        (cliente_id,),
    )
    gastos = cursor.fetchall()
    conn.close()

    total_gastos_obra = 0.0
    for g in gastos:
        tabela_gastos_obra.insert(
            "", tk.END, iid=str(g[0]),
            values=(g[1], formatar_moeda(g[2]), g[3]),
        )
        total_gastos_obra += g[2]

    saldo_obra = entrada - total_gastos_obra

    lbl_obra_entrada.config(text=formatar_moeda(entrada))
    lbl_obra_gastos.config(text=formatar_moeda(total_gastos_obra))
    lbl_obra_saldo.config(text=formatar_moeda(saldo_obra))

    if saldo_obra < 0:
        lbl_obra_saldo.config(foreground="red")
    else:
        lbl_obra_saldo.config(foreground="green")

def atualizar_resumo_geral():
    conn = database.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT SUM(entrada) FROM clientes")
    total_entradas = cursor.fetchone()[0] or 0.0

    cursor.execute("SELECT SUM(valor) FROM gastos")
    total_gastos = cursor.fetchone()[0] or 0.0

    conn.close()

    saldo = total_entradas - total_gastos

    lbl_total_entradas.config(text=formatar_moeda(total_entradas))
    lbl_total_gastos.config(text=formatar_moeda(total_gastos))
    lbl_saldo.config(text=formatar_moeda(saldo))

    if saldo < 0:
        lbl_saldo.config(foreground="red")
    else:
        lbl_saldo.config(foreground="green")

def limpar_campos_cliente():
    entry_nome.delete(0, tk.END)
    entry_tel.delete(0, tk.END)
    entry_end.delete(0, tk.END)
    entry_detalhes.delete(0, tk.END)
    entry_entrada.delete(0, tk.END)

def limpar_campos_gasto():
    combo_gasto_cliente.set('')
    entry_gasto_desc.delete(0, tk.END)
    entry_gasto_valor.delete(0, tk.END)
    entry_gasto_data.delete(0, tk.END)
    entry_gasto_data.insert(0, date.today().strftime("%d/%m/%Y"))


def editar_cliente():
    selecao = tabela_clientes.selection()
    if not selecao:
        messagebox.showwarning("Aviso", "Selecione um cliente na tabela para editar!")
        return

    cliente_id = int(selecao[0])
    conn = database.connect(DB_PATH)
    cliente = conn.execute(
        "SELECT nome, telefone, endereco, detalhes, entrada FROM clientes WHERE id = ?",
        (cliente_id,),
    ).fetchone()
    conn.close()
    if cliente is None:
        messagebox.showerror("Erro", "O cliente selecionado não foi encontrado.")
        carregar_clientes()
        return

    dialogo = tk.Toplevel(janela)
    dialogo.title("Editar cliente")
    dialogo.transient(janela)
    dialogo.resizable(False, False)
    campos = (
        ("Nome", cliente[0]),
        ("Telefone / WhatsApp", cliente[1] or ""),
        ("Endereço", cliente[2] or ""),
        ("Detalhes / medidas", cliente[3] or ""),
        ("Entrada histórica (R$)", str(cliente[4] or 0).replace(".", ",")),
    )
    entradas = []
    for linha, (rotulo, valor) in enumerate(campos):
        ttk.Label(dialogo, text=rotulo).grid(row=linha, column=0, sticky="w", padx=12, pady=6)
        entrada = ttk.Entry(dialogo, width=42)
        entrada.insert(0, valor)
        entrada.grid(row=linha, column=1, padx=12, pady=6)
        entradas.append(entrada)

    def salvar_edicao():
        nome = entradas[0].get().strip()
        if not nome:
            messagebox.showwarning("Aviso", "O nome do cliente é obrigatório!", parent=dialogo)
            return
        try:
            entrada_valor = converter_valor(entradas[4].get()) if entradas[4].get().strip() else 0.0
            if entrada_valor < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Erro", "Valor de entrada inválido!", parent=dialogo)
            return

        conn = database.connect(DB_PATH)
        conn.execute(
            """UPDATE clientes
               SET nome = ?, telefone = ?, endereco = ?, detalhes = ?, entrada = ?
               WHERE id = ?""",
            (
                nome, entradas[1].get().strip(), entradas[2].get().strip(),
                entradas[3].get().strip(), entrada_valor, cliente_id,
            ),
        )
        conn.commit()
        conn.close()
        dialogo.destroy()
        entry_busca_cliente.delete(0, tk.END)
        carregar_clientes()
        tabela_clientes.selection_set(str(cliente_id))
        atualizar_combobox_clientes()
        atualizar_resumo_geral()
        if combo_filtro_cliente.get().startswith(f"{cliente_id} - "):
            combo_filtro_cliente.set(f"{cliente_id} - {nome}")
            filtrar_gastos_por_cliente()
        if combo_gasto_cliente.get().startswith(f"{cliente_id} - "):
            combo_gasto_cliente.set(f"{cliente_id} - {nome}")

    botoes = ttk.Frame(dialogo)
    botoes.grid(row=len(campos), column=0, columnspan=2, sticky="e", padx=12, pady=12)
    ttk.Button(botoes, text="Cancelar", command=dialogo.destroy).pack(side="right", padx=(8, 0))
    ttk.Button(botoes, text="Salvar alterações", command=salvar_edicao).pack(side="right")
    dialogo.grab_set()
    entradas[0].focus_set()


def excluir_gasto():
    selecao = tabela_gastos_obra.selection()
    if not selecao:
        messagebox.showwarning("Aviso", "Selecione um gasto na tabela para excluir!")
        return

    gasto_id = int(selecao[0])
    valores = tabela_gastos_obra.item(selecao[0], "values")
    if not messagebox.askyesno(
        "Confirmar exclusão",
        f"Excluir o gasto '{valores[0]}' de {valores[1]}?",
    ):
        return

    conn = database.connect(DB_PATH)
    conn.execute("DELETE FROM gastos WHERE id = ?", (gasto_id,))
    conn.commit()
    conn.close()
    atualizar_resumo_geral()
    filtrar_gastos_por_cliente()


def exportar_relatorio():
    caminho = filedialog.asksaveasfilename(
        title="Exportar histórico financeiro legado",
        defaultextension=".csv",
        filetypes=(("Planilha CSV", "*.csv"),),
        initialfile="historico_financeiro_legado.csv",
    )
    if not caminho:
        return

    conn = database.connect(DB_PATH)
    clientes = conn.execute(
        "SELECT id, nome, telefone, entrada FROM clientes ORDER BY nome COLLATE NOCASE"
    ).fetchall()
    gastos = conn.execute(
        """SELECT c.id, c.nome, c.telefone, g.data, g.descricao, g.valor
           FROM gastos g JOIN clientes c ON c.id = g.cliente_id
           ORDER BY c.nome COLLATE NOCASE, g.id"""
    ).fetchall()
    conn.close()

    try:
        with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
            escritor = csv.writer(arquivo, delimiter=";")
            escritor.writerow(
                ("Tipo de histórico", "ID do cliente", "Cliente", "Telefone", "Data", "Descrição", "Valor (R$)")
            )
            for cliente_id, nome, telefone, entrada in clientes:
                escritor.writerow(
                    ("Entrada legada", cliente_id, nome, telefone or "", "", "Entrada / sinal histórica", f"{entrada or 0:.2f}")
                )
            for gasto in gastos:
                escritor.writerow(("Gasto legado", *gasto))
    except OSError as erro:
        messagebox.showerror("Erro ao exportar", f"Não foi possível salvar o relatório:\n{erro}")
        return

    messagebox.showinfo("Exportação concluída", "Histórico legado exportado com sucesso!")


# --- INTERFACE GRÁFICA ---
janela = tk.Tk()
janela.title("Gestão — Toldos e Telhados Ermelinda")
janela.geometry("1050x700")
janela.minsize(850, 600)

try:
    backup_migracao = conectar_bd()
except (OSError, RuntimeError, sqlite3.Error) as erro:
    messagebox.showerror(
        "Erro no banco de dados",
        f"Não foi possível inicializar o banco com segurança:\n{erro}",
        parent=janela,
    )
    janela.destroy()
    raise
if backup_migracao:
    messagebox.showinfo(
        "Backup de segurança criado",
        f"Antes da atualização, o banco foi copiado para:\n{backup_migracao}",
        parent=janela,
    )

estilo = ttk.Style(janela)
if "clam" in estilo.theme_names():
    estilo.theme_use("clam")
estilo.configure("TNotebook.Tab", padding=(14, 8))
estilo.configure("Treeview", rowheight=28)
estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))

cabecalho = ttk.Frame(janela, padding=(18, 16, 18, 8))
cabecalho.pack(fill="x")
ttk.Label(
    cabecalho, text="Toldos e Telhados Ermelinda", font=("Segoe UI", 18, "bold")
).pack(anchor="w")
ttk.Label(
    cabecalho, text="Gestão de clientes, serviços e fluxo financeiro",
    font=("Segoe UI", 10),
).pack(anchor="w", pady=(2, 0))

notebook = ttk.Notebook(janela)
notebook.pack(fill="both", expand=True, padx=16, pady=(4, 16))

# ABA 1: CLIENTES
aba_clientes = ttk.Frame(notebook)
notebook.add(aba_clientes, text=" Cadastrar Cliente ")

ttk.Label(aba_clientes, text="Nome do Cliente:").grid(row=0, column=0, sticky="w", padx=10, pady=5)
entry_nome = ttk.Entry(aba_clientes, width=40)
entry_nome.grid(row=0, column=1, padx=10, pady=5)

ttk.Label(aba_clientes, text="Telefone / WhatsApp:").grid(row=1, column=0, sticky="w", padx=10, pady=5)
entry_tel = ttk.Entry(aba_clientes, width=40)
entry_tel.grid(row=1, column=1, padx=10, pady=5)

ttk.Label(aba_clientes, text="Endereço:").grid(row=2, column=0, sticky="w", padx=10, pady=5)
entry_end = ttk.Entry(aba_clientes, width=40)
entry_end.grid(row=2, column=1, padx=10, pady=5)

ttk.Label(aba_clientes, text="Detalhes do Toldo / Medidas:").grid(row=3, column=0, sticky="w", padx=10, pady=5)
entry_detalhes = ttk.Entry(aba_clientes, width=40)
entry_detalhes.grid(row=3, column=1, padx=10, pady=5)

ttk.Label(
    aba_clientes,
    text="Entrada/sinal histórico (R$) — não conta no novo caixa:",
).grid(row=4, column=0, sticky="w", padx=10, pady=5)
entry_entrada = ttk.Entry(aba_clientes, width=40)
entry_entrada.grid(row=4, column=1, padx=10, pady=5)

btn_salvar_cliente = ttk.Button(aba_clientes, text="Salvar Cliente e Entrada histórica", command=salvar_cliente)
btn_salvar_cliente.grid(row=5, column=0, columnspan=2, pady=20)

# ABA 2: LISTAR CLIENTES
aba_lista_clientes = ttk.Frame(notebook)
notebook.add(aba_lista_clientes, text=" Clientes Salvos ")

colunas = ("ID", "Nome", "Telefone", "Endereço", "Detalhes", "Entrada")
tabela_clientes = ttk.Treeview(aba_lista_clientes, columns=colunas, show="headings", height=13)

tabela_clientes.heading("ID", text="ID")
tabela_clientes.heading("Nome", text="Nome")
tabela_clientes.heading("Telefone", text="Telefone")
tabela_clientes.heading("Endereço", text="Endereço")
tabela_clientes.heading("Detalhes", text="Detalhes/Medidas")
tabela_clientes.heading("Entrada", text="Entrada legada (R$)")

tabela_clientes.column("ID", width=35, anchor="center")
tabela_clientes.column("Nome", width=120)
tabela_clientes.column("Telefone", width=100)
tabela_clientes.column("Endereço", width=150)
tabela_clientes.column("Detalhes", width=180)
tabela_clientes.column("Entrada", width=90, anchor="e")

frame_busca_cliente = ttk.Frame(aba_lista_clientes)
frame_busca_cliente.pack(fill="x", padx=10, pady=(10, 4))
ttk.Label(frame_busca_cliente, text="Buscar por nome ou telefone:").pack(side="left", padx=(0, 8))
entry_busca_cliente = ttk.Entry(frame_busca_cliente)
entry_busca_cliente.pack(side="left", fill="x", expand=True)
entry_busca_cliente.bind("<KeyRelease>", lambda _: carregar_clientes())

frame_tabela_clientes = ttk.Frame(aba_lista_clientes)
frame_tabela_clientes.pack(fill="both", expand=True, padx=10, pady=5)
scroll_clientes_y = ttk.Scrollbar(frame_tabela_clientes, orient="vertical", command=tabela_clientes.yview)
scroll_clientes_x = ttk.Scrollbar(frame_tabela_clientes, orient="horizontal", command=tabela_clientes.xview)
tabela_clientes.configure(yscrollcommand=scroll_clientes_y.set, xscrollcommand=scroll_clientes_x.set)
tabela_clientes.pack(side="left", fill="both", expand=True)
scroll_clientes_y.pack(side="right", fill="y")
scroll_clientes_x.pack(side="bottom", fill="x")

frame_botoes_cliente = ttk.Frame(aba_lista_clientes)
frame_botoes_cliente.pack(fill="x", padx=10, pady=5)

btn_ver_gastos = ttk.Button(frame_botoes_cliente, text="Ver Gastos da Obra", command=ver_gastos_cliente_selecionado)
btn_ver_gastos.pack(side="left", padx=5)

btn_editar_cliente = ttk.Button(frame_botoes_cliente, text="Editar Cliente", command=editar_cliente)
btn_editar_cliente.pack(side="left", padx=5)

btn_excluir_cliente = ttk.Button(frame_botoes_cliente, text="Excluir Cliente Selecionado", command=excluir_cliente)
btn_excluir_cliente.pack(side="right", padx=5)

# ABA 3: REGISTRAR GASTO
aba_gastos = ttk.Frame(notebook)
notebook.add(aba_gastos, text=" Registrar Gasto ")

ttk.Label(aba_gastos, text="Selecione o Cliente/Obra:").grid(row=0, column=0, sticky="w", padx=10, pady=5)
combo_gasto_cliente = ttk.Combobox(aba_gastos, width=38, state="readonly")
combo_gasto_cliente.grid(row=0, column=1, padx=10, pady=5)

ttk.Label(aba_gastos, text="Descrição do Gasto (ex: Lona, Metalon):").grid(row=1, column=0, sticky="w", padx=10, pady=5)
entry_gasto_desc = ttk.Entry(aba_gastos, width=40)
entry_gasto_desc.grid(row=1, column=1, padx=10, pady=5)

ttk.Label(aba_gastos, text="Valor (R$):").grid(row=2, column=0, sticky="w", padx=10, pady=5)
entry_gasto_valor = ttk.Entry(aba_gastos, width=40)
entry_gasto_valor.grid(row=2, column=1, padx=10, pady=5)

ttk.Label(aba_gastos, text="Data (DD/MM/AAAA):").grid(row=3, column=0, sticky="w", padx=10, pady=5)
entry_gasto_data = ttk.Entry(aba_gastos, width=40)
entry_gasto_data.grid(row=3, column=1, padx=10, pady=5)
entry_gasto_data.insert(0, date.today().strftime("%d/%m/%Y"))

btn_salvar_gasto = ttk.Button(aba_gastos, text="Salvar Gasto da Obra", command=salvar_gasto)
btn_salvar_gasto.grid(row=4, column=0, columnspan=2, pady=20)

# ABA 4: GASTOS POR OBRA/CLIENTE
aba_gastos_obra = ttk.Frame(notebook)
notebook.add(aba_gastos_obra, text=" Gastos por Obra ")

frame_topo_filtro = ttk.Frame(aba_gastos_obra)
frame_topo_filtro.pack(fill="x", padx=10, pady=10)

ttk.Label(frame_topo_filtro, text="Selecione o Cliente/Obra:").pack(side="left", padx=5)
combo_filtro_cliente = ttk.Combobox(frame_topo_filtro, width=35, state="readonly")
combo_filtro_cliente.pack(side="left", padx=5)
combo_filtro_cliente.bind("<<ComboboxSelected>>", filtrar_gastos_por_cliente)

colunas_gasto = ("Descrição", "Valor", "Data")
tabela_gastos_obra = ttk.Treeview(aba_gastos_obra, columns=colunas_gasto, show="headings", height=8)
tabela_gastos_obra.heading("Descrição", text="Descrição do Material / Serviço")
tabela_gastos_obra.heading("Valor", text="Valor (R$)")
tabela_gastos_obra.heading("Data", text="Data")

tabela_gastos_obra.column("Descrição", width=350)
tabela_gastos_obra.column("Valor", width=120, anchor="e")
tabela_gastos_obra.column("Data", width=100, anchor="center")
frame_tabela_gastos = ttk.Frame(aba_gastos_obra)
frame_tabela_gastos.pack(fill="both", expand=True, padx=10, pady=5)
scroll_gastos_y = ttk.Scrollbar(frame_tabela_gastos, orient="vertical", command=tabela_gastos_obra.yview)
scroll_gastos_x = ttk.Scrollbar(frame_tabela_gastos, orient="horizontal", command=tabela_gastos_obra.xview)
tabela_gastos_obra.configure(yscrollcommand=scroll_gastos_y.set, xscrollcommand=scroll_gastos_x.set)
tabela_gastos_obra.pack(side="left", fill="both", expand=True)
scroll_gastos_y.pack(side="right", fill="y")
scroll_gastos_x.pack(side="bottom", fill="x")

ttk.Button(
    aba_gastos_obra, text="Excluir gasto selecionado", command=excluir_gasto,
).pack(anchor="e", padx=12, pady=(0, 4))

frame_resumo_obra = ttk.LabelFrame(aba_gastos_obra, text=" Resumo histórico da obra ")
frame_resumo_obra.pack(fill="x", padx=10, pady=10)

ttk.Label(frame_resumo_obra, text="Entrada/sinal histórico:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
lbl_obra_entrada = ttk.Label(frame_resumo_obra, text="R$ 0,00", font=("Arial", 10, "bold"), foreground="blue")
lbl_obra_entrada.grid(row=0, column=1, padx=10, pady=5, sticky="w")

ttk.Label(frame_resumo_obra, text="Gastos históricos da obra:").grid(row=0, column=2, padx=10, pady=5, sticky="w")
lbl_obra_gastos = ttk.Label(frame_resumo_obra, text="R$ 0,00", font=("Arial", 10, "bold"), foreground="orange")
lbl_obra_gastos.grid(row=0, column=3, padx=10, pady=5, sticky="w")

ttk.Label(frame_resumo_obra, text="Saldo histórico da entrada:").grid(row=1, column=0, padx=10, pady=5, sticky="w")
lbl_obra_saldo = ttk.Label(frame_resumo_obra, text="R$ 0,00", font=("Arial", 11, "bold"))
lbl_obra_saldo.grid(row=1, column=1, padx=10, pady=5, sticky="w")

# ABA 5: RESUMO GERAL
aba_resumo = ttk.Frame(notebook)
notebook.add(aba_resumo, text=" Histórico legado ")

ttk.Label(aba_resumo, text="Entradas legadas (sem registro detalhado de recebimento):", font=("Arial", 11)).grid(row=0, column=0, sticky="w", padx=15, pady=15)
lbl_total_entradas = ttk.Label(aba_resumo, text="R$ 0,00", font=("Arial", 11, "bold"), foreground="blue")
lbl_total_entradas.grid(row=0, column=1, sticky="w", padx=15, pady=15)

ttk.Label(aba_resumo, text="Gastos legados (sem registro de pagamento):", font=("Arial", 11)).grid(row=1, column=0, sticky="w", padx=15, pady=15)
lbl_total_gastos = ttk.Label(aba_resumo, text="R$ 0,00", font=("Arial", 11, "bold"), foreground="orange")
lbl_total_gastos.grid(row=1, column=1, sticky="w", padx=15, pady=15)

ttk.Label(aba_resumo, text="------------------------------------------------", font=("Arial", 11)).grid(row=2, column=0, columnspan=2, padx=15)

ttk.Label(aba_resumo, text="SALDO HISTÓRICO (não representa caixa atual):", font=("Arial", 13, "bold")).grid(row=3, column=0, sticky="w", padx=15, pady=15)
lbl_saldo = ttk.Label(aba_resumo, text="R$ 0,00", font=("Arial", 13, "bold"))
lbl_saldo.grid(row=3, column=1, sticky="w", padx=15, pady=15)

# Confirmação explícita e backup são salvaguardas operacionais, não autenticação de usuário.
btn_zerar_bd = ttk.Button(
    aba_resumo, text="Manutenção avançada (backup antes de zerar)",
    command=zerar_banco_de_dados,
)
btn_zerar_bd.grid(row=4, column=0, columnspan=2, pady=30, padx=15)
ttk.Button(
    aba_resumo, text="Exportar histórico legado (CSV)", command=exportar_relatorio,
).grid(row=5, column=0, columnspan=2, pady=(0, 20), padx=15)

aba_financeira = FinanceiroFrame(notebook, DB_PATH)
notebook.add(aba_financeira, text="Financeiro")
notebook.select(aba_financeira)
notebook.bind(
    "<<NotebookTabChanged>>",
    lambda _: aba_financeira._safe_refresh()
    if notebook.select() == str(aba_financeira) else None,
)

# Inicialização
carregar_clientes()
atualizar_combobox_clientes()
atualizar_resumo_geral()

janela.mainloop()