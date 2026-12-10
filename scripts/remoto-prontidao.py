#!/usr/bin/env python3
"""Confere se o PC e o A12 estao prontos para o trabalho A DISTANCIA (celular nos dados moveis, PC em casa). SO LE.

Pedido do Rafael (10/12/2026): "prepare o computador para quando eu sair com os dados moveis e o adb continue e possa
trabalhar com o meu celular a distancia". Duas vias independentes, para uma cobrir a outra:
  1. ADB pela Tailscale do app (galaxy-a12, porta 5555): o adb-auto do PC troca sozinho DMZ -> Tailscale em ate 30 s.
  2. SSH do Termux pela Tailscale do cofre (a12-cofre, porta 8022, so chave): funciona mesmo se o adb cair; de la o
     `cel` e o adb do proprio Termux agem no aparelho.

  python3 scripts/remoto-prontidao.py          confere tudo e mostra [OK]/[FALHA]/[AVISO]; saida 1 se houver FALHA
  python3 scripts/remoto-prontidao.py --json   o mesmo em JSON (para o Hermes/Univo)

Nada muda no PC nem no celular. O que falhar diz o conserto (os que precisam de root ou da mao do Rafael dizem isso).
"""
import json
import os
import socket
import subprocess
import sys

A12_TS = os.environ.get("A12_TS_IP", "100.64.0.2")       # Tailscale do app (galaxy-a12)
COFRE_TS = os.environ.get("A12_COFRE_IP", "100.64.0.3")  # Tailscale do cofre (a12-cofre, userspace no Termux)
CHAVE_SSH = os.path.expanduser("~/.ssh/a12_termux")
SERVICOS_PC = ["adb-auto", "sem-suspender", "ponte-pc", "omniroute", "univo-telemetria"]
_executa = subprocess.run  # os testes trocam por um falso


def roda(cmd, limite=20):
    try:
        p = _executa(cmd, capture_output=True, text=True, timeout=limite)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def porta(ip, p, limite=5):
    try:
        with socket.create_connection((ip, p), timeout=limite):
            return True
    except OSError:
        return False


def adb_sh(cmd):
    rc, s = roda(["adb", "shell", cmd], 20)
    return s if rc == 0 else ""


def conferir():
    r = []  # (nivel, item, detalhe)

    def add(nivel, item, detalhe):
        r.append({"nivel": nivel, "item": item, "detalhe": detalhe})

    # --- PC
    for s in SERVICOS_PC:
        _, out = roda(["systemctl", "--user", "is-active", s], 10)
        add("OK" if out == "active" else "FALHA", f"PC: servico {s}", out or "?")
    _, out = roda(["tailscale", "status", "--json"], 15)
    try:
        st = json.loads(out)
        add("OK" if st["Self"].get("Online") else "FALHA", "PC: Tailscale", "online" if st["Self"].get("Online") else "offline")
        pares = {p.get("HostName", ""): p for p in st.get("Peer", {}).values()}
    except (ValueError, KeyError, TypeError):
        add("FALHA", "PC: Tailscale", "sem status (tailscale fora?)")
        pares = {}
    # --- Via 1: ADB pela Tailscale do app
    a12 = next((p for n, p in pares.items() if "a12" in n.lower() and "cofre" not in n.lower()), None)
    add("OK" if a12 and a12.get("Online") else "FALHA", "A12: Tailscale do app (galaxy-a12)",
        "online" if a12 and a12.get("Online") else "fora: abrir o app Tailscale no celular")
    add("OK" if porta(A12_TS, 5555) else "FALHA", f"A12: adb 5555 pela Tailscale ({A12_TS})",
        "aberta" if porta(A12_TS, 5555) else "fechada: com o cabo, `python3 scripts/depuracao-sem-fio.py porta5555`")
    # --- Via 2: SSH pelo cofre
    cofre = next((p for n, p in pares.items() if "cofre" in n.lower()), None)
    add("OK" if cofre and cofre.get("Online") else "AVISO", "A12: Tailscale do cofre (a12-cofre)",
        "online" if cofre and cofre.get("Online") else "fora: no Termux, `cofre ligar`")
    if os.path.exists(CHAVE_SSH):  # sem o ssh no PATH, o roda devolve vazio = AVISO
        _, out = roda(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new",
                        "-i", CHAVE_SSH, "-p", "8022", COFRE_TS, "echo ssh-ok"], 25)
        add("OK" if "ssh-ok" in out else "AVISO", f"A12: ssh do Termux pelo cofre ({COFRE_TS}:8022)",
            "responde (reserva se o adb cair)" if "ssh-ok" in out else "sem resposta: `cel ssh ligar` e `cofre ligar` no Termux")
    else:
        add("AVISO", "A12: ssh do Termux", f"sem a chave {CHAVE_SSH}")
    # --- Aparelho (pelo adb que estiver de pe)
    if not adb_sh("echo ok"):
        add("FALHA", "A12: adb", "sem conexao agora (o resto do aparelho nao foi conferido)")
        return r
    # Quem reabre a 5555 no boot e o /data/adb/service.d/50-adb-wifi.sh (root, 02/12/2026; conferido em 10/12). O shell
    # nao le /data/adb; o sinal visivel e a porta de servico do adbd: so o tcpip ou aquele script a deixam em 5555.
    porta_agora = adb_sh("getprop service.adb.tcp.port")
    porta_boot = adb_sh("getprop persist.adb.tcp.port")
    ok = "5555" in (porta_agora, porta_boot)
    add("OK" if ok else "AVISO", "A12: 5555 volta sozinha depois de reiniciar",
        "sim (service.d/50-adb-wifi.sh do root reabre no boot; porta do adbd agora 5555)" if ok else
        "porta do adbd fora da 5555: conferir /data/adb/service.d/50-adb-wifi.sh (root) ou, com o cabo, "
        "`python3 scripts/depuracao-sem-fio.py porta5555`")
    vpn = adb_sh("settings get secure always_on_vpn_app")
    add("OK" if "tailscale" in vpn else "FALHA", "A12: VPN sempre ativa", vpn or "?")
    lock = adb_sh("settings get secure always_on_vpn_lockdown")
    add("OK" if lock in ("0", "null", "") else "AVISO", "A12: bloquear sem VPN desligado (Wi-Fi da escola)", lock or "?")
    dados = adb_sh("settings get global mobile_data")
    add("OK" if dados == "1" else "FALHA", "A12: dados moveis ligados", dados or "?")
    lista = adb_sh("dumpsys deviceidle whitelist")
    for pac, nome in (("com.tailscale.ipn", "Tailscale"), ("com.termux", "Termux")):
        add("OK" if pac in lista else "AVISO", f"A12: {nome} fora do Doze", "sim" if pac in lista else
            f"nao: `adb shell dumpsys deviceidle whitelist +{pac}`")
    adb_on = adb_sh("settings get global adb_enabled")
    add("OK" if adb_on == "1" else "FALHA", "A12: depuracao ADB ligada", adb_on or "?")
    return r


def main():
    r = conferir()
    if "--json" in sys.argv:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for x in r:
            print(f"[{x['nivel']:5}] {x['item']}: {x['detalhe']}")
        n = {k: sum(1 for x in r if x["nivel"] == k) for k in ("OK", "AVISO", "FALHA")}
        print(f"== OK={n['OK']} AVISO={n['AVISO']} FALHA={n['FALHA']}")
    return 1 if any(x["nivel"] == "FALHA" for x in r) else 0


if __name__ == "__main__":
    sys.exit(main())
