# Modelo de dados

```mermaid
erDiagram
    TABLES ||--o{ ACCOUNTS : recebe
    ACCOUNTS ||--o{ ORDER_ITEMS : contém
    PRODUCTS ||--o{ ORDER_ITEMS : referencia
    ACCOUNTS ||--o{ PAYMENTS : recebe
    CASH_SHIFTS ||--o{ PAYMENTS : contabiliza
    CASH_SHIFTS ||--o{ CASH_EXPENSES : contabiliza
    PAYMENTS o|--o{ CASH_EXPENSES : origina_estorno
    PRODUCTS ||--o{ STOCK_MOVEMENTS : movimenta
    ACCOUNTS o|--o{ STOCK_MOVEMENTS : consolida
    USERS ||--o{ AUTH_SESSIONS : autentica
    USERS ||--o{ AUDIT_EVENTS : efetua
```

`cash_expenses` mantém as despesas antigas e classifica eventos novos em despesa, estorno, sangria e suprimento. `order_items` conserva itens cancelados e seus dados de auditoria. `settings` inclui a política de estoque negativo. Todas as colunas monetárias de operação armazenam centavos inteiros.

As restrições parciais fazem cumprir uma comanda aberta por mesa e um único turno aberto. Chaves idempotentes têm índices únicos. Referências são validadas pelo SQLite em toda conexão. A leitura concorrente usa WAL. A espera por um gravador é de até 20 segundos.

O esquema atual usa `PRAGMA user_version=5`. A atualização verifica e copia a base existente com o gravador reservado. É interrompida se houver versão incompatível ou se a cópia falhar. Preserve a pasta de dados e o backup anterior a cada atualização.

A transferência atualiza a mesa da comanda e grava o evento em `audit_events` na mesma transação. A coluna `payments.table_number` guarda o número da mesa no momento de cada pagamento para preservar o extrato.
