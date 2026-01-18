# 📖 Documentación Detallada del Código - Sistema de Webhooks Mercado Pago

## Índice
1. [Arquitectura General](#arquitectura-general)
2. [app.py - Análisis Detallado](#apppy---análisis-detallado)
3. [Funciones Auxiliares](#funciones-auxiliares)
4. [Endpoints HTTP](#endpoints-http)
5. [Socket.IO Events](#socketio-events)
6. [Flujo de Datos](#flujo-de-datos)

---

## Arquitectura General

```
┌─────────────────────────────────────────────────────────────┐
│                      app.py (Flask)                         │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  1. Carga de Credenciales (local_credentials.json)   │  │
│  │     - MP_ACCESS_TOKEN                                 │  │
│  │     - MP_COLLECTOR_ID, MP_POS_ID, etc.              │  │
│  │     - MP_NOTIFICATION_URL (webhook URL)              │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  2. Configuración de Flask + Socket.IO               │  │
│  │     - CORS habilitado                                 │  │
│  │     - Socket.IO con autenticación por token          │  │
│  │     - SECRET_KEY para sesiones                       │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  3. Almacenamiento en Memoria                        │  │
│  │     - ordenes = {} (órdenes de pago)                 │  │
│  │     - sesiones_socket = {} (conexiones activas)      │  │
│  │     - sid_to_token = {} (mapeo session ID → token)   │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                  │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  4. Rutas y Eventos                                  │  │
│  │     HTTP:                                             │  │
│  │     - GET /  → index.html                            │  │
│  │     - GET /generate_token → crea token usuario       │  │
│  │     - POST /orden → crea orden en MP                 │  │
│  │     - POST /webhook → recibe notificaciones MP       │  │
│  │     - GET /orders/<id> → consulta estado orden       │  │
│  │                                                        │  │
│  │     Socket.IO:                                        │  │
│  │     - connect → valida token                         │  │
│  │     - crear_orden → crea orden y devuelve QR         │  │
│  │     - consultar_orden → consulta estado              │  │
│  │     - disconnect → limpia sesión                     │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## app.py - Análisis Detallado

### 📦 Imports y Configuración Inicial

```python
from flask import Flask, request, jsonify, render_template, session
from flask_socketio import SocketIO, emit, disconnect
import os
import requests
import hmac
import hashlib
import base64
import json
from datetime import datetime, timedelta, timezone
import logging
from flask_cors import CORS
import uuid
import secrets
```

**¿Qué hace cada import?**

- **Flask**: Framework web principal
- **flask_socketio**: Comunicación bidireccional en tiempo real con clientes
- **requests**: Llamadas HTTP a la API de Mercado Pago
- **hmac/hashlib**: Verificación de firma HMAC-SHA256 de webhooks
- **uuid**: Generación de IDs únicos para tokens y órdenes
- **logging**: Sistema de logs para debugging
- **CORS**: Permitir peticiones desde cualquier origen (desarrollo)

### 🔧 Inicialización de Flask

```python
app = Flask(__name__, template_folder="templates")
CORS(app)
app.config['SECRET_KEY'] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
async_mode = os.environ.get("ASYNC_MODE", None)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=async_mode)
```

**Línea por línea:**

1. **`Flask(__name__)`**: Crea la aplicación Flask
   - `template_folder="templates"`: Busca archivos HTML en carpeta `templates/`

2. **`CORS(app)`**: Habilita Cross-Origin Resource Sharing
   - Permite que frontends en otros dominios accedan a la API
   - **Producción**: Restringir a dominios específicos

3. **`SECRET_KEY`**: Clave secreta para:
   - Firmar cookies de sesión
   - Proteger contra CSRF
   - Si no existe en env, genera una aleatoria de 32 bytes

4. **`SocketIO(...)`**: Inicializa Socket.IO
   - `cors_allowed_origins="*"`: Acepta conexiones desde cualquier origen
   - `async_mode`: Modo asíncrono (eventlet, gevent, threading)
   - **Producción**: Restringir orígenes

### 📝 Sistema de Logging

```python
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("app")
```

**¿Qué hace?**
- Configura logs con formato: `2026-01-14 23:04:30 | INFO | Mensaje`
- Niveles: INFO, WARNING, ERROR, EXCEPTION
- **Uso**: `logger.info("mensaje")`, `logger.error("error")`

### 🔑 Carga de Credenciales

```python
def _load_local_credentials(path: str = "local_credentials.json"):
    """
    Cargar credenciales locales desde un JSON y establecerlas en las
    variables de entorno sólo cuando no existen. Esto permite mantener la
    configuración del entorno sin sobrescribirla al añadir credenciales de
    prueba locales.
    """
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                # no sobrescribir variables ya definidas en el entorno
                if os.environ.get(k) is None:
                    os.environ[k] = str(v)
            logger.info("Credenciales locales cargadas desde %s", path)
    except Exception as e:
        logger.warning("No se pudieron cargar local_credentials (%s): %s", path, e)
```

**Funcionamiento:**

1. **Lee `local_credentials.json`** si existe
2. **Para cada clave-valor**:
   - Si la variable de entorno NO existe → la crea
   - Si YA existe → NO la sobrescribe (prioridad a env vars)
3. **Uso**: Permite tener credenciales locales sin hardcodear

**Ejemplo de `local_credentials.json`:**
```json
{
  "MP_ACCESS_TOKEN": "APP_USR-xxx",
  "MP_COLLECTOR_ID": "123456",
  "MP_NOTIFICATION_URL": "https://xxx.ngrok.io/webhook"
}
```

### 🔒 Verificación de Firma HMAC

```python
def _verify_webhook_signature(payload_bytes: bytes, headers: dict) -> bool:
    """
    Verifica la firma del webhook usando HMAC-SHA256 si `MP_WEBHOOK_SECRET` está configurado.

    Soporta varios nombres de cabecera comunes y formatos hex o base64. Si no
    hay secreto configurado, la verificación se omite (devuelve True).
    """
    secret = os.environ.get("MP_WEBHOOK_SECRET")
    if not secret:
        return True  # Sin secreto = acepta cualquier webhook

    # Posibles nombres de header (Mercado Pago puede usar varios)
    candidates = [
        "x-hub-signature-256",
        "x-hub-signature",
        "x-hook-signature",
        "x-meli-signature",
        "x-mercadopago-signature",
        "signature",
    ]

    sig_header = None
    for name in candidates:
        if name in headers:
            sig_header = headers.get(name)
            break
        # También busca en Title-Case
        if name.title() in headers:
            sig_header = headers.get(name.title())
            break

    if not sig_header:
        logger.warning("Header de firma del webhook no encontrado; rechazando")
        return False

    # Calcular HMAC-SHA256 esperado
    mac = hmac.new(secret.encode(), msg=payload_bytes, digestmod=hashlib.sha256)
    expected_bytes = mac.digest()
    expected_hex = expected_bytes.hex()
    expected_b64 = base64.b64encode(expected_bytes).decode()
    
    # Formatos aceptados: hex crudo, base64 o con prefijo 'sha256=' + hex
    sig_val = sig_header.strip()
    
    # Comparaciones seguras en tiempo constante (previene timing attacks)
    try:
        if hmac.compare_digest(sig_val, expected_hex) or \
           hmac.compare_digest(sig_val, expected_b64) or \
           hmac.compare_digest(sig_val, f"sha256={expected_hex}"):
            return True
        # Admitir encabezado con prefijo
        if sig_val.startswith("sha256=") and \
           hmac.compare_digest(sig_val[7:], expected_hex):
            return True
    except Exception:
        pass

    logger.warning("Webhook signature mismatch")
    return False
```

**¿Por qué HMAC?**

Mercado Pago firma los webhooks para que puedas verificar que:
1. El webhook viene realmente de MP (no es un atacante)
2. El contenido no fue modificado en el camino

**Proceso:**
1. MP calcula: `HMAC-SHA256(payload, secret)`
2. Envía el hash en header `x-hub-signature-256`
3. Tú calculas el mismo hash con tu secret
4. Si coinciden → webhook válido ✅

**`hmac.compare_digest()`**: Compara dos strings en tiempo constante
- Previene timing attacks (medir tiempo de comparación para adivinar valores)

### ⚙️ Configuración de Mercado Pago

```python
ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN")
HEADERS = {"Content-Type": "application/json"}
if ACCESS_TOKEN:
    HEADERS["Authorization"] = f"Bearer {ACCESS_TOKEN}"

COLLECTOR_ID      = os.environ.get("MP_COLLECTOR_ID")
EXTERNAL_STORE_ID = os.environ.get("MP_EXTERNAL_STORE_ID")
EXTERNAL_POS_ID   = os.environ.get("MP_EXTERNAL_POS_ID")
POS_ID            = os.environ.get("MP_POS_ID")

CONFIG = {
    "MONTO": 1,          # Monto por defecto en pesos
    "TTL_SECONDS": 60    # Tiempo de validez del QR
}

MP_NOTIFICATION_URL = os.environ.get("MP_NOTIFICATION_URL", "http://127.0.0.1:5000/webhook")
```

**Variables clave:**

- **ACCESS_TOKEN**: Token OAuth de tu aplicación MP
- **COLLECTOR_ID**: Tu user_id en Mercado Pago
- **EXTERNAL_STORE_ID/POS_ID**: IDs de tu punto de venta
- **MP_NOTIFICATION_URL**: URL pública donde MP envía webhooks
  - **Importante**: Debe ser HTTPS en producción
  - Usar ngrok para desarrollo local

### 💾 Almacenamiento en Memoria

```python
# order_id -> {"qr_data": str, "expires_at": str, "pagada": bool, "mode": str, "user_token": str}
ordenes = {}

# token -> {"sid": socket_id, "orders": [order_ids], "last_event": timestamp}
sesiones_socket = {}

# sid -> token (mapeo inverso)
sid_to_token = {}
```

**Estructura de datos:**

**`ordenes`**: Diccionario de órdenes activas
```python
ordenes["ORDER-123"] = {
    "qr_data": "00020101021...",          # Contenido del QR
    "expires_at": "2026-01-14T23:10:00Z", # Cuándo expira
    "pagada": False,                       # Estado del pago
    "mode": "dynamic",                     # dynamic o fixed
    "user_token": "abc-123-xyz",          # Token del usuario que la creó
    "external_reference": "esp32_pago_abc" # Para matching con webhook
}
```

**`sesiones_socket`**: Usuarios conectados
```python
sesiones_socket["abc-123-xyz"] = {
    "sid": "socket_session_id",  # Session ID de Socket.IO
    "orders": ["ORDER-123"],      # IDs de órdenes creadas
    "last_event": datetime.now()  # Último evento (rate limiting)
}
```

**`sid_to_token`**: Mapeo rápido session → token
```python
sid_to_token["socket_session_id"] = "abc-123-xyz"
```

**⚠️ Limitación**: Memoria volátil
- Si reinicias el servidor, pierdes todas las órdenes
- **Producción**: Usar base de datos (PostgreSQL, MongoDB, Redis)

---

## Funciones Auxiliares

### ⏰ `_iso_expiration_from_ttl()`

```python
def _iso_expiration_from_ttl(ttl_seconds: int) -> str:
    """
    Calcula la fecha de expiración a partir de TTL (Time To Live)
    
    Args:
        ttl_seconds: Segundos de validez (mínimo 1)
    
    Returns:
        Fecha ISO 8601 en UTC: "2026-01-14T23:10:00.000Z"
    """
    # Asegura un TTL mínimo
    if ttl_seconds is None or ttl_seconds < 1:
        ttl_seconds = 1
    
    # Calcula fecha futura en UTC
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(ttl_seconds))
    
    # Formato requerido por Mercado Pago
    return expires_at.strftime("%Y-%m-%dT%H:%M:%S.000Z")
```

**Ejemplo:**
```python
# Ahora: 2026-01-14 23:00:00 UTC
# TTL: 120 segundos (2 minutos)
_iso_expiration_from_ttl(120)
# → "2026-01-14T23:02:00.000Z"
```

### ❌ `_bad()`

```python
def _bad(resp: requests.Response):
    """
    Maneja respuestas de error de la API de MP
    
    Args:
        resp: Respuesta de requests con error
    
    Returns:
        Tupla (JSON con error, status_code)
    """
    try:
        # Intenta parsear el JSON de error de MP
        return jsonify({"error": True, "details": resp.json()}), resp.status_code
    except Exception:
        # Si no es JSON, devuelve el texto crudo
        return jsonify({"error": True, "details": resp.text}), resp.status_code
```

**Uso:**
```python
r = requests.post(mp_url, json=data, headers=HEADERS)
if r.status_code != 201:
    return _bad(r)  # Devuelve el error al cliente
```

---

## Endpoints HTTP

### 🏠 `GET /`

```python
@app.get("/")
def home():
    """Sirve la página principal (index.html)"""
    return render_template("index.html")
```

**Simple**: Renderiza el template HTML con el frontend.

### 🎟️ `GET /generate_token`

```python
@app.get("/generate_token")
def generate_token():
    """
    Genera un token único para el cliente
    
    Este token se usa para:
    - Autenticar la conexión Socket.IO
    - Asociar órdenes con el usuario
    - Identificar a quién notificar cuando hay un pago
    
    Returns:
        JSON: {"token": "abc-123-xyz-..."}
    """
    token = str(uuid.uuid4())  # UUID v4 (aleatorio)
    
    # Crear sesión para este token
    sesiones_socket[token] = {
        "sid": None,              # Se asigna cuando conecta por socket
        "orders": [],             # IDs de órdenes creadas
        "last_event": datetime.now(timezone.utc)  # Para rate limiting
    }
    
    logger.info("Token generado: %s", token[:8])  # Log solo primeros 8 chars
    return jsonify({"token": token}), 200
```

**Flujo:**
1. Frontend carga → pide token
2. Backend genera UUID único
3. Crea entrada en `sesiones_socket`
4. Frontend usa ese token para conectar Socket.IO

### 📝 `POST /orden`

```python
@app.post("/orden")
def crear_orden():
    """
    Crea una orden de pago en Mercado Pago
    
    Body JSON:
        {
            "monto": 100,           # Opcional, default: CONFIG["MONTO"]
            "mode": "dynamic",      # "dynamic" o "fixed"
            "ttl_seconds": 120      # Opcional, default: CONFIG["TTL_SECONDS"]
        }
    
    Returns:
        JSON con QR y datos de la orden
    """
    try:
        # 1. Extraer parámetros del body
        data_in = request.get_json(silent=True) or {}
        amount = float(data_in.get("monto", 100.0))
        mode = (data_in.get("mode") or "dynamic").lower()
        ttl_seconds = int(data_in.get("ttl_seconds") or 120)
        expires_at = _iso_expiration_from_ttl(ttl_seconds)

        if mode == "dynamic":
            # QR DINÁMICO: Un QR por orden, expira después de TTL
            
            # URL del endpoint de MP para QR dinámicos
            url = f"https://api.mercadopago.com/instore/orders/qr/seller/collectors/{COLLECTOR_ID}/pos/{EXTERNAL_POS_ID}/qrs"
            
            # external_reference único: usamos UUID para poder correlacionar webhooks
            external_reference = f"esp32_pago_{uuid.uuid4().hex[:8]}"
            
            # Body del request a MP
            body = {
                "external_reference": external_reference,  # ID tuyo para matching
                "title": "Acceso",
                "description": "Habilitación de sistema",
                "notification_url": MP_NOTIFICATION_URL,  # Webhook URL
                "expiration_date": expires_at,
                "total_amount": amount,
                "items": [{
                    "title": "Acceso",
                    "description": "Habilitación",
                    "unit_price": amount,
                    "quantity": 1,
                    "unit_measure": "unit",
                    "category": "others",
                    "total_amount": amount
                }]
            }
            
            logger.info("Enviando a MP | expiration_date=%s | body=%s", expires_at, body)

            # 2. Llamada a la API de Mercado Pago
            r = requests.post(url, json=body, headers=HEADERS, timeout=15)
            
            if r.status_code == 201:
                # ¡Éxito! MP devuelve el QR
                j = r.json()
                order_id = str(j.get("in_store_order_id"))
                
                # 3. Guardar en memoria
                ordenes[order_id] = {
                    "qr_data": j.get("qr_data"),  # String EMVCo del QR
                    "expires_at": expires_at,
                    "pagada": False,
                    "mode": "dynamic",
                    "external_reference": external_reference
                }
                
                # 4. Responder al cliente
                return jsonify({
                    "mode": "dynamic",
                    "in_store_order_id": order_id,
                    "qr_data": j.get("qr_data"),
                    "expires_at": expires_at,
                    "ttl_seconds": ttl_seconds
                }), 201
            
            return _bad(r)  # Error de MP

        elif mode == "fixed":
            # QR FIJO: Un solo QR para múltiples órdenes
            # Se crea la orden y se asocia al QR estático del POS
            
            url = f"https://api.mercadopago.com/instore/qr/seller/collectors/{COLLECTOR_ID}/stores/{EXTERNAL_STORE_ID}/pos/{EXTERNAL_POS_ID}/orders"
            
            body = {
                "external_reference": "esp32_pago",  # Mismo para todas
                "title": "Acceso",
                "description": "Habilitación v2",
                "notification_url": MP_NOTIFICATION_URL,
                "expiration_date": expires_at,
                "total_amount": amount,
                "items": [{
                    "title": "Acceso",
                    "description": "Habilitación",
                    "unit_price": amount,
                    "quantity": 1,
                    "unit_measure": "unit",
                    "category": "others",
                    "total_amount": amount
                }]
            }
            
            # PUT: Actualiza la orden del QR fijo
            r = requests.put(url, json=body, headers=HEADERS, timeout=15)
            
            if r.status_code == 204:
                # Éxito (204 No Content)
                
                # Obtener el QR estático del POS
                static_qr = None
                try:
                    pos = requests.get(f"https://api.mercadopago.com/pos/{POS_ID}", headers=HEADERS, timeout=10)
                    if pos.status_code == 200:
                        static_qr = pos.json().get("qr_code")
                except Exception as e:
                    logger.warning("No se pudo obtener qr_code del POS: %s", e)

                # Guardar en memoria
                order_id = f"fixed_{datetime.now().timestamp()}"
                ordenes[order_id] = {
                    "qr_data": static_qr,
                    "expires_at": expires_at,
                    "pagada": False,
                    "mode": "fixed",
                    "external_reference": body.get("external_reference")
                }

                return jsonify({
                    "mode": "fixed",
                    "status": "pushed_to_static_qr",
                    "static_qr_data": static_qr,
                    "expires_at": expires_at,
                    "ttl_seconds": ttl_seconds,
                    "order_id": order_id
                }), 200
            
            return _bad(r)
        
        else:
            return jsonify({"error": True, "details": "mode must be 'dynamic' or 'fixed'"}), 400

    except Exception as e:
        logger.exception("Error en /orden: %s", e)
        return jsonify({"error": True, "details": str(e)}), 500
```

**Diferencia QR Dinámico vs Fijo:**

| Aspecto | Dinámico | Fijo |
|---------|----------|------|
| **QR** | Único por orden | Mismo para todas |
| **Uso** | Pago único | Múltiples pagos |
| **Expiración** | Expira después de TTL | No expira |
| **URL** | `/instore/orders/qr/seller/...` | `/instore/qr/seller/...` |
| **Método** | POST | PUT |

### 🔔 `POST /webhook` - **EL MÁS IMPORTANTE**

```python
@app.post("/webhook")
def webhook():
    """
    Recibe notificaciones de Mercado Pago cuando hay un evento
    
    MP envía webhooks para:
    - payment: Pago creado/actualizado
    - merchant_order: Orden modificada
    - otros eventos...
    
    Este endpoint:
    1. Verifica la firma HMAC (si está configurado)
    2. Extrae el external_reference del pago
    3. Busca la orden correspondiente
    4. Marca como pagada
    5. Notifica al cliente por Socket.IO
    """
    try:
        # 1. Obtener el payload raw (bytes) para verificar firma
        payload_bytes = request.get_data() or b""
        
        # 2. Verificar firma HMAC si está configurado MP_WEBHOOK_SECRET
        if not _verify_webhook_signature(payload_bytes, dict(request.headers)):
            return "Forbidden", 403

        # 3. Parsear el JSON
        try:
            payload = json.loads(payload_bytes.decode('utf-8')) if payload_bytes else {}
        except Exception:
            payload = request.get_json(silent=True) or {}
        
        logger.info("Webhook recibido: %s", payload)

        # 4. Extraer datos del webhook
        data = payload.get("data") or {}
        external_ref = data.get("external_reference")
        tipo = payload.get("type") or payload.get("topic")

        # 5. Resolver external_reference si no viene en el webhook
        # Esto puede pasar dependiendo del tipo de evento
        
        if not external_ref and data.get("id"):
            # Si no hay external_ref, obtenerlo del payment
            pid = data.get("id")
            try:
                rpay = requests.get(f"https://api.mercadopago.com/v1/payments/{pid}", headers=HEADERS, timeout=10)
                if rpay.status_code == 200:
                    payj = rpay.json()
                    # Buscar en varias ubicaciones posibles
                    external_ref = payj.get("external_reference") or (payj.get("order") or {}).get("external_reference")
            except Exception as e:
                logger.warning("No se pudo obtener payment %s: %s", pid, e)

        # Fallback: Intentar con merchant_order
        if not external_ref and data.get("id"):
            mid = data.get("id")
            try:
                rmo = requests.get(f"https://api.mercadopago.com/merchant_orders/{mid}", headers=HEADERS, timeout=10)
                if rmo.status_code == 200:
                    moj = rmo.json()
                    external_ref = moj.get("external_reference")
            except Exception as e:
                logger.warning("No se pudo obtener merchant_order %s: %s", mid, e)

        # 6. Procesar el pago si es un evento de payment
        if tipo and "payment" in tipo:
            if external_ref:
                # Buscar la orden que coincida con ese external_reference
                for oid, o in ordenes.items():
                    if o.get("external_reference") and external_ref.startswith(o.get("external_reference")):
                        # ¡ENCONTRAMOS LA ORDEN!
                        o["pagada"] = True
                        user_token = o.get("user_token")
                        
                        logger.info("Orden %s marcada como pagada | token=%s | external_ref=%s", 
                                    oid, (user_token[:8] if user_token else "?"), external_ref)
                        
                        # 7. NOTIFICAR AL CLIENTE POR SOCKET.IO
                        if user_token and user_token in sesiones_socket:
                            sid = sesiones_socket[user_token].get("sid")
                            if sid:
                                # Enviar evento 'pago_confirmado' solo a ese cliente
                                socketio.emit('pago_confirmado', {
                                    "order_id": oid,
                                    "message": "¡Pago recibido!"
                                }, room=sid)
                        
                        # No break: permitir múltiples coincidencias si existieran
            else:
                logger.warning("Webhook de pago sin external_reference y no se pudo resolver")
        
        return "OK", 200

    except Exception as e:
        logger.exception("Error en /webhook: %s", e)
        return "ERR", 500
```

**Flujo completo del webhook:**

```
1. Usuario paga con app MP
       ↓
2. MP procesa el pago
       ↓
3. MP envía POST a tu /webhook
       ├─ Header: x-hub-signature-256 (firma HMAC)
       └─ Body: {"type": "payment", "data": {"id": "123", "external_reference": "esp32_pago_abc"}}
       ↓
4. Tu backend:
       ├─ Verifica firma HMAC ✓
       ├─ Extrae external_reference
       ├─ Busca orden en memoria
       ├─ Marca como pagada
       └─ Envía evento Socket.IO al cliente
       ↓
5. Frontend recibe 'pago_confirmado'
       ↓
6. Muestra "¡PAGADO!" instantáneamente
```

**¿Por qué `external_reference`?**

Es el "pegamento" entre tu orden y el pago de MP:
- Tú generas: `"esp32_pago_abc123"`
- MP lo guarda en el pago
- Cuando MP envía el webhook, incluye ese external_reference
- Tú buscas qué orden tiene ese external_reference
- Sabes exactamente qué orden fue pagada

### 📊 `GET /orders/<order_id>`

```python
@app.get("/orders/<order_id>")
def get_order_status(order_id):
    """
    Consulta el estado de una orden
    
    Returns:
        JSON con todos los datos de la orden
    """
    o = ordenes.get(order_id)
    if not o:
        return jsonify({"error": "order_id no encontrado"}), 404
    
    return jsonify({
        "order_id": order_id,
        "qr_data": o["qr_data"],
        "expires_at": o["expires_at"],
        "pagada": o["pagada"],
        "mode": o["mode"]
    }), 200
```

---

## Socket.IO Events

### 🔌 `connect`

```python
@socketio.on('connect')
def handle_connect(auth):
    """
    Valida token y establece conexión socket
    
    Args:
        auth: Dict con el token: {"token": "abc-123"}
    
    Returns:
        False si el token es inválido (rechaza conexión)
        None si es válido (acepta conexión)
    """
    token = (auth or {}).get("token") if auth else None
    
    # Validar que el token existe y fue generado antes
    if not token or token not in sesiones_socket:
        logger.warning("Conexión rechazada: token inválido")
        return False  # Rechaza la conexión
    
    # Token válido: guardar session ID
    sid = request.sid  # Session ID único de Socket.IO
    sesiones_socket[token]["sid"] = sid
    sid_to_token[sid] = token  # Mapeo inverso para búsquedas rápidas
    
    logger.info("Cliente conectado | token=%s | sid=%s", token[:8], sid)
    
    # Enviar confirmación al cliente
    emit("connected", {"message": "Conectado al servidor de pagos"})
    return True  # Acepta la conexión
```

**Seguridad:**
- Solo tokens previamente generados con `/generate_token` pueden conectar
- Si el token no existe → rechaza conexión
- Esto previene conexiones no autorizadas

### 🚪 `disconnect`

```python
@socketio.on('disconnect')
def handle_disconnect():
    """
    Limpia sesión al desconectarse
    
    Se ejecuta automáticamente cuando:
    - Cliente cierra la página
    - Conexión se pierde
    - Cliente llama socket.disconnect()
    """
    sid = request.sid
    token_found = sid_to_token.get(sid)
    
    if token_found:
        logger.info("Cliente desconectado | token=%s", token_found[:8])
        
        # Limpiar memoria
        del sesiones_socket[token_found]
        del sid_to_token[sid]
```

### 🎫 `crear_orden` (Socket.IO)

```python
@socketio.on('crear_orden')
def handle_crear_orden(data):
    """
    Crea una orden de pago vía Socket.IO (alternativa a POST /orden)
    
    Args:
        data: Dict con parámetros opcionales:
            {
                "monto": 100,
                "ttl_seconds": 120
            }
    
    Emits:
        - 'orden_creada': Si éxito, con datos del QR
        - 'error': Si falla
    """
    # 1. Obtener token del cliente actual
    token = _get_token_from_sid()
    
    # 2. Validar autenticación
    if not token or token not in sesiones_socket:
        logger.warning("crear_orden rechazado: sin autenticación")
        emit("error", {"message": "No autenticado"})
        return
    
    # 3. Rate limiting básico (máximo 1 orden por segundo)
    sesion = sesiones_socket[token]
    now = datetime.now(timezone.utc)
    if (now - sesion["last_event"]).total_seconds() < 1:
        emit("error", {"message": "Espera antes de crear otra orden"})
        return
    sesion["last_event"] = now
    
    try:
        # 4. Extraer parámetros
        amount = float(data.get("monto", CONFIG["MONTO"]))
        ttl_seconds = int(data.get("ttl_seconds", CONFIG["TTL_SECONDS"]))
        
        # 5. Crear orden con Mercado Pago
        expires_at = _iso_expiration_from_ttl(ttl_seconds)
        
        # external_reference único con parte del token
        ext_ref = f"esp32_pago_{token[:8]}_{uuid.uuid4().hex[:6]}"
        
        url = f"https://api.mercadopago.com/instore/orders/qr/seller/collectors/{COLLECTOR_ID}/pos/{EXTERNAL_POS_ID}/qrs"
        
        body = {
            "external_reference": ext_ref,
            "title": "Acceso",
            "description": "Habilitación de sistema",
            "notification_url": MP_NOTIFICATION_URL,
            "expiration_date": expires_at,
            "total_amount": amount,
            "items": [{
                "title": "Acceso",
                "description": "Habilitación",
                "unit_price": amount,
                "quantity": 1,
                "unit_measure": "unit",
                "category": "others",
                "total_amount": amount
            }]
        }
        
        logger.info("Creando orden MP | monto=%s | ttl=%s", amount, ttl_seconds)
        r = requests.post(url, json=body, headers=HEADERS, timeout=15)
        
        if r.status_code != 201:
            logger.error("Error MP: %s", r.text)
            emit("error", {"message": "Error creando orden en Mercado Pago"})
            return
        
        j = r.json()
        order_id = str(j.get("in_store_order_id"))
        
        # 6. Guardar orden con referencia al usuario
        ordenes[order_id] = {
            "qr_data": j.get("qr_data"),
            "expires_at": expires_at,
            "pagada": False,
            "mode": "dynamic",
            "user_token": token,  # ← IMPORTANTE: Asocia orden con usuario
            "external_reference": ext_ref
        }
        
        # 7. Registrar orden en sesión
        sesion["orders"].append(order_id)
        
        logger.info("Orden creada: %s", order_id)
        
        # 8. Enviar QR por socket AL MISMO CLIENTE
        emit("orden_creada", {
            "order_id": order_id,
            "qr_data": j.get("qr_data"),
            "expires_at": expires_at,
            "ttl_seconds": ttl_seconds,
            "monto": amount
        })
        
    except Exception as e:
        logger.exception("Error en crear_orden: %s", e)
        emit("error", {"message": str(e)})
```

**Ventajas de Socket.IO vs HTTP:**
- ✅ Respuesta inmediata al mismo cliente
- ✅ No necesita polling
- ✅ Conexión persistente (más eficiente)

---

## Flujo de Datos Completo

### Creación de Orden

```
Frontend                     Backend                      Mercado Pago
   │                            │                              │
   ├─ 1. socket.emit           │                              │
   │  ('crear_orden')           │                              │
   │─────────────────────────>  │                              │
   │                            │                              │
   │                            ├─ 2. POST /instore/orders    │
   │                            │─────────────────────────────>│
   │                            │                              │
   │                            │  3. {qr_data, order_id}      │
   │                            │<─────────────────────────────┤
   │                            │                              │
   │                            ├─ 4. Guarda en ordenes{}      │
   │                            │    user_token asociado       │
   │                            │                              │
   │  5. evento 'orden_creada'  │                              │
   │    {qr_data, order_id}     │                              │
   │<───────────────────────────┤                              │
   │                            │                              │
   ├─ 6. Dibuja QR en canvas    │                              │
   │                            │                              │
```

### Procesamiento de Pago

```
Usuario MP App              Frontend                  Backend                  Mercado Pago
      │                        │                         │                          │
      ├─ 1. Escanea QR         │                         │                          │
      │                        │                         │                          │
      ├─ 2. Confirma pago      │                         │                          │
      │────────────────────────────────────────────────────────────────────────────>│
      │                        │                         │                          │
      │                        │                         │  3. Procesa pago         │
      │                        │                         │                          │
      │                        │                         │  4. POST /webhook        │
      │                        │                         │<─────────────────────────┤
      │                        │                         │                          │
      │                        │                         ├─ 5. Verifica firma HMAC  │
      │                        │                         ├─ 6. Busca orden          │
      │                        │                         ├─ 7. Marca pagada=True    │
      │                        │                         │                          │
      │                        │  8. socket.emit         │                          │
      │                        │     'pago_confirmado'   │                          │
      │                        │<────────────────────────┤                          │
      │                        │                         │                          │
      │                        ├─ 9. Muestra ✅ PAGADO   │                          │
      │                        │                         │                          │
```

**Tiempo total**: ~200ms desde que MP envía el webhook hasta que el frontend muestra "PAGADO"

---

## Notas de Producción

### 🔐 Seguridad

1. **HMAC Obligatorio**
   ```python
   # Configurar en local_credentials.json
   "MP_WEBHOOK_SECRET": "tu_secreto_mp"
   ```

2. **HTTPS Requerido**
   - MP solo envía webhooks a HTTPS
   - Usar certificados SSL válidos

3. **Rate Limiting**
   - Implementar límites más estrictos
   - Usar Redis para tracking distribuido

4. **CORS Restrictivo**
   ```python
   CORS(app, origins=["https://tu-dominio.com"])
   ```

### 💾 Base de Datos

Reemplazar diccionarios en memoria:

```python
# En lugar de:
ordenes = {}

# Usar:
from sqlalchemy import create_engine, Column, String, Boolean
# ... definir modelo Order ...
session.add(Order(id=order_id, qr_data=..., pagada=False))
session.commit()
```

### 🚀 WSGI Server

En lugar de `socketio.run()` desarrollo:

```bash
pip install gunicorn eventlet
gunicorn -w 4 -k eventlet -b 0.0.0.0:5000 wsgi:application
```

### 📊 Monitoreo

- **Logs**: Usar `logging` a archivo rotativo
- **Métricas**: Prometheus + Grafana
- **Alertas**: Sentry para errores

---

## Resumen de Variables Críticas

| Variable | Dónde | Propósito |
|----------|-------|-----------|
| `MP_ACCESS_TOKEN` | local_credentials.json | Autenticación con MP |
| `MP_WEBHOOK_SECRET` | local_credentials.json | Verificar firma HMAC |
| `MP_NOTIFICATION_URL` | local_credentials.json | URL donde MP envía webhooks |
| `ordenes` | Memoria | Almacén de órdenes activas |
| `sesiones_socket` | Memoria | Usuarios conectados |
| `external_reference` | Cada orden | Pegamento orden ↔ webhook |

---

**Documento generado para el proyecto de Webhooks Mercado Pago**
