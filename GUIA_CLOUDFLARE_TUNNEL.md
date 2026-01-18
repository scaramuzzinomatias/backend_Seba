# Guía de Configuración - Cloudflare Tunnel

Esta guía te ayudará a configurar Cloudflare Tunnel para exponer tu backend Flask con tu propio dominio (`api.ieasrl.ar`) sin afectar la configuración actual de Nextcloud.

---

## Requisitos Previos

- ✅ Cuenta de Cloudflare creada
- ✅ Dominio `ieasrl.ar` disponible
- ✅ Flask corriendo en `localhost:5000`
- ✅ Acceso de administrador en Windows

---

## Paso 1: Agregar Dominio a Cloudflare

### 1.1. En el Dashboard de Cloudflare:
1. Clic en **"Add a site"** o **"Agregar un sitio"**
2. Ingresa tu dominio: `ieasrl.ar`
3. Selecciona el plan **Free** (gratuito)
4. Clic en **"Continue"**

### 1.2. Configurar Nameservers:
Cloudflare te mostrará 2 nameservers, algo como:
```
aldo.ns.cloudflare.com
bella.ns.cloudflare.com
```

**IMPORTANTE:** Anota estos nameservers.

### 1.3. Actualizar en tu Registrador:
1. Ve al panel de control donde compraste el dominio (ej: NIC Argentina, GoDaddy, etc.)
2. Busca la sección **"DNS"** o **"Nameservers"**
3. Reemplaza los nameservers actuales por los de Cloudflare
4. Guarda los cambios

### 1.4. Esperar propagación:
- Vuelve a Cloudflare y clic en **"Done, check nameservers"**
- La propagación puede tardar entre 5 minutos y 24 horas
- Recibirás un email cuando esté activo

**✓ CHECKPOINT:** Tu dominio debe aparecer como "Active" en Cloudflare.

---

## Paso 2: Descargar e Instalar cloudflared

### 2.1. Descargar cloudflared:
1. Ve a: https://github.com/cloudflare/cloudflared/releases/latest
2. Descarga el archivo: `cloudflared-windows-amd64.exe`

### 2.2. Crear carpeta y mover el archivo:
```powershell
# Crear carpeta
New-Item -Path "C:\cloudflared" -ItemType Directory -Force

# Mover el archivo descargado a esa carpeta y renombrarlo
Move-Item -Path "$env:USERPROFILE\Downloads\cloudflared-windows-amd64.exe" -Destination "C:\cloudflared\cloudflared.exe"
```

**✓ CHECKPOINT:** Debes tener el archivo en `C:\cloudflared\cloudflared.exe`

---

## Paso 3: Autenticar cloudflared

### 3.1. Abrir PowerShell como Administrador:
- Busca "PowerShell" en el menú inicio
- Clic derecho → **"Ejecutar como administrador"**

### 3.2. Navegar a la carpeta:
```powershell
cd C:\cloudflared
```

### 3.3. Autenticar:
```powershell
.\cloudflared.exe tunnel login
```

Esto abrirá tu navegador automáticamente.

### 3.4. En el navegador:
1. Inicia sesión en Cloudflare (si no lo estás)
2. Selecciona el dominio **`ieasrl.ar`**
3. Clic en **"Authorize"** o **"Autorizar"**
4. Verás un mensaje: "You have successfully authorized cloudflared"

### 3.5. Verificar en PowerShell:
Deberías ver un mensaje como:
```
You have successfully logged in.
```

**✓ CHECKPOINT:** Autenticación exitosa.

---

## Paso 4: Crear el Túnel

### 4.1. Crear túnel:
En PowerShell (misma ventana):
```powershell
.\cloudflared.exe tunnel create mp-backend
```

### 4.2. Anotar información:
Verás una salida como esta:
```
Tunnel credentials written to C:\Users\TU_USUARIO\.cloudflared\abc123-def456-ghi789.json
Created tunnel mp-backend with id abc123-def456-ghi789
```

**IMPORTANTE:** Anota:
- **Tunnel ID:** `abc123-def456-ghi789` (tu ID será diferente)
- **Ruta del archivo de credenciales:** Algo como `C:\Users\TU_USUARIO\.cloudflared\abc123-def456-ghi789.json`

**✓ CHECKPOINT:** Túnel creado, tienes el ID y la ruta del archivo.

---

## Paso 5: Crear Archivo de Configuración

### 5.1. Crear el archivo config.yml:
Abre Notepad o VS Code y crea un archivo llamado `config.yml` con este contenido:

```yaml
tunnel: PONER-AQUI-TU-TUNNEL-ID
credentials-file: C:\Users\TU_USUARIO\.cloudflared\TU-TUNNEL-ID.json

ingress:
  - hostname: api.ieasrl.ar
    service: http://localhost:5000
  - service: http_status:404
```

### 5.2. Reemplazar valores:
- Reemplaza `PONER-AQUI-TU-TUNNEL-ID` con el Tunnel ID del paso 4.2
- Reemplaza `TU_USUARIO` con tu usuario de Windows
- Reemplaza `TU-TUNNEL-ID.json` con el nombre del archivo de credenciales

**Ejemplo real:**
```yaml
tunnel: abc123-def456-ghi789
credentials-file: C:\Users\mscaramuzzino\.cloudflared\abc123-def456-ghi789.json

ingress:
  - hostname: api.ieasrl.ar
    service: http://localhost:5000
  - service: http_status:404
```

### 5.3. Guardar archivo:
Guarda el archivo como: `C:\cloudflared\config.yml`

**✓ CHECKPOINT:** Archivo `config.yml` creado y guardado.

---

## Paso 6: Configurar DNS

