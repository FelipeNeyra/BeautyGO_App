$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$managePy = Join-Path $projectRoot "manage.py"
$virtualEnvPython = Join-Path $projectRoot "env\Scripts\python.exe"
$python = if (Test-Path -LiteralPath $virtualEnvPython -PathType Leaf) {
    $virtualEnvPython
} else {
    (Get-Command python.exe -ErrorAction Stop).Source
}
$taskName = "BeautyGO-Notificaciones"

if (-not (Test-Path -LiteralPath $managePy -PathType Leaf)) {
    throw "No se encontró manage.py: $managePy"
}

$action = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "`"$managePy`" enviar_recordatorios" `
    -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger `
    -Once `
    -At (Get-Date).AddMinutes(5) `
    -RepetitionInterval (New-TimeSpan -Hours 1) `
    -RepetitionDuration (New-TimeSpan -Days 3650)
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable

Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Recordatorios horarios de reservas y suscripciones pendientes de BeautyGO." `
    -Force | Out-Null

Write-Host "Tarea '$taskName' registrada para ejecutarse cada hora."
Write-Host "Comprueba que las variables EMAIL_HOST_USER y EMAIL_HOST_PASSWORD estén disponibles para esta cuenta de Windows."
