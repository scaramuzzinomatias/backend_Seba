# Quick check - Verifica que todo esté listo
Write-Host "`n🔍 VERIFICACIÓN RÁPIDA DEL SISTEMA" -ForegroundColor Cyan
Write-Host ("=" * 70) -ForegroundColor Gray

$allGood = $true

# 1. Verificar Python y venv
Write-Host "`n[1/7] Python y entorno virtual..." -NoNewline
if (Test-Path ".\.venv\Scripts\python.exe") {
    Write-Host " ✅" -ForegroundColor Green
} else {
    Write-Host " ❌" -ForegroundColor Red
    Write-Host "      Crea el entorno virtual primero" -ForegroundColor Yellow
    $allGood = $false
}

# 2. Verificar credenciales
Write-Host "[2/7] Credenciales (local_credentials.json)..." -NoNewline
if (Test-Path "local_credentials.json") {
    $creds = Get-Content "local_credentials.json" | ConvertFrom-Json
    if ($creds.MP_ACCESS_TOKEN -and $creds.MP_NOTIFICATION_URL) {
        Write-Host " ✅" -ForegroundColor Green
    } else {
        Write-Host " ⚠️  Incompletas" -ForegroundColor Yellow
        $allGood = $false
    }
} else {
    Write-Host " ❌" -ForegroundColor Red
    $allGood = $false
}

# 3. Verificar ngrok
Write-Host "[3/7] ngrok v3..." -NoNewline
if (Test-Path ".\ngrok3\ngrok.exe") {
    Write-Host " ✅" -ForegroundColor Green
} else {
    Write-Host " ❌" -ForegroundColor Red
    $allGood = $false
}

# 4. Verificar scripts
Write-Host "[4/7] Scripts de gestión..." -NoNewline
$scripts = @("manage_webhooks.ps1", "start_ngrok.ps1", "start_flask.ps1")
$scriptsOk = $true
foreach ($script in $scripts) {
    if (-not (Test-Path $script)) {
        $scriptsOk = $false
        break
    }
}
if ($scriptsOk) {
    Write-Host " ✅" -ForegroundColor Green
} else {
    Write-Host " ❌" -ForegroundColor Red
    $allGood = $false
}

# 5. Verificar scripts de test
Write-Host "[5/7] Scripts de prueba..." -NoNewline
$tests = @("test_webhook.py", "test_e2e.py")
$testsOk = $true
foreach ($test in $tests) {
    if (-not (Test-Path $test)) {
        $testsOk = $false
        break
    }
}
if ($testsOk) {
    Write-Host " ✅" -ForegroundColor Green
} else {
    Write-Host " ❌" -ForegroundColor Red
    $allGood = $false
}

# 6. Verificar documentación
Write-Host "[6/7] Documentación..." -NoNewline
if ((Test-Path "WEBHOOK_SETUP.md") -and (Test-Path "SETUP_COMPLETO.md")) {
    Write-Host " ✅" -ForegroundColor Green
} else {
    Write-Host " ⚠️  " -ForegroundColor Yellow
}

# 7. Verificar dependencias
Write-Host "[7/7] Dependencias Python..." -NoNewline
try {
    $output = & ".\.venv\Scripts\python.exe" -c "import flask, flask_socketio, requests; print('OK')" 2>&1
    if ($output -match "OK") {
        Write-Host " ✅" -ForegroundColor Green
    } else {
        Write-Host " ❌" -ForegroundColor Red
        Write-Host "      Ejecuta: & '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt" -ForegroundColor Yellow
        $allGood = $false
    }
} catch {
    Write-Host " ❌" -ForegroundColor Red
    $allGood = $false
}

# Resumen
Write-Host "`n" + ("=" * 70) -ForegroundColor Gray
if ($allGood) {
    Write-Host "✅ TODO LISTO - Sistema configurado correctamente" -ForegroundColor Green
    Write-Host "`n💡 Próximo paso:" -ForegroundColor Cyan
    Write-Host "   .\manage_webhooks.ps1 -StartAll" -ForegroundColor White
} else {
    Write-Host "⚠️  CONFIGURACIÓN INCOMPLETA" -ForegroundColor Yellow
    Write-Host "`nRevisa los items marcados con ❌ arriba" -ForegroundColor Yellow
}
Write-Host ("=" * 70) -ForegroundColor Gray
Write-Host ""
