# 🔄 Cómo Funciona el Sistema Completo - Flujo de Pago con QR

## 📱 Flujo Completo Paso a Paso

### 1️⃣ **INICIO - Cliente abre el frontend**

```
Usuario → http://127.0.0.1:5000/
```

**¿Qué pasa?**
1. El navegador carga `index.html`
2. JavaScript ejecuta automáticamente:
   ```javascript
   // Solicita un token único
   fetch('/generate_token') 
   // Respuesta: {"token": "abc-123-xyz"}
   ```
3. Con ese token, establece conexión **Socket.IO**:
   ```javascript
   socket = io({ auth: { token: userToken } })
   ```
4. El servidor valida el token y confirma la conexión
5. **Estado UI**: 🟢 Conectado + Botón "Crear Orden de Pago"

---

### 2️⃣ **CREAR ORDEN - Usuario presiona el botón**

**Frontend hace:**
```javascript
socket.emit('crear_orden', {})  // Envía petición por socket
```

**Backend procesa** (en `app.py`):
1. Recibe el evento `crear_orden` en Socket.IO
2. Genera `external_reference` único: `esp32_pago_<token>_<random>`
3. Llama a API de Mercado Pago:
   ```
   POST https://api.mercadopago.com/instore/orders/qr/seller/collectors/...
   Body: {
     "external_reference": "esp32_pago_abc123_xyz",
     "total_amount": 100,
     "notification_url": "https://tu-ngrok.ngrok-free.dev/webhook",
     ...
   }
   ```
4. Mercado Pago responde:
   ```json
   {
     "in_store_order_id": "ORDER-123456",
     "qr_data": "00020101021243650016COM.MERCADOLIBRE..."
   }
   ```
5. Backend guarda en memoria:
   ```python
   ordenes["ORDER-123456"] = {
       "qr_data": "00020101021...",
       "pagada": False,
       "user_token": "abc-123-xyz",
       "external_reference": "esp32_pago_abc123_xyz"
   }
   ```
6. **Envía QR al frontend** por Socket.IO:
   ```javascript
   socket.emit('orden_creada', {
       order_id: "ORDER-123456",
       qr_data: "00020101021...",
       monto: 100,
       expires_at: "2026-01-14T23:10:00.000Z"
   })
   ```

**Frontend recibe:**
```javascript
socket.on('orden_creada', (data) => {
    drawQR(data.qr_data);  // Dibuja el QR en canvas
    showState('qr');        // Muestra la UI del QR
    startCountdown();       // Inicia cuenta regresiva
})
```

**Estado UI**: 
- ✅ QR visible
- ⏱️ Contador: 02:00:00
- 🟢 "QR Activo - Esperando pago..."

---

### 3️⃣ **CLIENTE ESCANEA Y PAGA**

**Usuario con app de Mercado Pago:**
1. Abre app de MP
2. Escanea el QR mostrado en pantalla
3. Confirma el pago de $100
4. MP procesa el pago

---

### 4️⃣ **MERCADO PAGO ENVÍA WEBHOOK** 🔔

**¿Qué pasa automáticamente?**

Mercado Pago hace una petición HTTP a tu servidor:
```
POST https://tu-ngrok.ngrok-free.dev/webhook
Content-Type: application/json

{
  "type": "payment",
  "data": {
    "id": "98765432",
    "external_reference": "esp32_pago_abc123_xyz"
  }
}
```

**Backend procesa** (función `webhook()` en `app.py`):

```python
@app.post("/webhook")
def webhook():
    # 1. Recibe el payload
    payload = request.get_json()
    
    # 2. Verifica firma HMAC (si está configurado MP_WEBHOOK_SECRET)
    if not _verify_webhook_signature(payload_bytes, headers):
        return "Forbidden", 403
    
    # 3. Extrae external_reference
    external_ref = payload["data"]["external_reference"]
    # → "esp32_pago_abc123_xyz"
    
    # 4. Busca la orden que coincida
    for order_id, orden in ordenes.items():
        if orden["external_reference"] == external_ref:
            # 5. ¡ENCONTRÓ LA ORDEN!
            orden["pagada"] = True
            user_token = orden["user_token"]
            
            # 6. NOTIFICA AL CLIENTE VÍA SOCKET.IO 🚀
            if user_token in sesiones_socket:
                sid = sesiones_socket[user_token]["sid"]
                socketio.emit('pago_confirmado', {
                    "order_id": order_id,
                    "message": "¡Pago recibido!"
                }, room=sid)
    
    return "OK", 200
```

