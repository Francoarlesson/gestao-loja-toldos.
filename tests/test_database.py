import sqlite3
import tempfile
import unittest
from pathlib import Path

import database


class DatabaseMigrationTests(unittest.TestCase):
    def test_migration_preserves_legacy_records_and_creates_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "gestao_toldos.db"
            connection = sqlite3.connect(db_path)
            connection.executescript(
                """CREATE TABLE clientes (
                       id INTEGER PRIMARY KEY, nome TEXT NOT NULL, telefone TEXT,
                       endereco TEXT, detalhes TEXT, entrada REAL DEFAULT 0
                   );
                   CREATE TABLE gastos (
                       id INTEGER PRIMARY KEY, cliente_id INTEGER, descricao TEXT NOT NULL,
                       valor REAL NOT NULL, data TEXT NOT NULL
                   );
                   INSERT INTO clientes VALUES (7, 'Cliente legado', '11999', '', '', 3000);
                   INSERT INTO gastos VALUES (9, 7, 'Lona antiga', 700, '01/12/2026');"""
            )
            connection.close()

            backup_path = database.initialize_database(db_path)

            self.assertIsNotNone(backup_path)
            self.assertTrue(backup_path.is_file())
            migrated = database.connect(db_path)
            try:
                self.assertEqual(migrated.execute("PRAGMA user_version").fetchone()[0], 1)
                self.assertEqual(
                    tuple(migrated.execute("SELECT nome, entrada FROM clientes").fetchone()),
                    ("Cliente legado", 3000),
                )
                self.assertEqual(
                    tuple(migrated.execute("SELECT descricao, valor FROM gastos").fetchone()),
                    ("Lona antiga", 700),
                )
                self.assertEqual(
                    migrated.execute("SELECT COUNT(*) FROM recebimentos").fetchone()[0], 0
                )
            finally:
                migrated.close()
            cash = database.get_cash_summary(
                db_path, "2026-12-01", "2026-12-31"
            )
            self.assertEqual(cash["recebido_centavos"], 0)
            self.assertEqual(cash["pago_centavos"], 0)
            self.assertEqual(cash["a_receber_centavos"], 0)
            self.assertEqual(cash["a_pagar_centavos"], 0)

    def test_failed_migration_rolls_back_schema_and_version(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "invalid.db"
            connection = sqlite3.connect(db_path)
            connection.execute("CREATE TABLE clientes (id INTEGER PRIMARY KEY)")
            connection.close()

            with self.assertRaises(sqlite3.Error):
                database.initialize_database(db_path)

            connection = sqlite3.connect(db_path)
            try:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 0)
                self.assertEqual(
                    connection.execute(
                        "SELECT COUNT(*) FROM sqlite_master WHERE name = 'vendas'"
                    ).fetchone()[0],
                    0,
                )
            finally:
                connection.close()


class FinancialWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_directory.name) / "financeiro.db"
        database.initialize_database(self.db_path)
        connection = database.connect(self.db_path)
        connection.execute(
            "INSERT INTO clientes (id, nome) VALUES (1, 'Cliente teste')"
        )
        connection.commit()
        connection.close()

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_sales_only_affect_cash_when_partial_receipts_are_recorded(self):
        sale_id = database.create_sale(
            self.db_path, 1, "Cobertura de policarbonato", "Instalação", 800000, "2026-12-02"
        )
        before_payment = database.get_cash_summary(
            self.db_path, "2026-12-01", "2026-12-31"
        )
        self.assertEqual(before_payment["faturamento_centavos"], 800000)
        self.assertEqual(before_payment["recebido_centavos"], 0)
        self.assertEqual(before_payment["a_receber_centavos"], 800000)

        database.register_receipt(
            self.db_path, sale_id, 300000, "2026-12-03", "Pix"
        )
        database.register_receipt(
            self.db_path, sale_id, 250000, "2026-12-15", "Boleto"
        )
        after_payments = database.get_cash_summary(
            self.db_path, "2026-12-01", "2026-12-31"
        )
        self.assertEqual(after_payments["recebido_centavos"], 550000)
        self.assertEqual(after_payments["a_receber_centavos"], 250000)
        self.assertEqual(database.list_sales(self.db_path)[0]["pendente_centavos"], 250000)

        with self.assertRaises(ValueError):
            database.register_receipt(
                self.db_path, sale_id, 250001, "2026-12-20", "Pix"
            )

    def test_expense_counts_as_cash_outflow_only_when_paid(self):
        expense_id = database.create_expense(
            self.db_path,
            "Compra de lona",
            "Fornecedor teste",
            "Compra de lonas",
            100000,
            "2026-12-03",
            "2026-12-20",
        )
        unpaid = database.get_cash_summary(self.db_path, "2026-12-01", "2026-12-31")
        self.assertEqual(unpaid["pago_centavos"], 0)
        self.assertEqual(unpaid["a_pagar_centavos"], 100000)

        database.register_expense_payment(
            self.db_path, expense_id, 40000, "2026-12-10", "Transferência"
        )
        paid_part = database.get_cash_summary(
            self.db_path, "2026-12-01", "2026-12-31"
        )
        self.assertEqual(paid_part["pago_centavos"], 40000)
        self.assertEqual(paid_part["a_pagar_centavos"], 60000)
        self.assertEqual(
            database.list_expenses(self.db_path)[0]["status"], "Atrasada (parcial)"
        )

        with self.assertRaises(ValueError):
            database.register_expense_payment(
                self.db_path, expense_id, 60001, "2026-12-11", "Pix"
            )

    def test_opening_balance_and_period_filter_calculate_cash_correctly(self):
        sale_id = database.create_sale(
            self.db_path, 1, "Instalação", "Serviço", 100000, "2026-12-01"
        )
        database.register_receipt(self.db_path, sale_id, 10000, "2026-12-03", "Dinheiro")
        database.register_receipt(self.db_path, sale_id, 30000, "2026-12-05", "Dinheiro")
        database.set_opening_balance(self.db_path, 250000, "2026-12-01")

        summary = database.get_cash_summary(
            self.db_path, "2026-12-05", "2026-12-31"
        )
        self.assertEqual(summary["faturamento_centavos"], 0)
        self.assertEqual(summary["saldo_inicial_centavos"], 260000)
        self.assertEqual(summary["recebido_centavos"], 30000)
        self.assertEqual(summary["saldo_final_centavos"], 290000)

    def test_customer_with_sales_cannot_be_deleted(self):
        database.create_sale(
            self.db_path, 1, "Instalação", "Serviço", 100000, "2026-12-01"
        )
        with self.assertRaises(ValueError):
            database.delete_customer(self.db_path, 1)
        self.assertEqual(len(database.list_customers(self.db_path)), 1)

    def test_full_clear_creates_backup_before_removing_records(self):
        sale_id = database.create_sale(
            self.db_path, 1, "Instalação", "Serviço", 100000, "2026-12-01"
        )
        database.register_receipt(
            self.db_path, sale_id, 25000, "2026-12-02", "Pix"
        )

        backup_path = database.clear_all_data(self.db_path)

        self.assertTrue(backup_path.is_file())
        self.assertEqual(database.list_customers(self.db_path), [])
        backup = database.connect(backup_path)
        try:
            self.assertEqual(backup.execute("SELECT COUNT(*) FROM vendas").fetchone()[0], 1)
            self.assertEqual(backup.execute("SELECT COUNT(*) FROM recebimentos").fetchone()[0], 1)
        finally:
            backup.close()


class FormattingTests(unittest.TestCase):
    def test_brazilian_money_and_date_formats(self):
        self.assertEqual(database.parse_money_cents("R$ 1.234,56"), 123456)
        self.assertEqual(database.format_money(123456), "R$ 1.234,56")
        self.assertEqual(database.parse_br_date("27/12/2026"), "2026-12-27")
        with self.assertRaises(ValueError):
            database.parse_money_cents("12,345")
        with self.assertRaises(ValueError):
            database.parse_br_date("31/02/2026")


if __name__ == "__main__":
    unittest.main()
