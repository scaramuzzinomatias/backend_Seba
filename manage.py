#!/usr/bin/env python3
"""
Script de gestión para el sistema de webhooks de Mercado Pago
Reemplazo en Python del manage_webhooks.ps1

Uso:
    python manage.py start    # Inicia ngrok y Flask
    python manage.py stop     # Detiene todo
    python manage.py status   # Muestra estado
    python manage.py test     # Ejecuta pruebas
"""

import sys
import os
import time
import subprocess
import requests
import signal
import psutil
from pathlib import Path

# Colores para terminal
class Colors:
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    GRAY = '\033[90m'
    END = '\033[0m'
    BOLD = '\033[1m'

def print_color(text, color):
    """Imprime texto con color"""
    print(f"{color}{text}{Colors.END}")

def print_banner():
    """Muestra el banner del programa"""
    print()
    print_color("=" * 70, Colors.CYAN)
    print_color("  GESTOR DE WEBHOOKS - MERCADO PAGO", Colors.YELLOW)
    print_color("=" * 70, Colors.CYAN)
    print()

def check_ngrok_running():
    """Verifica si ngrok está corriendo"""
    try:
        response = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=2)
        return response.status_code == 200
    except:
        return False

def check_flask_running():
    """Verifica si Flask está corriendo"""
    try:
        response = requests.get("http://127.0.0.1:5000/health", timeout=2)
        return response.status_code == 200
    except:
        return False

def get_ngrok_url():
    """Obtiene la URL pública de ngrok"""
    try:
        response = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=2)
        data = response.json()
        for tunnel in data.get('tunnels', []):
            if tunnel.get('proto') == 'https':
                return tunnel.get('public_url')
    except:
        pass
    return None

def show_status():
    """Muestra el estado del sistema"""
    print()
    print_color("Estado del sistema:", Colors.YELLOW)
    print("-" * 70)
    
    # Estado de ngrok
    ngrok_running = check_ngrok_running()
    if ngrok_running:
        url = get_ngrok_url()
        print_color("  [OK] Ngrok: ", Colors.GREEN, end="")
        print("Corriendo")
        print_color(f"     URL: {url}", Colors.CYAN)
    else:
        print_color("  [X] Ngrok: ", Colors.RED, end="")
        print("Detenido")
    
    # Estado de Flask
    flask_running = check_flask_running()
    if flask_running:
        print_color("  [OK] Flask: ", Colors.GREEN, end="")
        print("Corriendo")
        print_color("     URL: http://127.0.0.1:5000", Colors.CYAN)
    else:
        print_color("  [X] Flask: ", Colors.RED, end="")
        print("Detenido")
    
    # Credenciales
    if Path("local_credentials.json").exists():
        print_color("  [OK] Credenciales: ", Colors.GREEN, end="")
        print("Configuradas")
    else:
        print_color("  [X] Credenciales: ", Colors.RED, end="")
        print("No encontradas")
    
    print("-" * 70)
    print()

