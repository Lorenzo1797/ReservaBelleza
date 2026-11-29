# Detiene el bot, el backend y, si lo creo dev-start, la configuracion de Funnel. Nunca elimina volumenes.
# Uso: .\scripts\dev-stop.ps1 [-KeepDatabase]
[CmdletBinding()]
param(
    [switch]$KeepDatabase
)

. (Join-Path $PSScriptRoot 'dev-common.ps1')

try {
    Write-Step 'Bot de Telegram'
    $botState = Read-State 'bot'
    if (Test-OwnedProcess -State $botState -Marker 'app.bot') {
        Stop-ProcessTree -RootId ([int]$botState.Pid)
        Write-Ok "Bot detenido (PID $($botState.Pid) y su arbol)"
    }
    elseif ($null -ne $botState) { Write-Warn 'El PID registrado del bot ya no corresponde a este proceso; no se detiene nada.' }
    else { Write-Info 'No hay bot gestionado por los scripts.' }
    Remove-State 'bot'

    Write-Step 'Backend FastAPI'
    $backendState = Read-State 'backend'
    if (Test-OwnedProcess -State $backendState -Marker 'app.main:app') {
        Stop-ProcessTree -RootId ([int]$backendState.Pid)
        Write-Ok "Backend detenido (PID $($backendState.Pid) y su arbol)"
    }
    elseif ($null -ne $backendState) { Write-Warn 'El PID registrado del backend ya no corresponde a este proceso; no se detiene nada.' }
    else { Write-Info 'No hay backend gestionado por los scripts.' }
    Remove-State 'backend'

    $owners = @(Get-PortOwnerIds -Port $script:ApiPort)
    if ($owners.Count -gt 0) { Write-Warn "El puerto $script:ApiPort sigue ocupado por el PID $($owners -join ', ') (no gestionado por los scripts)." }

    Write-Step 'Tailscale Funnel'
    $funnelState = Read-State 'funnel'
    $funnel = Get-FunnelConfig
    if ($funnel.Ok -and $funnel.Serves8000 -and $null -ne $funnelState -and [bool]$funnelState.CreatedByUs) {
        $reset = Invoke-Tool -FilePath $script:TailscaleExe -Arguments @('funnel', 'reset')
        if ($reset.ExitCode -eq 0) { Write-Ok 'Funnel desactivado (lo habia activado dev-start)' }
        else { Write-Warn "No se pudo desactivar Funnel (codigo $($reset.ExitCode)). Revisa 'tailscale funnel status'." }
    }
    elseif ($funnel.Ok -and $funnel.Serves8000) {
        Write-Info 'Funnel apunta al puerto 8000 pero fue configurado fuera de los scripts; se deja como esta.'
    }
    else { Write-Info 'Funnel no apunta al puerto 8000; no hay nada que desactivar.' }
    Remove-State 'funnel'

    if ($KeepDatabase) {
        Write-Step 'PostgreSQL'
        Write-Info 'Se mantiene la base de datos activa (-KeepDatabase).'
    }
    else {
        Write-Step 'PostgreSQL'
        $stop = Invoke-Tool -FilePath 'docker' -Arguments @('compose', 'stop', 'db')
        if ($stop.ExitCode -eq 0) { Write-Ok 'Contenedor detenido (datos conservados en el volumen)' }
        else { Write-Warn "docker compose stop db fallo (codigo $($stop.ExitCode))." }
    }
    Write-Step 'Verificacion'
    $leftoverBots = @(Get-ForeignProcessIds -Marker 'app.bot' -State $null)
    if ($leftoverBots.Count -gt 0) { Write-Warn "Siguen vivos procesos del bot de ReservaBelleza (PID $($leftoverBots -join ', '))." }
    else { Write-Ok 'Ningun proceso del bot de ReservaBelleza activo' }
    $leftoverApi = @(Get-PortOwnerIds -Port $script:ApiPort)
    if ($leftoverApi.Count -gt 0) { Write-Warn "El puerto $script:ApiPort sigue ocupado (PID $($leftoverApi -join ', '))." }
    else { Write-Ok "Puerto $script:ApiPort libre" }
    Write-Host ''
}
catch {
    Write-Host "`n[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
