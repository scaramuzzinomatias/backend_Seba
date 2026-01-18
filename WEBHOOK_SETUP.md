# Gestión de Webhooks - Mercado Pago

Sistema Flask para gestionar webhooks de Mercado Pago con soporte para verificación HMAC y notificaciones en tiempo real vía Socket.IO.

## 📋 Requisitos

- Python 3.8+
- ngrok (versión 3.x o superior)
- Credenciales de Mercado Pago (modo prueba o producción)

## 🚀 Configuración Rápida

### 1. Instalar dependencias

```powershell
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
```

### 2. Configurar credenciales

Edita `local_credentials.json` con tus credenciales:

```json
{
  "MP_ACCESS_TOKEN": "APP_USR-...",
  "MP_COLLECTOR_ID": "48969913",
  "MP_EXTERNAL_STORE_ID": "esp32_store",
  "MP_EXTERNAL_POS_ID": "esp32pos01",
  "MP_POS_ID": "119197859",
  "MP_NOTIFICATION_URL": "https://tu-url.ngrok-free.dev/webhook",
  "MP_WEBHOOK_SECRET": "tu_secreto_opcional"
}
```

**Nota:** `MP_WEBHOOK_SECRET` es opcional. Si lo configuras, todos los webhooks entrantes serán verificados con firma HMAC-SHA256.

### 3. Exponer puerto local con ngrok

Ejecuta el script de inicio de ngrok:

```powershell
.\start_ngrok.ps1
```

Esto:
- Inicia ngrok en background
- Obtiene la URL pública (ej: `https://xxxxx.ngrok-free.dev`)
- Actualiza automáticamente `local_credentials.json` con `MP_NOTIFICATION_URL`

**Alternativa manual:**

```powershell
.\ngrok3\ngrok.exe http 5000
```

Copia la URL HTTPS que muestra y actualiza `MP_NOTIFICATION_URL` en `local_credentials.json`.

### 4. Iniciar aplicación Flask

```powershell
.\start_flask.ps1
```

O manualmente:

```powershell
& ".\.venv\Scripts\python.exe" app.py
```

El servidor estará disponible en:
- Local: `http://127.0.0.1:5000`
- Público (via ngrok): `https://xxxxx.ngrok-free.dev`

## 📡 Endpoints de Webhook

### POST /webhook

Recibe notificaciones de Mercado Pago.

**Headers (opcional si usas HMAC):**
```
Content-Type: application/json
x-hub-signature-256: sha256=<hash_hmac>
```

**Payload de ejemplo (pago aprobado):**
```json
{
  "type": "payment",
  "data": {
    "id": "12345678",
    "external_reference": "esp32_pago_abc123"
  }
}
```

**Flujo de procesamiento:**

1. **Verificación de firma** (si `MP_WEBHOOK_SECRET` está configurado):
   - Calcula HMAC-SHA256 del payload
   - Compara con header `x-hub-signature-256`
   - Rechaza (403) si no coincide

2. **Extracción de datos:**
   - Obtiene `external_reference` del payload
   - Si no existe, consulta la API de MP usando el `payment_id` o `merchant_order_id`

3. **Marcado de orden:**
   - Busca la orden en memoria que coincida con `external_reference`
   - Marca como `pagada: true`

4. **Notificación Socket.IO:**
   - Si el usuario está conectado, envía evento `pago_confirmado` en tiempo real

**Tipos de eventos soportados:**
- `payment` - Notificación de pago
- `merchant_order` - Notificación de orden

## 🧪 Pruebas Locales

### Crear orden de prueba

```powershell
& ".\.venv\Scripts\python.exe" -c "
import requests
r = requests.post('http://127.0.0.1:5000/test_create_order', 
    json={
        'monto': 1,
        'external_reference': 'esp32_pago_test123'
    })
print(r.json())
"
```

### Simular webhook

Usa el script de prueba incluido:

```powershell
& ".\.venv\Scripts\python.exe" test_webhook.py
```

