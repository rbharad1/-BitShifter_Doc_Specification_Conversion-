[CmdletBinding()]
param(
    [switch]$Hybrid,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 8501,
    [string]$BackendHost = '127.0.0.1',
    [string]$ProxyUrl = ''
)

$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptDir

$python = Join-Path $scriptDir '.venv\Scripts\python.exe'
$apiUrl = "http://${BackendHost}:${BackendPort}"
$backendProcess = $null
$frontendProcess = $null
$originalBackendEnv = @{}
$originalSessionEnv = @{}
$copilotCliRoot = Join-Path $env:APPDATA 'Code\User\globalStorage\github.copilot-chat\copilotCli'
$copilotBatch = Join-Path $copilotCliRoot 'copilot.bat'

if (-not (Test-Path $python)) {
    Write-Error "Missing virtual environment Python at $python"
}

function Stop-ListenerOnPort {
    param(
        [int]$Port,
        [string]$Label
    )

    for ($attempt = 0; $attempt -lt 8; $attempt++) {
        $connections = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
        if (-not $connections) {
            return
        }

        $processIds = $connections | Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($processId in $processIds) {
            if (-not $processId) {
                continue
            }
            Write-Host "Stopping existing $Label process on port ${Port} (PID: $processId)"
            & taskkill /PID $processId /T /F | Out-Null
        }

        Start-Sleep -Seconds 1
    }

    $remaining = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    if ($remaining) {
        $remainingPids = ($remaining | Select-Object -ExpandProperty OwningProcess -Unique) -join ', '
        throw "Port $Port is still in use after attempting to stop the existing $Label process tree. Remaining PID(s): $remainingPids"
    }
}

$backendEnv = @{}
if ($Hybrid) {
    $backendEnv['HSIE_RUNTIME_MODE'] = 'hybrid'
    $backendEnv['HSIE_LLM_PROVIDER_ENABLED'] = 'true'
    $backendEnv['HSIE_LLM_STUB_MODE'] = 'false'
    $backendEnv['HSIE_FORCE_DETERMINISTIC'] = 'false'
    $backendEnv['HSIE_LLM_MODEL'] = 'auto'
    $backendEnv['HSIE_LLM_TIMEOUT_SECONDS'] = '45'
    $backendEnv['HSIE_LLM_MAX_RETRIES'] = '0'
    if (Test-Path $copilotBatch) {
        $backendEnv['HSIE_COPILOT_CLI_COMMAND'] = $copilotBatch
    }

    $resolvedProxy = $ProxyUrl
    if (-not $resolvedProxy) {
        $resolvedProxy = [Environment]::GetEnvironmentVariable('HTTPS_PROXY', 'Process')
    }
    if (-not $resolvedProxy) {
        $resolvedProxy = [Environment]::GetEnvironmentVariable('HTTP_PROXY', 'Process')
    }
    if (-not $resolvedProxy) {
        # Default to the known corporate proxy so hybrid Copilot auth works even
        # when -ProxyUrl is omitted. Override with -ProxyUrl or HTTPS_PROXY.
        $resolvedProxy = $env:HSIE_DEFAULT_PROXY
        if (-not $resolvedProxy) {
            $resolvedProxy = 'http://proxy-dmz.intel.com:912'
        }
        Write-Host "No proxy specified; defaulting hybrid proxy to $resolvedProxy (override with -ProxyUrl)."
    }
    if ($resolvedProxy) {
        $backendEnv['HTTP_PROXY'] = $resolvedProxy
        $backendEnv['HTTPS_PROXY'] = $resolvedProxy
        Write-Host "Hybrid backend will use proxy: $resolvedProxy"
    }
    else {
        Write-Warning "Hybrid mode enabled but no proxy resolved; Copilot CLI auth may fail (copilot_cli_auth_validation_failed)."
    }
}

try {
    foreach ($pair in @(
        @{ Key = 'NO_PROXY'; Value = '127.0.0.1,localhost' },
        @{ Key = 'no_proxy'; Value = '127.0.0.1,localhost' }
    )) {
        $key = [string]$pair.Key
        $originalSessionEnv[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, [string]$pair.Value, 'Process')
    }

    Stop-ListenerOnPort -Port $BackendPort -Label 'backend'
    Stop-ListenerOnPort -Port $FrontendPort -Label 'frontend'

    Write-Host "Starting backend on ${BackendHost}:${BackendPort}"
    if ($Hybrid) {
        Write-Host 'Hybrid mode enabled for backend launch.'
    }
    foreach ($key in $backendEnv.Keys) {
        $originalBackendEnv[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, $backendEnv[$key], 'Process')
    }
    $backendProcess = Start-Process -FilePath $python -ArgumentList @(
        '-m', 'uvicorn', 'app.main:app', '--app-dir', 'backend', '--host', $BackendHost, '--port', "$BackendPort"
    ) -PassThru -WorkingDirectory $scriptDir
    foreach ($key in $backendEnv.Keys) {
        [Environment]::SetEnvironmentVariable($key, $originalBackendEnv[$key], 'Process')
    }

    Write-Host 'Waiting for backend health endpoint...'
    $healthy = $false
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $response = Invoke-WebRequest -Uri "$apiUrl/health" -UseBasicParsing -TimeoutSec 1
            if ($response.StatusCode -eq 200) {
                $healthy = $true
                break
            }
        }
        catch {
        }
        Start-Sleep -Seconds 1
    }

    if (-not $healthy) {
        throw 'Backend health check did not become ready within 30 seconds.'
    }

    Write-Host "Starting frontend against $apiUrl"
    $frontendProcess = Start-Process -FilePath $python -ArgumentList @(
        'frontend\run_frontend.py', '--api-url', $apiUrl, '--port', "$FrontendPort"
    ) -PassThru -WorkingDirectory $scriptDir

    Write-Host "Backend PID: $($backendProcess.Id)"
    Write-Host "Frontend PID: $($frontendProcess.Id)"
    Write-Host 'Press Ctrl+C to stop both services.'

    Wait-Process -Id $frontendProcess.Id
}
finally {
    foreach ($key in $originalSessionEnv.Keys) {
        [Environment]::SetEnvironmentVariable($key, $originalSessionEnv[$key], 'Process')
    }
    foreach ($key in $backendEnv.Keys) {
        [Environment]::SetEnvironmentVariable($key, $originalBackendEnv[$key], 'Process')
    }
    if ($frontendProcess -and -not $frontendProcess.HasExited) {
        Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($backendProcess -and -not $backendProcess.HasExited) {
        Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    }
}
