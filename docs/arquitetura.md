# Arquitetura e manual técnico

BarFlow roda em um processo Uvicorn para um terminal. O navegador usa HTML, CSS e JS servidos pelo próprio FastAPI. O navegador recebe dados operacionais pela API e guarda tema, contexto de navegação e chave de envio pendente. O SQLite persiste o registro operacional.

```mermaid
flowchart LR
    UI[Interface no navegador] -->|HTTP local, sessão e CSRF| API[FastAPI por módulo]
    API --> Auth[Autenticação e permissões]
    API --> Services[Regras de comanda e estoque]
    API --> SQL[SQLAlchemy e migrações]
    Services --> SQL
    SQL --> DB[(SQLite em WAL)]
    DB --> Backup[Cópia online validada]
```

- **Rotas.** `accounts.py`, `inventory.py`, `cash.py`, `reports.py`, `users.py` e `health.py`.
- **Negócio.** `services.py` concentra cálculo, pagamento, reservas e baixa. Caixa e relatórios reutilizam as mesmas funções de extrato e totais.
- **Persistência.** `database.py` abre sessões e adquire a reserva de escrita antes das leituras decisórias. Cada caso de uso grava ou reverte integralmente. `models.py` define mapeamentos e `setup.py` aplica migrações.
- **Interface.** `workspace.js` gerencia navegação, tema e estado de caixa. `app.js` gerencia páginas e submissões. `barflow.css` usa tokens semânticos sobre os estilos existentes.
- **Scripts.** `criar_admin.py`, `demo.py`, `backup.py` e `restaurar.py` compartilham as regras e caminhos da aplicação.

A implantação de referência escuta em loopback e utiliza um arquivo SQLite em disco local. Se `BARFLOW_DATA_DIR` for definido, o instalador, launcher, servidor e rotinas de manutenção devem usar o mesmo valor. Guarde somente uma cópia operacional ativa por terminal. A opção `BARFLOW_CLOUD_DEMO` atende à demonstração acadêmica existente e exige uma base e credenciais exclusivas.
