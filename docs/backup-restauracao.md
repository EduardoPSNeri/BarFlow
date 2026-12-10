# Backup e restauração

O backup manual usa a API SQLite em modo de leitura. O script grava uma cópia temporária, executa `integrity_check` e `foreign_key_check` e publica o arquivo final sem sobrescrever outro backup. O destino deve suportar links físicos, como NTFS. O arquivo publicado é independente da base operacional.

```text
python scripts/backup.py --destino CAMINHO_DAS_COPIAS
python scripts/restaurar.py CAMINHO_DO_BACKUP --destino NOVA_PASTA
```

Para rotina diária, agende o primeiro comando no Agendador de Tarefas do Windows, usando o Python do ambiente virtual e o mesmo `BARFLOW_DATA_DIR` do servidor. Defina um código de saída monitorado e acrescente `--reter 14` se quiser conservar 14 cópias geradas por essa rotina. A limpeza roda somente após uma nova cópia verificada. Use um destino exclusivo para cada instalação.

A restauração valida o arquivo e exige uma pasta nova. Inicie uma instância isolada apontando `BARFLOW_DATA_DIR` para a pasta restaurada e confira usuários, comanda, último caixa e relatório. Para promover a cópia após a conferência, encerre a instância operacional e mude a configuração do launcher de forma controlada, preservando a pasta anterior.

Meta proposta para o piloto: no máximo um dia de operações entre cópias válidas e restauração em até uma hora, condicionada ao tamanho da base, infraestrutura e procedimento praticado. A execução atual valida arquivos sintéticos, interrupção abrupta do processo e cópia com escrita aberta. Falta medir recuperação após falha de disco, disco cheio, interrupção durante restauração e queda de energia no Windows.
