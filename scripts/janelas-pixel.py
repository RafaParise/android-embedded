#!/usr/bin/env python3
"""janelas-pixel.py - botoes de cima das janelas do KDE e botao do menu em pixel art, preto e azul (Rafael, 02/12/2026).

  python3 scripts/janelas-pixel.py             SIMULACAO: diz o que mudaria
  python3 scripts/janelas-pixel.py --aplicar   cria a decoracao Aurorae UnivoPixel, ativa e poe o '>_' no botao do menu
  python3 scripts/janelas-pixel.py --desfazer  volta a decoracao e o icone do menu de antes
Programas que desenham a propria barra (GNOME, Chromium com barra propria) nao usam a decoracao do KDE.
"""
import json
import pathlib
import subprocess
import sys

TEMA = pathlib.Path.home() / ".local" / "share" / "aurorae" / "themes" / "UnivoPixel"
ANTES = pathlib.Path.home() / ".local" / "state" / "univo-tema" / "janelas-antes.json"
AZUL, PRETO, BRANCO, CINZA = "#0078d4", "#000000", "#ffffff", "#606060"
BOTOES = {
    "close": ["#.....#", "##...##", ".##.##.", "..###..", ".##.##.", "##...##", "#.....#"],
    "minimize": [".......", ".......", ".......", ".......", ".......", "#######", "#######"],
    "maximize": ["#######", "#######", "#.....#", "#.....#", "#.....#", "#.....#", "#######"],
    "restore": ["..#####", "..#...#", "#####.#", "#####.#", "#...###", "#...#..", "#####.."],
    "alldesktops": [".......", "..###..", ".#####.", ".#####.", ".#####.", "..###..", "......."],
    "keepabove": ["...#...", "..###..", ".##.##.", "##...##", "...#...", "..###..", ".##.##."],
    "keepbelow": [".##.##.", "..###..", "...#...", "##...##", ".##.##.", "..###..", "...#..."],
    "shade": ["#######", ".......", "...#...", "..###..", ".##.##.", "##...##", "......."],
    "help": ["..###..", ".#...#.", ".....#.", "...##..", "...#...", ".......", "...#..."],
}


def botao(desenho):
    """Um SVG com os estados que o Aurorae pede, lado a lado; 7x7 quadradinhos de 2 px num botao de 22 px."""
    estados = {"active": (None, AZUL), "inactive": (None, CINZA), "hover": (AZUL, PRETO), "hover-inactive": (AZUL, PRETO),
               "pressed": (BRANCO, PRETO), "pressed-inactive": (BRANCO, PRETO), "deactivated": (None, CINZA),
               "deactivated-inactive": (None, CINZA)}
    g = []
    for n, (nome, (fundo, cor)) in enumerate(estados.items()):
        x0 = n * 30
        g.append(f'<g id="{nome}-center"><rect x="{x0}" y="0" width="22" height="22" fill="{fundo or PRETO}" fill-opacity="{1 if fundo else 0}"/>')
        g += [f'<rect x="{x0 + 4 + 2 * x}" y="{4 + 2 * y}" width="2" height="2" fill="{cor}"/>'
              for y, l in enumerate(desenho) for x, c in enumerate(l) if c == "#"]
        g.append("</g>")
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="22" viewBox="0 0 240 22" shape-rendering="crispEdges">{"".join(g)}</svg>'


def moldura():
    """Barra preta com linha de 2 px (azul na janela ativa, cinza nas outras)."""
    pecas, y0 = [], 0
    for prefixo, linha, borda in (("decoration", AZUL, True), ("decoration-inactive", CINZA, True),
                                  ("decoration-maximized", AZUL, False), ("decoration-maximized-inactive", CINZA, False)):
        def peca(nome, x, y, w, h, *linhas):
            pecas.append(f'<g id="{prefixo}-{nome}"><rect x="{x}" y="{y0 + y}" width="{w}" height="{h}" fill="{PRETO}"/>'
                         + "".join(f'<rect x="{a}" y="{y0 + b}" width="{c}" height="{d}" fill="{linha}"/>' for a, b, c, d in linhas) + "</g>")
        if borda:
            peca("topleft", 0, 0, 2, 30, (0, 0, 2, 30))
            peca("top", 10, 0, 20, 30, (10, 0, 20, 2), (10, 28, 20, 2))
            peca("topright", 40, 0, 2, 30, (40, 0, 2, 30))
            peca("left", 0, 40, 2, 20, (0, 40, 2, 20))
            peca("center", 10, 40, 20, 20)
            peca("right", 40, 40, 2, 20, (40, 40, 2, 20))
            peca("bottomleft", 0, 70, 2, 2, (0, 70, 2, 2))
            peca("bottom", 10, 70, 20, 2, (10, 70, 20, 2))
            peca("bottomright", 40, 70, 2, 2, (40, 70, 2, 2))
        else:
            peca("center", 0, 0, 40, 30, (0, 28, 40, 2))
        y0 += 80
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="50" height="{y0}" viewBox="0 0 50 {y0}" shape-rendering="crispEdges">{"".join(pecas)}</svg>'


