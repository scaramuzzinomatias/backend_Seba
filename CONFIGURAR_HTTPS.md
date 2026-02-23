# 🔒 Configuración HTTPS para Backend Flask

**Fecha creación**: Enero 2026
**Estado**: Preparado pero no activado (usar HTTP por ahora)

---

## 📋 Resumen

El ESP32 ya tiene soporte HTTPS implementado, pero está **desactivado por defecto** para compatibilidad con el backend actual que usa HTTP. Esta guía explica cómo activar HTTPS cuando sea necesario.

---

## ⚙️ Opción 1: Certificados Autofirmados (Desarrollo/Testing)

### Paso 1: Generar certificados

```bash
# En la carpeta del backend
openssl req -x509 -newkey rsa:4096 -nodes \
  -out cert.pem -keyout key.pem -days 365 \
  -subj "/CN=localhost"
```

### Paso 2: Modificar app.py

```python
# Al final de app.py (línea ~874)
if __name__ == "__main__":
    # HTTPS activado con certificados autofirmados
    socketio.run(
        app,
        host="0.0.0.0",
        port=5000,
        debug=False,
        allow_unsafe_werkzeug=True,
        ssl_context=('cert.pem', 'key.pem')  # ← Agregar esta línea
    )
```

### Paso 3: Configurar ESP32

En el portal web del ESP32 (http://192.168.4.1 o IP del dispositivo):

```
Backend URL: tu_servidor.local  (o IP)
Backend Port: 5000
Use HTTPS: ✓ (marcar checkbox)
Skip SSL Verification: ✓ (necesario para certificados autofirmados)
```

### Verificar funcionamiento

```bash
# Desde el backend
curl -k https://localhost:5000/health
# Debería responder: {"status": "ok", "mercadopago": ...}
```

---

## 🌐 Opción 2: Reverse Proxy con Nginx (Producción Recomendada)

### Paso 1: Instalar Nginx

```bash
sudo apt update
sudo apt install nginx certbot python3-certbot-nginx
```

### Paso 2: Configurar Nginx

Crear `/etc/nginx/sites-available/smartq-backend`:

```nginx
server {
    listen 80;
    server_name tu_dominio.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket support
    location /ws {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

Activar sitio:
```bash
sudo ln -s /etc/nginx/sites-available/smartq-backend /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### Paso 3: Obtener certificado SSL con Let's Encrypt

```bash
sudo certbot --nginx -d tu_dominio.com
```

Certbot configurará automáticamente HTTPS en Nginx.

### Paso 4: Configurar ESP32

```
Backend URL: tu_dominio.com
Backend Port: 443
Use HTTPS: ✓
Skip SSL Verification: ✗ (desmarcar - certificado válido)
```

### Renovación automática

```bash
# Verificar timer de renovación
sudo systemctl status certbot.timer

# Probar renovación manualmente
sudo certbot renew --dry-run
```

---

## 🔐 Opción 3: Cloudflare Tunnel (Más Simple)

Ya está documentado en `GUIA_CLOUDFLARE_TUNNEL.md`, pero resumido:

### Ventajas
- ✅ SSL/TLS gratis y automático
- ✅ Sin abrir puertos en firewall
- ✅ Sin configurar DNS
- ✅ Protección DDoS incluida

### Configuración ESP32

```
Backend URL: tu-tunel.trycloudflare.com
Backend Port: 443
Use HTTPS: ✓
Skip SSL Verification: ✗ (Cloudflare usa certificados válidos)
```

---

## 📝 Configuración Recomendada por Entorno

| Entorno | Método | use_https | skip_ssl_verification |
|---------|--------|-----------|----------------------|
| **Desarrollo Local** | HTTP simple | `false` | `false` |
| **Testing Interno** | Certificados autofirmados | `true` | `true` |
| **Staging** | Nginx + Let's Encrypt | `true` | `false` |
| **Producción** | Nginx + Let's Encrypt o Cloudflare | `true` | `false` |

---

## 🔍 Troubleshooting

### Error: "SSL handshake failed"

**Causa**: Certificado autofirmado pero `skip_ssl_verification = false`
**Solución**: Activar `skip_ssl_verification` en ESP32 o usar certificado válido

### Error: "Connection refused"

**Causa**: Puerto incorrecto o backend no escuchando en HTTPS
**Solución**: Verificar que backend tenga `ssl_context` configurado

### Error: "Certificate verify failed"

**Causa**: Certificado expirado o no trusted
**Solución**: Renovar certificado o activar `skip_ssl_verification` temporalmente

---

## 📊 Impacto en Rendimiento

- **HTTP**: ~50ms latencia promedio
- **HTTPS (local)**: ~60-70ms latencia (+20%)
- **HTTPS (Cloudflare)**: ~80-100ms latencia (+60%)

El incremento es aceptable considerando la mejora en seguridad.

---

## 🎯 Plan de Migración Sugerido

### Fase 1: Preparación (Actual)
- ✅ ESP32 con soporte HTTPS implementado
- ✅ Backend funcionando en HTTP
- ✅ Todo funciona sin cambios

### Fase 2: Testing Interno (1-2 días)
1. Generar certificados autofirmados
2. Activar HTTPS en backend
3. Configurar ESP32: `use_https=true, skip_ssl=true`
4. Probar comunicaciones
5. Verificar logs de encriptación

### Fase 3: Staging (1 semana)
1. Configurar Nginx con Let's Encrypt
2. Apuntar dominio de staging
3. Configurar ESP32: `use_https=true, skip_ssl=false`
4. Pruebas de estrés
5. Verificar renovación de certificados

### Fase 4: Producción
1. Replicar configuración en servidor prod
2. Migrar ESP32s gradualmente
3. Monitorear errores SSL
4. Documentar incidencias

---

## 📚 Referencias

- [Flask SSL Context](https://flask.palletsprojects.com/en/2.3.x/deploying/self-hosted/)
- [Nginx SSL Best Practices](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Let's Encrypt Documentation](https://letsencrypt.org/docs/)
- [ESP32 WiFiClientSecure](https://github.com/espressif/arduino-esp32/tree/master/libraries/WiFiClientSecure)

---

## 🔧 Comandos Útiles

```bash
# Verificar certificado SSL
openssl x509 -in cert.pem -text -noout

# Testear HTTPS endpoint
curl -k -v https://localhost:5000/health

# Ver logs de Nginx SSL
sudo tail -f /var/log/nginx/error.log

# Renovar certificado Let's Encrypt
sudo certbot renew

# Verificar puerto HTTPS escuchando
sudo netstat -tlnp | grep :443
```

---

**Nota Final**: Por ahora seguir usando HTTP. Activar HTTPS solo cuando tengas un entorno de staging/producción con dominio público o necesites probar en entorno controlado.
