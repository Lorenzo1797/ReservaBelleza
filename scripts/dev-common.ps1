# Funciones compartidas por dev-start.ps1, dev-stop.ps1 y dev-status.ps1.
# Solo ASCII: Windows PowerShell 5.1 lee los .ps1 sin BOM como ANSI.
# Nunca se imprimen valores de .env ni tokens; los logs se redactan antes de mostrarse.

$ErrorActionPreference = 'Stop'

$script:RepoRoot     = Split-Path -Parent $PSScriptRoot
$script:BackendDir   = Join-Path $script:RepoRoot 'backend'
$script:VenvPython   = Join-Path $script:BackendDir '.venv\Scripts\python.exe'
$script:FrontendDir  = Join-Path $script:RepoRoot 'frontend'
$script:FrontendDist = Join-Path $script:FrontendDir 'dist'
$script:EnvFile      = Join-Path $script:RepoRoot '.env'
$script:EnvExampleFile = Join-Path $script:RepoRoot '.env.example'
# Valores de ejemplo de .env.example: si una variable los contiene, aun no esta configurada.
$script:PlaceholderPattern = 'REEMPLAZAR|CAMBIAR|TUS_ID|USUARIO|CONTRASENA|tu-dominio'
# Claves que el arranque exige. MINI_APP_URL solo es obligatoria con -WithTunnel (la compruebe dev-start).
$script:RequiredEnvKeys = @('POSTGRES_USER', 'POSTGRES_PASSWORD', 'POSTGRES_DB', 'DATABASE_URL', 'JWT_SECRET_KEY', 'TELEGRAM_BOT_TOKEN', 'TELEGRAM_ADMIN_IDS')
$script:DockerDesktopExe = 'C:\Program Files\Docker\Docker\Docker Desktop.exe'
$script:DockerStartTimeoutSec = 180
$script:LocalDir     = Join-Path $script:RepoRoot '.local'
$script:StateDir     = Join-Path $script:LocalDir 'state'
$script:LogDir       = Join-Path $script:LocalDir 'logs'
$script:BackupDir    = Join-Path $script:LocalDir 'backups'
$script:ApiPort      = 8000
$script:HealthUrl    = "http://127.0.0.1:$($script:ApiPort)/health"
$script:DbContainer  = 'reservabelleza-db'

$script:TailscaleExe = 'C:\Program Files\Tailscale\tailscale.exe'
if (-not (Test-Path $script:TailscaleExe)) {
    $found = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($found) { $script:TailscaleExe = $found.Source }
}

function Write-Step([string]$Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text)   { Write-Host "    [OK] $Text" -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host "    [AVISO] $Text" -ForegroundColor Yellow }
function Write-Info([string]$Text) { Write-Host "    $Text" }

function Initialize-LocalDirs {
    foreach ($dir in @($script:LocalDir, $script:StateDir, $script:LogDir, $script:BackupDir)) {
        if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
    }
}

# Ejecuta un programa nativo sin que su stderr se convierta en errores de PowerShell.
function Invoke-Tool {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [string]$WorkingDirectory = $script:RepoRoot
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    Push-Location $WorkingDirectory
    try {
        $output = & $FilePath @Arguments 2>&1 | ForEach-Object { "$_" }
        $code = $LASTEXITCODE
    }
    finally {
        Pop-Location
        $ErrorActionPreference = $previous
    }
    return [pscustomobject]@{ ExitCode = $code; Output = @($output) }
}

function Format-Redacted([string]$Text) {
    # Tokens de Telegram: <id numerico>:<secreto>
    return [regex]::Replace($Text, '\d{5,}:[A-Za-z0-9_-]{25,}', '<TOKEN_REDACTADO>')
}

function Get-LogTail([string]$Path, [int]$Lines = 15) {
    if (-not (Test-Path $Path)) { return @() }
    return @(Get-Content -Path $Path -Tail $Lines | ForEach-Object { Format-Redacted $_ })
}

