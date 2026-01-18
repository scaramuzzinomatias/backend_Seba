import requests, json

url='http://127.0.0.1:5000/orden'
payload={'monto':1,'mode':'dynamic','ttl_seconds':120,'notification_url':'https://bardic-arnette-procellous.ngrok-free.dev/webhook'}
try:
    r=requests.post(url, json=payload, timeout=30)
    print('status', r.status_code)
    try:
        print(json.dumps(r.json(), indent=2))
    except Exception:
        print(r.text)
except Exception as e:
    print('error', e)
