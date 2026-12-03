param(
    [Parameter(Mandatory=$true)][ValidateSet('Prepare','Install','Uninstall')][string]$Mode,
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [string]$DataDir = (Join-Path $env:ProgramData 'CDTI')
)
$ErrorActionPreference = 'Stop'
$taskName = 'CDTI Server'
$exe = [IO.Path]::GetFullPath((Join-Path $InstallDir 'CDTI-Servidor.exe'))
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task -and @($task.Actions | Where-Object { $_.Execute -ne $exe }).Count) { throw 'Ja existe uma tarefa CDTI Server de outra instalacao. Nada foi alterado.' }
if ($Mode -in 'Prepare','Uninstall') {
    if ($task) { Stop-ScheduledTask -TaskName $taskName }
    Get-CimInstance Win32_Process -Filter "Name='CDTI-Servidor.exe'" | Where-Object { $_.ExecutablePath -eq $exe } | ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction Stop }
    if ($Mode -eq 'Uninstall') {
        if ($task) { Unregister-ScheduledTask -TaskName $taskName -Confirm:$false }
        Get-NetFirewallRule -Name 'CDTI-Installer-8080' -ErrorAction SilentlyContinue | Remove-NetFirewallRule
        # Banco, chave, logs e backups nunca sao removidos pelo desinstalador.
        exit 0
    }
    if (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue) { throw 'A porta 8080 esta em uso por outro servidor. Encerre a instalacao anterior antes de continuar.' }
    exit 0
}
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$acl = New-Object Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true,$false)
foreach ($grant in @(@('S-1-5-18','FullControl'),@('S-1-5-32-544','FullControl'),@('S-1-5-19','Modify'))) {
    $sid = New-Object Security.Principal.SecurityIdentifier($grant[0])
    $rule = New-Object Security.AccessControl.FileSystemAccessRule($sid,$grant[1],'ContainerInherit,ObjectInherit','None','Allow')
    $acl.AddAccessRule($rule)
}
Set-Acl -LiteralPath $DataDir -AclObject $acl
$action = New-ScheduledTaskAction -Execute $exe -Argument ('--serve --data-dir "{0}"' -f $DataDir) -WorkingDirectory $InstallDir
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
if (-not (Get-NetFirewallRule -Name 'CDTI-Installer-8080' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -Name 'CDTI-Installer-8080' -DisplayName 'CDTI - rede local TCP 8080' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8080 -Program $exe -RemoteAddress LocalSubnet -Profile Any | Out-Null
}
Start-ScheduledTask -TaskName $taskName
for ($attempt=0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 1
    try {
        $status = Invoke-RestMethod 'http://127.0.0.1:8080/api/status' -TimeoutSec 2
        if ($null -ne $status.installed) { exit 0 }
    } catch {}
}
throw 'Servidor nao respondeu. Consulte server-error.log em ProgramData\CDTI.'
