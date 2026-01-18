import requests, sys, time

time.sleep(1)
try:
    t = requests.get('http://127.0.0.1:4040/api/tunnels', timeout=5).json()
except Exception as e:
    print('error_api', e)
    sys.exit(1)

if not t.get('tunnels'):
    print('no_tunnels')
    sys.exit(2)

url = None
for x in t.get('tunnels', []):
    if x.get('proto') == 'https':
        url = x.get('public_url')
        break
if not url:
    url = t['tunnels'][0].get('public_url')
print('ngrok_url', url)
notif = url + '/webhook'
print('notification_url', notif)
print('creating order...')
try:
    r = requests.post('http://127.0.0.1:5000/orden', json={'monto':1,'mode':'dynamic','ttl_seconds':120,'notification_url':notif}, timeout=30)
    print('status', r.status_code)
    print(r.text)
except Exception as e:
    print('order_error', e)
    sys.exit(3)
