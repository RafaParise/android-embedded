#!/usr/bin/env python3
"""modo-jogo-pc.py ligar|desligar|status - modo jogo do PC (pedido do Rafael, 02/12/2026), para a ponte e o Univo.

Repassa para ~/Projetos/univo-unificado/bin/servidor.py jogo ...: com o modo ligado o PC conta como "em uso pesado":
pausa os timers de telemetria, antivirus e backup (servidor.json > pc_timers_pausar) e manda o celular desligar o
servidor dele. O `cel jogo ligar` do celular chama isto pela ponte (acao pc-jogo-ligar). Desfazer: desligar.
"""
import os
import pathlib
import subprocess
import sys

SERVIDOR = pathlib.Path(os.environ.get("PROJETOS_DIR", pathlib.Path.home() / "Projetos")) / "univo-unificado" / "bin" / "servidor.py"


def main(args):
    acao = args[0] if args else "status"
    if acao not in ("ligar", "desligar", "status"):
        print(__doc__)
        return 2
    if not SERVIDOR.exists():
        print(f"servidor.py nao encontrado em {SERVIDOR}")
        return 1
    return subprocess.run([sys.executable, "-B", str(SERVIDOR), "jogo", acao], timeout=120).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
