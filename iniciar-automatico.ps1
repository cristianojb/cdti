param(
    [string]$PythonExecutable,
    [switch]$Supervisionar
)

$ErrorActionPreference = 'Stop'
$projectDirectory = $PSScriptRoot
$startupLog = Join-Path $projectDirectory 'startup.log'
$startupMutex = New-Object System.Threading.Mutex($false, 'Local\CDTI-Startup')
$ownsStartupMutex = $false

function Write-StartupLog([string]$message) {
    Add-Content -LiteralPath $startupLog -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + ' ' + $message) -Encoding UTF8
}

function Test-CdtiReady {
    $response = $null
    try {
        $request = [Net.HttpWebRequest]::Create('http://127.0.0.1:8080/api/status')
        $request.Proxy = $null
        $request.Timeout = 2000
        $request.ReadWriteTimeout = 2000
        $response = $request.GetResponse()
        $reader = [IO.StreamReader]::new($response.GetResponseStream())
        try {
            $status = ConvertFrom-Json -InputObject ($reader.ReadToEnd())
            return $status.PSObject.Properties.Name -contains 'installed'
        } finally { $reader.Dispose() }
    } catch { return $false }
    finally { if ($null -ne $response) { $response.Dispose() } }
}

try {
    $ownsStartupMutex = $startupMutex.WaitOne(0)
    if (-not $ownsStartupMutex) { exit 0 }
    if ($Supervisionar) { Write-StartupLog 'Tarefa de inicializacao iniciada.' }
    if (Test-CdtiReady) { Write-StartupLog 'CDTI ja esta disponivel na porta 8080.'; exit 0 }

    Set-Location -LiteralPath $projectDirectory
    if (-not $PythonExecutable) {
        $PythonExecutable = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
    }
    if (-not (Test-Path -LiteralPath $pythonExecutable)) {
        $pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
        if (-not $pythonLauncher) { throw 'Python nao encontrado. Verifique a instalacao usada pelo CDTI.' }
        $pythonExecutable = $pythonLauncher.Source
        $pythonArguments = @('-3', 'app.py')
    } else { $pythonArguments = @('app.py') }

    $env:CDTI_DB = Join-Path $projectDirectory 'cdti.db'
    $env:PORT = '8080'
    $env:PYTHONUTF8 = '1'
    if ($Supervisionar) { Write-StartupLog 'Iniciando o servidor Python.' }
    $serverProcess = Start-Process -FilePath $pythonExecutable -ArgumentList $pythonArguments -WorkingDirectory $projectDirectory -WindowStyle Hidden -RedirectStandardOutput (Join-Path $projectDirectory 'server.log') -RedirectStandardError (Join-Path $projectDirectory 'server-error.log') -PassThru
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        if (Test-CdtiReady) {
            Write-StartupLog ('CDTI disponivel em http://localhost:8080. PID ' + $serverProcess.Id)
            if (-not $Supervisionar) { exit 0 }
            $serverProcess.WaitForExit()
            throw ('Servidor encerrado. Codigo: ' + $serverProcess.ExitCode)
        }
        if ($serverProcess.HasExited) { throw 'O servidor encerrou durante a inicializacao. Consulte server-error.log.' }
        Start-Sleep -Seconds 1
    }
    throw 'O servidor nao respondeu durante a inicializacao. Consulte server-error.log.'
} catch {
    if ($Supervisionar -and $serverProcess -and -not $serverProcess.HasExited) {
        Stop-Process -InputObject $serverProcess -ErrorAction SilentlyContinue
    }
    Write-StartupLog ('ERRO: ' + $_.Exception.Message)
    exit 1
} finally {
    if ($ownsStartupMutex) { $startupMutex.ReleaseMutex() }
    $startupMutex.Dispose()
}
