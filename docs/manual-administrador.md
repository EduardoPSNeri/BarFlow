# Manual do administrador

- Crie contas individuais em **Administração → Usuários**, com o menor acesso compatível com a função. Use **Minha senha** para trocar uma senha existente.
- Cadastre ou oculte mesas pelo painel de mesas. Mantenha produtos ativos e organizados por categoria. Use o movimento de estoque para entradas, avarias, perdas e correções, com motivo.
- Mantenha estoque negativo desabilitado salvo se houver necessidade operacional documentada. Confira reservas antes de movimentar unidades.
- Confira **Caixa**, o extrato, a origem das despesas e as divergências. O histórico de turnos pode ser consultado por usuários autorizados em `GET /api/cash/shifts`.
- Consulte as alterações de preço, criação de usuários e mudanças de política em **Auditoria**. Essa tela mostra o diagnóstico do banco e o espaço disponível. Responsáveis e motivos de outros eventos constam nas respectivas operações.
- Planeje backups regulares num destino separado e execute uma restauração de conferência. Registre a data da última cópia confirmada.

Veja as instruções de [backup e restauração](backup-restauracao.md) e a [matriz de permissões](seguranca.md).
