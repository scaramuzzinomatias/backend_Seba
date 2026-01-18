"""
Script de prueba para simular webhooks de Mercado Pago
"""
import requests
import json
import hmac
import hashlib

# URL del webhook (local o pública de ngrok)
WEBHOOK_URL = "https://bardic-arnette-procellous.ngrok-free.dev/webhook"
# Para pruebas locales: WEBHOOK_URL = "http://127.0.0.1:5000/webhook"

# Secreto para firmar webhooks (opcional, solo si MP_WEBHOOK_SECRET está configurado)
WEBHOOK_SECRET = None  # Cambiar a tu secreto si usas firma HMAC

def enviar_webhook_pago(external_reference="esp32_pago_test", payment_id="12345678"):
    """
    Simula un webhook de pago aprobado de Mercado Pago
    """
    payload = {
        "type": "payment",
        "data": {
            "id": payment_id,
            "external_reference": external_reference
        }
    }
    
    payload_bytes = json.dumps(payload).encode('utf-8')
    headers = {"Content-Type": "application/json"}
    
    # Si hay secreto configurado, firmar el payload
    if WEBHOOK_SECRET:
        mac = hmac.new(
            WEBHOOK_SECRET.encode(),
            msg=payload_bytes,
            digestmod=hashlib.sha256
        )
        signature = f"sha256={mac.hexdigest()}"
        headers["x-hub-signature-256"] = signature
        print(f"✓ Firma HMAC generada: {signature[:20]}...")
    else:
        print("⚠ Sin firma HMAC (MP_WEBHOOK_SECRET no configurado)")
    
    print(f"\n📤 Enviando webhook a: {WEBHOOK_URL}")
    print(f"📦 Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(
            WEBHOOK_URL,
            data=payload_bytes,
            headers=headers,
            timeout=10
        )
        
        print(f"\n✅ Respuesta: {response.status_code}")
        if response.text:
            print(f"📄 Contenido: {response.text}")
        
        return response.status_code == 200
        
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error al enviar webhook: {e}")
        return False


def enviar_webhook_merchant_order(external_reference="esp32_pago_test", order_id="98765432"):
    """
    Simula un webhook de merchant_order de Mercado Pago
    """
    payload = {
        "type": "merchant_order",
        "data": {
            "id": order_id,
            "external_reference": external_reference
        }
    }
    
    payload_bytes = json.dumps(payload).encode('utf-8')
    headers = {"Content-Type": "application/json"}
    
    if WEBHOOK_SECRET:
        mac = hmac.new(
            WEBHOOK_SECRET.encode(),
            msg=payload_bytes,
            digestmod=hashlib.sha256
        )
        signature = f"sha256={mac.hexdigest()}"
        headers["x-hub-signature-256"] = signature
    
    print(f"\n📤 Enviando webhook merchant_order a: {WEBHOOK_URL}")
    print(f"📦 Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(
            WEBHOOK_URL,
            data=payload_bytes,
            headers=headers,
            timeout=10
        )
        
        print(f"\n✅ Respuesta: {response.status_code}")
        if response.text:
            print(f"📄 Contenido: {response.text}")
        
        return response.status_code == 200
        
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error al enviar webhook: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("🧪 PRUEBA DE WEBHOOKS - MERCADO PAGO")
    print("=" * 60)
    
    # Ejemplo 1: Webhook de pago
    print("\n[TEST 1] Webhook de pago aprobado")
    print("-" * 60)
    enviar_webhook_pago(
        external_reference="esp32_pago_abc123",
        payment_id="12345678"
    )
    
    # Ejemplo 2: Webhook de merchant_order
    print("\n\n[TEST 2] Webhook de merchant_order")
    print("-" * 60)
    enviar_webhook_merchant_order(
        external_reference="esp32_pago_abc123",
        order_id="98765432"
    )
    
    print("\n" + "=" * 60)
    print("✓ Pruebas completadas")
    print("=" * 60)
    print("\nRevisa los logs de app.py para ver si los webhooks fueron procesados.")
    print("Si creaste una orden con external_reference 'esp32_pago_abc123',")
    print("debería marcarse como pagada.")