O manualmente:

```powershell
& ".\.venv\Scripts\python.exe" -c "
import requests, json
payload = {
    'type': 'payment',
    'data': {
        'id': '12345',
        'external_reference': 'esp32_pago_test123'
    }
}
r = requests.post('http://127.0.0.1:5000/webhook', json=payload)
print('Status:', r.status_code, '| Response:', r.text)
"
```

### Verificar estado de orden

```powershell
& ".\.venv\Scripts\python.exe" -c "
import requests
r = requests.get('http://127.0.0.1:5000/orden_pagada/test_xxxx')
print(r.text)
"
```

Respuestas posibles:
- `"paid"` - Orden pagada
- `"pending"` - Orden pendiente o no encontrada

## 🔒 Seguridad con HMAC

### Configurar webhook secret en Mercado Pago

1. Ve a tu cuenta de Mercado Pago → Integraciones → Webhooks
2. Configura un "webhook secret"
3. Copia el secreto y añádelo a `local_credentials.json`:
   ```json
   {
     "MP_WEBHOOK_SECRET": "tu_secreto_aqui"
   }
   ```

### Verificación de firma

El código en `app.py` automáticamente:
- Lee `MP_WEBHOOK_SECRET` del entorno
- Calcula HMAC-SHA256 del payload entrante
- Compara con headers: `x-hub-signature-256`, `x-meli-signature`, etc.
- Rechaza webhooks no firmados o con firma inválida

**Formatos de firma aceptados:**
- `sha256=<hex>`
- `<hex>` (sin prefijo)
- `<base64>`

## 📚 Arquitectura

```
Cliente Web/App
    ↓
Flask App (puerto 5000)
    ↓
ngrok (túnel HTTPS público)
    ↓
Mercado Pago (envía webhooks)
```

**Componentes:**

1. **app.py** - Servidor Flask principal
   - Rutas REST para órdenes
   - Endpoint `/webhook` para MP
   - Socket.IO para notificaciones en tiempo real

2. **local_credentials.json** - Credenciales sensibles
   - No commitear a git (añadir a `.gitignore`)
   - Cargado automáticamente al inicio

3. **ngrok** - Túnel HTTPS
   - Expone localhost:5000 públicamente
   - Requerido para recibir webhooks de MP

## 🔧 Variables de Entorno

Configurables en `local_credentials.json`:

| Variable | Descripción | Requerido |
|----------|-------------|-----------|
| `MP_ACCESS_TOKEN` | Token de acceso de MP | ✅ Sí |
| `MP_COLLECTOR_ID` | ID del colector | ✅ Sí |
| `MP_EXTERNAL_STORE_ID` | ID de tienda externa | ✅ Sí (para QR fijo) |
| `MP_EXTERNAL_POS_ID` | ID de POS externo | ✅ Sí |
| `MP_POS_ID` | ID interno del POS | ✅ Sí (para QR fijo) |
| `MP_NOTIFICATION_URL` | URL pública del webhook | ✅ Sí |
| `MP_WEBHOOK_SECRET` | Secreto para HMAC | ⚠️ Recomendado |
| `SECRET_KEY` | Clave secreta Flask | ⚠️ Auto-generada si omite |

## 📝 Logs

Los logs se muestran en consola con formato:

```
2026-01-14 23:04:30,309 | INFO | Credenciales locales cargadas desde local_credentials.json
2026-01-14 23:04:35,123 | INFO | Webhook recibido: {'type': 'payment', 'data': {...}}
2026-01-14 23:04:35,456 | INFO | Orden abc123 marcada como pagada
```

**Niveles de log:**
- `INFO` - Operaciones normales
- `WARNING` - Problemas no críticos (firma faltante, external_reference no resuelto)
- `ERROR` - Errores de procesamiento
- `EXCEPTION` - Errores con stack trace completo

## 🐛 Troubleshooting

### ngrok no inicia

