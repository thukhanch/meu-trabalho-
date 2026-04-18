#!/usr/bin/env python3
"""
Execute UMA VEZ após 'make start'.
Cria a instância no Evolution API, configura o webhook e exibe o QR Code.
"""
import os
import sys
import time
import json
import urllib.request
import urllib.error
from pathlib import Path


def load_env():
    env = {}
    env_file = Path(".env")
    if not env_file.exists():
        print("ERRO: arquivo .env não encontrado. Copie .env.example para .env e preencha.")
        sys.exit(1)
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def req(method, url, data=None, headers={}):
    body = json.dumps(data).encode() if data else None
    r = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def wait_for_evolution(base_url, headers):
    print("Aguardando Evolution API iniciar", end="", flush=True)
    for _ in range(40):
        try:
            status, _ = req("GET", f"{base_url}/", headers=headers)
            if status < 500:
                print(" ✓")
                return True
        except Exception:
            pass
        print(".", end="", flush=True)
        time.sleep(3)
    print(" TIMEOUT")
    return False


def create_instance(base_url, headers, instance):
    print(f"Criando instância '{instance}'...", end=" ")
    status, body = req(
        "POST",
        f"{base_url}/instance/create",
        data={"instanceName": instance, "qrcode": True, "integration": "WHATSAPP-BAILEYS"},
        headers=headers,
    )
    if status in (200, 201):
        print("✓")
        return True
    if status == 400 and ("already" in str(body).lower() or "exist" in str(body).lower()):
        print("já existe ✓")
        return True
    print(f"ERRO {status}: {body}")
    return False


def set_webhook(base_url, headers, instance, webhook_url):
    print(f"Configurando webhook → {webhook_url}...", end=" ")
    status, body = req(
        "POST",
        f"{base_url}/webhook/set/{instance}",
        data={
            "url": webhook_url,
            "enabled": True,
            "events": {
                "MESSAGES_UPSERT": True,
                "CONNECTION_UPDATE": True,
                "QRCODE_UPDATED": True,
                "MESSAGES_UPDATE": False,
                "CONTACTS_UPSERT": False,
                "CHATS_UPSERT": False,
            },
        },
        headers=headers,
    )
    if status in (200, 201):
        print("✓")
        return True
    print(f"ERRO {status}: {body}")
    return False


def get_qrcode(base_url, headers, instance):
    print("Buscando QR Code...", end=" ")
    time.sleep(2)
    status, body = req("GET", f"{base_url}/instance/connect/{instance}", headers=headers)
    if status == 200:
        print("✓\n")
        b64 = body.get("base64") or body.get("qrcode", {}).get("base64", "")
        pairingCode = body.get("pairingCode")
        print("=" * 60)
        print("  CONECTE SEU WHATSAPP")
        print("=" * 60)
        print(f"\n  Acesse no navegador:")
        print(f"  http://localhost:8080/instance/connect/{instance}")
        print(f"\n  Ou escaneie via WhatsApp → Dispositivos Vinculados")
        if pairingCode:
            print(f"\n  Código de emparelhamento: {pairingCode}")
        print("\n" + "=" * 60)
        return True
    print(f"ERRO {status}: {body}")
    return False


def main():
    env = load_env()
    api_key = env.get("EVOLUTION_API_KEY", "")
    instance = env.get("EVOLUTION_INSTANCE", "agente")
    base_url = "http://localhost:8080"
    webhook_url = "http://agent:3000/webhook"

    if not api_key:
        print("ERRO: EVOLUTION_API_KEY não definida no .env")
        sys.exit(1)

    headers = {"apikey": api_key, "Content-Type": "application/json"}

    if not wait_for_evolution(base_url, headers):
        print("Evolution API não respondeu. Verifique com: make logs-all")
        sys.exit(1)

    if not create_instance(base_url, headers, instance):
        sys.exit(1)

    if not set_webhook(base_url, headers, instance, webhook_url):
        print("Webhook falhou, mas pode continuar. Configure manualmente se necessário.")

    get_qrcode(base_url, headers, instance)

    print("\nSetup concluído!")
    print("Após escanear o QR Code, envie uma mensagem para testar o agente.\n")


if __name__ == "__main__":
    main()
