#!/usr/bin/env python3
"""som-pc.py ARGS - repassa para ~/Projetos/parise-linux/scripts/som.py (saidas de som do PC), para a ponte e o Univo.
Ex.: som-pc.py saida todos | saida jbl | celular ligar | status. Pedido do Rafael, 02/12/2026."""
import os
import pathlib
import subprocess
import sys

SOM = pathlib.Path(os.environ.get("PROJETOS_DIR", pathlib.Path.home() / "Projetos")) / "parise-linux" / "scripts" / "som.py"

if __name__ == "__main__":
    if not SOM.exists():
        sys.exit(f"som.py nao encontrado em {SOM}")
    sys.exit(subprocess.run([sys.executable, "-B", str(SOM), *sys.argv[1:]], timeout=180).returncode)
