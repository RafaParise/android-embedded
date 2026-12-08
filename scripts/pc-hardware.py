#!/usr/bin/env python3
"""pc-hardware.py - sensores e RGB do PC para o Univo (07/12/2026, PEDIDOS-07-12 P14; acoes pc-sensores e pc-rgb-* da ponte).

  pc-hardware.py sensores            CPU (cada nucleo), GPU, NVMe, placa, memoria, disco e rede (so le; painel-pc.py)
  pc-hardware.py rgb univo|jogo|noite  aplica o perfil do OpenRGB (o Aura da placa e das memorias no Linux)
Desfazer: outro perfil de RGB (univo = azul do Univo, jogo = arco-iris, noite = apagado). Sensores so leem.
"""
import pathlib
import subprocess
import sys

PAINEL = pathlib.Path.home() / "Projetos" / "parise-linux" / "scripts" / "painel-pc.py"
PERFIS = ("univo", "jogo", "noite")


def main():
    a = sys.argv[1:]
    if a[:1] == ["sensores"]:
        subprocess.run([sys.executable, str(PAINEL)], capture_output=True, timeout=20)   # 1a leitura: base do uso e da rede
        import time
        time.sleep(1.5)
        return subprocess.run([sys.executable, str(PAINEL), "texto"], timeout=20).returncode
    if a[:1] == ["rgb"] and len(a) == 2 and a[1] in PERFIS:
        r = subprocess.run(["flatpak", "run", "--command=openrgb", "org.openrgb.OpenRGB", "--noautoconnect", "--profile", a[1]],
                           capture_output=True, text=True, timeout=120)
        print(f"RGB do PC: perfil {a[1]}" if r.returncode == 0 else f"RGB falhou: {(r.stderr or r.stdout).strip()[-200:]}")
        return r.returncode
    print((__doc__ or "").split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main())
