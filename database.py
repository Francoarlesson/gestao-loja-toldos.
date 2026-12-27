from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sqlite3

SCHEMA_VERSION = 1
MAX_MONEY_CENTAVOS = 9_223_372_036_854_775_807
PAYMENT_METHODS = ("Pix", "Dinheiro", "Cartão", "Transferência", "Boleto")
EXPENSE_CATEGORIES = (
    "Compra de lonas",
    "Compra de policarbonato",
    "Compra de telhas",
    "Estruturas metálicas",
    "Matéria-prima",
    "Funcionários",
    "Prestadores de serviços",
    "Combustível",
    "Transporte e logística",
    "Aluguel",
    "Energia elétrica",
    "Água",
    "Internet",
    "Marketing e publicidade",
    "Impostos",
    "Manutenção de veículos",
    "Despesas administrativas",
    "Outras despesas",
)


def connect(db_path):
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_backup(db_path):
    path = Path(db_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Banco de dados não encontrado para backup: {path}")

    backup_dir = path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = date.today().strftime("%Y%m%d")
    counter = 1
    while True:
        backup_path = backup_dir / f"{path.stem}_{timestamp}_{counter:03d}.db"
        if not backup_path.exists():
            break
        counter += 1

    source = sqlite3.connect(str(path))
    destination = sqlite3.connect(str(backup_path))
    try:
        source.backup(destination)
    except Exception:
        destination.close()
        source.close()
        backup_path.unlink(missing_ok=True)
        raise
    destination.close()
    source.close()
    return backup_path


def initialize_database(db_path):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    existing_database = path.is_file() and path.stat().st_size > 0

    connection = sqlite3.connect(str(path))
    try:
        current_version = connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()

    if current_version > SCHEMA_VERSION:
        raise RuntimeError(
            f"O banco está na versão {current_version}, mais recente que a suportada "
            f"({SCHEMA_VERSION})."
        )
    if current_version == SCHEMA_VERSION:
        return None

    backup_path = create_backup(path) if existing_database else None
    connection = connect(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        _migrate_to_v1(connection)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return backup_path


def _migrate_to_v1(connection):
    connection.execute(
        """CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            telefone TEXT,
            endereco TEXT,
            detalhes TEXT,
            entrada REAL DEFAULT 0.0
        )"""
    )
    connection.execute(
        """CREATE TABLE IF NOT EXISTS gastos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER,
            descricao TEXT NOT NULL,
            valor REAL NOT NULL,
            data TEXT NOT NULL,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id) ON DELETE CASCADE
        )"""
    )

    existing_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(clientes)")
    }
    required_customer_columns = {
        "id", "nome", "telefone", "endereco", "detalhes", "entrada",
    }
    if not required_customer_columns.issubset(existing_columns):
        raise sqlite3.DatabaseError(
            "A tabela legada 'clientes' não tem o formato esperado; migração interrompida."
        )
    for column in ("cpf_cnpj", "whatsapp", "email", "observacoes"):
        if column not in existing_columns:
            connection.execute(f"ALTER TABLE clientes ADD COLUMN {column} TEXT")
    existing_expense_columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(gastos)")
    }
    required_expense_columns = {"id", "cliente_id", "descricao", "valor", "data"}
    if not required_expense_columns.issubset(existing_expense_columns):
        raise sqlite3.DatabaseError(
            "A tabela legada 'gastos' não tem o formato esperado; migração interrompida."
        )

    schema_script = """CREATE TABLE IF NOT EXISTS fornecedores (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               nome TEXT NOT NULL,
               documento TEXT,
               telefone TEXT,
               email TEXT,
               produtos TEXT,
               observacoes TEXT
           );
           CREATE TABLE IF NOT EXISTS vendas (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               numero TEXT NOT NULL UNIQUE,
               cliente_id INTEGER NOT NULL,
               tipo_servico TEXT NOT NULL,
               descricao TEXT NOT NULL,
               valor_total_centavos INTEGER NOT NULL CHECK (valor_total_centavos > 0),
               data_venda TEXT NOT NULL,
               status TEXT NOT NULL DEFAULT 'Ativa'
                   CHECK (status IN ('Ativa', 'Cancelada')),
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               FOREIGN KEY(cliente_id) REFERENCES clientes(id) ON DELETE RESTRICT
           );
           CREATE TABLE IF NOT EXISTS recebimentos (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               venda_id INTEGER NOT NULL,
               valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
               data_recebimento TEXT NOT NULL,
               forma_pagamento TEXT NOT NULL,
               observacoes TEXT,
               comprovante_path TEXT,
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               FOREIGN KEY(venda_id) REFERENCES vendas(id) ON DELETE RESTRICT
           );
           CREATE TABLE IF NOT EXISTS despesas (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               descricao TEXT NOT NULL,
               fornecedor TEXT,
               categoria TEXT NOT NULL,
               valor_total_centavos INTEGER NOT NULL CHECK (valor_total_centavos > 0),
               data_compra TEXT NOT NULL,
               data_vencimento TEXT NOT NULL,
               observacoes TEXT,
               comprovante_path TEXT,
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
           );
           CREATE TABLE IF NOT EXISTS pagamentos_despesa (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               despesa_id INTEGER NOT NULL,
               valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
               data_pagamento TEXT NOT NULL,
               forma_pagamento TEXT NOT NULL,
               observacoes TEXT,
               comprovante_path TEXT,
               created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
               FOREIGN KEY(despesa_id) REFERENCES despesas(id) ON DELETE RESTRICT
           );
           CREATE TABLE IF NOT EXISTS configuracao_caixa (
               id INTEGER PRIMARY KEY CHECK (id = 1),
               saldo_inicial_centavos INTEGER NOT NULL DEFAULT 0
                   CHECK (saldo_inicial_centavos >= 0),
               data_saldo_inicial TEXT NOT NULL
           );
           CREATE INDEX IF NOT EXISTS idx_vendas_cliente_data
               ON vendas(cliente_id, data_venda);
           CREATE INDEX IF NOT EXISTS idx_recebimentos_venda_data
               ON recebimentos(venda_id, data_recebimento);
           CREATE INDEX IF NOT EXISTS idx_recebimentos_data
               ON recebimentos(data_recebimento);
           CREATE INDEX IF NOT EXISTS idx_despesas_vencimento
               ON despesas(data_vencimento);
           CREATE INDEX IF NOT EXISTS idx_pagamentos_despesa_data
               ON pagamentos_despesa(despesa_id, data_pagamento);
           CREATE INDEX IF NOT EXISTS idx_pagamentos_data
               ON pagamentos_despesa(data_pagamento)"""
    for sql_statement in schema_script.split(";"):
        if sql_statement.strip():
                connection.execute(sql_statement)

    connection.execute(
        """INSERT OR IGNORE INTO configuracao_caixa
               (id, saldo_inicial_centavos, data_saldo_inicial)
                       VALUES (1, 0, '1970-01-01')"""
    )