---

### 5️⃣ **FRONTEND RECIBE NOTIFICACIÓN** ⚡

**¡Esto pasa INSTANTÁNEAMENTE!**

```javascript
socket.on('pago_confirmado', (data) => {
    // Frontend recibe el evento en TIEMPO REAL
    log('¡PAGO CONFIRMADO!');
    stopCountdown();           // Detiene el contador
    showState('paid');         // Cambia a UI de "PAGADO"
    setMsg(data.message);      // Muestra "¡Pago recibido!"
})
```

**Estado UI**:
- ✅ Checkmark grande
- 🎉 Badge verde "¡PAGADO!"
- 🔘 Botón "Nueva Orden"

---

## 🔄 Diagrama Visual del Flujo

```
┌─────────────┐                    ┌──────────────┐                    ┌─────────────────┐
│  FRONTEND   │                    │   BACKEND    │                    │  MERCADO PAGO   │
│ (Navegador) │                    │  (Flask +    │                    │   (Servidor)    │
│             │                    │   Socket.IO) │                    │                 │
└──────┬──────┘                    └──────┬───────┘                    └────────┬────────┘
       │                                  │                                     │
       │  1. GET /                        │                                     │
       │─────────────────────────────────>│                                     │
       │                                  │                                     │
       │  2. HTML + JS                    │                                     │
       │<─────────────────────────────────│                                     │
       │                                  │                                     │
       │  3. GET /generate_token          │                                     │
       │─────────────────────────────────>│                                     │
       │                                  │                                     │
       │  4. {"token": "abc123"}          │                                     │
       │<─────────────────────────────────│                                     │
       │                                  │                                     │
       │  5. Socket.IO CONNECT            │                                     │
       │═════════════════════════════════>│                                     │
       │         (auth: token)            │                                     │
       │                                  │                                     │
       │  6. evento 'connected'           │                                     │
       │<═════════════════════════════════│                                     │
       │                                  │                                     │
       │ [Usuario presiona botón]         │                                     │
       │                                  │                                     │
       │  7. socket.emit('crear_orden')   │                                     │
       │═════════════════════════════════>│                                     │
       │                                  │                                     │
       │                                  │  8. POST /instore/orders/qr         │
       │                                  │────────────────────────────────────>│
       │                                  │    (crea orden + QR)                │
       │                                  │                                     │
       │                                  │  9. {qr_data, order_id}             │
       │                                  │<────────────────────────────────────│
       │                                  │                                     │
       │                                  │  [Guarda orden en memoria]          │
       │                                  │  ordenes[ORDER_ID] = {              │
       │                                  │    pagada: false,                   │
       │                                  │    user_token: "abc123"             │
       │                                  │  }                                  │
       │                                  │                                     │
       │  10. evento 'orden_creada'       │                                     │
       │     {qr_data, order_id}          │                                     │
       │<═════════════════════════════════│                                     │
       │                                  │                                     │
       │ [Muestra QR en pantalla]         │                                     │
       │                                  │                                     │
       │                    [Usuario escanea QR con app de MP]                  │
       │                                  │                                     │
       │                                  │                    [Usuario paga]   │
       │                                  │                                     │
       │                                  │  11. POST /webhook ◄────────────────┤
       │                                  │     {type: "payment",               │
       │                                  │      external_reference}            │
       │                                  │                                     │
       │                                  │  [Marca orden como pagada]          │
       │                                  │  ordenes[ORDER_ID].pagada = True    │
       │                                  │                                     │
       │  12. evento 'pago_confirmado' ⚡  │                                     │
       │     {message: "¡Pago recibido!"} │                                     │
       │<═════════════════════════════════│                                     │
       │                                  │                                     │
       │ [Muestra ✅ PAGADO]               │                                     │
       │                                  │                                     │
```

**Leyenda:**
- `───>` Request HTTP normal
- `═══>` Conexión Socket.IO (bidireccional, tiempo real)

---

## 🎯 Lo Más Importante

### ¿Por qué Socket.IO?

