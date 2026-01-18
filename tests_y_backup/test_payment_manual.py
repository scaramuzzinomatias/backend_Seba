#!/usr/bin/env python3
"""
Script para simular un pago manualmente
Uso: Primero crea una orden en el navegador, copia el order_id de los logs,
luego ejecuta este script pasando el order_id
"""

import requests
import sys
import json

BASE_URL = "http://localhost:5000"

if len(sys.argv) < 2:
    print("Uso: python test_payment_manual.py <order_id>")
    print("\nEjemplo:")
    print("  python test_payment_manual.py 966e8184-1b70-4eef-bf3e-802c45784c9d")
    sys.exit(1)

order_id = sys.argv[1]

print(f"Simulando pago para orden: {order_id}")
print(f"Enviando solicitud a {BASE_URL}/test_payment")

try:
    response = requests.post(
        f"{BASE_URL}/test_payment",
        json={"order_id": order_id},
        timeout=5
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Respuesta: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 200:
        print("\n✓ Pago simulado exitosamente!")
        print("Deberías ver la animación de '¡PAGADO!' en el navegador")
    else:
        print("\n✗ Error en la simulación del pago")
        
except requests.exceptions.ConnectionError:
    print("✗ Error: No se puede conectar al servidor en http://localhost:5000")
    print("Asegúrate de que el servidor está ejecutándose")
except Exception as e:
    print(f"✗ Error: {e}")
