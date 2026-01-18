import json, requests, sys

# Cargar token desde local_credentials.json
with open('local_credentials.json','r',encoding='utf-8') as f:
    creds = json.load(f)
ACCESS_TOKEN = creds.get('MP_ACCESS_TOKEN')
COLLECTOR_ID = creds.get('MP_COLLECTOR_ID')

if not ACCESS_TOKEN:
    print('no_access_token')
    sys.exit(1)

HEADERS = {'Authorization': f'Bearer {ACCESS_TOKEN}', 'Content-Type':'application/json'}

endpoints = [
    'https://api.mercadopago.com/pos',
    f'https://api.mercadopago.com/collectors/{COLLECTOR_ID}/pos',
    f'https://api.mercadopago.com/collectors/{COLLECTOR_ID}/devices',
    f'https://api.mercadopago.com/collectors/{COLLECTOR_ID}/pos?limit=50',
    f'https://api.mercadopago.com/pos?collector_id={COLLECTOR_ID}',
    f'https://api.mercadopago.com/merchant_orders?collector_id={COLLECTOR_ID}&limit=1',
    'https://api.mercadopago.com/pos/search',
]

for ep in endpoints:
    try:
        r = requests.get(ep, headers=HEADERS, timeout=15)
        print('\n===', ep, '=>', r.status_code)
        text = r.text
        # show up to 2000 chars to avoid flooding
        print(text[:2000])
    except Exception as e:
        print('\n===', ep, '=> error', e)

# Try to fetch /pos/{id} if a POS id was guessed from environment
maybe_pos = creds.get('MP_POS_ID')
if maybe_pos:
    try:
        r = requests.get(f'https://api.mercadopago.com/pos/{maybe_pos}', headers=HEADERS, timeout=15)
        print('\n=== pos lookup /pos/{} =>'.format(maybe_pos), r.status_code)
        print(r.text[:2000])
    except Exception as e:
        print('pos lookup error', e)

print('\nDone')
