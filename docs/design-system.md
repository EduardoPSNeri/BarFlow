# Design System · Gestão em movimento

A assinatura combina o nome BarFlow com o lema Gestão em movimento. O ícone usa três barras deslocadas que compõem um F em movimento. O símbolo é reutilizado no favicon e na marca lateral.

| Token | Cor | Uso |
|---|---|---|
| Graphite | `#171923` | Navegação e fundo escuro |
| Flame Orange | `#FF7849` | Ação primária e marca |
| Golden Amber | `#FFBF47` | Pagamento parcial e foco escuro |
| Emerald | `#10B981` | Quitação e confirmações |
| Cloud | `#F8FAFC` | Fundo claro |
| Critical Red | `#EF4444` | Token reservado para severidade crítica |

Tipografia do sistema, sem download. Os componentes usam superfícies planas, contorno de foco, estados textuais e alvos operacionais em torno de 44 px. O painel separa busca, filtros, ações e cartões. A navegação mantém seções contextuais e pode ser recolhida. O tema claro/escuro é uma preferência local.

## Comparação em Chromium

As capturas usam as mesmas mesas e registros sintéticos. No painel antigo, o fluxo principal era entrar na comanda. O painel atual apresenta saldo, tempo, status e caminhos diretos para pedidos e pagamentos.

| Antes | BarFlow 3 |
|---|---|
| [Painel 2.1](evidencias/mesas-antes.png) | [Painel 3.0 a 1366 px](evidencias/mesas-1366.png) |

[Mesas a 390 px](evidencias/mesas-390.png) · [Tema escuro](evidencias/mesas-escuro.png) · [Pedidos](evidencias/pedidos.png) · [Pagamentos](evidencias/pagamentos.png)

Os extratos com rolagem são regiões nomeadas e podem receber foco de teclado. A triagem automatizada cobriu 360 e 1366 px nos dois temas. [Resultado axe-core](evidencias/acessibilidade.json)


## Salão e visão financeira

A navegação, os atalhos e as ações principais usam um subconjunto local do Phosphor Icons 2.1.1. O arquivo WOFF e a licença MIT acompanham o pacote Windows. Rótulos permanecem visíveis nas ações operacionais. O menu recolhe em telas menores e os filtros de mesa podem ser expandidos conforme necessário.

A visão financeira compara o último dia selecionado com o dia anterior. Quando a data final for hoje, usa o mesmo horário de corte nos dois dias. As barras mostram vendas encerradas e recebimentos por forma, com valores textuais.

Capturas atuais com dados sintéticos:

- [Painel de mesas em 1366 px](evidencias/salao/mesas-1366.png) e [390 px](evidencias/salao/mesas-390.png).
- [Visão financeira em 1366 px](evidencias/salao/relatorios-1366.png) e [390 px no tema escuro](evidencias/salao/relatorios-390.png).

O fluxo Playwright confirmou abertura, cancelamento, reabertura, fechamento e a consulta ao painel financeiro. Foram 56 verificações de largura em oito telas, sem requisições externas durante o teste. O axe-core passou por 32 verificações a 360 e 1366 px, nos temas claro e escuro, sem violações nas regras exercitadas. [Playwright](evidencias/salao/barflow-salao-playwright.json) · [axe-core](evidencias/salao/barflow-salao-axe.json)
