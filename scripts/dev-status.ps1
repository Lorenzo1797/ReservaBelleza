# Informe de solo lectura del estado local. No modifica procesos, base de datos ni configuracion.
# Uso: .\scripts\dev-status.ps1
. (Join-Path $PSScriptRoot 'dev-common.ps1')

Write-Step 'Estado de ReservaBelleza (solo lectura)'
Write-StatusTable (Get-ProjectStatus)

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
