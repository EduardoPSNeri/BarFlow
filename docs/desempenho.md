# Desempenho medido

Ambiente: máquina Cloud Linux 6.18.64, processador reportado AMD EPYC 9V74, Python 3.12.14, Chromium em modo headless e API Uvicorn local. Base sintética inicial: 15 mesas, 60 produtos, 56 vendas fechadas, seis comandas abertas e 15 turnos de caixa.

| Medição Playwright | Método | Resultado | Meta inicial |
|---|---|---|---|
| Abrir mesa e navegar para pedidos | Da busca ao catálogo disponível, com POST e leitura dos produtos | 211 ms | Até 1.000 ms |
| Registrar Tônica | Do clique até a linha aparecer no resumo, incluindo POST e leitura da comanda | 82 ms | Até 500 ms |
| Registrar Pudim | Mesmo método, segundo item da comanda | 80 ms | Até 500 ms |

[Evidência bruta](evidencias/playwright.json)

Esses resultados são amostras de uma única execução no ambiente descrito. A latência percebida depende da CPU, do disco, da escala da base e da contenção de gravações. Quotas de CPU e memória do Cloud não foram usadas como referência de compra. Faltam percentis com volume maior, teste sustentado e medições no hardware Windows do piloto.
