$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$folder = Join-Path $env:RUNNER_TEMP 'Pacote BarFlow extraido'
Expand-Archive release/BarFlow-Windows-x64.zip $folder
$env:LOCALAPPDATA = Join-Path $env:RUNNER_TEMP 'BarFlow usuario de teste'
$env:PIP_NO_INDEX = '1'
Remove-Item Env:BARFLOW_DATA_DIR -ErrorAction SilentlyContinue
$database = Join-Path $env:LOCALAPPDATA 'BarFlow'
$origin = 'http://127.0.0.1:8000'

function Get-BarFlowServer {
    $token = (Get-Content -LiteralPath (Join-Path $database 'desktop.token') -Raw).Trim()
    Invoke-RestMethod "$origin/_barflow/desktop" -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 3
}

$exe = Join-Path $folder 'BarFlow.exe'
Remove-Item -LiteralPath $exe
Push-Location $folder
try {
    $username = 'admin-teste'
    $password = ([Guid]::NewGuid().ToString('N')).Substring(0, 6)
    $install = @($username, 'curta', 'curta', $password, 'confirmacao-incorreta', $password, $password) | cmd /d /c Instalar.bat
    if ($LASTEXITCODE -ne 0) { throw "Falha do instalador: $($install | Select-Object -Last 1)" }
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { throw 'A instalação não recriou BarFlow.exe.' }
    $messages = $install -join "`n"
    if (-not $messages.Contains("Administrador cadastrado: $username") -or $messages.Contains($password)) {
        throw 'O instalador deveria cadastrar o usuário informado sem exibir a senha.'
    }

    $initial = Get-BarFlowServer
    if ((Invoke-RestMethod "$origin/health").status -ne 'ok') { throw 'API indisponível.' }
    if ((Invoke-WebRequest "$origin/login.html").Content -notmatch 'BarFlow') { throw 'Interface ausente.' }
    if ((Invoke-WebRequest "$origin/js/app.js").StatusCode -ne 200) { throw 'JavaScript ausente.' }
    if ((Invoke-WebRequest "$origin/js/reports.js").StatusCode -ne 200) { throw 'Dashboard ausente.' }
    if ((Invoke-WebRequest "$origin/css/barflow-icons.woff").StatusCode -ne 200) { throw 'Fonte de ícones ausente.' }
    if (-not (Test-Path -LiteralPath (Join-Path $database 'barflow.db'))) { throw 'Banco está fora da pasta de dados esperada.' }

    $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $auth = Invoke-RestMethod "$origin/api/auth/login" -WebSession $session -Method Post -ContentType 'application/json' -Body (@{username=$username; password=$password} | ConvertTo-Json -Compress)
    if ($auth.user.must_change_password) { throw 'A senha escolhida deveria estar ativa desde o primeiro acesso.' }
    $daily = Invoke-RestMethod "$origin/api/reports/daily" -WebSession $session
    if ($daily.sales_history.Count -ne 7) { throw 'Comparação diária indisponível.' }
    $opened = Invoke-RestMethod "$origin/api/tables/open" -WebSession $session -Headers @{ 'X-CSRF-Token' = $auth.csrf_token } -Method Post -ContentType 'application/json' -Body '{"number":7}'
    $moved = Invoke-RestMethod "$origin/api/tables/7/transfer?account_id=$($opened.id)" -WebSession $session -Headers @{ 'X-CSRF-Token' = $auth.csrf_token } -Method Post -ContentType 'application/json' -Body '{"destination_number":8,"request_id":"windows-transfer-smoke"}'
    if ($moved.id -ne $opened.id -or $moved.table_number -ne 8) { throw 'A comanda não foi transferida.' }

    $shell = New-Object -ComObject WScript.Shell
    foreach ($location in @('Desktop', 'Programs')) {
        $path = Join-Path ($shell.SpecialFolders.Item($location)) 'BarFlow.lnk'
        if (-not (Test-Path -LiteralPath $path)) { throw "Atalho ausente em $location." }
        $shortcut = $shell.CreateShortcut($path)
        if ($shortcut.TargetPath -ne $exe -or
            $shortcut.WorkingDirectory -ne $folder -or
            $shortcut.IconLocation -notmatch ('^' + [regex]::Escape($exe) + ',\s*0$')) {
            throw "Atalho incorreto em $location."
        }
    }

    Add-Type -AssemblyName System.Drawing
    $icon = [System.Drawing.Icon]::ExtractAssociatedIcon($exe)
    $bitmap = $icon.ToBitmap()
    try {
        if ($bitmap.GetPixel(2,2).ToArgb() -ne [System.Drawing.ColorTranslator]::FromHtml('#ff7849').ToArgb()) {
            throw 'Ícone da marca ausente.'
        }
    } finally {
        $bitmap.Dispose()
        $icon.Dispose()
    }

    $launcher = Start-Process -FilePath $exe -WorkingDirectory $env:RUNNER_TEMP -PassThru
    if (-not $launcher.WaitForExit(35000) -or $launcher.ExitCode -ne 0 -or (Get-BarFlowServer).pid -ne $initial.pid) {
        throw 'O executável deveria reutilizar a instância existente.'
    }

    cmd /d /c Parar.bat
    if ($LASTEXITCODE -ne 0 -or (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue)) {
        throw 'O servidor não liberou a porta.'
    }

    $foreign = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 8000)
    $foreign.Start()
    try {
        & .\.venv\Scripts\python.exe -m scripts.desktop open 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 1 -or -not (Get-NetTCPConnection -LocalPort 8000 -State Listen -OwningProcess $PID)) {
            throw 'O iniciador interferiu com a porta de outro programa.'
        }
    } finally {
        $foreign.Stop()
    }

    $launchers = 1..2 | ForEach-Object { Start-Process -FilePath $exe -PassThru }
    foreach ($launcher in $launchers) {
        if (-not $launcher.WaitForExit(35000) -or $launcher.ExitCode -ne 0) {
            throw 'Falha ao abrir BarFlow.exe simultaneamente.'
        }
    }
    $newServer = Get-BarFlowServer
    $listeners = @(Get-NetTCPConnection -LocalPort 8000 -State Listen)
    if ($newServer.pid -eq $initial.pid -or $listeners.Count -ne 1 -or $listeners[0].OwningProcess -ne $newServer.pid) {
        throw 'Deveria haver só uma instância após reabrir.'
    }
    $tables = Invoke-RestMethod "$origin/api/tables" -WebSession $session
    if ($tables.Count -ne 2 -or $tables[1].number -ne 8 -or $tables[1].account.id -ne $opened.id) { throw 'A mesa não foi preservada.' }

    cmd /d /c Backup.bat
    if ($LASTEXITCODE -ne 0 -or (Get-ChildItem "$database/backups/*.db").Count -ne 1) {
        throw 'O backup verificado não foi criado.'
    }

    Remove-Item -LiteralPath $exe
    do {
        $newPassword = ([Guid]::NewGuid().ToString('N')).Substring(0, 6)
    } while ($newPassword -eq $password)
    $reinstall = @($password, $password, $newPassword, $newPassword) | cmd /d /c Instalar.bat
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw 'A reinstalação deveria recriar o executável.'
    }
    $messages = $reinstall -join "`n"
    if (-not $messages.Contains("Senha atualizada para o administrador: $username") -or
        $messages.Contains($password) -or $messages.Contains($newPassword)) {
        throw 'A reinstalação deveria redefinir a senha sem exibir as credenciais.'
    }

    $me = Invoke-WebRequest "$origin/api/auth/me" -WebSession $session -SkipHttpErrorCheck
    if ($me.StatusCode -ne 401) { throw 'A sessão anterior deveria ser revogada.' }
    $oldLogin = Invoke-WebRequest "$origin/api/auth/login" -SkipHttpErrorCheck -Method Post -ContentType 'application/json' -Body (@{username=$username; password=$password} | ConvertTo-Json -Compress)
    if ($oldLogin.StatusCode -ne 401) { throw 'A senha anterior deveria ser recusada.' }
    Invoke-RestMethod "$origin/api/auth/login" -WebSession $session -Method Post -ContentType 'application/json' -Body (@{username=$username; password=$newPassword} | ConvertTo-Json -Compress) | Out-Null
    $tables = Invoke-RestMethod "$origin/api/tables" -WebSession $session
    if ($tables.Count -ne 2 -or $tables[1].number -ne 8 -or $tables[1].account.id -ne $opened.id) { throw 'A reinstalação não preservou os dados.' }
} finally {
    if (Test-Path '.venv\Scripts\python.exe') { cmd /d /c Parar.bat }
    Pop-Location
}
