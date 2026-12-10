# Regras de negócio

| Área | Regra |
|---|---|
| Mesa | Uma comanda aberta por mesa ativa. Repetir a abertura devolve a comanda atual. A mesa pode ser ocultada quando estiver livre. |
| Pedido | Um item guarda descrição e preço em centavos do momento do lançamento. O administrador ou gerente registra cancelamento com motivo. O total exclui cancelados. |
| Estoque | Pedidos abertos reservam unidades de produtos controlados. Ao quitar e encerrar, um movimento por produto consolida a saída. Cancelar libera a reserva. Ativar estoque negativo suspende essas validações. |
| Pagamento | Com caixa aberto, aplicar o menor valor entre recebido e saldo. Apenas dinheiro aceita excedente, registrado como troco. Crédito e débito coexistem com registros antigos de cartão genérico. |
| Estorno | Gerente ou administrador registra motivo, pagamento de origem e valor. Só pode estornar comanda aberta até o saldo líquido daquele pagamento. O turno atual recebe o evento. Em dinheiro, o saldo físico deve cobrir a saída. |
| Cancelamento | Comanda pode ser cancelada quando não possui itens ativos nem saldo recebido líquido. Um item pode ser cancelado se o novo total comporta os pagamentos líquidos já registrados. |
| Encerramento | Requer um ou mais itens ativos e quitação. A baixa e o fechamento ocorrem na mesma transação. |
| Caixa | Um turno aberto por vez. Suprimento e sangria afetam a gaveta. Despesas e estornos são registrados em separado. A divergência exige justificativa. Uma comanda pode receber pagamentos em turnos diferentes. |
| Relatório | Venda reconhecida na data de encerramento da comanda. Recebimento e estorno pertencem à própria data de registro. O período financeiro segue Brasília. |

**Saldo pendente** é o total ativo menos pagamentos aplicados líquidos de estornos. **Dinheiro esperado** é saldo inicial + recebimentos em dinheiro − estornos e despesas em dinheiro + suprimentos − sangrias. O recebimento aplicado já exclui o troco. **Resultado do movimento** é recebimentos menos estornos e despesas registrados. Apuração de lucro exige informações adicionais de custo e competência.

Os clientes atuais enviam identificadores de reenvio para pedidos, pagamentos, despesas, ajustes e movimentos de estoque. Clientes legados podem omitir a chave em despesas e movimentos. Integrações devem enviar a chave e reutilizá-la após falhas de comunicação.
