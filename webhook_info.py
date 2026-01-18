#!/usr/bin/env python3
"""Script para mostrar instrucciones de configuración de webhooks en Mercado Pago"""

import json

# Cargar credenciales
with open("local_credentials.json", "r") as f:
    creds = json.load(f)

WEBHOOK_URL = creds["MP_NOTIFICATION_URL"]

print()
print("=" * 80)
print(" CONFIGURACIÓN DE WEBHOOKS - MERCADO PAGO")
print("=" * 80)
print()
print("IMPORTANTE: Los webhooks de Mercado Pago se configuran desde el panel web")
print()
print("Pasos para configurar el webhook:")
print()
print("  1. Ingresa a: https://www.mercadopago.com.ar/developers/panel/app")
print("  2. Selecciona tu aplicación")
print("  3. Ve a 'Webhooks' en el menú lateral")
print("  4. Haz clic en 'Configurar notificaciones'")
print("  5. Selecciona el evento 'Payments'")
print(f"  6. Ingresa esta URL: {WEBHOOK_URL}")
print("  7. (Opcional) Configura un 'Webhook secret' para mayor seguridad")
print("  8. Guarda los cambios")
print()
print("=" * 80)
print()
print("URLS ACTUALES DEL SISTEMA:")
print()
print(f"  🌐 Backend Flask (local):    http://127.0.0.1:5000")
print(f"  🌍 Ngrok (público):          {WEBHOOK_URL.replace('/webhook', '')}")
print(f"  📡 Webhook URL:              {WEBHOOK_URL}")
print()
print("=" * 80)
print()
print("VERIFICACIÓN:")
print()

# Verificar que el backend esté funcionando
import requests

try:
    response = requests.get("http://127.0.0.1:5000/health", timeout=2)
    if response.status_code == 200:
        print("  ✓ Flask está corriendo correctamente")
    else:
        print(f"  ⚠ Flask respondió con código: {response.status_code}")
except Exception as e:
    print(f"  ✗ Flask NO está corriendo - Inicia el servidor primero")

try:
    ngrok_url = WEBHOOK_URL.replace("/webhook", "")
    response = requests.get(ngrok_url, timeout=5)
    print(f"  ✓ Ngrok está funcionando correctamente")
except Exception as e:
    print(f"  ✗ Ngrok NO es accesible - Verifica que esté corriendo")

print()
print("=" * 80)
