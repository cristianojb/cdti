param(
    [string]$Python = 'python',
    [Parameter(Mandatory=$true)][string]$Iscc,
    [string]$Version = '1.1.0',
    [switch]$IsolatedTest
)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
Push-Location -LiteralPath $root
try {
    & $Python -m PyInstaller --noconfirm --clean 'packaging\windows\cdti.spec'
    if ($LASTEXITCODE -ne 0) { throw 'Falha no empacotamento Python.' }
    & $Python 'packaging\windows\licenses.py' 'dist\CDTI'
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao reunir os avisos dos componentes.' }
    $arguments = @('/Qp',('/DAppVersion=' + $Version))
    if ($IsolatedTest) { $arguments += '/DIsolatedTest=1' }
    & $Iscc @arguments 'packaging\windows\setup.iss'
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao gerar o instalador.' }
    $release = Join-Path $root 'dist\release'
    if (-not $IsolatedTest) {
        $installer = Join-Path $release ('CDTI-Instalador-' + $Version + '-windows-x64.exe')
        if (-not (Test-Path -LiteralPath $installer -PathType Leaf)) { throw 'Instalador da versao solicitada nao encontrado.' }
        $digest = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
        ($digest + '  ' + [IO.Path]::GetFileName($installer)) | Set-Content -LiteralPath (Join-Path $release 'SHA256SUMS') -Encoding ascii
    }
} finally { Pop-Location }