# Estado persistido de los procesos gestionados: backend, bot y funnel.
function Read-State([string]$Name) {
    $path = Join-Path $script:StateDir "$Name.json"
    if (-not (Test-Path $path)) { return $null }
    return Get-Content -Path $path -Raw | ConvertFrom-Json
}

function Write-State([string]$Name, [hashtable]$Data) {
    Initialize-LocalDirs
    $path = Join-Path $script:StateDir "$Name.json"
    ($Data | ConvertTo-Json) | Set-Content -Path $path -Encoding UTF8
}

function Remove-State([string]$Name) {
    $path = Join-Path $script:StateDir "$Name.json"
    if (Test-Path $path) { Remove-Item -Path $path }
}

function Get-ProcessInfo([int]$ProcessId) {
    return Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
}

# Un proceso es nuestro solo si el PID, la fecha de creacion y la linea de comandos coinciden con el estado.
function Test-OwnedProcess($State, [string]$Marker) {
    if ($null -eq $State) { return $false }
    $info = Get-ProcessInfo -ProcessId ([int]$State.Pid)
    if ($null -eq $info) { return $false }
    $created = ([datetime]$info.CreationDate).ToString('o')
    return ($created -eq [string]$State.Created) -and ([string]$info.CommandLine -like "*$Marker*")
}

function Get-ProcessTreeIds([int]$RootId) {
    $ids = New-Object System.Collections.Generic.List[int]
    $queue = New-Object System.Collections.Generic.Queue[int]
    $queue.Enqueue($RootId)
    while ($queue.Count -gt 0) {
        $current = $queue.Dequeue()
        $ids.Add($current)
        $children = Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId = $current" -ErrorAction SilentlyContinue
        foreach ($child in $children) { $queue.Enqueue([int]$child.ProcessId) }
    }
    return $ids.ToArray()
}

# El venv de Windows lanza el interprete base como proceso hijo: se detiene todo el arbol, hijos primero.
function Stop-ProcessTree([int]$RootId) {
    $ids = @(Get-ProcessTreeIds -RootId $RootId)
    [array]::Reverse($ids)
    foreach ($id in $ids) {
        if ($id -eq $PID) { continue }
        Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    }
}

