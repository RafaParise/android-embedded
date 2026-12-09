#!/usr/bin/env python3
"""adb-auto (08/12/2026, pedido do Rafael: "a depuracao pular sozinha do cabo, DMZ, ethernet na porta LAN do PC e Wi-Fi").

Vigia do PC (servico systemd do usuario `adb-auto`): a cada 30 s chama `adb-remoto.py garantir --manter-viva`, que ja
escolhe a via (cabo > DMZ > rede local > gateway > Tailscale) e so aceita o A12 de verdade (ro.serialno). Com
--manter-viva uma conexao que funciona NUNCA e trocada (espelho, webcam e copias grandes nao caem); o cabo sempre manda.
Assim: tirou o cabo = vai para a rede em ate 30 s; saiu de casa = Tailscale; voltou = segue na que esta viva.

  python3 scripts/adb-auto.py            laco (o servico)
  python3 scripts/adb-auto.py uma-vez    uma volta e mostra a via
Pausar (ex.: antes de mexer no adb a mao): `touch ~/.cache/adb-auto.pausa`; voltar: apagar o arquivo.
Registro (so as trocas): ~/.local/state/adb-auto.log
"""
import datetime
import pathlib
import subprocess
import sys
import time

AQUI = pathlib.Path(__file__).resolve().parent
REMOTO = AQUI / "adb-remoto.py"
PAUSA = pathlib.Path.home() / ".cache" / "adb-auto.pausa"
LOG = pathlib.Path.home() / ".local" / "state" / "adb-auto.log"
INTERVALO_S = 30
LIMITE_S = 150  # o garantir tem orcamento proprio; isto so evita travar o laco


def reg(texto):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {texto}\n")


def volta():
    """Uma chamada do garantir. Devolve a via ('cabo', 'dmz', 'tailscale-nova'...) ou '' sem conexao."""
    try:
        r = subprocess.run([sys.executable, "-B", str(REMOTO), "garantir", "--manter-viva"], capture_output=True,
                           text=True, timeout=LIMITE_S)
    except subprocess.TimeoutExpired:
        return "tempo-esgotado"
    linhas = [l for l in r.stdout.splitlines() if l.strip()]
    return linhas[0].strip() if r.returncode == 0 and linhas else ""


def laco():
    anterior = None
    reg("vigia ligado")
    while True:
        if PAUSA.exists():
            if anterior != "pausa":
                reg("pausado (~/.cache/adb-auto.pausa)")
                anterior = "pausa"
        else:
            via = volta()
            base = via.replace("-nova", "")
            if base != anterior:
                reg(f"via: {via or 'sem conexao'}")
                anterior = base
        time.sleep(INTERVALO_S)


if __name__ == "__main__":
    if sys.argv[1:] == ["uma-vez"]:
        print(volta() or "sem conexao")
    else:
        laco()
