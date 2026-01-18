# Sistema de Pago por QR con Mercado Pago

Sistema completo de pagos con QR de Mercado Pago, webhooks y notificaciones en tiempo real.

## 🚀 Inicio Rápido

### Opción 1: Script Automatizado (Recomendado)

```powershell
# Iniciar todo el sistema (ngrok + Flask)
.\manage_webhooks.ps1 -StartAll

# Ver estado
.\manage_webhooks.ps1 -Status

# Ejecutar pruebas
.\manage_webhooks.ps1 -Test

# Detener todo
.\manage_webhooks.ps1 -StopAll
```

### Opción 2: Paso a Paso

1. **Instalar dependencias:**
```powershell
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
```

2. **Configurar credenciales en `local_credentials.json`:**
```json
{
  "MP_ACCESS_TOKEN": "APP_USR-...",
  "MP_COLLECTOR_ID": "48969913",
  "MP_EXTERNAL_STORE_ID": "esp32_store",
  "MP_EXTERNAL_POS_ID": "esp32pos01",
  "MP_POS_ID": "119197859",
  "MP_NOTIFICATION_URL": "https://xxxxx.ngrok-free.dev/webhook"
}
```

3. **Iniciar ngrok:**
```powershell
.\start_ngrok.ps1
```

4. **Iniciar Flask:**
```powershell
.\start_flask.ps1
```

## 📚 Documentación Completa

Ver [WEBHOOK_SETUP.md](WEBHOOK_SETUP.md) para documentación detallada de webhooks.

## 🧪 Pruebas

```powershell
# Test end-to-end completo
& ".\.venv\Scripts\python.exe" test_e2e.py

# Test solo webhook
& ".\.venv\Scripts\python.exe" test_webhook.py
```

## Arquitectura

### Backend (app.py)
- **Framework:** Flask + Flask-SocketIO
- **Responsabilidades:**
  - Gestión de credenciales de Mercado Pago
  - Creación de órdenes de pago
  - Generación de QR
  - Notificaciones de pago (webhook)
  - Comunicación por WebSocket con el cliente

### Frontend (index.html)
- **Tecnología:** JavaScript vanilla + Socket.IO client
- **Responsabilidades:**
  - Solicitar orden de pago (POST)
  - Recibir QR por Socket.IO
  - Mostrar QR y countdown
  - Recibir notificación de pago por Socket.IO
  - Interfaz usuario

## Flujo de datos

```
1. Cliente abre la página → Obtiene token único
2. Cliente hace POST /generate_token → Recibe token
3. Cliente se conecta por WebSocket con token de autenticación
4. Cliente emite evento "crear_orden"
5. Backend crea orden en Mercado Pago
6. Backend emite evento "orden_creada" con QR
7. Cliente muestra QR y countdown
8. Usuario escanea y paga
9. Webhook de MP notifica al backend
10. Backend emite evento "pago_confirmado"
11. Cliente muestra "¡PAGADO!" y está listo para nueva orden
```

## Endpoints HTTP

- `GET /` - Página principal
- `GET /generate_token` - Genera token de sesión
- `GET /health` - Health check
- `POST /webhook` - Webhook de Mercado Pago
- `GET /orders/<order_id>` - Consultar estado de orden (sin usar en la versión Socket.IO)
- `GET /orden_pagada/<order_id>` - Consultar si fue pagada (sin usar en la versión Socket.IO)

## Eventos Socket.IO

### Del cliente al servidor
- `crear_orden` - Solicita crear una nueva orden
  - Datos: `{ monto: float, ttl_seconds: int }`

### Del servidor al cliente
- `connected` - Confirmación de conexión exitosa
- `orden_creada` - Orden creada y QR listo
  - Datos: `{ order_id, qr_data, expires_at, ttl_seconds }`
- `pago_confirmado` - Pago recibido
  - Datos: `{ order_id, message }`
- `error` - Error en la operación
  - Datos: `{ message }`

## Seguridad

✅ **Implementado:**
- Autenticación por token único por sesión
- Validación de token en cada evento
- Aislamiento de órdenes (usuario solo ve sus órdenes)
- Rate limiting básico (1 evento por segundo)
- CORS configurado

⚠️ **Producción:**
- Para WSS (WebSocket Secure), configurar SSL certificates
- Usar JWT en lugar de UUID para mayor seguridad
- Implementar base de datos para persistencia
- Agregar más validaciones

## Despliegue en Producción

Opciones recomendadas:

- Gunicorn + Eventlet:
  ```bash
  # Bindear a 0.0.0.0:5000
  gunicorn -k eventlet -w 1 wsgi:application -b 0.0.0.0:5000
  ```

- Docker (ejemplo):
  ```bash
  docker build -t mp-backend .
  docker run -p 5000:5000 --env MP_ACCESS_TOKEN=... mp-backend
  ```

Notas:
- Configure `ASYNC_MODE=eventlet` en el entorno si necesita forzar el modo asíncrono.
- Use un reverse-proxy (nginx) y configure SSL para WSS.
- Para escalado con múltiples procesos/hosts, use un message queue (Redis/Kafka) y configure `message_queue` en `SocketIO(...)`.

## Webhooks y verificación

- Para mayor seguridad, puedes definir `MP_WEBHOOK_SECRET` en tu entorno o en `local_credentials.json`.
- Si `MP_WEBHOOK_SECRET` está presente, el servidor verificará la firma HMAC-SHA256 del body del webhook. Asegúrate de enviar el header con la firma (ej.: `X-Hub-Signature-256` o `X-Hub-Signature`).

Ejemplo de `local_credentials.json` (no se sobreescriben variables ya definidas):

```json
{
  "MP_ACCESS_TOKEN": "TU_ACCESS_TOKEN_DE_PRUEBA",
  "MP_COLLECTOR_ID": "48969913",
  "MP_EXTERNAL_STORE_ID": "esp32_store",
  "MP_EXTERNAL_POS_ID": "esp32pos01",
  "MP_POS_ID": "119197859",
  "MP_WEBHOOK_SECRET": "tu_secreto_de_webhook"
}
```

Coloca ese archivo en la raíz del proyecto con nombre `local_credentials.json`. Las variables que ya existan en el entorno no serán sobreescritas.

## Consumo de datos

Comparativa con polling:
- **Socket.IO:** ~3-5 KB (conexión persistente + 2 eventos)
- **Polling (cada 2s):** ~60 KB (300 requests con headers)
- **Ahorro:** 12x-20x menos datos

Perfecto para internet medido.