@contextmanager
def _transaction(db_path):
    connection = connect(db_path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def parse_money_cents(value):
    text = str(value).strip().replace("R$", "").replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(text)
        if not amount.is_finite() or amount < 0:
            raise ValueError("Informe um valor monetário válido e não negativo.")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("Informe no máximo duas casas decimais.")
    except InvalidOperation as error:
        raise ValueError("Informe um valor monetário válido.") from error
    cents = int(amount * 100)
    if cents > MAX_MONEY_CENTAVOS:
        raise ValueError("O valor informado excede o limite suportado.")
    return cents


def format_money(cents):
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    whole_formatted = f"{whole:,}".replace(",", ".")
    return f"{sign}R$ {whole_formatted},{fraction:02d}"


def parse_br_date(value):
    try:
        parsed = datetime.strptime(value.strip(), "%d/%m/%Y").date()
    except ValueError as error:
        raise ValueError("Informe uma data válida no formato DD/MM/AAAA.") from error
    if parsed.strftime("%d/%m/%Y") != value.strip():
        raise ValueError("Informe a data no formato DD/MM/AAAA.")
    return parsed.isoformat()


def format_br_date(value):
    return date.fromisoformat(value).strftime("%d/%m/%Y")


def create_sale(db_path, cliente_id, tipo_servico, descricao, valor_total_centavos, data_venda):
    if valor_total_centavos <= 0:
        raise ValueError("O valor da venda deve ser maior que zero.")
    if valor_total_centavos > MAX_MONEY_CENTAVOS:
        raise ValueError("O valor da venda excede o limite suportado.")
    if not tipo_servico.strip() or not descricao.strip():
        raise ValueError("Informe o tipo de serviço e a descrição.")
    date.fromisoformat(data_venda)

    with _transaction(db_path) as connection:
        next_id = connection.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM vendas"
        ).fetchone()[0]
        numero = f"V-{next_id:06d}"
        connection.execute(
            """INSERT INTO vendas
               (numero, cliente_id, tipo_servico, descricao, valor_total_centavos, data_venda)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                numero, cliente_id, tipo_servico.strip(), descricao.strip(),
                valor_total_centavos, data_venda,
            ),
        )
        return connection.execute("SELECT last_insert_rowid()").fetchone()[0]


def _validate_payment(valor_centavos, forma_pagamento, data_pagamento):
    if valor_centavos <= 0:
        raise ValueError("O valor do pagamento deve ser maior que zero.")
    if valor_centavos > MAX_MONEY_CENTAVOS:
        raise ValueError("O valor do pagamento excede o limite suportado.")
    if forma_pagamento not in PAYMENT_METHODS:
        raise ValueError("Selecione uma forma de pagamento válida.")
    date.fromisoformat(data_pagamento)


def register_receipt(
    db_path, venda_id, valor_centavos, data_recebimento, forma_pagamento, observacoes=""
):
    _validate_payment(valor_centavos, forma_pagamento, data_recebimento)
    with _transaction(db_path) as connection:
        venda = connection.execute(
            "SELECT valor_total_centavos, status FROM vendas WHERE id = ?",
            (venda_id,),
        ).fetchone()
        if venda is None or venda["status"] != "Ativa":
            raise ValueError("A venda selecionada não está disponível para recebimentos.")
        recebido = connection.execute(
            "SELECT COALESCE(SUM(valor_centavos), 0) FROM recebimentos WHERE venda_id = ?",
            (venda_id,),
        ).fetchone()[0]
        if valor_centavos > venda["valor_total_centavos"] - recebido:
            raise ValueError("O recebimento excede o saldo pendente da venda.")
        connection.execute(
            """INSERT INTO recebimentos
               (venda_id, valor_centavos, data_recebimento, forma_pagamento, observacoes)
               VALUES (?, ?, ?, ?, ?)""",
            (venda_id, valor_centavos, data_recebimento, forma_pagamento, observacoes.strip()),
        )


def create_expense(
    db_path, descricao, fornecedor, categoria, valor_total_centavos,
    data_compra, data_vencimento, observacoes="",
):
    if not descricao.strip():
        raise ValueError("Informe a descrição da despesa.")
    if categoria not in EXPENSE_CATEGORIES:
        raise ValueError("Selecione uma categoria de despesa válida.")
    if valor_total_centavos <= 0:
        raise ValueError("O valor da despesa deve ser maior que zero.")
    if valor_total_centavos > MAX_MONEY_CENTAVOS:
        raise ValueError("O valor da despesa excede o limite suportado.")
    date.fromisoformat(data_compra)
    date.fromisoformat(data_vencimento)
    with _transaction(db_path) as connection:
        cursor = connection.execute(
            """INSERT INTO despesas
               (descricao, fornecedor, categoria, valor_total_centavos,
                data_compra, data_vencimento, observacoes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                descricao.strip(), fornecedor.strip(), categoria,
                valor_total_centavos, data_compra, data_vencimento,
                observacoes.strip(),
            ),
        )
        return cursor.lastrowid


