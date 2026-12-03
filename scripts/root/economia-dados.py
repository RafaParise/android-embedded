#!/usr/bin/env python3
"""economia-dados.py - Economia de dados do Android ligada, com os apps do Rafael liberados em 2o plano.

  python3 scripts/root/economia-dados.py              mostra o estado (o que falta liberar, o que sobra)
  python3 scripts/root/economia-dados.py --aplicar    liga a economia e libera a lista (idempotente)
  python3 scripts/root/economia-dados.py --desfazer   desliga a economia (a lista fica guardada pelo Android)
Em 1o plano todo app tem rede cheia; a economia so corta o 2o plano de quem nao esta na lista. O uid muda quando o
app e reinstalado: rode --aplicar depois de reinstalar (a restauracao do aparelho ja chama). Nao precisa de root.
"""
import argparse
import re
import subprocess
import sys

LIBERADOS = [
    "com.termux", "com.termux.api", "com.termux.boot", "com.termux.widget", "com.tailscale.ipn", "com.whatsapp.w4b",
    "net.thunderbird.android", "br.gov.sp.educacao.sed.android", "br.gov.sp.educacao.saladofuturo",
    "br.gov.sp.educacao.saladofuturo.professores", "com.ordoc.app", "br.kit.botoes", "org.kde.kdeconnect_tp",
    "com.microsoft.teams", "com.microsoft.office.outlook", "org.fossify.calendar", "org.fossify.clock",
    "io.github.rafaparise.arena",  # partidas e repasse entre casas (02/12)
]


def sh(cmd):
    r = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=60)
    return r.stdout


def uids(texto):
    """'package:x uid:10299' -> {'x': 10299}"""
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"package:(\S+) uid:(\d+)", texto)}


def liberados(texto):
    return {int(u) for u in re.findall(r"\b(\d{4,})\b", texto.split(":", 1)[-1])}


def plano(mapa, lista_atual):
    faltam = {p: mapa[p] for p in LIBERADOS if p in mapa and mapa[p] not in lista_atual}
    ausentes = [p for p in LIBERADOS if p not in mapa]
    return faltam, ausentes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--desfazer", action="store_true")
    a = ap.parse_args()
    if a.desfazer:
        sh("cmd netpolicy set restrict-background false")
        print("economia de dados DESLIGADA:", sh("cmd netpolicy get restrict-background").strip())
        return
    mapa = uids(sh("pm list packages -U"))
    atual = liberados(sh("cmd netpolicy list restrict-background-whitelist"))
    faltam, ausentes = plano(mapa, atual)
    print("economia:", sh("cmd netpolicy get restrict-background").strip())
    print(f"liberar: {', '.join(faltam) or 'nada'} | nao instalados: {', '.join(ausentes) or 'nenhum'}")
    if not a.aplicar:
        print("SIMULACAO (use --aplicar)")
        return
    sh("cmd netpolicy set restrict-background true")
    for p, u in faltam.items():
        sh(f"cmd netpolicy add restrict-background-whitelist {u}")
    falta = plano(mapa, liberados(sh("cmd netpolicy list restrict-background-whitelist")))[0]
    print("ok" if not falta else f"FALHOU: {', '.join(falta)}")
    sys.exit(1 if falta else 0)


if __name__ == "__main__":
    main()