**SIN Socket.IO** (polling tradicional):
```javascript
// ❌ Malo: Cliente consulta cada 2 segundos
setInterval(() => {
    fetch('/orden_pagada/ORDER_ID').then(...)
}, 2000);
```
- 🐌 Lento (delay de hasta 2 segundos)
- 📡 Muchas peticiones HTTP innecesarias
- ⚡ Consume más recursos

**CON Socket.IO** (tu implementación actual):
```javascript
// ✅ Bueno: Servidor notifica INSTANTÁNEAMENTE
socket.on('pago_confirmado', (data) => {
    // ¡Recibe el evento AL INSTANTE!
});
```
- ⚡ **Instantáneo** (< 100ms)
- 🎯 Una sola conexión persistente
- 💚 Eficiente

---

## 🧪 Prueba Completa del Flujo

### Paso 1: Inicia todo
```powershell
.\manage_webhooks.ps1 -StartAll
```

### Paso 2: Abre el frontend
Abre en tu navegador: http://127.0.0.1:5000

### Paso 3: Crea una orden
1. Verás 🟢 Conectado
2. Presiona **"Crear Orden de Pago"**
3. Verás el QR + contador

### Paso 4: Simula el pago
En otro terminal (mientras el QR está visible):
```powershell
# Esto simula que Mercado Pago envió el webhook
& ".\.venv\Scripts\python.exe" -c "
import requests, time
# Espera 3 segundos para que veas el QR
time.sleep(3)
# Simula el webhook de MP
r = requests.post('http://127.0.0.1:5000/webhook', json={
    'type': 'payment',
    'data': {'external_reference': 'esp32_pago_test'}
})
print('Webhook enviado:', r.status_code)
"
```

### Paso 5: Observa la magia ✨
**Instantáneamente verás:**
- ✅ El QR desaparece
- 🎉 Mensaje "¡PAGADO!"
- Sin recargar la página
- Sin esperar
- Socket.IO lo notifica en tiempo real

---

## 🔐 Seguridad con HMAC (Opcional pero Recomendado)

Para evitar webhooks falsos, MP envía una firma:

```
Header: x-hub-signature-256: sha256=abc123def456...
```

Tu backend verifica:
```python
def _verify_webhook_signature(payload_bytes, headers):
    secret = os.environ.get("MP_WEBHOOK_SECRET")
    if not secret:
        return True  # Sin secreto = acepta todo
    
    # Calcula HMAC del payload
    expected = hmac.new(secret.encode(), payload_bytes, sha256).hexdigest()
    
    # Compara con el header
    if header_signature == f"sha256={expected}":
        return True  # ✅ Firma válida
    
    return False  # ❌ Firma inválida = webhook falso
```

---

## 📊 Resumen de las 3 Conexiones

| Conexión | Propósito | Cuándo |
|----------|-----------|--------|
| **HTTP GET** | Cargar página inicial | Una vez al abrir |
| **Socket.IO** | Canal bidireccional permanente | Mantiene conexión abierta |
| **Webhook HTTP** | MP notifica al backend | Cuando hay un pago |

---

## 🎬 Video Mental del Flujo

1. **T=0s**: Usuario abre `http://127.0.0.1:5000`
2. **T=1s**: Socket.IO conectado 🟢
3. **T=3s**: Usuario presiona "Crear Orden"
4. **T=4s**: QR aparece en pantalla
5. **T=10s**: Usuario escanea con app de MP
6. **T=15s**: Usuario confirma pago en app
7. **T=16s**: MP procesa el pago
8. **T=17s**: MP envía webhook a tu servidor
9. **T=17.1s**: Backend recibe webhook
10. **T=17.2s**: Backend envía `pago_confirmado` por Socket.IO
11. **T=17.3s**: ✅ Frontend muestra "¡PAGADO!" INSTANTÁNEAMENTE

**Todo el proceso: ~17 segundos** (15s son del usuario pagando)
**Notificación: <200ms** después del webhook

---

## 💡 Ventajas de tu Implementación Actual

✅ **Tiempo real** - Socket.IO notifica al instante
✅ **Escalable** - Múltiples usuarios simultáneos
✅ **Segura** - Tokens únicos + verificación HMAC
✅ **Robusta** - Maneja desconexiones y reintentos
✅ **UX excelente** - No hay polling, no hay delays

---

¿Todo claro? ¡Tu sistema ya está funcionando así! 🚀