function Start-ManagedProcess {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$Marker
    )
    Initialize-LocalDirs
    $outLog = Join-Path $script:LogDir "$Name.out.log"
    $errLog = Join-Path $script:LogDir "$Name.err.log"
    $proc = Start-Process -FilePath $script:VenvPython -ArgumentList $Arguments -WorkingDirectory $script:BackendDir `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    $info = $null
    for ($i = 0; $i -lt 10 -and $null -eq $info; $i++) {
        Start-Sleep -Milliseconds 200
        $info = Get-ProcessInfo -ProcessId $proc.Id
    }
    if ($null -eq $info) { throw "No se pudo registrar el proceso '$Name'." }
    Write-State $Name @{
        Pid       = $proc.Id
        Created   = ([datetime]$info.CreationDate).ToString('o')
        Marker    = $Marker
        StartedAt = (Get-Date).ToString('o')
    }
    return $proc.Id
}

function Get-PortOwnerIds([int]$Port) {
    $connections = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    return @($connections | Select-Object -ExpandProperty OwningProcess -Unique)
}

function Get-ApiHealth {
    try { return Invoke-RestMethod -Uri $script:HealthUrl -TimeoutSec 3 }
    catch { return $null }
}

# Devuelve el valor de una clave de .env solo para comprobaciones internas. Nunca se imprime.
# $null si la clave no existe; cadena vacia si existe sin valor.
function Get-EnvValue([string]$Key) {
    if (-not (Test-Path $script:EnvFile)) { return $null }
    $pattern = '^\s*' + [regex]::Escape($Key) + '\s*=\s*(.*?)\s*$'
    foreach ($line in Get-Content -Path $script:EnvFile) {
        if ($line -match $pattern) { return $Matches[1].Trim('"', "'") }
    }
    return $null
}

function Test-DockerReady {
    if ($null -eq (Get-Command docker -ErrorAction SilentlyContinue)) { return $false }
    try {
        $result = Invoke-Tool -FilePath 'docker' -Arguments @('info', '--format', '{{.ServerVersion}}')
        return ($result.ExitCode -eq 0)
    }
    catch { return $false }
}

# Abre Docker Desktop si el motor no responde y espera a que este listo. No cierra ni modifica contenedores.
function Start-DockerEngine {
    if (Test-DockerReady) { return }
    if ($null -eq (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'No se encuentra el comando docker. Instala Docker Desktop.'
    }
    if (-not (Test-Path $script:DockerDesktopExe)) {
        throw "Docker Desktop no esta instalado en '$script:DockerDesktopExe'. Instalalo o arranca el motor a mano."
    }
    Write-Info 'Docker Desktop esta cerrado; lo abro...'
    if ($null -eq (Get-Process -Name 'Docker Desktop' -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath $script:DockerDesktopExe | Out-Null
    }
    $deadline = (Get-Date).AddSeconds($script:DockerStartTimeoutSec)
    while ((Get-Date) -lt $deadline) {
        if (Test-DockerReady) { return }
        Start-Sleep -Seconds 3
    }
    throw "El motor Docker no respondio tras $script:DockerStartTimeoutSec s. Revisa Docker Desktop (puede pedir aceptar terminos o reiniciar)."
}

# Copia de seguridad completa (esquema y datos) dentro de .local\backups. Nunca borra nada.
function Backup-Database([string]$Label) {
    Initialize-LocalDirs
    $inside = '/tmp/reservabelleza-backup.sql'
    $dump = Invoke-Tool -FilePath 'docker' -Arguments @('exec', $script:DbContainer, 'sh', '-c', "pg_dump -U `$POSTGRES_USER -d `$POSTGRES_DB -f $inside")
    if ($dump.ExitCode -ne 0) { throw "pg_dump fallo (codigo $($dump.ExitCode))." }
    $target = Join-Path $script:BackupDir "$Label-$(Get-Date -Format 'yyyyMMdd-HHmmss').sql"
    $copy = Invoke-Tool -FilePath 'docker' -Arguments @('cp', "$($script:DbContainer):$inside", $target)
    Invoke-Tool -FilePath 'docker' -Arguments @('exec', $script:DbContainer, 'rm', '-f', $inside) | Out-Null
    if ($copy.ExitCode -ne 0 -or -not (Test-Path $target) -or (Get-Item $target).Length -eq 0) {
        throw 'No se pudo copiar la copia de seguridad fuera del contenedor.'
    }
    return $target
}

# Comprueba que la raiz sirve la Mini App (HTML) y no solo JSON de API.
function Test-MiniAppUrl([string]$BaseUrl) {
    try {
        $response = Invoke-WebRequest -Uri "$BaseUrl/" -Headers @{ Accept = 'text/html' } -UseBasicParsing -TimeoutSec 15
        return ($response.StatusCode -eq 200 -and [string]$response.Headers['Content-Type'] -match 'text/html')
    }
    catch { return $false }
}

function Test-PublicHealth([string]$BaseUrl) {
    try {
        $health = Invoke-RestMethod -Uri "$BaseUrl/health" -TimeoutSec 15
        return ($health.status -eq 'ok')
    }
    catch { return $false }
}

function Get-DbContainerHealth {
    $result = Invoke-Tool -FilePath 'docker' -Arguments @('inspect', '-f', '{{.State.Health.Status}}', $script:DbContainer)
    if ($result.ExitCode -ne 0) { return 'missing' }
    return ($result.Output -join '').Trim()
}

function Get-RevisionToken($Lines) {
    foreach ($line in $Lines) {
        if ($line -match '^(\S+)(\s+\(head\))?\s*$') { return $Matches[1] }
    }
    return $null
}

function Get-AlembicRevisions {
    $current = Invoke-Tool -FilePath $script:VenvPython -Arguments @('-m', 'alembic', '-c', 'alembic.ini', 'current') -WorkingDirectory $script:BackendDir
    $heads = Invoke-Tool -FilePath $script:VenvPython -Arguments @('-m', 'alembic', '-c', 'alembic.ini', 'heads') -WorkingDirectory $script:BackendDir
    return [pscustomobject]@{
        Ok      = ($current.ExitCode -eq 0 -and $heads.ExitCode -eq 0)
        Current = Get-RevisionToken $current.Output
        Head    = Get-RevisionToken $heads.Output
    }
}

function Get-TailscaleState {
    if (-not (Test-Path $script:TailscaleExe)) { return $null }
    $result = Invoke-Tool -FilePath $script:TailscaleExe -Arguments @('status', '--json')
    if ($result.ExitCode -ne 0) { return $null }
    try { $json = ($result.Output -join "`n") | ConvertFrom-Json }
    catch { return $null }
    return [pscustomobject]@{
        BackendState = [string]$json.BackendState
        DnsName      = ([string]$json.Self.DNSName).TrimEnd('.')
    }
}

