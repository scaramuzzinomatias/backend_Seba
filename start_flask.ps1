# Script para iniciar la aplicación Flask
Write-Host "Iniciando aplicación Flask..." -ForegroundColor Yellow

# Verificar que las credenciales están configuradas
if (Test-Path "local_credentials.json") {
    Write-Host "✓ Credenciales encontradas" -ForegroundColor Green
} else {
    Write-Host "✗ Archivo local_credentials.json no encontrado" -ForegroundColor Red
    exit 1
}

# Iniciar Flask
Write-Host "`nIniciando servidor Flask en http://127.0.0.1:5000" -ForegroundColor Cyan
Write-Host "Presiona Ctrl+C para detener el servidor" -ForegroundColor Yellow
Write-Host "`n" + ("=" * 60) + "`n" -ForegroundColor Magenta

& ".\.venv\Scripts\python.exe" app.py
