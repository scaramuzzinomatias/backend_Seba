# app.py
from flask import Flask, request, jsonify, render_template, session
from flask_socketio import SocketIO, emit, disconnect
from flask_sock import Sock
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

app = Flask(__name__, template_folder="templates")
CORS(app)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
# Permitir sobrescribir el modo asíncrono mediante variable de entorno (p.ej. 'eventlet') para producción
async_mode = os.environ.get("ASYNC_MODE", None)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=async_mode)
sock = Sock(app)  # WebSocket simple para ESP32

# Configuración de logging temprana para que el loader pueda registrar
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger("app")


def _load_local_credentials(path: str = "local_credentials.json"):
    """Cargar credenciales locales desde un JSON y establecerlas en las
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


# Cargar credenciales locales si existen (no sobreescribe vars de entorno existentes)
_load_local_credentials()


def _verify_webhook_signature(payload_bytes: bytes, headers: dict) -> bool:
    """Verifica la firma del webhook usando HMAC-SHA256 si `MP_WEBHOOK_SECRET` está configurado.

    Soporta varios nombres de cabecera comunes y formatos hex o base64. Si no
    hay secreto configurado, la verificación se omite (devuelve True).
    """
    secret = os.environ.get("MP_WEBHOOK_SECRET")
    if not secret:
        return True

    # posibles nombres de header (comprobar variantes en minúsculas/título)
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
        # also try title-case variants
        if name.title() in headers:
            sig_header = headers.get(name.title())
            break

    if not sig_header:
        logger.warning("Header de firma del webhook no encontrado; rechazando")
        return False

    # calcular HMAC-SHA256 esperado
    mac = hmac.new(secret.encode(), msg=payload_bytes, digestmod=hashlib.sha256)
    expected_bytes = mac.digest()
    expected_hex = expected_bytes.hex()
    expected_b64 = base64.b64encode(expected_bytes).decode()
    # Formatos aceptados: hex crudo, base64 o con prefijo 'sha256=' + hex
    sig_val = sig_header.strip()
    # Comparaciones seguras en tiempo constante
    try:
        if (
            hmac.compare_digest(sig_val, expected_hex)
            or hmac.compare_digest(sig_val, expected_b64)
            or hmac.compare_digest(sig_val, f"sha256={expected_hex}")
        ):
            return True
        # admitir encabezado con prefijo
        if sig_val.startswith("sha256=") and hmac.compare_digest(
            sig_val[7:], expected_hex
        ):
            return True
    except Exception:
        pass

    logger.warning("Webhook signature mismatch")
    return False


# ========= Configuración Mercado Pago =========
# Las credenciales deben proporcionarse vía variables de entorno o
# mediante el archivo `local_credentials.json` (no se sobrescriben vars ya establecidas).
ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN")
HEADERS = {"Content-Type": "application/json"}
if ACCESS_TOKEN:
    HEADERS["Authorization"] = f"Bearer {ACCESS_TOKEN}"

COLLECTOR_ID = os.environ.get("MP_COLLECTOR_ID")
EXTERNAL_STORE_ID = os.environ.get("MP_EXTERNAL_STORE_ID")
EXTERNAL_POS_ID = os.environ.get("MP_EXTERNAL_POS_ID")
POS_ID = os.environ.get("MP_POS_ID")

# ========= Configuración de la aplicación =========
# Edita estos valores para cambiar monto y tiempo de validez
CONFIG = {
    "MONTO": 1,  # Monto en pesos
    "TTL_SECONDS": 60,  # Tiempo de validez en segundos
}

# URL que Mercado Pago usará para enviar webhooks. Para pruebas locales
# puedes apuntar a tu ngrok público (p.ej. https://xxxxx.ngrok.io/webhook).
MP_NOTIFICATION_URL = os.environ.get(
    "MP_NOTIFICATION_URL", "http://127.0.0.1:5000/webhook"
)

# ========= Almacenamiento en memoria de órdenes =========
# order_id -> {"qr_data": str, "expires_at": str ISO, "pagada": bool, "mode": "dynamic"/"fixed", "user_token": str}
ordenes = {}

# ========= Almacenamiento de sesiones socket =========
# token -> {"sid": socket_id, "orders": [order_ids], "last_event": timestamp}
sesiones_socket = {}

# ========= Almacenamiento de ESP32 conectados =========
# order_id -> {"sid": socket_id, "device_id": str}
esp32_sockets = {}
# WebSocket simple para ESP32 (no Socket.IO)
esp32_ws_connections = {}  # order_id -> websocket object


# ========= Funciones auxiliares =========
def _iso_expiration_from_ttl(ttl_seconds: int) -> str:
    # Asegura un TTL mínimo y devuelve la fecha de expiración en formato ISO UTC
    if ttl_seconds is None or ttl_seconds < 1:
        ttl_seconds = 1
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(ttl_seconds))
    return expires_at.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _bad(resp: requests.Response):
    try:
        return jsonify({"error": True, "details": resp.json()}), resp.status_code
    except Exception:
        return jsonify({"error": True, "details": resp.text}), resp.status_code


# ========= Rutas Frontend =========
@app.get("/")
def home():
    return render_template("index.html")


@app.get("/generate_token")
def generate_token():
    """Genera un token único para el cliente"""
    token = str(uuid.uuid4())
    sesiones_socket[token] = {
        "sid": None,
        "orders": [],
        "last_event": datetime.now(timezone.utc),
    }
    logger.info("Token generado: %s", token[:8])
    return jsonify({"token": token}), 200


# ========= Crear orden =========
@app.post("/orden")
def crear_orden():
    try:
        data_in = request.get_json(silent=True) or {}
        amount = float(data_in.get("monto", 100.0))
        mode = (data_in.get("mode") or "dynamic").lower()
        ttl_seconds = int(data_in.get("ttl_seconds") or 120)

        # Identificación del dispositivo (nuevo)
        device_id = data_in.get("device_id", "unknown")
        device_name = data_in.get("device_name", "")

        logger.info(
            "Orden desde dispositivo %s (%s) - Monto: %.2f",
            device_id,
            device_name or "sin nombre",
            amount,
        )

        expires_at = _iso_expiration_from_ttl(ttl_seconds)

        if mode == "dynamic":
            url = f"https://api.mercadopago.com/instore/orders/qr/seller/collectors/{COLLECTOR_ID}/pos/{EXTERNAL_POS_ID}/qrs"
            # usar external_reference único para poder correlacionar webhooks
            external_reference = f"esp32_pago_{uuid.uuid4().hex[:8]}"
            body = {
                "external_reference": external_reference,
                "title": "Acceso",
                "description": "Habilitación de sistema",
                "notification_url": MP_NOTIFICATION_URL,
                "expiration_date": expires_at,
                "total_amount": amount,
                "items": [
                    {
                        "title": "Acceso",
                        "description": "Habilitación",
                        "unit_price": amount,
                        "quantity": 1,
                        "unit_measure": "unit",
                        "category": "others",
                        "total_amount": amount,
                    }
                ],
            }
            logger.info(
                "Enviando a MP | expiration_date=%s | body=%s", expires_at, body
            )

            r = requests.post(url, json=body, headers=HEADERS, timeout=15)
            if r.status_code == 201:
                j = r.json()
                order_id = str(j.get("in_store_order_id"))
                # Guardar en memoria, incluyendo external_reference y device info
                ordenes[order_id] = {
                    "qr_data": j.get("qr_data"),
                    "expires_at": expires_at,
                    "pagada": False,
                    "mode": "dynamic",
                    "external_reference": external_reference,
                    "device_id": device_id,
                    "device_name": device_name,
                }
                return (
                    jsonify(
                        {
                            "mode": "dynamic",
                            "in_store_order_id": order_id,
                            "qr_data": j.get("qr_data"),
                            "expires_at": expires_at,
                            "ttl_seconds": ttl_seconds,
                        }
                    ),
                    201,
                )
            return _bad(r)

        elif mode == "fixed":
            url = f"https://api.mercadopago.com/instore/qr/seller/collectors/{COLLECTOR_ID}/stores/{EXTERNAL_STORE_ID}/pos/{EXTERNAL_POS_ID}/orders"
            body = {
                "external_reference": "esp32_pago",
                "title": "Acceso",
                "description": "Habilitación v2",
                "notification_url": MP_NOTIFICATION_URL,
                "expiration_date": expires_at,
                "total_amount": amount,
                "items": [
                    {
                        "title": "Acceso",
                        "description": "Habilitación",
                        "unit_price": amount,
                        "quantity": 1,
                        "unit_measure": "unit",
                        "category": "others",
                        "total_amount": amount,
                    }
                ],
            }
            r = requests.put(url, json=body, headers=HEADERS, timeout=15)
            if r.status_code == 204:
                static_qr = None
                try:
                    pos = requests.get(
                        f"https://api.mercadopago.com/pos/{POS_ID}",
                        headers=HEADERS,
                        timeout=10,
                    )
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
                    "external_reference": body.get("external_reference"),
                    "device_id": device_id,
                    "device_name": device_name,
                }

                return (
                    jsonify(
                        {
                            "mode": "fixed",
                            "status": "pushed_to_static_qr",
                            "static_qr_data": static_qr,
                            "expires_at": expires_at,
                            "ttl_seconds": ttl_seconds,
                            "order_id": order_id,
                        }
                    ),
                    200,
                )
            return _bad(r)
        else:
            return (
                jsonify(
                    {"error": True, "details": "mode must be 'dynamic' or 'fixed'"}
                ),
                400,
            )

    except Exception as e:
        logger.exception("Error en /orden: %s", e)
        return jsonify({"error": True, "details": str(e)}), 500


@app.post("/webhook")
def webhook():
    try:
        payload_bytes = request.get_data() or b""
        # verificar firma si aplica
        if not _verify_webhook_signature(payload_bytes, dict(request.headers)):
            return "Forbidden", 403

        try:
            payload = json.loads(payload_bytes.decode("utf-8")) if payload_bytes else {}
        except Exception:
            payload = request.get_json(silent=True) or {}
        logger.info("Webhook recibido: %s", payload)

        # Extraemos datos y tipo de evento
        data = payload.get("data") or {}
        external_ref = data.get("external_reference")
        tipo = payload.get("type") or payload.get("topic")

        # Si no tenemos external_reference, intentar resolverlo mediante el id del pago
        if not external_ref and data.get("id"):
            pid = data.get("id")
            try:
                rpay = requests.get(
                    f"https://api.mercadopago.com/v1/payments/{pid}",
                    headers=HEADERS,
                    timeout=10,
                )
                if rpay.status_code == 200:
                    payj = rpay.json()
                    # buscar en varias ubicaciones posibles
                    external_ref = payj.get("external_reference") or (
                        payj.get("order") or {}
                    ).get("external_reference")
            except Exception as e:
                logger.warning("No se pudo obtener payment %s: %s", pid, e)

        # Como fallback, intentar merchant_order si id presente
        if not external_ref and data.get("id"):
            mid = data.get("id")
            try:
                rmo = requests.get(
                    f"https://api.mercadopago.com/merchant_orders/{mid}",
                    headers=HEADERS,
                    timeout=10,
                )
                if rmo.status_code == 200:
                    moj = rmo.json()
                    external_ref = moj.get("external_reference")
            except Exception as e:
                logger.warning("No se pudo obtener merchant_order %s: %s", mid, e)

        # Marcamos la orden como pagada si coincide
        if tipo and "payment" in tipo:
            if external_ref:
                # Buscar la orden que tenga ese external_reference
                for oid, o in ordenes.items():
                    if o.get("external_reference") and external_ref.startswith(
                        o.get("external_reference")
                    ):
                        o["pagada"] = True
                        user_token = o.get("user_token")
                        logger.info(
                            "Orden %s marcada como pagada | token=%s | external_ref=%s",
                            oid,
                            (user_token[:8] if user_token else "?"),
                            external_ref,
                        )
                        # Notificar por socket al cliente web
                        if user_token and user_token in sesiones_socket:
                            sid = sesiones_socket[user_token].get("sid")
                            if sid:
                                socketio.emit(
                                    "pago_confirmado",
                                    {"order_id": oid, "message": "¡Pago recibido!"},
                                    room=sid,
                                )
                        # Notificar a ESP32 si está conectado esperando esta orden
                        if oid in esp32_sockets:
                            esp32_sid = esp32_sockets[oid]["sid"]
                            socketio.emit(
                                "payment_confirmed",
                                {"order_id": oid, "status": "paid"},
                                room=esp32_sid,
                            )
                            logger.info(
                                "Notificación enviada a ESP32 (Socket.IO) | order_id=%s",
                                oid,
                            )
                        # Notificar a ESP32 vía WebSocket simple
                        if oid in esp32_ws_connections:
                            try:
                                esp32_ws_connections[oid].send(
                                    json.dumps(
                                        {
                                            "event": "payment_confirmed",
                                            "order_id": oid,
                                            "status": "paid",
                                        }
                                    )
                                )
                                logger.info(
                                    "Notificación enviada a ESP32 (WebSocket) | order_id=%s",
                                    oid,
                                )
                            except Exception as ws_err:
                                logger.error(
                                    "Error enviando notificación WebSocket a ESP32: %s",
                                    ws_err,
                                )
                                # Limpiar conexión muerta
                                if oid in esp32_ws_connections:
                                    del esp32_ws_connections[oid]
                        # no break; permitir múltiples coincidencias si existieran
            else:
                logger.warning(
                    "Webhook de pago sin external_reference y no se pudo resolver"
                )
        return "OK", 200

    except Exception as e:
        logger.exception("Error en /webhook: %s", e)
        return "ERR", 500


# ========= Endpoints para Consultar Estado =========
@app.get("/orden/<order_id>")
def get_orden(order_id):
    o = ordenes.get(order_id)
    if not o:
        return jsonify({"error": "order_id no encontrado"}), 404
    return jsonify(
        {"qr_data": o["qr_data"], "expires_at": o["expires_at"], "pagada": o["pagada"]}
    )


@app.get("/orders/<order_id>")
def get_order_status(order_id):
    """Endpoint para consultar estado de una orden"""
    o = ordenes.get(order_id)
    if not o:
        return jsonify({"error": "order_id no encontrado"}), 404
    return (
        jsonify(
            {
                "order_id": order_id,
                "qr_data": o["qr_data"],
                "expires_at": o["expires_at"],
                "pagada": o["pagada"],
                "mode": o["mode"],
            }
        ),
        200,
    )


@app.get("/orden_pagada/<order_id>")
def orden_pagada(order_id):
    # Obtener device_id del query param (opcional)
    device_id = request.args.get("device_id", "unknown")

    o = ordenes.get(order_id)
    if not o:
        logger.debug("Consulta orden %s desde %s: not found", order_id, device_id)
        return "pending"

    status = "paid" if o["pagada"] else "pending"
    logger.debug("Consulta orden %s desde %s: %s", order_id, device_id, status)
    return status


# ========= Otros endpoints =========
@app.get("/merchant_order/<order_id>")
def get_merchant_order(order_id):
    try:
        url = f"https://api.mercadopago.com/merchant_orders/{order_id}"
        r = requests.get(url, headers=HEADERS, timeout=10)
        return (r.json(), r.status_code) if r.content else ("", r.status_code)
    except Exception as e:
        logger.exception("Error consultando merchant_order %s: %s", order_id, e)
        return jsonify({"error": True, "details": str(e)}), 500


@app.get("/health")
def health():
    """Endpoint de health check que verifica disponibilidad de Mercado Pago"""
    # Verificar si tenemos configuración básica
    if not ACCESS_TOKEN or not COLLECTOR_ID:
        return (
            jsonify(
                {
                    "status": "error",
                    "mercadopago": False,
                    "message": "Credenciales de Mercado Pago no configuradas",
                }
            ),
            503,
        )

    # Intentar hacer una consulta simple a la API de Mercado Pago para verificar conectividad
    try:
        # Usar el endpoint /users/me que es ligero y verifica el token
        url = "https://api.mercadopago.com/users/me"
        r = requests.get(url, headers=HEADERS, timeout=3)

        mp_disponible = r.status_code == 200

        return jsonify({"status": "ok", "mercadopago": mp_disponible}), 200

    except requests.exceptions.Timeout:
        logger.warning("Health check: Timeout al conectar con Mercado Pago")
        return jsonify({"status": "ok", "mercadopago": False}), 200

    except Exception as e:
        logger.error("Health check: Error al verificar Mercado Pago: %s", str(e))
        return jsonify({"status": "ok", "mercadopago": False}), 200


# ========= Almacenamiento de sesiones socket (sid -> token) =========
# Para acceder al token desde el sid después de conectarse
sid_to_token = {}


# ========= Socket.IO Events =========
@socketio.on("connect")
def handle_connect(auth):
    """Valida token y establece conexión socket"""
    token = (auth or {}).get("token") if auth else None

    if not token or token not in sesiones_socket:
        logger.warning("Conexión rechazada: token inválido")
        return False

    sid = request.sid
    sesiones_socket[token]["sid"] = sid
    sid_to_token[sid] = token  # Guardar mapeo sid -> token
    logger.info("Cliente conectado | token=%s | sid=%s", token[:8], sid)
    emit("connected", {"message": "Conectado al servidor de pagos"})
    return True


@socketio.on("disconnect")
def handle_disconnect():
    """Limpia sesión al desconectarse"""
    sid = request.sid
    token_found = sid_to_token.get(sid)

    if token_found:
        logger.info("Cliente desconectado | token=%s", token_found[:8])
        del sesiones_socket[token_found]
        del sid_to_token[sid]


def _get_token_from_sid():
    """Obtiene el token a partir del sid actual"""
    sid = request.sid
    return sid_to_token.get(sid)


@socketio.on("crear_orden")
def handle_crear_orden(data):
    """Crea una orden de pago"""
    token = _get_token_from_sid()

    # Validar autenticación
    if not token or token not in sesiones_socket:
        logger.warning("crear_orden rechazado: sin autenticación")
        emit("error", {"message": "No autenticado"})
        return

    # Rate limiting básico (máximo 1 orden por segundo)
    sesion = sesiones_socket[token]
    now = datetime.now(timezone.utc)
    if (now - sesion["last_event"]).total_seconds() < 1:
        emit("error", {"message": "Espera antes de crear otra orden"})
        return
    sesion["last_event"] = now

    try:
        amount = float(data.get("monto", CONFIG["MONTO"]))
        ttl_seconds = int(data.get("ttl_seconds", CONFIG["TTL_SECONDS"]))

        # Crear orden con Mercado Pago
        expires_at = _iso_expiration_from_ttl(ttl_seconds)
        # crear external_reference único con token para poder mapear webhooks
        ext_ref = f"esp32_pago_{token[:8]}_{uuid.uuid4().hex[:6]}"
        url = f"https://api.mercadopago.com/instore/orders/qr/seller/collectors/{COLLECTOR_ID}/pos/{EXTERNAL_POS_ID}/qrs"
        body = {
            "external_reference": ext_ref,
            "title": "Acceso",
            "description": "Habilitación de sistema",
            "notification_url": MP_NOTIFICATION_URL,
            "expiration_date": expires_at,
            "total_amount": amount,
            "items": [
                {
                    "title": "Acceso",
                    "description": "Habilitación",
                    "unit_price": amount,
                    "quantity": 1,
                    "unit_measure": "unit",
                    "category": "others",
                    "total_amount": amount,
                }
            ],
        }

        logger.info("Creando orden MP | monto=%s | ttl=%s", amount, ttl_seconds)
        r = requests.post(url, json=body, headers=HEADERS, timeout=15)

        if r.status_code != 201:
            logger.error("Error MP: %s", r.text)
            emit("error", {"message": "Error creando orden en Mercado Pago"})
            return

        j = r.json()
        order_id = str(j.get("in_store_order_id"))

        # Guardar orden con referencia al usuario y external_reference
        ordenes[order_id] = {
            "qr_data": j.get("qr_data"),
            "expires_at": expires_at,
            "pagada": False,
            "mode": "dynamic",
            "user_token": token,
            "external_reference": ext_ref,
        }

        # Registrar orden en sesión
        sesion["orders"].append(order_id)

        logger.info("Orden creada: %s", order_id)

        # Enviar QR por socket
        emit(
            "orden_creada",
            {
                "order_id": order_id,
                "qr_data": j.get("qr_data"),
                "expires_at": expires_at,
                "ttl_seconds": ttl_seconds,
                "monto": amount,
            },
        )

    except Exception as e:
        logger.exception("Error en crear_orden: %s", e)
        emit("error", {"message": str(e)})


@socketio.on("consultar_orden")
def handle_consultar_orden(data):
    """Consulta estado de una orden (solo el propietario puede verla)"""
    token = _get_token_from_sid()
    order_id = data.get("order_id")

    # Validar autenticación
    if not token or token not in sesiones_socket:
        emit("error", {"message": "No autenticado"})
        return

    # Validar que la orden pertenece al usuario
    if order_id not in ordenes:
        emit("error", {"message": "Orden no encontrada"})
        return

    if ordenes[order_id]["user_token"] != token:
        logger.warning("Acceso denegado a orden: %s", order_id)
        emit("error", {"message": "Acceso denegado"})
        return
    # Enviar estado de la orden al propietario
    o = ordenes[order_id]
    emit(
        "estado_orden",
        {"order_id": order_id, "pagada": o["pagada"], "expires_at": o["expires_at"]},
    )


# ======= Endpoint de prueba para marcar orden como pagada (solo testing) ======
@app.post("/test_payment")
def test_payment():
    """Marca una orden como pagada para pruebas locales."""
    try:
        data = request.get_json(silent=True) or {}
        order_id = data.get("order_id")
        if not order_id:
            return jsonify({"error": "order_id missing"}), 400

        o = ordenes.get(order_id)
        if not o:
            return jsonify({"error": "order_id not found"}), 404

        o["pagada"] = True
        user_token = o.get("user_token")
        # Notificar por socket si el usuario está conectado
        if user_token and user_token in sesiones_socket:
            sid = sesiones_socket[user_token].get("sid")
            if sid:
                socketio.emit(
                    "pago_confirmado",
                    {"order_id": order_id, "message": "Pago simulado (testing)"},
                    room=sid,
                )

        return jsonify({"ok": True, "order_id": order_id}), 200
    except Exception as e:
        logger.exception("Error en /test_payment: %s", e)
        return jsonify({"error": True, "details": str(e)}), 500


@app.post("/test_create_order")
def test_create_order():
    """Crea una orden falsa en memoria para pruebas locales."""
    try:
        data = request.get_json(silent=True) or {}
        order_id = data.get("order_id") or f"test_{uuid.uuid4()}"
        monto = float(data.get("monto", CONFIG.get("MONTO", 1)))
        ttl_seconds = int(data.get("ttl_seconds", CONFIG.get("TTL_SECONDS", 60)))
        expires_at = _iso_expiration_from_ttl(ttl_seconds)

        # assign an external_reference for testing too
        external_reference = (
            data.get("external_reference") or f"esp32_pago_{uuid.uuid4().hex[:8]}"
        )
        ordenes[order_id] = {
            "qr_data": "TEST_QR_DATA",
            "expires_at": expires_at,
            "pagada": False,
            "mode": "test",
            "user_token": data.get("user_token"),
            "external_reference": external_reference,
        }

        return (
            jsonify({"ok": True, "order_id": order_id, "expires_at": expires_at}),
            201,
        )
    except Exception as e:
        logger.exception("Error en /test_create_order: %s", e)
        return jsonify({"error": True, "details": str(e)}), 500


# ========= Socket.IO Events para ESP32 =========
@socketio.on("esp32_register")
def handle_esp32_register(data):
    """Registra un ESP32 para recibir notificaciones de una orden específica"""
    try:
        order_id = data.get("order_id")
        device_id = data.get("device_id", "unknown")

        if not order_id:
            emit("error", {"message": "order_id requerido"})
            return

        # Verificar que la orden existe
        if order_id not in ordenes:
            emit("error", {"message": "order_id no encontrado"})
            return

        sid = request.sid
        esp32_sockets[order_id] = {"sid": sid, "device_id": device_id}

        logger.info(
            "ESP32 registrado | order_id=%s | device_id=%s | sid=%s",
            order_id,
            device_id,
            sid,
        )

        # Verificar si ya está pagada
        if ordenes[order_id].get("pagada"):
            emit("payment_confirmed", {"order_id": order_id, "status": "paid"})
            logger.info(
                "Orden ya pagada, notificando inmediatamente | order_id=%s", order_id
            )
        else:
            emit(
                "registered",
                {"order_id": order_id, "message": "Esperando confirmación de pago"},
            )

    except Exception as e:
        logger.exception("Error en esp32_register: %s", e)
        emit("error", {"message": str(e)})


@socketio.on("esp32_disconnect")
def handle_esp32_disconnect(data):
    """Desregistra un ESP32"""
    try:
        order_id = data.get("order_id")
        if order_id and order_id in esp32_sockets:
            del esp32_sockets[order_id]
            logger.info("ESP32 desregistrado | order_id=%s", order_id)
    except Exception as e:
        logger.exception("Error en esp32_disconnect: %s", e)


# ========= WebSocket simple para ESP32 =========
@sock.route("/ws/esp32")
def esp32_websocket(ws):
    """Endpoint WebSocket simple para ESP32 usando ArduinoWebsockets"""
    order_id = None
    try:
        logger.info("ESP32 WebSocket conectado")

        while True:
            message = ws.receive()
            if message is None:
                break

            try:
                data = json.loads(message)
                event = data.get("event")

                if event == "register":
                    order_id = data.get("order_id")
                    if order_id:
                        esp32_ws_connections[order_id] = ws
                        logger.info("ESP32 registrado vía WS | order_id=%s", order_id)
                        ws.send(
                            json.dumps({"event": "registered", "order_id": order_id})
                        )
                    else:
                        ws.send(
                            json.dumps(
                                {"event": "error", "message": "order_id requerido"}
                            )
                        )

                elif event == "ping":
                    ws.send(json.dumps({"event": "pong"}))

            except json.JSONDecodeError:
                logger.warning("Mensaje WebSocket inválido recibido")
                ws.send(json.dumps({"event": "error", "message": "JSON inválido"}))

    except Exception as e:
        logger.exception("Error en WebSocket ESP32: %s", e)
    finally:
        # Limpiar conexión
        if order_id and order_id in esp32_ws_connections:
            del esp32_ws_connections[order_id]
            logger.info("ESP32 WebSocket desconectado | order_id=%s", order_id)


# ========= Main =========

# (removed stray code)

# ========= Main =========
if __name__ == "__main__":
    # Para usar WSS (WebSocket Secure) en producción, configura:
    # - SSL certificates (certfile, keyfile)
    # - socketio.run(app, ..., ssl_context=('cert.pem', 'key.pem'))
    socketio.run(
        app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True
    )
