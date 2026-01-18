import json, requests
creds = json.load(open('local_credentials.json'))
print('Using token:', (creds.get('MP_ACCESS_TOKEN') or '')[:16] + '...')
headers = {'Authorization': 'Bearer ' + creds.get('MP_ACCESS_TOKEN'), 'Content-Type':'application/json'}
try:
    r = requests.get('https://api.mercadopago.com/users/me', headers=headers, timeout=10)
    print('status code:', r.status_code)
    try:
        print('json:', r.json())
    except Exception:
        print('text:', r.text[:500])
except Exception as e:
    print('error:', e)
