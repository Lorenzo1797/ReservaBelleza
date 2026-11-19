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
$script:LocalDir     = Join-Path $script:RepoRoot '.local'
$script:StateDir     = Join-Path $script:LocalDir 'state'
$script:LogDir       = Join-Path $script:LocalDir 'logs'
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
    foreach ($dir in @($script:LocalDir, $script:StateDir, $script:LogDir)) {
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
    $result = Invoke-Tool -FilePath 'docker' -Arguments @('info', '--format', '{{.ServerVersion}}')
    return ($result.ExitCode -eq 0)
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
