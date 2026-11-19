# Arranque local de ReservaBelleza: PostgreSQL (Docker), backend FastAPI, bot de Telegram y Tailscale Funnel.
# Uso: .\scripts\dev-start.ps1 [-SkipBuild] [-AllowPublicDocs]
# No ejecuta migraciones, no edita .env y no realiza pasos manuales de Telegram ni de inicio de sesion en Tailscale.
[CmdletBinding()]
param(
    [switch]$SkipBuild,
    [switch]$AllowPublicDocs
)

. (Join-Path $PSScriptRoot 'dev-common.ps1')

try {
    Write-Step 'Comprobaciones previas (solo lectura)'
    if (-not (Test-Path $script:VenvPython)) { throw "No existe el entorno virtual del backend ($script:VenvPython)." }
    if (-not (Test-Path $script:EnvFile)) { throw '.env no existe. Copia .env.example a .env y completa los valores localmente.' }
    Write-Ok '.env y entorno virtual presentes'

    $docsSetting = Get-EnvValue 'ENABLE_API_DOCS'
    $docsOff = ($null -ne $docsSetting) -and ($docsSetting -match '^(false|0|no|off)$')
    if (-not $docsOff -and -not $AllowPublicDocs) {
        throw 'ENABLE_API_DOCS no esta en false. Con Funnel, Swagger quedaria publico. Anade ENABLE_API_DOCS=false a .env (accion manual) o ejecuta con -AllowPublicDocs.'
    }
    Write-Ok 'Documentacion API desactivada para la exposicion publica'

    if (-not $SkipBuild -and -not (Test-Path (Join-Path $script:FrontendDir 'node_modules'))) {
        throw 'Falta frontend\node_modules. Ejecuta npm install en frontend.'
    }

    $tailscale = Get-TailscaleState
    if ($null -eq $tailscale) { throw 'Tailscale no esta instalado o no responde.' }
    if ($tailscale.BackendState -ne 'Running') {
        throw "Tailscale no esta conectado (estado: $($tailscale.BackendState)). Inicia sesion en Tailscale (accion manual) y reintenta."
    }
    $funnel = Get-FunnelConfig
    if (-not $funnel.Ok) { throw 'No se pudo consultar la configuracion de Funnel.' }
    if (-not $funnel.Empty -and -not $funnel.Serves8000) {
        throw 'Funnel ya tiene otra configuracion que no apunta al puerto 8000. Revisala con "tailscale funnel status" antes de continuar.'
    }
    Write-Ok "Tailscale conectado ($($tailscale.DnsName))"

    $backendState = Read-State 'backend'
    $reuseBackend = $false
    $owners = @(Get-PortOwnerIds -Port $script:ApiPort)
    if ($owners.Count -gt 0) {
        if ((Test-OwnedProcess -State $backendState -Marker 'app.main:app') -and ($null -ne (Get-ApiHealth))) {
            $reuseBackend = $true
            Write-Ok 'Backend ya gestionado por estos scripts; se reutiliza'
        }
        else {
            throw "El puerto $script:ApiPort esta ocupado por el PID $($owners -join ', ') que no gestionan estos scripts. Ciérralo manualmente; el script no detiene procesos ajenos."
        }
    }
    elseif ($null -ne $backendState) {
        Remove-State 'backend'
    }

    $botState = Read-State 'bot'
    $reuseBot = Test-OwnedProcess -State $botState -Marker 'app.bot'
    if ($reuseBot) { Write-Ok 'Bot ya gestionado por estos scripts; se reutiliza' }
    elseif ($null -ne $botState) { Remove-State 'bot' }

    if (-not (Test-DockerReady)) { throw 'Docker no responde. Abre Docker Desktop y espera a que el motor este activo.' }
    Write-Ok 'Motor Docker activo'

    Write-Step 'PostgreSQL (Docker)'
    $up = Invoke-Tool -FilePath 'docker' -Arguments @('compose', 'up', '-d', 'db')
    if ($up.ExitCode -ne 0) { throw "docker compose up -d db fallo (codigo $($up.ExitCode))." }
    $health = 'unknown'
    $deadline = (Get-Date).AddSeconds(90)
    do {
        $health = Get-DbContainerHealth
        if ($health -eq 'healthy') { break }
        Start-Sleep -Seconds 3
    } while ((Get-Date) -lt $deadline)
    if ($health -ne 'healthy') { throw "El contenedor de base de datos no esta sano (estado: $health)." }
    Write-Ok 'Base de datos sana'

    Write-Step 'Migraciones (solo verificacion)'
    $rev = Get-AlembicRevisions
    if (-not $rev.Ok) { throw 'No se pudo consultar Alembic.' }
    if ($rev.Current -ne $rev.Head) {
        throw "La base esta en la revision '$($rev.Current)' y el codigo espera '$($rev.Head)'. El arranque no migra automaticamente: haz copia de seguridad y ejecuta 'alembic upgrade head' solo tras autorizacion."
    }
    Write-Ok "Revision de base de datos correcta ($($rev.Current))"

    if (-not $SkipBuild) {
        Write-Step 'Build del frontend'
        Initialize-LocalDirs
        $build = Invoke-Tool -FilePath 'npm.cmd' -Arguments @('run', 'build') -WorkingDirectory $script:FrontendDir
        $build.Output | Set-Content -Path (Join-Path $script:LogDir 'frontend-build.log') -Encoding UTF8
        if ($build.ExitCode -ne 0) { throw "npm run build fallo (codigo $($build.ExitCode)). Revisa .local\logs\frontend-build.log." }
        Write-Ok 'Frontend compilado'
    }
    if (-not (Test-Path (Join-Path $script:FrontendDist 'index.html'))) {
        throw 'No existe frontend\dist\index.html. Ejecuta el script sin -SkipBuild.'
    }

    if (-not $reuseBackend) {
        Write-Step 'Backend FastAPI (127.0.0.1:8000)'
        $backendPid = Start-ManagedProcess -Name 'backend' -Marker 'app.main:app' -Arguments @(
            '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$script:ApiPort")
        $healthy = $false
        $deadline = (Get-Date).AddSeconds(60)
        while ((Get-Date) -lt $deadline) {
            if (-not (Test-OwnedProcess -State (Read-State 'backend') -Marker 'app.main:app')) { break }
            $h = Get-ApiHealth
            if ($null -ne $h -and $h.status -eq 'ok' -and $h.database -eq 'up') { $healthy = $true; break }
            Start-Sleep -Seconds 2
        }
        if (-not $healthy) {
            Stop-ProcessTree -RootId $backendPid
            Remove-State 'backend'
            $tail = Get-LogTail (Join-Path $script:LogDir 'backend.err.log')
            throw "El backend no respondio correctamente en /health. Ultimas lineas:`n$($tail -join "`n")"
        }
        Write-Ok "Backend activo (PID $backendPid)"
    }

    if (-not $reuseBot) {
        Write-Step 'Bot de Telegram'
        $botPid = Start-ManagedProcess -Name 'bot' -Marker 'app.bot' -Arguments @('-m', 'app.bot')
        $started = $false
        $deadline = (Get-Date).AddSeconds(40)
        while ((Get-Date) -lt $deadline) {
            if (-not (Test-OwnedProcess -State (Read-State 'bot') -Marker 'app.bot')) { break }
            $log = Get-Content -Path (Join-Path $script:LogDir 'bot.err.log') -Raw -ErrorAction SilentlyContinue
            if ($log -match 'Bot iniciado como') { $started = $true; break }
            Start-Sleep -Seconds 2
        }
        if (-not $started) {
            Stop-ProcessTree -RootId $botPid
            Remove-State 'bot'
            $tail = Get-LogTail (Join-Path $script:LogDir 'bot.err.log')
            throw "El bot no arranco. Si el mensaje indica otra instancia, cierra el proceso que la ejecuta. Ultimas lineas:`n$($tail -join "`n")"
        }
        Write-Ok "Bot activo (PID $botPid)"
    }

    Write-Step 'Tailscale Funnel'
    $prevFunnel = Read-State 'funnel'
    $reuseFunnel = $funnel.Serves8000
    if (-not $reuseFunnel) {
        $enable = Invoke-Tool -FilePath $script:TailscaleExe -Arguments @('funnel', '--bg', "$script:ApiPort")
        if ($enable.ExitCode -ne 0) {
            throw "No se pudo activar Funnel (codigo $($enable.ExitCode)). Si pide habilitarlo, hazlo en la consola de administracion de Tailscale (accion manual). Salida: $(Format-Redacted ($enable.Output -join ' '))"
        }
    }
    $createdByUs = if ($reuseFunnel -and $null -ne $prevFunnel) { [bool]$prevFunnel.CreatedByUs } else { -not $reuseFunnel }
    Write-State 'funnel' @{ CreatedByUs = $createdByUs; Port = $script:ApiPort; DnsName = $tailscale.DnsName; StartedAt = (Get-Date).ToString('o') }
    Write-Ok ($(if ($reuseFunnel) { 'Funnel ya activo para el puerto 8000; se reutiliza' } else { 'Funnel activado para el puerto 8000' }))

    $publicUrl = "https://$($tailscale.DnsName)"
    Write-Step 'Comprobacion publica'
    $publicOk = $false
    for ($i = 0; $i -lt 3 -and -not $publicOk; $i++) {
        try {
            $ph = Invoke-RestMethod -Uri "$publicUrl/health" -TimeoutSec 20
            $publicOk = ($ph.status -eq 'ok')
        }
        catch { Start-Sleep -Seconds 5 }
    }
    if ($publicOk) { Write-Ok "Health publico OK: $publicUrl" }
    else { Write-Warn 'El health publico no respondio aun. Puede tardar al emitirse el certificado; reintenta con dev-status.' }

    $miniApp = Get-EnvValue 'MINI_APP_URL'
    if ($miniApp -eq $publicUrl -or $miniApp -eq "$publicUrl/") {
        Write-Ok 'MINI_APP_URL coincide con la URL de Funnel'
    }
    else {
        Write-Warn "MINI_APP_URL no coincide con $publicUrl. Actualizalo en .env y en BotFather (acciones manuales) y reinicia con dev-stop / dev-start."
    }

    Write-Step 'Resumen'
    Write-Info "URL publica (Mini App): $publicUrl"
    Write-Info "Documentacion local: http://127.0.0.1:$script:ApiPort/health"
    Write-Info "Logs: $script:LogDir"
    Write-Info 'Para detener: .\scripts\dev-stop.ps1'
}
catch {
    Write-Host "`n[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    Write-Info 'Los servicios ya iniciados siguen activos; corrige la causa y vuelve a ejecutar dev-start.ps1 (es idempotente).'
    exit 1
}
