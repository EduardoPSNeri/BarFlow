# ADR 001 · Monólito local e migração do SQLite

**Estado:** aceito para o RC de terminal único.

A operação precisa funcionar com internet desligada e manter instalações existentes. A arquitetura atual já fornece API local, banco transacional e interface estática. Mantemos FastAPI, SQLAlchemy e SQLite e evoluímos HTML e JavaScript usando componentes e estilos locais.

As migrações SQLite usam `user_version`, executam alterações aditivas em transação e criam uma cópia validada antes de atualizar uma base existente. As regras de escrita usam `BEGIN IMMEDIATE` para reservar o gravador antes de ler o estado financeiro ou a disponibilidade.

Essa decisão limita o escopo a um terminal e a disco local. Concorrência entre terminais, compartilhamento de arquivos e layouts de impressão exigem decisões e validações próprias.