def register_expense_payment(
    db_path, despesa_id, valor_centavos, data_pagamento, forma_pagamento, observacoes=""
):
    _validate_payment(valor_centavos, forma_pagamento, data_pagamento)
    with _transaction(db_path) as connection:
        despesa = connection.execute(
            "SELECT valor_total_centavos FROM despesas WHERE id = ?",
            (despesa_id,),
        ).fetchone()
        if despesa is None:
            raise ValueError("A despesa selecionada não foi encontrada.")
        pago = connection.execute(
            "SELECT COALESCE(SUM(valor_centavos), 0) FROM pagamentos_despesa WHERE despesa_id = ?",
            (despesa_id,),
        ).fetchone()[0]
        if valor_centavos > despesa["valor_total_centavos"] - pago:
            raise ValueError("O pagamento excede o saldo pendente da despesa.")
        connection.execute(
            """INSERT INTO pagamentos_despesa
               (despesa_id, valor_centavos, data_pagamento, forma_pagamento, observacoes)
               VALUES (?, ?, ?, ?, ?)""",
            (despesa_id, valor_centavos, data_pagamento, forma_pagamento, observacoes.strip()),
        )


def set_opening_balance(db_path, saldo_inicial_centavos, data_saldo_inicial):
    if saldo_inicial_centavos < 0:
        raise ValueError("O saldo inicial não pode ser negativo.")
    if saldo_inicial_centavos > MAX_MONEY_CENTAVOS:
        raise ValueError("O saldo inicial excede o limite suportado.")
    date.fromisoformat(data_saldo_inicial)
    with _transaction(db_path) as connection:
        connection.execute(
            """UPDATE configuracao_caixa
               SET saldo_inicial_centavos = ?, data_saldo_inicial = ?
               WHERE id = 1""",
            (saldo_inicial_centavos, data_saldo_inicial),
        )


