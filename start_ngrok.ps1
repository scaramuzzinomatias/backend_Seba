# Script para iniciar ngrok y obtener la URL pública
Write-Host "Iniciando ngrok..." -ForegroundColor Yellow

# Iniciar ngrok en background
$ngrokJob = Start-Job -ScriptBlock {
    Set-Location $using:PWD
    & ".\ngrok3\ngrok.exe" http 5000
}

# Esperar a que ngrok inicie
Start-Sleep -Seconds 5

# Obtener URL pública
try {
    $response = Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -ErrorAction Stop
    $httpsUrl = $response.tunnels | Where-Object { $_.proto -eq "https" } | Select-Object -First 1 -ExpandProperty public_url
    
    if ($httpsUrl) {
        Write-Host "`nNgrok iniciado correctamente!" -ForegroundColor Green
        Write-Host "URL pública: $httpsUrl" -ForegroundColor Cyan
        Write-Host "`nActualizando local_credentials.json..." -ForegroundColor Yellow
        
        # Leer credenciales actuales
        $credentials = Get-Content "local_credentials.json" -Raw | ConvertFrom-Json
        
        # Añadir URL de webhook
        $credentials | Add-Member -MemberType NoteProperty -Name "MP_NOTIFICATION_URL" -Value "$httpsUrl/webhook" -Force
        
        # Guardar credenciales actualizadas
        $credentials | ConvertTo-Json -Depth 10 | Set-Content "local_credentials.json"
        
        Write-Host "✓ local_credentials.json actualizado con MP_NOTIFICATION_URL" -ForegroundColor Green
        Write-Host "`nURL del webhook: $httpsUrl/webhook" -ForegroundColor Cyan
        
        # Mostrar instrucciones
        Write-Host "`n========================================" -ForegroundColor Magenta
        Write-Host "Ngrok está corriendo en background" -ForegroundColor Magenta
        Write-Host "========================================" -ForegroundColor Magenta
        Write-Host "Para iniciar la app Flask, ejecuta:" -ForegroundColor White
        Write-Host '  & ".\.venv\Scripts\python.exe" app.py' -ForegroundColor Cyan
        Write-Host "`nPara detener ngrok:" -ForegroundColor White
        Write-Host "  Get-Job | Stop-Job; Get-Job | Remove-Job" -ForegroundColor Cyan
    } else {
        Write-Host "Error: No se pudo obtener URL de ngrok" -ForegroundColor Red
        Get-Job | Stop-Job
        Get-Job | Remove-Job
    }
} catch {
    Write-Host "Error al conectar con ngrok API: $_" -ForegroundColor Red
    Get-Job | Stop-Job
    Get-Job | Remove-Job
}
