#!/usr/bin/env python3
"""Script para configurar webhooks en Mercado Pago"""

import requests
import json

# Cargar credenciales
with open("local_credentials.json", "r") as f:
    creds = json.load(f)

ACCESS_TOKEN = creds["MP_ACCESS_TOKEN"]
WEBHOOK_URL = creds["MP_NOTIFICATION_URL"]

headers = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Content-Type": "application/json",
}

print("=" * 70)
print("CONFIGURACIÓN DE WEBHOOKS - MERCADO PAGO")
print("=" * 70)
print()

# 1. Listar webhooks existentes
print("1. Listando webhooks existentes...")
try:
    response = requests.get("https://api.mercadopago.com/v1/webhooks", headers=headers)

    if response.status_code == 200:
        webhooks = response.json()
        print(f"✓ Se encontraron {len(webhooks)} webhook(s)")
        for i, webhook in enumerate(webhooks, 1):
            print(f"\n  Webhook #{i}:")
            print(f"    ID: {webhook.get('id')}")
            print(f"    URL: {webhook.get('url')}")
            print(f"    Eventos: {', '.join(webhook.get('events', []))}")
            print(f"    Activo: {webhook.get('active')}")
    else:
        print(f"✗ Error al listar webhooks: {response.status_code}")
        print(f"  Respuesta: {response.text}")
except Exception as e:
    print(f"✗ Error: {e}")

print()
print("-" * 70)
print()

# 2. Crear/actualizar webhook
print(f"2. Configurando webhook con URL: {WEBHOOK_URL}")
print()

# Verificar si ya existe un webhook con esta URL
webhook_exists = False
if response.status_code == 200:
    webhooks = response.json()
    for webhook in webhooks:
        if webhook.get("url") == WEBHOOK_URL:
            webhook_exists = True
            webhook_id = webhook.get("id")
            print(f"✓ Webhook ya existe (ID: {webhook_id})")
            break

if not webhook_exists:
    # Crear nuevo webhook
    print("Creando nuevo webhook...")

    webhook_data = {"url": WEBHOOK_URL, "events": ["payment", "merchant_order"]}

    try:
        response = requests.post(
            "https://api.mercadopago.com/v1/webhooks",
            headers=headers,
            json=webhook_data,
        )

        if response.status_code in [200, 201]:
            webhook = response.json()
            print(f"✓ Webhook creado exitosamente!")
            print(f"  ID: {webhook.get('id')}")
            print(f"  URL: {webhook.get('url')}")
            print(f"  Eventos: {', '.join(webhook.get('events', []))}")
        else:
            print(f"✗ Error al crear webhook: {response.status_code}")
            print(f"  Respuesta: {response.text}")
    except Exception as e:
        print(f"✗ Error: {e}")
else:
    print("No es necesario crear uno nuevo.")

print()
print("=" * 70)
print("CONFIGURACIÓN COMPLETADA")
print("=" * 70)
print()
print("URLs del sistema:")
print(f"  Backend Flask: http://127.0.0.1:5000")
print(f"  Ngrok público: {WEBHOOK_URL.replace('/webhook', '')}")
print(f"  Webhook URL: {WEBHOOK_URL}")
print()
