#MP_ACCESS_TOKEN = "APP_USR-1187469416947302-092715-7fcb492a656ac447ec7563ab6c2daa09-1154625699"

import requests
from datetime import datetime, timedelta

# ---------------------------
# CONFIGURACIÓN
# ---------------------------
MP_ACCESS_TOKEN = "APP_USR-1187469416947302-092715-7fcb492a656ac447ec7563ab6c2daa09-1154625699"
MP_EXTERNAL_STORE_ID = "store_001"
MP_EXTERNAL_POS_ID = "pos_001"

# Productos de prueba
ITEMS = [
    {"title": "Producto 1", "quantity": 1, "unit_price": 100},
    {"title": "Producto 2", "quantity": 2, "unit_price": 50}
]

BASE_URL = "https://api.mercadopago.com"
HEADERS = {"Authorization": f"Bearer {MP_ACCESS_TOKEN}", "Content-Type": "application/json"}
ENV_FILE = ".env"

# ---------------------------
# FUNCIONES AUXILIARES
# ---------------------------
def abort(msg):
    print(f"\n❌ {msg}")
    exit(1)

def save_env(vars_dict):
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        for k, v in vars_dict.items():
            f.write(f"{k}={v}\n")
    print(f"\n✅ Variables guardadas en {ENV_FILE}")

def get_test_user():
    """Obtiene collector_id del sandbox test user"""
    res = requests.get(f"{BASE_URL}/users/me", headers=HEADERS)
    if res.status_code != 200:
        abort(f"Error obteniendo test user: {res.text}")
    user = res.json()
    return user.get("id")

# ---------------------------
# SCRIPT PRINCIPAL
# ---------------------------
def main():
    vars_env = {}

    # --- Test user sandbox ---
    collector_id = get_test_user()
    print(f"✔ Collector ID sandbox: {collector_id}")
    vars_env["MP_ACCESS_TOKEN"] = MP_ACCESS_TOKEN
    vars_env["MP_COLLECTOR_ID"] = str(collector_id)

    # --- Crear store (sandbox) con ubicación mínima válida ---
    store_payload = {
        "name": "Tienda Sandbox",
        "external_id": MP_EXTERNAL_STORE_ID,
        "location": {
            "zip_code": "1414",
            "street_name": "Av. Test",
            "street_number": 123,
            "city_name": "Palermo",
            "state_name": "CABA",
            "country_id": "AR"
        }
    }
    res = requests.post(f"{BASE_URL}/users/{collector_id}/stores", headers=HEADERS, json=store_payload)
    if res.status_code not in (200, 201):
        abort(f"Error creando store: {res.text}")
    store_id = res.json()["id"]
    print(f"✔ Store creada | ID: {store_id}")
    vars_env["MP_EXTERNAL_STORE_ID"] = MP_EXTERNAL_STORE_ID

    # --- Crear POS (sandbox) ---
    pos_payload = {"name": "Caja Sandbox", "external_id": MP_EXTERNAL_POS_ID, "store_id": store_id}
    res = requests.post(f"{BASE_URL}/pos", headers=HEADERS, json=pos_payload)
    if res.status_code not in (200, 201):
        abort(f"Error creando POS: {res.text}")
    pos_id = res.json()["id"]
    print(f"✔ POS creado | ID: {pos_id}")
    vars_env["MP_EXTERNAL_POS_ID"] = MP_EXTERNAL_POS_ID
    vars_env["MP_POS_ID"] = str(pos_id)

    # --- Crear Preference de checkout ---
    preference_payload = {
        "items": ITEMS,
        "back_urls": {
            "success": "https://www.tu-sitio.com/success",
            "failure": "https://www.tu-sitio.com/failure",
            "pending": "https://www.tu-sitio.com/pending"
        },
        "auto_return": "approved"
    }
    res = requests.post(f"{BASE_URL}/checkout/preferences", headers=HEADERS, json=preference_payload)
    if res.status_code not in (200, 201):
        abort(f"Error creando preference: {res.text}")
    preference = res.json()
    preference_id = preference.get("id")
    init_point = preference.get("init_point")
    print(f"✔ Preference creada | ID: {preference_id}")
    print(f"   URL checkout sandbox: {init_point}")
    vars_env["MP_PREFERENCE_ID"] = preference_id
    vars_env["MP_PREFERENCE_INIT_POINT"] = init_point

    # --- Crear QR dinámico ---
    qr_payload = {
        "collector_id": collector_id,
        "store_id": store_id,
        "pos_id": pos_id,
        "transaction_amount": sum(i["quantity"] * i["unit_price"] for i in ITEMS),
        "external_reference": f"TEST_QR_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "expiration_date": (datetime.now() + timedelta(days=7)).isoformat()
    }
    res = requests.post(f"{BASE_URL}/point_of_sale/dynamic_qr", headers=HEADERS, json=qr_payload)
    if res.status_code not in (200, 201):
        abort(f"Error creando QR dinámico: {res.text}")
    qr_data = res.json()
    qr_id = qr_data.get("id")
    qr_url = qr_data.get("qr_code_url") or qr_data.get("qr_code_base64")
    print(f"✔ QR dinámico creado | ID: {qr_id}")
    print(f"   URL/QR Base64: {qr_url}")
    vars_env["MP_DYNAMIC_QR_ID"] = qr_id
    vars_env["MP_DYNAMIC_QR_URL"] = qr_url

    # --- Guardar variables en .env ---
    save_env(vars_env)
    print("\n🎉 Flujo sandbox definitivo listo para testeo!")

# ---------------------------
# EJECUCIÓN
# ---------------------------
if __name__ == "__main__":
    main()
