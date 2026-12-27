# Gestão — Toldos e Telhados Ermelinda

Aplicativo desktop em Python com Tkinter e SQLite. A primeira etapa do sistema mantém o cadastro e o histórico antigos e acrescenta um fluxo financeiro separado para vendas, recebimentos, despesas e pagamentos.

## Executar

Requisitos: Python 3 com Tkinter disponível. O SQLite e as demais bibliotecas usadas fazem parte da biblioteca padrão; não há pacotes Python externos para instalar.

No Windows, execute `Abrir_Sistema.bat` ou:

```bat
python app.py
```

Em Linux:

```bash
python3 app.py
```

O arquivo `gestao_toldos.db` é criado ao lado do aplicativo.

## O que está disponível

- Cadastro, busca, edição, exclusão e consulta histórica de clientes.
- Consulta e exportação CSV dos registros antigos.
- Registro de vendas/serviços e recebimentos totais ou parciais.
- Registro de despesas por categoria, com vencimento e pagamentos totais ou parciais.
- Fluxo de caixa por período, com saldo inicial, recebimentos e pagamentos confirmados, saldo final, valores a receber e valores a pagar.
- Categorias de despesas e formas de pagamento configuradas no aplicativo.
- Backup manual pelo módulo Financeiro e backup automático antes de migrações e da limpeza completa dos dados.

Uma venda não aumenta o caixa até que um recebimento seja lançado. Uma despesa não reduz o caixa até que um pagamento seja registrado. Valores são armazenados em centavos nas novas tabelas.

## Banco de dados e dados antigos

Na primeira execução com um banco anterior à versão atual, o aplicativo cria uma cópia em `backups/` antes de aplicar a migração SQLite versionada. A migração adiciona as estruturas necessárias sem apagar as tabelas `clientes` e `gastos`.

Os campos antigos `clientes.entrada` e `gastos` permanecem no histórico legado. Como esses registros não informam com segurança o estado de quitação e os recebimentos não têm data ou forma de pagamento, eles não são importados para o novo caixa nem usados para calcular valores atuais a receber/pagar. A limpeza completa exige digitar `ZERAR` e gera um backup antes de excluir. Isso evita a senha fixa que existia no código, mas não substitui autenticação; o aplicativo ainda é local e não tem login de usuários.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

## Próximas etapas

Esta etapa ainda não inclui gráficos, orçamentos com aprovação, cadastro de fornecedores na interface, agenda/execução de serviços, estoque, anexos, exportação Excel/PDF ou login de usuários. Esses módulos devem ser adicionados incrementalmente, com testes e migrações próprias.
