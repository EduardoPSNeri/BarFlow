# Solução de problemas

| Sintoma | Verificação |
|---|---|
| Janela não abre | Confirme instalação de Edge ou Chrome e consulte `data/inicializacao.log`. Para ver a saída em tempo real use `iniciar_diagnostico.bat`. |
| Servidor não inicia | Verifique a disponibilidade da porta 8000 na instalação Windows. Confirme a existência do ambiente virtual e as permissões na pasta de dados. |
| Base vazia após atualização | Compare o `BARFLOW_DATA_DIR` e a pasta padrão utilizados pelos dois lançamentos. Preserve as duas pastas até identificar a base correta. |
| Banco ocupado | Aguarde a operação terminar, confirme que só há um terminal ativo e repita usando os mesmos dados na aba. |
| Comanda sem estoque disponível | Confira unidades físicas, reservas e cancelamentos. Registre o ajuste com o motivo ou solicite estorno ao responsável. |
| Divergência no caixa | Revise dinheiro, troco, sangria, suprimento, despesas e estornos. Informe a diferença contada e sua justificativa. |
| Backup rejeitado | Use outra cópia validada e um destino com espaço e suporte a links físicos. Preserve a base operacional para diagnóstico. |

A rota `/health` verifica disponibilidade básica. **Auditoria → Diagnóstico local** mostra esquema, WAL, chaves estrangeiras e espaço livre para perfis autorizados.