**Error:** "ngrok-agent version too old"

**Solución:** Usa ngrok v3:
```powershell
.\ngrok3\ngrok.exe http 5000
```

### Flask no recibe webhooks

1. **Verifica que ngrok está corriendo:**
   ```powershell
   Invoke-RestMethod http://127.0.0.1:4040/api/tunnels | ConvertTo-Json
   ```

2. **Verifica URL en MP:**
   - Debe apuntar a `https://xxxxx.ngrok-free.dev/webhook`
   - No usar `http://` (MP requiere HTTPS)

3. **Verifica firewall:**
   - Permite conexiones entrantes en puerto 5000

### Webhook rechazado con 403

**Causa:** Firma HMAC inválida o faltante

**Soluciones:**
- Quita `MP_WEBHOOK_SECRET` de `local_credentials.json` para deshabilitar verificación
- O configura el mismo secreto en MP y en tu app

### Orden no se marca como pagada

1. **Verifica logs de Flask** - debe mostrar "Webhook recibido"
2. **Verifica `external_reference`** - debe coincidir con la orden creada
3. **Consulta orden manualmente:**
   ```powershell
   & ".\.venv\Scripts\python.exe" -c "
   import requests
   r = requests.get('http://127.0.0.1:5000/orders/ORDER_ID')
   print(r.json())
   "
   ```

## 📦 Estructura del Proyecto

```
Backend Test/
├── app.py                          # Aplicación Flask principal
├── local_credentials.json          # Credenciales (NO COMMITEAR)
├── requirements.txt                # Dependencias Python
├── start_ngrok.ps1                 # Script para iniciar ngrok
├── start_flask.ps1                 # Script para iniciar Flask
├── test_webhook.py                 # Script de prueba de webhooks
├── WEBHOOK_SETUP.md                # Esta documentación
├── ngrok3/                         # Binarios de ngrok v3
│   └── ngrok.exe
└── templates/
    └── index.html                  # Frontend web (opcional)
```

## 🌐 Endpoints API Completos

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/` | Página principal |
| GET | `/health` | Health check |
| GET | `/generate_token` | Genera token de sesión Socket.IO |
| POST | `/orden` | Crea orden QR dinámica o fija |
| POST | `/webhook` | Recibe notificaciones de MP |
| GET | `/orden/<id>` | Consulta orden por ID |
| GET | `/orders/<id>` | Consulta orden (alias) |
| GET | `/orden_pagada/<id>` | Estado simple: "paid" o "pending" |
| GET | `/merchant_order/<id>` | Proxy a API de MP |
| POST | `/test_payment` | Marca orden como pagada (testing) |
| POST | `/test_create_order` | Crea orden falsa (testing) |

## 🔗 Enlaces Útiles

- [Documentación de Webhooks de MP](https://www.mercadopago.com.ar/developers/es/docs/your-integrations/notifications/webhooks)
- [API Reference de MP](https://www.mercadopago.com.ar/developers/es/reference)
- [ngrok Documentation](https://ngrok.com/docs)

## ⚠️ Notas de Producción

Para desplegar en producción:

1. **Usa un servidor WSGI apropiado:**
   ```powershell
   & ".\.venv\Scripts\python.exe" -m pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:5000 --worker-class eventlet wsgi:application
   ```

2. **Configura HTTPS nativo** (sin ngrok):
   - Usa certificados SSL válidos
   - Configura Nginx/Apache como reverse proxy

3. **Variables de entorno del sistema** (no usar `local_credentials.json`):
   ```powershell
   $env:MP_ACCESS_TOKEN = "..."
   $env:MP_WEBHOOK_SECRET = "..."
   ```

4. **Habilita verificación HMAC** (obligatorio en producción)

5. **Usa base de datos** en lugar de diccionario `ordenes` en memoria

6. **Configura rate limiting** y protección DDoS

## 📄 Licencia

Este proyecto es para uso interno y pruebas educativas.