def start_ngrok():
    """Inicia ngrok en background"""
    print_color("\n[1/2] Iniciando ngrok...", Colors.CYAN)
    
    if check_ngrok_running():
        print_color("  [!] Ngrok ya esta corriendo", Colors.YELLOW)
        return None
    
    # Determinar el ejecutable de ngrok
    ngrok_path = Path("ngrok3/ngrok.exe")
    if not ngrok_path.exists():
        ngrok_path = Path("ngrok.exe")
    
    if not ngrok_path.exists():
        print_color("  [X] ngrok.exe no encontrado", Colors.RED)
        return None
    
    # Iniciar ngrok en background
    try:
        # En Windows, usar CREATE_NEW_CONSOLE para que se abra en ventana separada
        if sys.platform == "win32":
            CREATE_NEW_CONSOLE = 0x00000010
            process = subprocess.Popen(
                [str(ngrok_path), "http", "5000"],
                creationflags=CREATE_NEW_CONSOLE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        else:
            process = subprocess.Popen(
                [str(ngrok_path), "http", "5000"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        
        # Esperar a que inicie
        print("  Esperando a que ngrok inicie", end="", flush=True)
        for _ in range(10):
            time.sleep(1)
            print(".", end="", flush=True)
            if check_ngrok_running():
                print()
                url = get_ngrok_url()
                print_color(f"  [OK] Ngrok iniciado: {url}", Colors.GREEN)
                
                # Actualizar local_credentials.json
                update_credentials_with_url(url)
                return process
        
        print()
        print_color("  [X] Timeout esperando ngrok", Colors.RED)
        return None
        
    except Exception as e:
        print_color(f"  [X] Error iniciando ngrok: {e}", Colors.RED)
        return None

def update_credentials_with_url(ngrok_url):
    """Actualiza local_credentials.json con la URL de ngrok"""
    import json
    
    creds_file = Path("local_credentials.json")
    if not creds_file.exists():
        return
    
    try:
        with open(creds_file, 'r', encoding='utf-8') as f:
            creds = json.load(f)
        
        webhook_url = f"{ngrok_url}/webhook"
        creds['MP_NOTIFICATION_URL'] = webhook_url
        
        with open(creds_file, 'w', encoding='utf-8') as f:
            json.dump(creds, f, indent=2, ensure_ascii=False)
        
        print_color(f"  [OK] Actualizado MP_NOTIFICATION_URL: {webhook_url}", Colors.GREEN)
    except Exception as e:
        print_color(f"  [!] No se pudo actualizar credenciales: {e}", Colors.YELLOW)

def start_flask():
    """Inicia Flask en background"""
    print_color("\n[2/2] Iniciando Flask...", Colors.CYAN)
    
    if check_flask_running():
        print_color("  [!] Flask ya esta corriendo", Colors.YELLOW)
        return None
    
    # Determinar el ejecutable de Python
    python_path = Path(".venv/Scripts/python.exe")
    if not python_path.exists():
        python_path = Path("python")
    
    try:
        # En Windows, usar CREATE_NEW_CONSOLE para ventana separada
        if sys.platform == "win32":
            CREATE_NEW_CONSOLE = 0x00000010
            process = subprocess.Popen(
                [str(python_path), "app.py"],
                creationflags=CREATE_NEW_CONSOLE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        else:
            process = subprocess.Popen(
                [str(python_path), "app.py"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        
        # Esperar a que inicie
        print("  Esperando a que Flask inicie", end="", flush=True)
        for _ in range(15):
            time.sleep(1)
            print(".", end="", flush=True)
            if check_flask_running():
                print()
                print_color("  [OK] Flask iniciado correctamente", Colors.GREEN)
                return process
        
        print()
        print_color("  [X] Timeout esperando Flask", Colors.RED)
        return None
        
    except Exception as e:
        print_color(f"  [X] Error iniciando Flask: {e}", Colors.RED)
        return None

def start_all():
    """Inicia todos los servicios"""
    print_color("\nIniciando servicios...", Colors.YELLOW)
    
    # Verificar credenciales
    if not Path("local_credentials.json").exists():
        print_color("[X] Error: local_credentials.json no encontrado", Colors.RED)
        return
    
    # Iniciar ngrok
    ngrok_process = start_ngrok()
    
    # Iniciar Flask
    flask_process = start_flask()
    
    # Mostrar resumen
    print()
    print_color("=" * 70, Colors.GREEN)
    print_color("  Sistema iniciado", Colors.GREEN)
    print_color("=" * 70, Colors.GREEN)
    
    show_status()
    
    print_color("\nProximos pasos:", Colors.YELLOW)
    print("  1. Ejecuta pruebas: python manage.py test")
    print("  2. O abre el navegador en: http://127.0.0.1:5000")
    print()
    
    # Guardar PIDs para poder detener después
    save_pids(ngrok_process, flask_process)

def save_pids(ngrok_process, flask_process):
    """Guarda los PIDs de los procesos"""
    pids = {}
    if ngrok_process:
        pids['ngrok'] = ngrok_process.pid
    if flask_process:
        pids['flask'] = flask_process.pid
    
    if pids:
        import json
        with open('.processes.json', 'w') as f:
            json.dump(pids, f)

def load_pids():
    """Carga los PIDs guardados"""
    import json
    try:
        with open('.processes.json', 'r') as f:
            return json.load(f)
    except:
        return {}

def stop_all():
    """Detiene todos los servicios"""
    print_color("\nDeteniendo servicios...", Colors.YELLOW)
    
    stopped_count = 0
    
    # Intentar cargar PIDs guardados
    pids = load_pids()
    
    # Detener Flask
    print_color("\n[1/2] Deteniendo Flask...", Colors.CYAN)
    if 'flask' in pids:
        try:
            process = psutil.Process(pids['flask'])
            process.terminate()
            process.wait(timeout=5)
            print_color("  [OK] Flask detenido", Colors.GREEN)
            stopped_count += 1
        except:
            pass
    
    # Buscar y detener procesos de Flask por nombre
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = proc.info.get('cmdline') or []
            if any('app.py' in str(arg) for arg in cmdline):
                proc.terminate()
                proc.wait(timeout=5)
                print_color(f"  [OK] Flask detenido (PID {proc.pid})", Colors.GREEN)
                stopped_count += 1
        except:
            pass
    
    # Detener ngrok
    print_color("\n[2/2] Deteniendo ngrok...", Colors.CYAN)
    if 'ngrok' in pids:
        try:
            process = psutil.Process(pids['ngrok'])
            process.terminate()
            process.wait(timeout=5)
            print_color("  [OK] Ngrok detenido", Colors.GREEN)
            stopped_count += 1
        except:
            pass
    
    # Buscar y detener procesos de ngrok por nombre
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            if 'ngrok' in proc.info['name'].lower():
                proc.terminate()
                proc.wait(timeout=5)
                print_color(f"  [OK] Ngrok detenido (PID {proc.pid})", Colors.GREEN)
                stopped_count += 1
        except:
            pass
    
    if stopped_count == 0:
        print_color("  [!] No se encontraron procesos corriendo", Colors.YELLOW)
    else:
        print_color(f"\n[OK] {stopped_count} servicio(s) detenido(s)", Colors.GREEN)
    
    # Limpiar archivo de PIDs
    try:
        Path('.processes.json').unlink()
    except:
        pass
    
    print()

def run_tests():
    """Ejecuta las pruebas end-to-end"""
    print_color("\nEjecutando pruebas end-to-end...", Colors.YELLOW)
    print()
    
    if not check_flask_running():
        print_color("[X] Flask no esta corriendo", Colors.RED)
        print_color("   Ejecuta: python manage.py start", Colors.YELLOW)
        return
    
    # Ejecutar tests
    python_path = Path(".venv/Scripts/python.exe")
    if not python_path.exists():
        python_path = "python"
    
    subprocess.call([str(python_path), "test_e2e.py"])

def show_help():
    """Muestra la ayuda"""
    print_color("\nUso:", Colors.YELLOW)
    print("  python manage.py start    # Inicia ngrok y Flask")
    print("  python manage.py stop     # Detiene todo")
    print("  python manage.py status   # Muestra estado")
    print("  python manage.py test     # Ejecuta pruebas")
    print()

def main():
    """Función principal"""
    if len(sys.argv) < 2:
        print_banner()
        show_help()
        show_status()
        return
    
    command = sys.argv[1].lower()
    
    if command == "start":
        print_banner()
        start_all()
    elif command == "stop":
        print_banner()
        stop_all()
    elif command == "status":
        print_banner()
        show_status()
    elif command == "test":
        print_banner()
        run_tests()
    else:
        print_banner()
        print_color(f"Comando desconocido: {command}", Colors.RED)
        show_help()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        print_color("\nInterrumpido por el usuario", Colors.YELLOW)
        sys.exit(0)