# Funnel sin configuracion devuelve {}. Serves8000 indica que ya apunta al puerto de la API.
function Get-FunnelConfig {
    $result = Invoke-Tool -FilePath $script:TailscaleExe -Arguments @('funnel', 'status', '--json')
    $text = ($result.Output -join "`n").Trim()
    if ($result.ExitCode -ne 0) {
        return [pscustomobject]@{ Ok = $false; Empty = $false; Serves8000 = $false; Text = $text }
    }
    $empty = ($text -eq '' -or $text -eq '{}' -or $text -eq 'null')
    return [pscustomobject]@{
        Ok         = $true
        Empty      = $empty
        Serves8000 = (-not $empty) -and ($text -match '(127\.0\.0\.1|localhost):8000\b')
        Text       = $text
    }
}

# Claves de .env sin valor o con el valor de ejemplo. Devuelve solo nombres, nunca valores.
function Get-MissingEnvKeys([string[]]$Keys) {
    $missing = @()
    foreach ($key in $Keys) {
        $value = Get-EnvValue $key
        if ([string]::IsNullOrWhiteSpace($value) -or ($value -cmatch $script:PlaceholderPattern)) { $missing += $key }
    }
    return $missing
}

# Huella de los ficheros de entrada. Si cambia, hay que volver a instalar dependencias.
function Get-InputHash([string[]]$Paths) {
    return (($Paths | ForEach-Object { (Get-FileHash -Algorithm SHA256 -Path $_).Hash }) -join ';')
}

function Test-MarkerStale([string]$Name, [string[]]$Paths) {
    $marker = Join-Path $script:StateDir "$Name.sha"
    if (-not (Test-Path $marker)) { return $true }
    return ((Get-Content -Path $marker -Raw).Trim() -ne (Get-InputHash $Paths))
}

function Write-Marker([string]$Name, [string[]]$Paths) {
    Initialize-LocalDirs
    Set-Content -Path (Join-Path $script:StateDir "$Name.sha") -Value (Get-InputHash $Paths) -Encoding ASCII
}

# Procesos python con el marcador que no son los gestionados por estos scripts (p. ej. un bot lanzado a mano).
function Get-ForeignProcessIds([string]$Marker, $State) {
    $own = @()
    if (Test-OwnedProcess -State $State -Marker $Marker) { $own = @(Get-ProcessTreeIds -RootId ([int]$State.Pid)) }
    $found = Get-CimInstance -ClassName Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { [string]$_.CommandLine -like "*$Marker*" } |
        ForEach-Object { [int]$_.ProcessId }
    return @($found | Where-Object { $own -notcontains $_ })
}

