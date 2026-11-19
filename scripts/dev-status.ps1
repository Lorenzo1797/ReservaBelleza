# Informe de solo lectura del estado local. No modifica procesos, base de datos ni configuracion.
# Uso: .\scripts\dev-status.ps1
. (Join-Path $PSScriptRoot 'dev-common.ps1')

Write-Step 'Docker y PostgreSQL'
if (Test-DockerReady) {
    Write-Ok 'Motor Docker activo'
    $health = Get-DbContainerHealth
    if ($health -eq 'healthy') { Write-Ok 'Contenedor reservabelleza-db sano' }
    else { Write-Warn "Contenedor reservabelleza-db: $health" }
}
else { Write-Warn 'Docker no responde.' }

if ((Test-Path $script:VenvPython) -and (Get-DbContainerHealth) -eq 'healthy') {
    $rev = Get-AlembicRevisions
    if ($rev.Ok -and $rev.Current -eq $rev.Head) { Write-Ok "Migraciones al dia ($($rev.Current))" }
    elseif ($rev.Ok) { Write-Warn "Migraciones pendientes: base en '$($rev.Current)', codigo en '$($rev.Head)'" }
    else { Write-Warn 'No se pudo consultar Alembic.' }
}

Write-Step 'Frontend'
if (Test-Path (Join-Path $script:FrontendDist 'index.html')) { Write-Ok 'frontend\dist presente' }
else { Write-Warn 'frontend\dist no existe; ejecuta dev-start.ps1.' }

Write-Step 'Backend'
$backendState = Read-State 'backend'
$backendAlive = Test-OwnedProcess -State $backendState -Marker 'app.main:app'
if ($backendAlive) { Write-Ok "Gestionado por los scripts (PID $($backendState.Pid))" }
elseif ($null -ne $backendState) { Write-Warn 'Estado obsoleto: el proceso registrado ya no existe.' }
else { Write-Info 'No iniciado por los scripts.' }
$owners = @(Get-PortOwnerIds -Port $script:ApiPort)
if ($owners.Count -gt 0) { Write-Info "Puerto $script:ApiPort escuchando (PID $($owners -join ', '))" }
else { Write-Info "Puerto $script:ApiPort libre" }
$health = Get-ApiHealth
if ($null -ne $health -and $health.status -eq 'ok') { Write-Ok "/health local: database=$($health.database)" }
else { Write-Warn '/health local no responde.' }

Write-Step 'Bot de Telegram'
$botState = Read-State 'bot'
if (Test-OwnedProcess -State $botState -Marker 'app.bot') {
    $log = Get-Content -Path (Join-Path $script:LogDir 'bot.err.log') -Raw -ErrorAction SilentlyContinue
    if ($log -match 'Bot iniciado como') { Write-Ok "Activo (PID $($botState.Pid))" }
    else { Write-Warn "Proceso vivo (PID $($botState.Pid)) sin confirmacion de inicio en el log." }
}
elseif ($null -ne $botState) { Write-Warn 'Estado obsoleto: el proceso registrado ya no existe.' }
else { Write-Info 'No iniciado por los scripts.' }

Write-Step 'Tailscale Funnel'
$ts = Get-TailscaleState
if ($null -eq $ts) { Write-Warn 'Tailscale no instalado o no responde.' }
else {
    if ($ts.BackendState -eq 'Running') { Write-Ok "Tailscale conectado ($($ts.DnsName))" }
    else { Write-Warn "Tailscale estado: $($ts.BackendState)" }
    $funnel = Get-FunnelConfig
    if ($funnel.Ok -and $funnel.Serves8000) {
        Write-Ok "Funnel apunta al puerto 8000: https://$($ts.DnsName)"
        $miniApp = Get-EnvValue 'MINI_APP_URL'
        if ($miniApp -eq "https://$($ts.DnsName)" -or $miniApp -eq "https://$($ts.DnsName)/") { Write-Ok 'MINI_APP_URL coincide con Funnel' }
        else { Write-Warn 'MINI_APP_URL no coincide con la URL de Funnel (revisa .env y BotFather).' }
    }
    elseif ($funnel.Ok) { Write-Info 'Funnel no apunta al puerto 8000.' }
    else { Write-Warn 'No se pudo consultar Funnel.' }
}

Write-Step 'Configuracion (sin mostrar valores)'
if (Test-Path $script:EnvFile) {
    $docs = Get-EnvValue 'ENABLE_API_DOCS'
    if ($null -ne $docs -and $docs -match '^(false|0|no|off)$') { Write-Ok 'ENABLE_API_DOCS desactivado' }
    else { Write-Warn 'ENABLE_API_DOCS no esta en false: Swagger quedaria publico con Funnel.' }
}
else { Write-Warn '.env no existe.' }

Write-Host ''
Write-Info "Logs: $script:LogDir"
Write-Host ''
