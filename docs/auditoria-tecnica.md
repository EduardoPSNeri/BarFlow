# Auditoria técnica inicial

Base: `origin/main` em `7915a71`. A árvore coincide com `origin/refactor/barflow-operacao` (`cb8441f`), já integrada pelo PR #8. O histórico registra a integração do FastAPI, do caixa v2.1 e a modularização das transações. As branches anteriores constam no histórico da main.

## Mapa

| Módulo | Endpoints | Persistência |
|---|---|---|
| accounts / services | tables, account, items, payments, close, cancel | tables, accounts, order_items, payments, stock_movements |
| inventory | products, products/{id}/stock, stock/movements, settings | products, stock_movements, settings |
| cash | cash/current, open, close, expenses, ledger | cash_shifts, cash_expenses, payments |
| reports | reports/summary, finance, finance/csv | agregações dos registros de caixa e comandas fechadas |
| users / security | auth/login, me, logout, change-password, users | users, auth_sessions |
| health | health | leitura de disponibilidade do SQLite |

Centavos inteiros, preços históricos em OrderItem, WAL, chaves estrangeiras, índice parcial por mesa e BEGIN IMMEDIATE nas mutações já existem. Auth usa Argon2id, cookie HttpOnly com SameSite Strict, CSRF por sessão, revogação no logout e troca de senha. HTML/JS/CSS são locais. O script Windows instala Python e dependências pela internet. O backup manual já usa a API online do SQLite.

## Achados

| ID | Nível | Achado |
|---|---|---|
| A01 | P0 | Instalação provisiona credencial administrativa previsível; obrigação de troca permite disputa pelo primeiro acesso. |
| A02 | P0 | Despesa sem chave idempotente. Reenvio pode duplicar a saída. |
| A03 | P1 | O navegador gera outro UUID após falha de comunicação, perdendo a deduplicação de pagamentos e pedidos. |
| A04 | P1 | Mudança de esquema sem versão, cópia validada ou processo de recuperação. |
| A05 | P1 | Estoque insuficiente é detectado após recebimento; pagamento pode ficar preso até ajuste. |
| A06 | P1 | Faltam estorno, cancelamento de item e suprimento auditáveis; divergência do caixa sem justificativa. |
| A07 | P1 | Somente dois perfis, sem trilha de alteração de preço, configurações e usuários. |
| A08 | P2 | Limite de login por par usuário/IP cresce sem expurgo global; verificação Argon2 dentro da reserva de escrita. |
| A09 | P2 | Extratos/relatórios materializam todas as linhas do período; movimentações consultam produtos individualmente. |
| A10 | P2 | store.js é legado, sem referência nas páginas operacionais. |
| A11 | P2 | JS concentra todas as telas; falta verificação de navegabilidade, contraste e responsividade. |
| A12 | P1 | Instalação limpa em Windows e recuperação de falhas ainda exigem evidência do ambiente de destino. |

## Dependências e documentação

A pilha atual atende ao monólito local. SQLAlchemy e Pydantic já separam persistência e validação. Evita-se substituir a interface por uma cadeia de build para resolver problemas de integridade. O README descreve o fluxo v2 e scripts de operação. Dependências diretas estão em requirements.txt; transitivas não são bloqueadas. A CI valida Python e sintaxe JavaScript. Suíte inicial cobre API, finanças, bootstrap, política de senhas, launcher e modo cloud.

Linha de base executada em Linux com Python 3.12: **20 aprovados** em 5,53 s. Aviso de depreciação no TestClient. A branch `test/regras-comandas-pagamentos` tem dois commits exclusivos, voltados ao armazenamento demonstrativo local e à CI da época. Seus testes de regras são hoje cobertos pelo fluxo FastAPI; integrar o armazenamento legado criaria dois caminhos de operação.
