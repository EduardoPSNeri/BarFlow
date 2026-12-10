# BarFlow · Gestão em movimento

Gestão local de mesas, comandas, pedidos, estoque e caixa para bares e pequenos estabelecimentos. O BarFlow usa FastAPI, SQLite e uma interface em português do Brasil. A interface e a API usam arquivos e serviços locais durante o atendimento.

**Versão de trabalho:** 3.0.0-rc.1. **Validação parcial, com NO-GO para piloto operacional.** Consulte os resultados, condições de aceite e pendências na [homologação](docs/homologacao.md).

## Primeira execução

No Windows, o pacote **BarFlow-Windows-x64** inclui `Instalar.bat`, `BarFlow.exe`, atalhos e comandos de backup e encerramento. Consulte o [guia de instalação](docs/instalacao-windows.md). Para desenvolvimento ou demonstração em Python 3.12:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/criar_admin.py
python -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
```

Abra `http://127.0.0.1:3000/`. O script mostra a senha provisória exclusiva uma vez. Entre como `admin` e defina uma senha de 12 a 128 caracteres. A variável `BARFLOW_DATA_DIR` permite escolher a pasta local. O padrão é `data/` na raiz.

## Operação e suporte

| Assunto | Documentação |
|---|---|
| Uso diário | [Manual do usuário](docs/manual-usuario.md) · [Regras de negócio](docs/regras-de-negocio.md) |
| Administração | [Manual do administrador](docs/manual-administrador.md) · [Permissões e segurança](docs/seguranca.md) |
| Manutenção | [Instalação Windows](docs/instalacao-windows.md) · [Backup e restauração](docs/backup-restauracao.md) · [Solução de problemas](docs/troubleshooting.md) |
| Engenharia | [Auditoria inicial](docs/auditoria-tecnica.md) · [Arquitetura](docs/arquitetura.md) · [Modelo de dados](docs/modelagem-banco.md) · [ADR](docs/adr/001-monolito-local.md) |
| Evidências | [Homologação](docs/homologacao.md) · [Desempenho](docs/desempenho.md) · [Design System e capturas](docs/design-system.md) |
| Planejamento | [Changelog](CHANGELOG.md) · [Progresso](docs/progresso.md) · [Roadmap](docs/roadmap.md) · [Demonstração comercial](docs/demonstracao.md) |

Os pagamentos são registros internos de valores recebidos pelo estabelecimento. Emissão fiscal, confirmação bancária e integração com maquininhas estão fora do escopo desta versão.

## Verificação local

```sh
python -m pytest -q
python -m compileall -q backend scripts tests
node --check Frontend/js/app.js
node --check Frontend/js/workspace.js
```

O roteiro Playwright e o procedimento de execução com uma base descartável estão na [homologação](docs/homologacao.md).