def get_opening_balance(db_path):
    connection = connect(db_path)
    try:
        row = connection.execute(
            """SELECT saldo_inicial_centavos, data_saldo_inicial
               FROM configuracao_caixa WHERE id = 1"""
        ).fetchone()
        return dict(row)
    finally:
        connection.close()


def delete_customer(db_path, cliente_id):
    with _transaction(db_path) as connection:
        has_sales = connection.execute(
            "SELECT 1 FROM vendas WHERE cliente_id = ? LIMIT 1",
            (cliente_id,),
        ).fetchone()
        if has_sales:
            raise ValueError(
                "Este cliente possui vendas registradas. Preserve o cadastro para manter "
                "o histórico financeiro."
            )
        connection.execute("DELETE FROM gastos WHERE cliente_id = ?", (cliente_id,))
        connection.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))


def clear_all_data(db_path):
    backup_path = create_backup(db_path)
    with _transaction(db_path) as connection:
        for table in (
            "pagamentos_despesa",
            "despesas",
            "recebimentos",
            "vendas",
            "gastos",
            "clientes",
            "fornecedores",
        ):
            connection.execute(f"DELETE FROM {table}")
        connection.execute(
            """UPDATE configuracao_caixa
               SET saldo_inicial_centavos = 0, data_saldo_inicial = '1970-01-01'
               WHERE id = 1"""
        )
    return backup_path


def list_customers(db_path):
    connection = connect(db_path)
    try:
        return connection.execute(
            "SELECT id, nome FROM clientes ORDER BY nome COLLATE NOCASE"
        ).fetchall()
    finally:
        connection.close()


def list_sales(db_path, only_open=False):
    connection = connect(db_path)
    try:
        rows = connection.execute(
            """SELECT v.id, v.numero, c.nome AS cliente, v.tipo_servico, v.descricao,
                      v.valor_total_centavos, v.data_venda, v.status,
                      COALESCE(SUM(r.valor_centavos), 0) AS recebido_centavos
               FROM vendas v
               JOIN clientes c ON c.id = v.cliente_id
               LEFT JOIN recebimentos r ON r.venda_id = v.id
               WHERE v.status = 'Ativa'
               GROUP BY v.id
               ORDER BY v.id DESC"""
        ).fetchall()
        sales = []
        for row in rows:
            sale = dict(row)
            sale["pendente_centavos"] = (
                sale["valor_total_centavos"] - sale["recebido_centavos"]
            )
            if not only_open or sale["pendente_centavos"] > 0:
                sales.append(sale)
        return sales
    finally:
        connection.close()


def list_expenses(db_path, only_open=False):
    connection = connect(db_path)
    try:
        rows = connection.execute(
            """SELECT d.id, d.descricao, d.fornecedor, d.categoria,
                      d.valor_total_centavos, d.data_compra, d.data_vencimento,
                      COALESCE(SUM(p.valor_centavos), 0) AS pago_centavos
               FROM despesas d
               LEFT JOIN pagamentos_despesa p ON p.despesa_id = d.id
               GROUP BY d.id
               ORDER BY d.data_vencimento, d.id"""
        ).fetchall()
        expenses = []
        today = date.today().isoformat()
        for row in rows:
            expense = dict(row)
            expense["pendente_centavos"] = (
                expense["valor_total_centavos"] - expense["pago_centavos"]
            )
            if expense["pendente_centavos"] == 0:
                expense["status"] = "Paga"
            elif expense["data_vencimento"] < today:
                expense["status"] = (
                    "Atrasada (parcial)" if expense["pago_centavos"] > 0 else "Atrasada"
                )
            elif expense["pago_centavos"] > 0:
                expense["status"] = "Parcial"
            else:
                expense["status"] = "Pendente"
            if not only_open or expense["pendente_centavos"] > 0:
                expenses.append(expense)
        return expenses
    finally:
        connection.close()


def _sum_receipts(connection, start_date, end_date):
    return connection.execute(
        """SELECT COALESCE(SUM(valor_centavos), 0)
           FROM recebimentos
           WHERE data_recebimento >= ? AND data_recebimento <= ?""",
        (start_date, end_date),
    ).fetchone()[0]


def _sum_expense_payments(connection, start_date, end_date):
    return connection.execute(
        """SELECT COALESCE(SUM(valor_centavos), 0)
           FROM pagamentos_despesa
           WHERE data_pagamento >= ? AND data_pagamento <= ?""",
        (start_date, end_date),
    ).fetchone()[0]


