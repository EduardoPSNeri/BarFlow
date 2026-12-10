param(
    [Parameter(Mandatory)][string]$IconPath,
    [Parameter(Mandatory)][string]$OutputPath
)

$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw 'Compilador do .NET Framework 4.x x64 indisponivel.'
}
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'BarFlowLauncher.cs')).Path
$icon = (Resolve-Path -LiteralPath $IconPath).Path
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
$folder = Split-Path -Parent $output
$build = Join-Path $folder ('.barflow-build-' + [Guid]::NewGuid().ToString('N'))

New-Item -ItemType Directory -Path $build -Force | Out-Null
try {
    $exe = Join-Path $build 'BarFlow.exe'
    & $compiler /nologo /codepage:65001 /target:winexe /platform:x64 /reference:System.Windows.Forms.dll "/win32icon:$icon" "/out:$exe" $source
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw 'Falha ao compilar BarFlow.exe.'
    }
    Move-Item -LiteralPath $exe -Destination $output
} finally {
    Remove-Item -LiteralPath $build -Recurse -Force
}