### 6.1. Crear registro DNS automáticamente:
En PowerShell:
```powershell
.\cloudflared.exe tunnel route dns mp-backend api.ieasrl.ar
```

Deberías ver:
```
Successfully created DNS route for api.ieasrl.ar
```

### 6.2. Verificar en Cloudflare Dashboard:
1. Ve a tu dominio en Cloudflare
2. Clic en **"DNS"** en el menú lateral
3. Deberías ver un nuevo registro:
   - **Type:** CNAME
   - **Name:** api
   - **Content:** `abc123-def456-ghi789.cfargotunnel.com`
   - **Proxy status:** Proxied (nube naranja)

**✓ CHECKPOINT:** Registro DNS creado.

---

## Paso 7: Iniciar el Túnel (Primera Prueba)

### 7.1. Asegurarte que Flask esté corriendo:
En otra terminal PowerShell:
```powershell
cd "c:\Users\mscaramuzzino\OneDrive - Ingenieros Electronicos Asociados S.R.L\Documentos\PROYECTOS\Mercado Pago\SmartQ - Vending - Soft"
& ".\.venv\Scripts\python.exe" app.py
```

Debes ver:
```
* Running on http://127.0.0.1:5000
```

### 7.2. Iniciar el túnel:
En la terminal PowerShell de administrador (en `C:\cloudflared`):
```powershell
.\cloudflared.exe tunnel --config C:\cloudflared\config.yml run mp-backend
```

### 7.3. Verificar conexión:
Deberías ver mensajes como:
```
2026-01-17 ... INF Connection registered connIndex=0
2026-01-17 ... INF Connection registered connIndex=1
...
```

**IMPORTANTE:** NO cierres esta ventana, el túnel debe quedar corriendo.

### 7.4. Probar en el navegador:
Abre tu navegador y ve a:
```
https://api.ieasrl.ar
```

Deberías ver tu aplicación Flask funcionando.

**✓ CHECKPOINT:** Túnel funcionando correctamente.

---

## Paso 8: Configurar como Servicio de Windows (Opcional pero Recomendado)

Para que el túnel se inicie automáticamente con Windows:

### 8.1. Instalar como servicio:
En PowerShell (como administrador):
```powershell
.\cloudflared.exe service install
```

### 8.2. Iniciar el servicio:
```powershell
.\cloudflared.exe service start
```

### 8.3. Verificar que esté corriendo:
```powershell
Get-Service -Name cloudflared
```

Debe mostrar:
```
Status: Running
```

**✓ CHECKPOINT:** Servicio instalado y corriendo.

---

## Paso 9: Actualizar Configuración del Proyecto

### 9.1. Actualizar local_credentials.json:
Abre el archivo `local_credentials.json` y cambia:
```json
{
  "MP_NOTIFICATION_URL": "https://api.ieasrl.ar/webhook"
}
```

### 9.2. Actualizar webhook en Mercado Pago:
1. Ve a: https://www.mercadopago.com.ar/developers/panel/app
2. Selecciona tu aplicación
3. Ve a **"Webhooks"**
4. Actualiza la URL a: `https://api.ieasrl.ar/webhook`
5. Guarda los cambios

**✓ CHECKPOINT:** Configuración completada.

---

## Comandos Útiles

### Ver estado del túnel:
```powershell
.\cloudflared.exe tunnel info mp-backend
```

### Ver túneles disponibles:
```powershell
.\cloudflared.exe tunnel list
```

### Detener el servicio:
```powershell
.\cloudflared.exe service stop
```

### Reiniciar el servicio:
```powershell
.\cloudflared.exe service stop
.\cloudflared.exe service start
```

### Ver logs del servicio:
```powershell
Get-EventLog -LogName Application -Source cloudflared -Newest 50
```

---

## Solución de Problemas

### Problema: "Connection refused" al acceder a api.ieasrl.ar
**Solución:**
- Verifica que Flask esté corriendo en `localhost:5000`
- Reinicia el túnel

### Problema: El túnel no se conecta
**Solución:**
- Verifica el archivo `config.yml` (indentación YAML correcta)
- Verifica que el Tunnel ID sea correcto
- Verifica que la ruta del archivo de credenciales sea correcta

### Problema: DNS no resuelve
**Solución:**
- Espera 5-10 minutos para propagación DNS
- Verifica en Cloudflare Dashboard que el registro CNAME exista
- Usa `nslookup api.ieasrl.ar` para verificar

---

## URLs Finales

Una vez configurado, tendrás:

- **Backend local:** http://127.0.0.1:5000
- **Backend público:** https://api.ieasrl.ar
- **Webhook Mercado Pago:** https://api.ieasrl.ar/webhook
- **Nextcloud:** https://ieasrl.ar (sin cambios)

---

## Resumen de Archivos Importantes

```
C:\cloudflared\
├── cloudflared.exe                          # Ejecutable
└── config.yml                               # Configuración del túnel

C:\Users\TU_USUARIO\.cloudflared\
└── abc123-def456-ghi789.json                # Credenciales del túnel
```

---

## Notas Finales

✅ **Ventajas de esta configuración:**
- URL permanente con tu dominio
- SSL/HTTPS gratis automático
- No necesitas abrir puertos en el router
- No afecta a Nextcloud
- Se inicia automáticamente con Windows

⚠ **Importante:**
- No borres el archivo de credenciales (`.json`)
- No compartas el Tunnel ID públicamente
- Mantén el servicio corriendo para que el webhook funcione

---

**¿Necesitas ayuda?**
Si tienes problemas en algún paso, revisa la sección de "Solución de Problemas" o pide ayuda específica sobre el paso que te está causando dificultades.
