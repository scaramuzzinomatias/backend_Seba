"""
Script completo de prueba end-to-end del sistema de webhooks
Crea una orden, simula un webhook y verifica el estado
"""
import requests
import json
import time
import sys

BASE_URL = "http://127.0.0.1:5000"
WEBHOOK_URL = "https://bardic-arnette-procellous.ngrok-free.dev/webhook"

def print_section(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)

def check_server():
    """Verifica que el servidor Flask esté corriendo"""
    try:
        r = requests.get(f"{BASE_URL}/health", timeout=3)
        if r.status_code == 200:
            print("✅ Servidor Flask está corriendo")
            return True
    except:
        pass
    print("❌ Servidor Flask no está corriendo")
    print("   Por favor inicia Flask con: .\\start_flask.ps1")
    return False

def create_test_order():
    """Crea una orden de prueba"""
    print("\n📦 Creando orden de prueba...")
    
    external_ref = f"esp32_pago_test_{int(time.time())}"
    
    try:
        r = requests.post(
            f"{BASE_URL}/test_create_order",
            json={
                "monto": 100,
                "external_reference": external_ref
            },
            timeout=10
        )
        
        if r.status_code == 201:
            data = r.json()
            order_id = data.get("order_id")
            print(f"✅ Orden creada exitosamente")
            print(f"   Order ID: {order_id}")
            print(f"   External Reference: {external_ref}")
            print(f"   Expira: {data.get('expires_at')}")
            return order_id, external_ref
        else:
            print(f"❌ Error al crear orden: {r.status_code}")
            print(f"   Respuesta: {r.text}")
            return None, None
            
    except Exception as e:
        print(f"❌ Error de conexión: {e}")
        return None, None

def check_order_status(order_id):
    """Consulta el estado de una orden"""
    try:
        r = requests.get(f"{BASE_URL}/orders/{order_id}", timeout=5)
        if r.status_code == 200:
            data = r.json()
            pagada = data.get("pagada")
            status_icon = "✅" if pagada else "⏳"
            status_text = "PAGADA" if pagada else "PENDIENTE"
            print(f"{status_icon} Estado: {status_text}")
            return pagada
        else:
            print(f"❌ Error al consultar orden: {r.status_code}")
            return None
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

def send_webhook(external_ref, payment_id="12345678"):
    """Envía un webhook simulado"""
    print(f"\n🔔 Enviando webhook...")
    
    payload = {
        "type": "payment",
        "data": {
            "id": payment_id,
            "external_reference": external_ref
        }
    }
    
    # Intentar con URL pública primero, luego local
    urls_to_try = [WEBHOOK_URL, f"{BASE_URL}/webhook"]
    
    for url in urls_to_try:
        try:
            print(f"   Intentando: {url}")
            r = requests.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            if r.status_code == 200:
                print(f"✅ Webhook enviado exitosamente a {url}")
                print(f"   Respuesta: {r.text}")
                return True
            else:
                print(f"⚠️  Status {r.status_code}: {r.text}")
                
        except Exception as e:
            print(f"⚠️  Error con {url}: {e}")
            continue
    
    print("❌ No se pudo enviar el webhook a ninguna URL")
    return False

def run_full_test():
    """Ejecuta el test completo"""
    print_section("🧪 PRUEBA END-TO-END DEL SISTEMA DE WEBHOOKS")
    
    # 1. Verificar servidor
    print_section("PASO 1: Verificar servidor Flask")
    if not check_server():
        return False
    
    # 2. Crear orden
    print_section("PASO 2: Crear orden de prueba")
    order_id, external_ref = create_test_order()
    
    if not order_id:
        print("\n❌ No se pudo crear la orden. Abortando test.")
        return False
    
    # 3. Verificar estado inicial
    print_section("PASO 3: Verificar estado inicial")
    print(f"📊 Consultando orden {order_id}...")
    pagada = check_order_status(order_id)
    
    if pagada:
        print("⚠️  La orden ya está marcada como pagada (inesperado)")
    
    # 4. Enviar webhook
    print_section("PASO 4: Simular webhook de Mercado Pago")
    webhook_sent = send_webhook(external_ref)
    
    if not webhook_sent:
        print("\n⚠️  El webhook no se envió correctamente")
        print("    Verifica que ngrok esté corriendo y la URL sea correcta")
    
    # 5. Verificar estado final
    print_section("PASO 5: Verificar estado después del webhook")
    time.sleep(1)  # Pequeña pausa para procesamiento
    print(f"📊 Consultando orden {order_id}...")
    pagada_final = check_order_status(order_id)
    
    # 6. Resultado
    print_section("📊 RESULTADO DEL TEST")
    
    if pagada_final:
        print("✅ ¡TEST EXITOSO!")
        print("   La orden fue marcada como pagada correctamente")
        print(f"   Order ID: {order_id}")
        print(f"   External Reference: {external_ref}")
        return True
    else:
        print("❌ TEST FALLIDO")
        print("   La orden no fue marcada como pagada")
        print("\n🔍 Posibles causas:")
        print("   • El webhook no llegó al servidor")
        print("   • La external_reference no coincide")
        print("   • Error en el procesamiento del webhook")
        print("\n💡 Revisa los logs de Flask para más detalles")
        return False

def test_webhook_only():
    """Solo prueba el envío de webhook sin crear orden"""
    print_section("🧪 PRUEBA SIMPLE DE WEBHOOK")
    
    if not check_server():
        return False
    
    print("\n🔔 Enviando webhook de prueba genérico...")
    external_ref = "esp32_pago_generic_test"
    
    if send_webhook(external_ref):
        print("\n✅ Webhook enviado correctamente")
        print("   Revisa los logs de Flask para ver si fue procesado")
        return True
    else:
        print("\n❌ No se pudo enviar el webhook")
        return False

if __name__ == "__main__":
    print("\n" + "🚀 " * 35)
    print("   SISTEMA DE PRUEBAS - WEBHOOKS MERCADO PAGO")
    print("🚀 " * 35)
    
    if len(sys.argv) > 1 and sys.argv[1] == "--webhook-only":
        success = test_webhook_only()
    else:
        success = run_full_test()
    
    print("\n" + "=" * 70)
    if success:
        print("  ✅ Todas las pruebas pasaron correctamente")
    else:
        print("  ❌ Algunas pruebas fallaron")
    print("=" * 70 + "\n")
    
    sys.exit(0 if success else 1)
