#!/usr/bin/env python3
"""Fundo de tela de terminal preto, com a fonte pixel e o azul do Univo, igual no PC e no celular (pedido do Rafael, 02/12/2026).

  python3 scripts/fundo-terminal.py             SIMULACAO: so gera as imagens em diagnostico/tema-retro/fundo-*.png
  python3 scripts/fundo-terminal.py --aplicar   gera e poe no PC (KDE) e no celular (adb, tela inicial e bloqueio)

Sem dado pessoal na imagem. DESFAZER no PC: Configurar papel de parede; no celular: segurar a tela inicial > Papeis de parede.
"""
import pathlib
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FONTE = RAIZ / "diagnostico" / "tema-retro" / "fonte" / "retro.ttf"
PASTA = RAIZ / "diagnostico" / "tema-retro"
AZUL, CINZA = (0, 120, 212), (144, 144, 144)
LINHAS = [
    (AZUL, "UNIVO CORE"),
    (CINZA, "----------------------------------------"),
    (CINZA, "sistema ........ pronto"),
    (CINZA, "telemetria ..... gravando"),
    (CINZA, "ponte pc<->a12 . ligada"),
    (CINZA, ""),
    (AZUL, "univo:~$ _"),
]


def gerar(w, h, nome, tam):
    im = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(FONTE), tam)
    x, y = int(w * 0.06), int(h * 0.12)
    for yy in range(0, h, 4):  # linhas de varredura bem fracas, como monitor antigo
        d.line((0, yy, w, yy), fill=(0, 6, 12))
    for cor, txt in LINHAS:
        d.text((x, y), txt, font=f, fill=cor)
        y += int(tam * 1.5)
    p = PASTA / nome
    im.save(p)
    return p


def main(a):
    if a not in ([], ["--aplicar"]):
        print(__doc__)
        return 2
    pc = gerar(1920, 1080, "fundo-pc.png", 32)
    cel = gerar(720, 1600, "fundo-celular.png", 24)
    print(f"imagens: {pc} e {cel}")
    if not a:
        print("SIMULACAO: nada aplicado.")
        return 0
    r = subprocess.run(["plasma-apply-wallpaperimage", str(pc)], capture_output=True, text=True)
    print("PC: " + (r.stdout + r.stderr).strip()[:120])
    alvo = "/sdcard/Pictures/fundo-terminal.png"
    subprocess.run(["adb", "push", str(cel), alvo], capture_output=True)
    print("celular: imagem em " + alvo)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