def get_cash_summary(db_path, start_date, end_date):
    date.fromisoformat(start_date)
    date.fromisoformat(end_date)
    if start_date > end_date:
        raise ValueError("A data inicial deve ser anterior ou igual à data final.")

    connection = connect(db_path)
    try:
        settings = connection.execute(
            "SELECT saldo_inicial_centavos, data_saldo_inicial FROM configuracao_caixa WHERE id = 1"
        ).fetchone()
        baseline = settings["data_saldo_inicial"]
        if start_date < baseline:
            raise ValueError("O período começa antes da data do saldo inicial configurado.")

        opening_balance = settings["saldo_inicial_centavos"]
        if start_date > baseline:
            previous_end = (date.fromisoformat(start_date).toordinal() - 1)
            previous_end = date.fromordinal(previous_end).isoformat()
            opening_balance += _sum_receipts(connection, baseline, previous_end)
            opening_balance -= _sum_expense_payments(connection, baseline, previous_end)

        received = _sum_receipts(connection, start_date, end_date)
        paid = _sum_expense_payments(connection, start_date, end_date)
        receivable = connection.execute(
            """SELECT COALESCE(SUM(v.valor_total_centavos), 0)
                      - COALESCE(SUM(r.total_recebido), 0)
               FROM vendas v
               LEFT JOIN (
                   SELECT venda_id, SUM(valor_centavos) AS total_recebido
                   FROM recebimentos GROUP BY venda_id
               ) r ON r.venda_id = v.id
               WHERE v.status = 'Ativa'"""
        ).fetchone()[0]
        payable = connection.execute(
            """SELECT COALESCE(SUM(d.valor_total_centavos), 0)
                      - COALESCE(SUM(p.total_pago), 0)
               FROM despesas d
               LEFT JOIN (
                   SELECT despesa_id, SUM(valor_centavos) AS total_pago
                   FROM pagamentos_despesa GROUP BY despesa_id
               ) p ON p.despesa_id = d.id"""
        ).fetchone()[0]
        sales_count = connection.execute(
            """SELECT COUNT(*) FROM vendas
               WHERE status = 'Ativa' AND data_venda >= ? AND data_venda <= ?""",
            (start_date, end_date),
        ).fetchone()[0]
        faturamento = connection.execute(
            """SELECT COALESCE(SUM(valor_total_centavos), 0)
               FROM vendas
               WHERE status = 'Ativa' AND data_venda >= ? AND data_venda <= ?""",
            (start_date, end_date),
        ).fetchone()[0]
        return {
            "saldo_inicial_centavos": opening_balance,
            "faturamento_centavos": faturamento,
            "recebido_centavos": received,
            "pago_centavos": paid,
            "movimento_liquido_centavos": received - paid,
            "saldo_final_centavos": opening_balance + received - paid,
            "a_receber_centavos": receivable,
            "a_pagar_centavos": payable,
            "vendas_quantidade": sales_count,
        }
    finally:
        connection.close()


def list_cash_movements(db_path, start_date, end_date):
    date.fromisoformat(start_date)
    date.fromisoformat(end_date)
    if start_date > end_date:
        raise ValueError("A data inicial deve ser anterior ou igual à data final.")
    connection = connect(db_path)
    try:
        baseline = connection.execute(
            "SELECT data_saldo_inicial FROM configuracao_caixa WHERE id = 1"
        ).fetchone()["data_saldo_inicial"]
        rows = connection.execute(
            """SELECT data, tipo, referencia, descricao, valor_centavos,
                      forma_pagamento, sinal
               FROM (
                   SELECT r.data_recebimento AS data, 'Recebimento' AS tipo,
                          v.numero AS referencia, c.nome || ' — ' || v.descricao AS descricao,
                          r.valor_centavos, r.forma_pagamento, 1 AS sinal
                   FROM recebimentos r
                   JOIN vendas v ON v.id = r.venda_id
                   JOIN clientes c ON c.id = v.cliente_id
                   UNION ALL
                   SELECT p.data_pagamento AS data, 'Pagamento' AS tipo,
                          CAST(d.id AS TEXT) AS referencia,
                          d.descricao || ' — ' || COALESCE(d.fornecedor, '') AS descricao,
                          p.valor_centavos, p.forma_pagamento, -1 AS sinal
                   FROM pagamentos_despesa p
                   JOIN despesas d ON d.id = p.despesa_id
               )
               WHERE data >= ? AND data <= ?
               ORDER BY data DESC, referencia""",
            (max(baseline, start_date), end_date),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()
