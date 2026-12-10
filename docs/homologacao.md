# Homologação técnica · BarFlow 3.0.0-rc.1

**Decisão: NO-GO para um piloto com operação real.** Os testes sustentam uma demonstração controlada com dados sintéticos. Para um piloto, ainda é necessário validar a instalação em Windows 10 e 11, operar offline nas máquinas de destino, executar recuperação sob falhas e obter aceite dos usuários em condições reais.

| Verificação | Resultado |
|---|---|
| Linha de base da main | 20 testes aprovados |
| Suíte do RC | 28 testes aprovados em Linux, com um aviso de depreciação do adaptador TestClient |
| Fluxo Chromium/Playwright | Duas formas de pagamento, troco, encerramento, tema e 28 verificações de largura |
| Acessibilidade automatizada | 32 verificações axe-core de 8 telas em 360 e 1366 px, nos dois temas. Zero violações nas regras exercitadas. [Evidência](evidencias/acessibilidade.json) |
| Código e dependências | Sintaxe Python/JS verificada, pip check consistente e pip-audit sem avisos após atualização |
| Backup e recuperação | Cópia online com transação aberta, rejeição de cópia inválida, restauração isolada e interrupção de subprocesso |
| Atualização | Base populada pelo commit 7915a71 migrou do esquema 0 ao 4, com cópia anterior idêntica |
| Distribuição Windows | Resolução de rodas win_amd64 conferida. Validação final em estações Windows 10 e 11 pendente |

[Matriz completa](matriz-homologacao.md) · [Desempenho](desempenho.md) · [Segurança](seguranca.md) · [Evidências visuais](design-system.md) · [PR #9](https://github.com/EduardoPSNeri/BarFlow/pull/9)

## Reproduzir Playwright

1. Instale Playwright 1.65.2 em uma pasta de testes separada e instale Chromium com `npx playwright install chromium` ou aponte `CHROMIUM_PATH` a um Chromium já disponível.
2. Rode `python scripts/demo.py --destino PASTA_NOVA` e inicie Uvicorn em uma porta local com `BARFLOW_DATA_DIR` apontando para a pasta. O teste modifica essa base.
3. Exporte `BARFLOW_TEST_URL` e `BARFLOW_TEST_PASSWORD` com URL e senha sintética, e `NODE_PATH` com o diretório `node_modules` que contém Playwright.
4. Rode `node tests/browser/operacao.cjs` a partir da raiz. Opcionalmente defina `BARFLOW_SCREENSHOTS` para criar capturas e `BARFLOW_BASELINE_URL` para registrar a interface anterior.

O mesmo fluxo foi exercitado em 360, 390, 768, 1024, 1366, 1440 e 1920 px para as quatro telas operacionais. O teste intercepta requisições do Chromium e recusa origens externas. A conectividade do sistema operacional em Windows e a parte visual precisam de aceite próprio.


A triagem axe-core 4.14.1 encontrou regiões de extrato sem foco de teclado no layout de 360 px. Depois de nomear as regiões e habilitar o foco, as 32 verificações retornaram zero violações. Para reproduzir, instale `axe-core@4.14.1` junto ao Playwright e execute `node tests/browser/acessibilidade.cjs` com as mesmas variáveis. A validação manual com leitor de tela permanece pendente.
