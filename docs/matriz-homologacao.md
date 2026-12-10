# Matriz de homologação · BarFlow 3.0.0-rc.1

Os testes executados usaram dados sintéticos. A tabela registra resultados para os cenários e ambientes indicados. A suíte principal está em [tests](../tests/) e o navegador em [operacao.cjs](../tests/browser/operacao.cjs).

| ID | Módulo | Cenário | Pré-condições | Procedimento | Resultado esperado | Resultado obtido | Evidência | Criticidade | Status |
|---|---|---|---|---|---|---|---|---|---|
| H01 | Mesas | Abrir comanda | Mesa ativa e livre | Abrir mesa | Comanda aberta | ID criado | test_api · fluxo principal | P1 | Aprovado |
| H02 | Mesas | Abrir em duplicidade | Comanda aberta | Repetir abertura | Mesma comanda | Mesmo ID | test_api · fluxo principal | P0 | Aprovado |
| H03 | Pedidos | Múltiplos itens | Mesa aberta, produtos disponíveis | Registrar Tônica e Pudim | Ambos no resumo | Ambos presentes | Playwright | P1 | Aprovado |
| H04 | Produtos | Preço histórico | Pedido de R$ 14,00 | Alterar catálogo para R$ 26,00 | Pedido mantém valor | R$ 14,00 no pedido | test_api · histórico | P0 | Aprovado |
| H05 | Pagamento | Parcial | Caixa aberto, saldo pendente | Receber parte por Pix | Comanda segue com saldo | Saldo exibido e segunda forma aceita | test_api e Playwright | P0 | Aprovado |
| H06 | Pagamento | Combinado | Pagamento parcial existente | Completar em espécie | Saldo zero | Quitação confirmada | test_api e Playwright | P0 | Aprovado |
| H07 | Pagamento | Troco | Saldo R$ 6,00 | Informar R$ 10,00 em dinheiro | Troco R$ 4,00 | R$ 4,00 | test_api · fluxo principal | P0 | Aprovado |
| H08 | Pagamento | Pix e cartão excedentes | Saldo disponível | Enviar valor superior | Recusa | HTTP 400 em Pix e débito | test_api · fluxo e baixa | P0 | Aprovado |
| H09 | Caixa | Pagamento sem turno | Caixa fechado, comanda com item | Tentar pagar | Recusa e nenhum recebimento | HTTP 400, histórico vazio | test_api · caixa fechado | P0 | Aprovado |
| H10 | Comanda | Encerrar devedora | Saldo pendente | Solicitar fechamento | Bloqueio | HTTP 400 | test_api · fluxo principal | P0 | Aprovado |
| H11 | Comanda | Encerrar quitada | Saldo zero, itens ativos | Confirmar fechamento | Mesa liberada | Comanda encerrada e mesa livre | test_api e Playwright | P0 | Aprovado |
| H12 | Estoque | Baixa por venda | Estoque 10, itens de quantidade 2 | Pagar e encerrar | Estoque 8 | Estoque 8 | test_api · fluxo principal | P0 | Aprovado |
| H13 | Estoque | Tentativa de baixa duplicada | Comanda quitada | Enviar dois fechamentos em paralelo | Um movimento | HTTP 200/404, saída única | test_api · baixa única | P0 | Aprovado |
| H14 | Estoque | Estoque insuficiente | Sem estoque ou unidades reservadas | Registrar pedido ou saída | Bloqueio | HTTP 400 | test_api · reservas | P1 | Aprovado |
| H15 | Pedidos | Cancelar item | Comanda aberta | Tentar com valor recebido, estornar e cancelar | Recusa inicial e histórico após estorno | Motivo persistido e estoque conservado | test_api · ajustes e estornos | P0 | Aprovado |
| H16 | Pagamento | Estorno | Comanda aberta, pagamento líquido existente | Estornar valor e reenviar | Um evento e limite respeitado | Reenvio devolveu o mesmo ID, excesso recusado | test_api · ajustes e estornos | P0 | Aprovado |
| H17 | Caixa | Sangria | Dinheiro em gaveta | Registrar R$ 2,00 | Dedução física | Valor refletido no saldo esperado | test_api · ajustes e estornos | P0 | Aprovado |
| H18 | Caixa | Suprimento | Turno aberto | Registrar R$ 5,00 | Acréscimo físico | Valor refletido no saldo esperado | test_api · ajustes e estornos | P0 | Aprovado |
| H19 | Caixa | Despesa | Dinheiro disponível | Registrar saída e reenviar | Uma saída | Um ID, saldo correto | test_finance_v21 e test_api | P0 | Aprovado |
| H20 | Caixa | Fechamento | Turno aberto | Informar saldo contado | Fechamento confirmado | Saldo contado registrado | test_api · despesa e fechamento | P0 | Aprovado |
| H21 | Caixa | Divergência | Diferença de R$ 0,01 | Fechar com e sem justificativa | Recusa sem motivo | Motivo persistido, diferença correta | test_api · ajustes e estornos | P1 | Aprovado |
| H22 | Relatórios | Conciliação | Venda, pagamentos e despesas sintéticos | Comparar totais, extrato e CSV | Coincidência por data e evento | Totais e data local coincidiram nas asserções | test_api · CSV e fluxo financeiro | P0 | Aprovado |
| H23 | Segurança | Operação sem acesso | Garçom ou caixa | Tentar pagar como garçom e acessar relatórios como caixa | HTTP 403 | HTTP 403 | test_api · permissões | P0 | Aprovado |
| H24 | API | Reenvio simultâneo | Caixa aberto | Enviar mesma despesa e mesmo pagamento por duas threads | Uma gravação cada | IDs coincidentes e saldos corretos | test_api · despesas e baixa única | P0 | Aprovado |
| H25 | Banco | Processo encerra durante escrita | SQLite em WAL | Encerrar subprocesso com gravação aberta | Commit anterior permanece | Linha confirmada preservada, transação aberta revertida | test_migration · reinício | P0 | Aprovado |
| H26 | Backup | Cópia e restauração | Base sintética aberta | Copiar, restaurar, tentar cópia inválida | Só dados confirmados e arquivo válido | Reproduzido em pasta separada | test_migration · backup e restauração | P0 | Aprovado |
| H27 | Migração | Atualizar instalação anterior | Base sintética criada no commit 7915a71 | Iniciar revisão nova e conferir origem e cópia | Dados preservados e esquema 4 | Comanda, pagamento e estoque coincidiram | [migração](evidencias/migracao.json) | P0 | Aprovado |
| H28 | Offline | Operar com navegador restrito a origens locais | Aplicação e dependências instaladas | Bloquear origens externas e executar o fluxo | Fluxo funciona localmente | Fluxo completo com zero tentativas externas | [Playwright](evidencias/playwright.json) | P0 | Aprovado |
| H29 | Windows | Instalação em Windows 10 e 11 limpos | Estações de destino disponíveis | Instalar, abrir, validar atualização e operação desconectada | Ambas passam | Execução nessas estações pendente | [guia Windows](instalacao-windows.md) | P1 | Bloqueado |
| H30 | Navegador | Fluxo real da abertura ao fechamento | Base demo, Chromium | Abrir, lançar dois itens, pagar e fechar | Mesa volta a Livre | Fluxo completo aprovado | [Playwright](evidencias/playwright.json) | P1 | Aprovado |
| H31 | Interface | Sete larguras | Dados sintéticos | Medir mesas, pedidos, pagamentos e caixa em 360–1920 px | Sem overflow de página | 28 verificações passaram | [Playwright](evidencias/playwright.json) | P1 | Aprovado |
| H32 | Recuperação | Disco cheio, interrupção na restauração e energia | Ambiente de falha controlado | Exercitar cenários separados | Recuperação reproduzível | Sem medição para os cenários específicos | [backup](backup-restauracao.md) | P1 | Não executado |
| H33 | Instalação | Instalador autônomo assinado | Artefato gerado e Windows cliente | Instalar, atualizar e desinstalar | Dados preservados | Artefato autônomo pendente | [guia Windows](instalacao-windows.md) | P1 | Bloqueado |
| H34 | Acessibilidade | WCAG 2.2 AA aplicável | Ferramentas e tecnologias assistivas | Contraste, teclado, leitor de tela e zoom | Critérios aplicáveis verificados | Tema e layout exercitados; avaliação formal pendente | [Design System](design-system.md) | P2 | Não executado |
| H35 | Acessibilidade | Triagem automática WCAG 2/2.1/2.2 | Oito telas, dois temas e duas larguras | Executar axe-core | Zero violações exercitadas | 32 verificações aprovadas | [axe-core](evidencias/acessibilidade.json) | P2 | Aprovado |
