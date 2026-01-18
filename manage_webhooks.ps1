# Script maestro para gestionar todo el sistema de webhooks
param(
    [switch]$StartAll,
    [switch]$StopAll,
    [switch]$Test,
    [switch]$Status
)

$ErrorActionPreference = "Continue"

function Show-Banner {
    Write-Host ""
    Write-Host ("=" * 70) -ForegroundColor Cyan
    Write-Host "  GESTOR DE WEBHOOKS - MERCADO PAGO" -ForegroundColor Yellow
    Write-Host ("=" * 70) -ForegroundColor Cyan
    Write-Host ""
}

function Show-Help {
    Write-Host "Uso:" -ForegroundColor Yellow
    Write-Host "  .\manage_webhooks.ps1 -StartAll    # Inicia ngrok y Flask"
    Write-Host "  .\manage_webhooks.ps1 -StopAll     # Detiene todo"
    Write-Host "  .\manage_webhooks.ps1 -Test        # Ejecuta pruebas E2E"
    Write-Host "  .\manage_webhooks.ps1 -Status      # Muestra estado"
    Write-Host ""
}

function Test-NgrokRunning {
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2 -ErrorAction Stop
        return $true
    } catch {
        return $false
    }
}

function Test-FlaskRunning {
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:5000/health" -TimeoutSec 2 -ErrorAction Stop
        return $true
    } catch {
        return $false
    }
}

function Get-NgrokUrl {
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2
        $url = $response.tunnels | Where-Object { $_.proto -eq "https" } | Select-Object -First 1 -ExpandProperty public_url
        return $url
    } catch {
        return $null
    }
}

function Show-Status {
    Write-Host "`nEstado del sistema:" -ForegroundColor Yellow
    Write-Host ("-" * 70)
    
    # Ngrok
    $ngrokRunning = Test-NgrokRunning
    if ($ngrokRunning) {
        $ngrokUrl = Get-NgrokUrl
        Write-Host "  [OK] Ngrok: " -NoNewline -ForegroundColor Green
        Write-Host "Corriendo"
        Write-Host "     URL: $ngrokUrl" -ForegroundColor Cyan
    } else {
        Write-Host "  [X] Ngrok: " -NoNewline -ForegroundColor Red
        Write-Host "Detenido"
    }
    
    # Flask
    $flaskRunning = Test-FlaskRunning
    if ($flaskRunning) {
        Write-Host "  [OK] Flask: " -NoNewline -ForegroundColor Green
        Write-Host "Corriendo"
        Write-Host "     URL: http://127.0.0.1:5000" -ForegroundColor Cyan
    } else {
        Write-Host "  [X] Flask: " -NoNewline -ForegroundColor Red
        Write-Host "Detenido"
    }
    
    # Credenciales
    if (Test-Path "local_credentials.json") {
        Write-Host "  [OK] Credenciales: " -NoNewline -ForegroundColor Green
        Write-Host "Configuradas"
    } else {
        Write-Host "  [X] Credenciales: " -NoNewline -ForegroundColor Red
        Write-Host "No encontradas"
    }
    
    Write-Host ("-" * 70)
    Write-Host ""
}

function Start-AllServices {
    Write-Host "`nIniciando servicios..." -ForegroundColor Yellow
    
    # Verificar credenciales
    if (-not (Test-Path "local_credentials.json")) {
        Write-Host "[X] Error: local_credentials.json no encontrado" -ForegroundColor Red
        return
    }
    
    # Iniciar Ngrok
    Write-Host "`n[1/2] Iniciando ngrok..." -ForegroundColor Cyan
    if (Test-NgrokRunning) {
        Write-Host "  [!] Ngrok ya esta corriendo" -ForegroundColor Yellow
    } else {
        & ".\start_ngrok.ps1"
        Start-Sleep -Seconds 2
    }
    
    # Iniciar Flask
    Write-Host "`n[2/2] Iniciando Flask..." -ForegroundColor Cyan
    if (Test-FlaskRunning) {
        Write-Host "  [!] Flask ya esta corriendo" -ForegroundColor Yellow
    } else {
        Write-Host "  Iniciando Flask en background..." -ForegroundColor Gray
        Start-Job -Name "FlaskServer" -ScriptBlock {
            Set-Location $using:PWD
            & ".\.venv\Scripts\python.exe" app.py
        } | Out-Null
        
        # Esperar a que Flask inicie
        $timeout = 10
        $elapsed = 0
        while (-not (Test-FlaskRunning) -and $elapsed -lt $timeout) {
            Start-Sleep -Seconds 1
            $elapsed++
            Write-Host "." -NoNewline
        }
        Write-Host ""
        
        if (Test-FlaskRunning) {
            Write-Host "  [OK] Flask iniciado correctamente" -ForegroundColor Green
        } else {
            Write-Host "  [X] Flask no se inicio correctamente" -ForegroundColor Red
            Write-Host "     Verifica los logs con: Get-Job -Name FlaskServer | Receive-Job" -ForegroundColor Yellow
        }
    }
    
    Write-Host "`n" + ("=" * 70) -ForegroundColor Green
    Write-Host "  Sistema iniciado" -ForegroundColor Green
    Write-Host ("=" * 70) -ForegroundColor Green
    
    Show-Status
    
    Write-Host "`nProximos pasos:" -ForegroundColor Yellow
    Write-Host "  1. Ejecuta pruebas: .\manage_webhooks.ps1 -Test"
    Write-Host "  2. O abre el navegador en: http://127.0.0.1:5000"
    Write-Host ""
}

function Stop-AllServices {
    Write-Host "`nDeteniendo servicios..." -ForegroundColor Yellow
    
    # Detener Flask
    Write-Host "`n[1/2] Deteniendo Flask..." -ForegroundColor Cyan
    $flaskJob = Get-Job -Name "FlaskServer" -ErrorAction SilentlyContinue
    if ($flaskJob) {
        Stop-Job -Name "FlaskServer"
        Remove-Job -Name "FlaskServer"
        Write-Host "  [OK] Flask detenido" -ForegroundColor Green
    } else {
        Write-Host "  [!] Flask no estaba corriendo como Job" -ForegroundColor Yellow
    }
    
    # Detener Ngrok
    Write-Host "`n[2/2] Deteniendo ngrok..." -ForegroundColor Cyan
    $ngrokJobs = Get-Job | Where-Object { $_.Command -like "*ngrok*" }
    if ($ngrokJobs) {
        $ngrokJobs | Stop-Job
        $ngrokJobs | Remove-Job
        Write-Host "  [OK] Ngrok detenido" -ForegroundColor Green
    } else {
        Write-Host "  [!] Ngrok no estaba corriendo como Job" -ForegroundColor Yellow
    }
    
    Write-Host "`n[OK] Servicios detenidos" -ForegroundColor Green
    Write-Host ""
}

function Run-Tests {
    Write-Host "`nEjecutando pruebas end-to-end..." -ForegroundColor Yellow
    Write-Host ""
    
    # Verificar que todo este corriendo
    if (-not (Test-FlaskRunning)) {
        Write-Host "[X] Flask no esta corriendo" -ForegroundColor Red
        Write-Host "   Ejecuta: .\manage_webhooks.ps1 -StartAll" -ForegroundColor Yellow
        return
    }
    
    # Ejecutar tests
    & ".\.venv\Scripts\python.exe" test_e2e.py
}

# Main
Show-Banner

if ($StartAll) {
    Start-AllServices
}
elseif ($StopAll) {
    Stop-AllServices
}
elseif ($Test) {
    Run-Tests
}
elseif ($Status) {
    Show-Status
}
else {
    Show-Help
    Show-Status
}