RC = """[General]
ActiveTextColor=0,120,212,255
InactiveTextColor=96,96,96,255
UseTextShadow=false
TitleAlignment=Left
TitleVerticalAlignment=Center
Animation=0
DefaultButtonsLeft=MS
DefaultButtonsRight=HIAX
Shadow=false

[Layout]
BorderLeft=2
BorderRight=2
BorderBottom=2
TitleEdgeTop=4
TitleEdgeBottom=4
TitleEdgeLeft=6
TitleEdgeRight=6
TitleEdgeTopMaximized=4
TitleEdgeBottomMaximized=4
TitleEdgeLeftMaximized=6
TitleEdgeRightMaximized=6
TitleBorderLeft=6
TitleBorderRight=6
TitleHeight=22
ButtonWidth=22
ButtonHeight=22
ButtonSpacing=4
ButtonMarginTop=0
ExplicitButtonSpacer=8
PaddingLeft=0
PaddingRight=0
PaddingTop=0
PaddingBottom=0
"""
META = """[Desktop Entry]
Name=UnivoPixel
Comment=Janelas em pixel art, preto e azul do Univo
X-KDE-PluginInfo-Name=UnivoPixel
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-License=GPL-3.0
"""


def roda(*c):
    r = subprocess.run(list(c), capture_output=True, text=True, timeout=60)
    return r.returncode, (r.stdout + r.stderr).strip()


def ler(chave):
    return roda("kreadconfig6", "--file", "kwinrc", "--group", "org.kde.kdecoration2", "--key", chave)[1]


def menu(icone=None):
    """Le (ou troca) o icone do botao do menu sem reiniciar o plasmashell."""
    troca = f"w[j].writeConfig('icon', {json.dumps(icone)}); w[j].reloadConfig();" if icone else ""
    js = ("var ps = panels(); for (var i = 0; i < ps.length; i++) { var w = ps[i].widgets('org.kde.plasma.kickoff');"
          "for (var j = 0; j < w.length; j++) { w[j].currentConfigGroup = ['General'];"
          f"{troca} print(w[j].readConfig('icon')); }} }}")
    _, s = roda("busctl", "--user", "--json=short", "call", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell",
                "evaluateScript", "s", js)
    try:
        return json.loads(s)["data"][0].strip()
    except (ValueError, KeyError, IndexError):
        return ""


def main(a):
    atual = {"library": ler("library"), "theme": ler("theme"), "menu": menu()}
    if a == ["--desfazer"]:
        if not ANTES.exists():
            print("nada a desfazer")
            return 0
        v = json.loads(ANTES.read_text())
        for k in ("library", "theme"):
            roda("kwriteconfig6", "--file", "kwinrc", "--group", "org.kde.kdecoration2", "--key", k, v[k])
        roda("busctl", "--user", "call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure")
        menu(v["menu"] or "start-here-kde-symbolic")
        ANTES.unlink()
        print("voltou:", v)
        return 0
    if a != ["--aplicar"]:
        print("SIMULACAO. Hoje:", atual, "-> decoracao UnivoPixel e icone univo-menu")
        return 0
    TEMA.mkdir(parents=True, exist_ok=True)
    for n, d in BOTOES.items():
        (TEMA / f"{n}.svg").write_text(botao(d), encoding="utf-8")
    (TEMA / "decoration.svg").write_text(moldura(), encoding="utf-8")
    (TEMA / "UnivoPixelrc").write_text(RC, encoding="utf-8")
    (TEMA / "metadata.desktop").write_text(META, encoding="utf-8")
    if not ANTES.exists():
        ANTES.parent.mkdir(parents=True, exist_ok=True)
        ANTES.write_text(json.dumps(atual))
    print(roda("/usr/libexec/plasma-apply-aurorae", str(TEMA))[1][-200:])
    print("decoracao:", ler("library"), ler("theme"), "| menu:", menu("univo-menu"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
