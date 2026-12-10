# Instalação Windows

O instalador por código-fonte é destinado a Windows x64 com Python 3.12 e Microsoft Edge ou Google Chrome. Execute `instalar_windows.bat` e acompanhe a configuração. Ao final, conserve em local privado a senha provisória apresentada, execute `iniciar_windows.bat` e faça a troca de senha.

Se o Python não estiver disponível, o script oferece o instalador oficial 3.12.10 e valida sua assinatura. Para instalação desconectada, instale previamente o Python de origem verificada e coloque as rodas de dependências numa pasta `wheelhouse` junto de `requirements.txt`. Em uma máquina online com Python 3.12, prepare:

```powershell
python -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
```

Use a arquitetura de destino ao resolver os pacotes. Na presença de `wheelhouse`, o script instala com `--no-index`. Após a instalação, os recursos da interface são servidos localmente.

Para atualizar, faça backup, pare o servidor, preserve a pasta de dados e execute o instalador da revisão nova. É possível separar a pasta de aplicação usando `BARFLOW_DATA_DIR`. Configure a variável de modo consistente para todos os scripts. Remover o código não exige remover o banco. Mantenha os dados e backups ao limpar a pasta da aplicação, especialmente se usava a configuração padrão.

A resolução de rodas `win_amd64` do Python 3.12 foi verificada. A homologação requer uma estação limpa Windows 10 e outra Windows 11, incluindo modo janela, atualização, instalação offline e recuperação. A instalação por wheelhouse, a verificação do SQLite e a geração de backup passaram no runner Windows Server 2025. [Execução da CI](https://github.com/EduardoPSNeri/BarFlow/actions/runs/48626644921/job/149439078216)
