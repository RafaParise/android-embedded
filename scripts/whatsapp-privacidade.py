#!/usr/bin/env python3
"""whatsapp-privacidade.py - isola o WhatsApp Business do que ele lê do aparelho (pedido do Rafael, 09/12/2026:
"não quero as coletas de dados, telemetrias e nem a IA da Meta de nenhuma forma, isole tudo").

O que faz (só pelo adb, sem root; tudo volta com --desfazer):
  - tira as permissões que não servem para conversar: localização (fina e aproximada) e estado do telefone (número,
    operadora, chamadas);
  - nega pelo appops: lista de contas do Google e instalar apps (a varredura de Wi-Fi e a localização contínua caem
    junto com a permissão de localização).
O que NÃO faz, e por quê:
  - contatos, câmera, microfone, arquivos, notificações e Bluetooth (fone nas chamadas) ficam: sem eles o app perde o uso.
    Tirar os CONTATOS é a escolha mais forte de privacidade (a Meta deixa de receber a agenda) e fica para o Rafael
    (`--sem-contatos`): os nomes viram números e conversa nova só pelo número.
  - bloquear domínio do WhatsApp no hosts: a telemetria (eventos "wam") vai pela mesma conexão das mensagens [Provável];
    bloquear derruba o app (o rede-root recusa whatsapp.* de propósito).
  - a Meta AI não tem chave geral no app: ela só lê o que for mandado a ela; o que dá é não usá-la e ligar a
    "Privacidade avançada da conversa" nas conversas (ajuste do próprio app, feito na tela).

Uso:  python3 scripts/whatsapp-privacidade.py                 simulação: mostra o estado e o que mudaria
      python3 scripts/whatsapp-privacidade.py --aplicar        aplica (guarda o estado anterior em diagnostico/)
      python3 scripts/whatsapp-privacidade.py --sem-contatos --aplicar   idem, tirando também os contatos
      python3 scripts/whatsapp-privacidade.py --desfazer       volta exatamente ao estado guardado
Fora de casa: ANDROID_SERIAL=100.64.0.2:5555 (padrão: o primeiro aparelho do adb).
"""
import json
import os
import pathlib
import subprocess
import sys

PACOTE = os.environ.get("WA_PACOTE", "com.whatsapp.w4b")
PERMISSOES = ["android.permission.ACCESS_FINE_LOCATION", "android.permission.ACCESS_COARSE_LOCATION",
              "android.permission.READ_PHONE_STATE"]
CONTATOS = ["android.permission.READ_CONTACTS", "android.permission.WRITE_CONTACTS"]
APPOPS = {"GET_ACCOUNTS": "ignore", "REQUEST_INSTALL_PACKAGES": "deny"}
# Varredura de Wi-Fi e localização contínua não têm modo próprio no Android 12: seguem a COARSE_LOCATION, que fica
# "ignore" quando a permissão de localização sai (conferido no A12 em 09/12). A conferência olha essas duas.
LOCALIZACAO = ["COARSE_LOCATION", "FINE_LOCATION"]
ESTADO = pathlib.Path(__file__).resolve().parent.parent / "diagnostico" / "whatsapp-privacidade-antes.json"


def adb(*args):
    cmd = ["adb"] + (["-s", os.environ["ANDROID_SERIAL"]] if os.environ.get("ANDROID_SERIAL") else []) + ["shell", *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return r.returncode, (r.stdout + r.stderr).strip()


def concedidas():
    _, out = adb("dumpsys", "package", PACOTE)
    return {linha.strip().split(":")[0] for linha in out.splitlines() if "granted=true" in linha and "permission." in linha}


def modo_appop(op):
    """Modo do app inteiro (uid): o Android 12 ignora o modo por pacote dessas operações (conferido no A12 em 09/12:
    `appops set PACOTE GET_ACCOUNTS ignore` volta rc 0 e nada muda; com --uid vale)."""
    _, out = adb("appops", "get", "--uid", PACOTE, op)
    for linha in out.splitlines():
        if linha.startswith(f"Uid mode: {op}:"):
            return linha.split(":", 2)[2].split(";")[0].strip()
    return "default"


def foto(perms):
    g = concedidas()
    return {"permissoes": {p: p in g for p in perms}, "appops": {op: modo_appop(op) for op in APPOPS}}


def main(argv):
    aplicar, desfazer = "--aplicar" in argv, "--desfazer" in argv
    perms = PERMISSOES + (CONTATOS if "--sem-contatos" in argv else [])
    rc, _ = adb("pm", "path", PACOTE)
    if rc != 0:
        print(f"{PACOTE} não está instalado")
        return 1
    if desfazer:
        if not ESTADO.is_file():
            print("nada guardado para desfazer")
            return 1
        antes = json.loads(ESTADO.read_text(encoding="utf-8"))
        for p, tinha in antes["permissoes"].items():
            if tinha:
                print("devolve", p.rsplit(".", 1)[-1], adb("pm", "grant", PACOTE, p)[1] or "ok")
        for op, modo in antes["appops"].items():
            print("appop", op, "->", modo, adb("appops", "set", "--uid", PACOTE, op, modo)[1] or "ok")
        return 0
    agora = foto(perms)
    print("estado atual:", json.dumps(agora, ensure_ascii=False))
    mudar_p = [p for p, tem in agora["permissoes"].items() if tem]
    mudar_o = [op for op, modo in agora["appops"].items() if modo != APPOPS[op]]
    print("tiraria:", [p.rsplit(".", 1)[-1] for p in mudar_p] or "nada", "| appops:", mudar_o or "nada")
    if not aplicar:
        print("(simulação: nada mudou; rode com --aplicar)")
        return 0
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    if not ESTADO.is_file():  # guarda só o estado ORIGINAL (rodar de novo não apaga o caminho de volta)
        ESTADO.write_text(json.dumps(agora, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in mudar_p:
        print("tira", p.rsplit(".", 1)[-1], adb("pm", "revoke", PACOTE, p)[1] or "ok")
    for op in mudar_o:
        print("appop", op, "->", APPOPS[op], adb("appops", "set", "--uid", PACOTE, op, APPOPS[op])[1] or "ok")
    depois = foto(perms)
    loc = {op: modo_appop(op) for op in LOCALIZACAO}
    ok = (not any(depois["permissoes"].values()) and all(depois["appops"][op] == APPOPS[op] for op in APPOPS)
          and all(m in ("ignore", "deny") for m in loc.values()))
    depois["localizacao"] = loc
    print("conferido:", "OK" if ok else "FALHOU", json.dumps(depois, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