function Write-StatusTable($Status) {
    Write-Host ''
    Write-Host ('{0,-18} {1}' -f 'Componente', 'Estado')
    Write-Host ('{0,-18} {1}' -f '------------------', '----------------------------------------')
    foreach ($key in $Status.Keys) {
        $value = [string]$Status[$key]
        $color = switch -Regex ($value) {
            '^OK'           { 'Green' }
            '^(ERROR|DOWN)' { 'Red' }
            default         { 'Yellow' }
        }
        Write-Host ('{0,-18} ' -f $key) -NoNewline
        Write-Host $value -ForegroundColor $color
    }
}

# Estado real de cada componente. Solo lectura: no arranca, para ni modifica nada.
# Cada valor empieza por OK, WARN, DOWN, ERROR, STOPPED, NOT CONFIGURED o DISABLED.
function Get-ProjectStatus {
    $status = [ordered]@{}
    if (-not (Test-DockerReady)) {
        $status['Docker'] = 'DOWN motor no responde'
        return $status
    }
    $status['Docker'] = 'OK motor activo'

    $dbHealth = Get-DbContainerHealth
    $status['PostgreSQL'] = if ($dbHealth -eq 'healthy') { 'OK contenedor sano' } else { "ERROR estado: $dbHealth" }
    if ($dbHealth -eq 'healthy' -and (Test-Path $script:VenvPython)) {
        $rev = Get-AlembicRevisions
        $status['Migraciones'] = if (-not $rev.Ok) { 'ERROR no se pudo consultar Alembic' }
            elseif ($rev.Current -eq $rev.Head) { "OK revision $($rev.Current)" }
            else { "ERROR base en $($rev.Current), codigo en $($rev.Head)" }
    }

    $apiHealth = Get-ApiHealth
    $backendOwned = Test-OwnedProcess -State (Read-State 'backend') -Marker 'app.main:app'
    if ($null -ne $apiHealth -and $apiHealth.status -eq 'ok' -and $apiHealth.database -eq 'up') {
        $status['Backend /health'] = if ($backendOwned) { 'OK database=up' } else { 'WARN database=up (proceso no gestionado)' }
    }
    else { $status['Backend /health'] = 'DOWN no responde' }

    $status['Mini App local'] = if (Test-MiniAppUrl "http://127.0.0.1:$script:ApiPort") { 'OK HTML servido' } else { 'DOWN no sirve HTML' }

    $botState = Read-State 'bot'
    $foreignBots = @(Get-ForeignProcessIds -Marker 'app.bot' -State $botState)
    if ($foreignBots.Count -gt 0) { $status['Bot Telegram'] = "WARN instancia no gestionada (PID $($foreignBots -join ', '))" }
    elseif (Test-OwnedProcess -State $botState -Marker 'app.bot') {
        $log = Get-Content -Path (Join-Path $script:LogDir 'bot.err.log') -Raw -ErrorAction SilentlyContinue
        $status['Bot Telegram'] = if ($log -match 'Bot iniciado como') { "OK PID $($botState.Pid), una instancia" } else { 'WARN proceso vivo sin confirmacion en el log' }
    }
    else { $status['Bot Telegram'] = 'STOPPED no iniciado por los scripts' }

    $tailscale = Get-TailscaleState
    if ($null -eq $tailscale) { $status['Funnel HTTPS'] = 'NOT CONFIGURED Tailscale no disponible' }
    else {
        $funnel = Get-FunnelConfig
        if (-not ($funnel.Ok -and $funnel.Serves8000)) { $status['Funnel HTTPS'] = 'DISABLED no apunta al puerto 8000 (usa -WithTunnel)' }
        elseif ($tailscale.BackendState -ne 'Running') { $status['Funnel HTTPS'] = "WARN Tailscale $($tailscale.BackendState)" }
        else {
            $publicUrl = "https://$($tailscale.DnsName)"
            $status['Funnel HTTPS'] = "OK $publicUrl"
            $status['Health HTTPS'] = if (Test-PublicHealth $publicUrl) { 'OK status=ok' } else { 'DOWN no responde' }
            $status['Mini App HTTPS'] = if (Test-MiniAppUrl $publicUrl) { 'OK HTML servido' } else { 'DOWN no sirve HTML' }
        }
    }
    return $status
}
