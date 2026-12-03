param(
    [string]$Conta = [Security.Principal.WindowsIdentity]::GetCurrent().Name,
    [string]$Python = (Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe')
)

$ErrorActionPreference = 'Stop'
$taskName = 'CDTI - Iniciar com o Windows'
$launcher = Join-Path $PSScriptRoot 'iniciar-automatico.ps1'
$powershell = Join-Path $env:windir 'System32\WindowsPowerShell\v1.0\powershell.exe'
$resultLog = Join-Path $PSScriptRoot 'configurar-inicio-cdti.log'
$sid = ([Security.Principal.NTAccount]::new($Conta)).Translate([Security.Principal.SecurityIdentifier]).Value
$switched = $false

function Get-CdtiListener {
    Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
}

try {
    if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Python do CDTI nao encontrado.' }

    $action = New-ScheduledTaskAction -Execute $powershell -WorkingDirectory $PSScriptRoot -Argument (
        '-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -PythonExecutable "{1}" -Supervisionar' -f $launcher,$Python
    )
    $trigger = New-ScheduledTaskTrigger -AtStartup
    $principal = New-ScheduledTaskPrincipal -UserId $sid -LogonType S4U -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

    $listeners = @(Get-CdtiListener)
    if ($listeners.Count -gt 1) { throw 'Mais de um processo usa a porta 8080.' }
    $interactiveProcess = $null
    if ($listeners.Count -eq 1) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listeners[0])"
        if ($process.ExecutablePath -ne $Python -or $process.CommandLine -notmatch '\bapp\.py\b') {
            throw 'A porta 8080 e usada por outro programa.'
        }
        if ($process.SessionId -ne 0) { $interactiveProcess = $process }
    }

    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
    $ruleName = 'CDTI-HTTP-8080-LAN'
    if (-not (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -Name $ruleName -DisplayName 'CDTI na rede local (TCP 8080)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8080 -Program $Python -RemoteAddress LocalSubnet -Profile Any | Out-Null
    }
    if ($interactiveProcess) {
        Stop-Process -Id $interactiveProcess.ProcessId
        $switched = $true
        Wait-Process -Id $interactiveProcess.ProcessId -Timeout 10 -ErrorAction SilentlyContinue
    }
    Start-ScheduledTask -TaskName $taskName

    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Seconds 1
        $listeners = @(Get-CdtiListener)
        if ($listeners.Count -ne 1) { continue }
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listeners[0])"
        if ($process.SessionId -ne 0 -or $process.ExecutablePath -ne $Python) { continue }
        try { $status = Invoke-RestMethod -Uri 'http://127.0.0.1:8080/api/status' -TimeoutSec 2 }
        catch { continue }
        if ($status.installed) {
            if ([Security.Principal.WindowsIdentity]::GetCurrent().User.Value -eq $sid) {
                $startup = [Environment]::GetFolderPath('Startup')
                $shortcut = Join-Path $startup 'CDTI - Iniciar sistema.lnk'
                $saved = Join-Path $PSScriptRoot 'CDTI - Atalho de inicializacao anterior.lnk'
                if ((Test-Path -LiteralPath $shortcut) -and -not (Test-Path -LiteralPath $saved)) {
                    Move-Item -LiteralPath $shortcut -Destination $saved
                }
            }
            'OK: CDTI ativo na porta 8080, na sessao 0 (PID {0}).' -f $process.ProcessId | Set-Content -LiteralPath $resultLog
            exit 0
        }
    }
    $result = (Get-ScheduledTaskInfo -TaskName $taskName).LastTaskResult
    throw ('CDTI nao respondeu pela tarefa de inicializacao. Resultado da tarefa: 0x{0:X8}.' -f $result)
} catch {
    ('ERRO: ' + $_.Exception.Message) | Set-Content -LiteralPath $resultLog
    if ($switched -and -not @(Get-CdtiListener).Count) {
        Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
        Start-Process -FilePath $powershell -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "{0}" -PythonExecutable "{1}"' -f $launcher,$Python) -WindowStyle Hidden
    }
    throw
}
