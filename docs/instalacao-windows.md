# Instalação Windows

## Pacote com BarFlow.exe

1. Abra [Executável Windows no GitHub Actions](https://github.com/EduardoPSNeri/BarFlow/actions/workflows/windows-package.yml), selecione uma execução aprovada da revisão desejada e baixe o artefato **BarFlow-Windows-x64**. O GitHub pede login para baixar artefatos.
2. Extraia todos os arquivos de `BarFlow-Windows-x64.zip` para uma pasta gravável e execute `Instalar.bat`. Se o download do GitHub vier em um ZIP externo com o mesmo nome, extraia também o ZIP interno.
3. Na primeira instalação, escolha o nome de usuário e confirme a senha de 6 a 128 caracteres. O terminal do Windows mostra um `*` por caractere digitado. Abra `BarFlow.exe` ou o atalho **BarFlow** e entre com a conta que você cadastrou.
4. Use `Backup.bat` para criar uma cópia verificada. Para encerrar o serviço, feche a janela do BarFlow e execute `Parar.bat`. Fechar a janela mantém o serviço local em execução.

`Instalar.bat` exibe o caminho de `BarFlow.exe` ao concluir. Se esse arquivo foi apagado, execute o instalador do pacote atualizado na mesma pasta para recriá-lo com o compilador .NET Framework 4.x x64 do Windows. Em cada reinstalação, digite e confirme uma senha nova para o administrador existente. Se houver mais de um administrador ativo, escolha a conta a atualizar. O banco é preservado, as sessões dessa conta são encerradas e os atalhos são atualizados.

O executável abre a interface em modo aplicativo do Edge ou Chrome, com perfil dedicado. O pacote já inclui as dependências Python. A instalação precisa de Python 3.12 x64. Se ele não estiver instalado, o instalador oferece baixar a distribuição oficial. Depois de instalar, o atendimento funciona localmente na porta 8000.

A pasta padrão de dados do pacote é `%LOCALAPPDATA%\BarFlow`. Se já houver um banco em `data\barflow.db` na própria pasta extraída, o pacote usa essa base. Para atualizar uma instalação antiga em outra pasta, preserve a cópia original, faça um backup e defina `BARFLOW_DATA_DIR` com o caminho absoluto da pasta de dados que deseja usar. Configure a variável no ambiente do usuário Windows antes de executar o instalador e reabra o terminal. Dessa forma ela também vale para os atalhos e os scripts de manutenção.

Antes de atualizar, faça um backup e pare a versão anterior. Em uma instalação que já usa `%LOCALAPPDATA%\BarFlow`, extraia a versão nova em outra pasta e execute `Instalar.bat` com a mesma conta. O instalador reusa a base e atualiza os atalhos. O executável é compilado pela CI sem assinatura de código. A homologação em estações Windows 10/11 continua registrada na [matriz](matriz-homologacao.md).

## Instalação a partir do código-fonte

O instalador por código-fonte é destinado a Windows x64 com Python 3.12 e Microsoft Edge ou Google Chrome. Execute `instalar_windows.bat` e acompanhe a configuração. Cadastre o administrador no primeiro uso. Nas reinstalações, informe e confirme uma senha nova para a conta administrativa. Ao final, abra `BarFlow.exe` e use as credenciais que você definiu.

Se o Python não estiver disponível, o script oferece o instalador oficial 3.12.10 e valida sua assinatura. Para instalação desconectada, instale previamente o Python de origem verificada e coloque as rodas de dependências numa pasta `wheelhouse` junto de `requirements.txt`. Em uma máquina online com Python 3.12, prepare:

```powershell
python -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
```

Use a arquitetura de destino ao resolver os pacotes. Na presença de `wheelhouse`, o script instala com `--no-index`. Após a instalação, os recursos da interface são servidos localmente.

Para atualizar, faça backup, pare o servidor, preserve a pasta de dados e execute o instalador da revisão nova. É possível separar a pasta de aplicação usando `BARFLOW_DATA_DIR`. Configure a variável de modo consistente para todos os scripts. Remover o código não exige remover o banco. Mantenha os dados e backups ao limpar a pasta da aplicação, especialmente se usava a configuração padrão.

A resolução de rodas `win_amd64` do Python 3.12 foi verificada. A homologação requer uma estação limpa Windows 10 e outra Windows 11, incluindo modo janela, atualização, instalação offline e recuperação. A instalação por wheelhouse, a verificação do SQLite e a geração de backup passaram no runner Windows Server 2025. [Execução da CI](https://github.com/EduardoPSNeri/BarFlow/actions/runs/48626644921/job/149439078216)
