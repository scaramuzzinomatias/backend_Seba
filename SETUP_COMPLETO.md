# ✅ SISTEMA DE WEBHOOKS CONFIGURADO

## 📋 Resumen de lo Realizado

### 1. Configuración Completada

✅ **ngrok v3 instalado** en `ngrok3/`
✅ **URL pública generada**: `https://bardic-arnette-procellous.ngrok-free.dev`
✅ **Credenciales actualizadas** en `local_credentials.json`:
   - MP_ACCESS_TOKEN
   - MP_COLLECTOR_ID  
   - MP_EXTERNAL_STORE_ID
   - MP_EXTERNAL_POS_ID
   - MP_POS_ID
   - MP_NOTIFICATION_URL (webhook URL pública)

✅ **Código actualizado** en `app.py`:
   - Verificación HMAC mejorada
   - URL de webhook configurable desde credenciales
   - Procesamiento robusto de eventos de pago

### 2. Scripts Creados

- `start_ngrok.ps1` - Inicia ngrok y actualiza credenciales automáticamente
- `start_flask.ps1` - Inicia la aplicación Flask
- `manage_webhooks.ps1` - Script maestro para gestionar todo
- `test_webhook.py` - Pruebas manuales de webhooks
- `test_e2e.py` - Pruebas end-to-end automáticas
- `WEBHOOK_SETUP.md` - Documentación completa

### 3. Documentación

- README.md actualizado con inicio rápido
- WEBHOOK_SETUP.md con guía completa de webhooks
- Ejemplos de uso y troubleshooting

## 🚀 Cómo Usar

### Opción Rápida (Todo en Uno)

```powershell
.\manage_webhooks.ps1 -StartAll
```

Esto inicia:
1. ngrok (expone puerto 5000 públicamente)
2. Flask (servidor en http://127.0.0.1:5000)

### Ver Estado

```powershell
.\manage_webhooks.ps1 -Status
```

Muestra:
- ✅/❌ Estado de ngrok
- ✅/❌ Estado de Flask
- 🌐 URLs públicas
- ⚙️ Estado de credenciales

### Ejecutar Pruebas

```powershell
# Prueba completa end-to-end
.\manage_webhooks.ps1 -Test

# O manualmente
& ".\.venv\Scripts\python.exe" test_e2e.py
```

### Detener Todo

```powershell
.\manage_webhooks.ps1 -StopAll
```

## 📡 URLs Importantes

- **Local**: http://127.0.0.1:5000
- **Público**: https://bardic-arnette-procellous.ngrok-free.dev
- **Webhook**: https://bardic-arnette-procellous.ngrok-free.dev/webhook
- **Dashboard ngrok**: http://127.0.0.1:4040

## 🔧 Configurar Webhook en Mercado Pago

1. Ve a: https://www.mercadopago.com.ar/developers/panel/app
2. Selecciona tu aplicación
3. Ve a "Webhooks"
4. Añade esta URL: `https://bardic-arnette-procellous.ngrok-free.dev/webhook`
5. Selecciona eventos: "Pagos"
6. Guarda

**Nota**: La URL de ngrok cambia cada vez que lo reinicias (versión gratuita).
Si reinicias ngrok, ejecuta `.\start_ngrok.ps1` para actualizar la URL automáticamente.

## 🧪 Flujo de Prueba Típico

```powershell
# 1. Iniciar sistema
.\manage_webhooks.ps1 -StartAll

# 2. Crear orden (desde otro terminal)
& ".\.venv\Scripts\python.exe" -c "
import requests
r = requests.post('http://127.0.0.1:5000/orden', 
    json={'monto': 100, 'mode': 'dynamic'})
print(r.json())
"

# 3. Simular webhook (para testing local)
& ".\.venv\Scripts\python.exe" test_webhook.py

# 4. O usar la prueba automática
.\manage_webhooks.ps1 -Test
```

## 📊 Endpoints Disponibles

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/` | GET | Página principal |
| `/health` | GET | Health check |
| `/orden` | POST | Crear orden QR |
| `/webhook` | POST | **Recibir webhooks de MP** |
| `/orders/<id>` | GET | Consultar orden |
| `/orden_pagada/<id>` | GET | Estado: "paid" o "pending" |

## 🔒 Seguridad (Opcional)

Para añadir verificación HMAC:

1. Genera un secreto en Mercado Pago → Webhooks → Secret
2. Añádelo a `local_credentials.json`:
   ```json
   {
     "MP_WEBHOOK_SECRET": "tu_secreto_aqui"
   }
   ```
3. Reinicia Flask

El código automáticamente verificará la firma de todos los webhooks entrantes.

## ⚠️ Importante

- **ngrok URL cambia**: En la versión gratuita, la URL cambia cada reinicio
- **Actualizar MP**: Debes actualizar la URL del webhook en Mercado Pago cada vez
- **Producción**: Para producción, usa un dominio fijo y certificado SSL propio

## 🆘 Problemas Comunes

### ngrok no inicia
```powershell
# Usa ngrok v3
.\ngrok3\ngrok.exe http 5000
```

### Flask no responde
```powershell
# Verifica que esté corriendo
Invoke-RestMethod http://127.0.0.1:5000/health

# Revisa logs
Get-Job -Name FlaskServer | Receive-Job
```

### Webhook no llega
1. Verifica que ngrok esté corriendo: http://127.0.0.1:4040
2. Verifica URL en Mercado Pago
3. Revisa logs de Flask

## 📞 Próximos Pasos

1. **Testing Local**: Usa `test_e2e.py` para verificar el flujo completo
2. **Configurar en MP**: Añade la URL del webhook en el panel de desarrolladores
3. **Prueba Real**: Crea una orden y paga con la app de MP en modo prueba
4. **Monitoreo**: Revisa logs de Flask para ver webhooks entrantes

## 📝 Archivos Clave

- `app.py` - Servidor Flask principal
- `local_credentials.json` - Credenciales (⚠️ NO COMMITEAR)
- `manage_webhooks.ps1` - Gestor todo-en-uno
- `WEBHOOK_SETUP.md` - Documentación detallada

---

¡Sistema listo para usar! 🎉
