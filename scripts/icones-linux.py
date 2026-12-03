#!/usr/bin/env python3
"""Icones do PC (KDE) no mesmo estilo dos icones do celular: pixel art, preto e azul do Univo (regra do Rafael, 02/12/2026).

  python3 scripts/icones-linux.py             SIMULACAO: quantos icones acharia (nada grava)
  python3 scripts/icones-linux.py --aplicar   gera o tema ~/.local/share/icons/UnivoPixel e o ativa no KDE
  python3 scripts/icones-linux.py --desfazer  volta o tema de icones de antes (o UnivoPixel fica na pasta, sem uso)

Converte o icone de cada programa do menu e os de pastas, aparelhos e arquivos do Breeze com a MESMA funcao do celular
(icones-univo.py). O que nao for convertido cai no Breeze. Programa novo: rodar --aplicar de novo.
Sem sudo; so mexe na conta do usuario. O tema gerado nao vai ao git (arte de terceiros).
"""
import configparser
import importlib.util
import io
import pathlib
import subprocess
import sys

CASA = pathlib.Path.home()
TEMA = CASA / ".local/share/icons/UnivoPixel"
ANTES = CASA / ".local/state/a12-retro/icones-antes.txt"
MENUS = [CASA / ".local/share/applications", CASA / ".local/share/flatpak/exports/share/applications",
         pathlib.Path("/var/lib/flatpak/exports/share/applications"), pathlib.Path("/usr/share/applications")]
BASES = [CASA / ".local/share/icons", CASA / ".local/share/flatpak/exports/share/icons",
         pathlib.Path("/var/lib/flatpak/exports/share/icons"), pathlib.Path("/usr/share/icons")]
TEMAS = ("hicolor", "breeze-dark", "breeze", "Adwaita")
BREEZE = pathlib.Path("/usr/share/icons/breeze-dark")
LADO = 192
GRUPOS = {"apps", "categories", "devices", "preferences", "actions", "mimetypes", "places", "status"}

_esp = importlib.util.spec_from_file_location("icones_univo", pathlib.Path(__file__).with_name("icones-univo.py"))
_iu = importlib.util.module_from_spec(_esp)
_esp.loader.exec_module(_iu)


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import icones_desenho  # noqa: E402


def icones_do_menu(menus=None):
    nomes = set()
    for pasta in (menus or MENUS):
        for d in sorted(pasta.glob("*.desktop")) if pasta.exists() else ():
            c = configparser.RawConfigParser(strict=False, interpolation=None)
            c.optionxform = str
            try:
                c.read(d, encoding="utf-8")
                nome = c.get("Desktop Entry", "Icon", fallback="").strip()
            except (configparser.Error, UnicodeDecodeError, OSError):
                continue
            if nome:
                nomes.add(nome)
    return sorted(nomes)


def _peso(p):
    """SVG primeiro; depois o maior PNG (pasta 256x256, 128x128...)."""
    if p.suffix == ".svg":
        return 10000
    for parte in p.parts:
        n = parte.split("x")[0].split("@")[0]
        if n.isdigit():
            return int(n)
    return 1


def indice(bases=None):
    """nome do icone -> melhor arquivo (SVG, ou o maior PNG); o tema anterior na lista ganha."""
    achados = {}
    for tema in reversed(TEMAS):
        for base in reversed(bases or BASES):
            raiz = base / tema
            if not raiz.exists():
                continue
            melhores = {}
            for p in raiz.rglob("*"):
                if p.suffix in (".svg", ".png") and "symbolic" not in p.name and GRUPOS & set(p.parts):
                    if p.stem not in melhores or _peso(p) > _peso(melhores[p.stem]):
                        melhores[p.stem] = p
            achados.update(melhores)
    return achados


def rasteriza(p):
    if p.suffix == ".png":
        return p
    r = subprocess.run(["magick", "-background", "none", "-density", "384", str(p), "-resize", f"{LADO}x{LADO}", "png:-"],
                       capture_output=True, timeout=60)
    if r.returncode or not r.stdout:
        raise ValueError("magick nao leu")
    return io.BytesIO(r.stdout)


def lista():
    """(pasta do tema, nome, arquivo de origem)"""
    idx, sai, sem = indice(), [], []
    for n in icones_do_menu():
        p = pathlib.Path(n)
        if p.is_absolute():
            continue  # caminho fixo no .desktop: o tema de icones nao alcanca
        p = idx.get(n) or idx.get(n.rsplit(".", 1)[0] if n.endswith((".png", ".svg")) else n)
        if p:
            sai.append(("apps", n, p))
        else:
            sem.append(n)
    for grupo in ("places", "devices", "mimetypes"):
        pasta = BREEZE / grupo / "64"
        if pasta.exists():
            sai += [(grupo, p.stem, p) for p in sorted(pasta.glob("*.svg"))]
    return sai, sem


def _roda(*c):
    return subprocess.run(list(c), capture_output=True, text=True, timeout=120)


def tema_atual():
    return _roda("kreadconfig6", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme").stdout.strip() or "breeze-dark"


def ativa(nome):
    p = pathlib.Path("/usr/libexec/plasma-changeicons")
    if p.exists():
        _roda(str(p), nome)
    _roda("kwriteconfig6", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme", nome)
    return tema_atual()


def alto_falante(ondas, mudo=False):
    """Icone de som desenhado em pixel (24x24 ampliado 8x): o convertido do Breeze virava um quadrado irreconhecivel no
    painel (02/12/2026). Azul #0078D4, ondas brancas; mudo = X cinza. Fundo transparente (fica bem no painel preto)."""
    from PIL import Image, ImageDraw
    az, br, ci = (0, 120, 212, 255), (255, 255, 255, 255), (144, 144, 144, 255)
    im = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([2, 9, 5, 14], fill=az)                      # corpo
    d.polygon([(6, 9), (11, 4), (11, 19), (6, 14)], fill=az)  # cone
    if mudo:
        for i in range(6):
            d.point([(15 + i, 9 + i), (20 - i, 9 + i)], fill=ci)
            d.point([(15 + i, 10 + i), (20 - i, 10 + i)], fill=ci)
    for k in range(ondas):                                   # ondas: arcos de 1 pixel, cada vez mais longe
        r = 3 + 3 * k
        d.arc([11 - r, 11.5 - r, 11 + r + 1, 12.5 + r], -50, 50, fill=br, width=1)
    return im.resize((LADO, LADO), Image.NEAREST)


SOM = {"audio-volume-high": 3, "audio-volume-medium": 2, "audio-volume-low": 1, "audio-volume-zero": 0, "audio-volume-muted": -1}


def icones_de_som():
    """Grava status/192 (audio-volume-*, com e sem -symbolic) e troca o audio-card/audio-speakers pelo alto-falante."""
    pasta = TEMA / "status" / str(LADO)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, ondas in SOM.items():
        im = alto_falante(max(ondas, 0), mudo=ondas < 0)
        for n in (nome, nome + "-symbolic", nome + "-panel"):
            im.save(pasta / (n + ".png"))
    for n in ("audio-card", "audio-speakers"):
        (TEMA / "devices" / str(LADO)).mkdir(parents=True, exist_ok=True)
        alto_falante(3).save(TEMA / "devices" / str(LADO) / (n + ".png"))
    return len(SOM) * 3 + 2


# ---- simbolos (bandeja, menus, barras): SVG de quadradinhos que segue a cor do tema -----------------------------------
GRADE_GLIFO = 22


def svg_de_pixels(ligados, lado=GRADE_GLIFO):
    """ligados = {(x, y)}. Faixas horizontais viram um retangulo so; a cor e a do texto (ColorScheme-Text) do tema."""
    d = []
    for y in range(lado):
        x = 0
        while x < lado:
            if (x, y) in ligados:
                n = 1
                while (x + n, y) in ligados:
                    n += 1
                d.append(f"M{x} {y}h{n}v1h-{n}z")
                x += n
            else:
                x += 1
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{lado}" height="{lado}" viewBox="0 0 {lado} {lado}">'
            '<defs><style type="text/css" id="current-color-scheme">.ColorScheme-Text{color:#0078d4;}</style></defs>'
            f'<path class="ColorScheme-Text" fill="currentColor" shape-rendering="crispEdges" d="{"".join(d)}"/></svg>')


def pixels_do_svg(arquivo, corte=0.40):
    """Desenha grande e liga o quadradinho quando pelo menos 40 % dele esta coberto (sem borda suave)."""
    from PIL import Image
    n = GRADE_GLIFO * 8
    r = subprocess.run(["magick", "-background", "none", "-density", "768", str(arquivo), "-resize", f"{n}x{n}!", "png:-"],
                       capture_output=True, timeout=60)
    if r.returncode or not r.stdout:
        raise ValueError("magick nao leu")
    alfa = Image.open(io.BytesIO(r.stdout)).convert("RGBA").getchannel("A").resize((GRADE_GLIFO, GRADE_GLIFO), Image.BOX)
    return {(x, y) for y in range(GRADE_GLIFO) for x in range(GRADE_GLIFO) if alfa.getpixel((x, y)) >= 255 * corte}


def glifos():
    from concurrent.futures import ThreadPoolExecutor
    nomes = [(g, a) for g in ("status", "actions") for a in sorted((BREEZE / g / "22").glob("*.svg"))]
    reais = sorted({a.resolve() for _, a in nomes})

    def um(a):
        try:
            return a, pixels_do_svg(a)
        except Exception:
            return a, None
    with ThreadPoolExecutor(8) as ex:
        feitos = dict(ex.map(um, reais))
    n = 0
    for g, a in nomes:
        px = feitos.get(a.resolve())
        if not px or a.stem.startswith("audio-volume"):  # vazio = fica o Breeze; o alto-falante e desenhado a mao
            continue
        destino = TEMA / g / str(GRADE_GLIFO) / a.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(svg_de_pixels(px), encoding="utf-8")
        n += 1
    return n


MENU = ["##        ", " ##       ", "  ##      ", "   ##     ", "    ##    ", "   ##     ", "  ##      ", " ##       ", "##  ######", "    ######"]


TAMANHOS = (22, 24, 32, 48, 64)


def desenhados(tema=None):
    """Por cima das imagens convertidas: os desenhos feitos por codigo (os mesmos do celular)."""
    pasta = (tema or TEMA) / "apps" / str(LADO)
    pasta.mkdir(parents=True, exist_ok=True)
    for nome in icones_desenho.NO_PC:
        im = icones_desenho.png(nome)
        im.save(pasta / (nome + ".png"))
        for n in TAMANHOS:
            menor = (tema or TEMA) / "apps" / str(n)
            menor.mkdir(parents=True, exist_ok=True)
            icones_desenho.no_tamanho(nome, n).save(menor / (nome + ".png"))
        for outro in (tema or TEMA).glob(f"*/{LADO}/{nome}.png"):  # o mesmo nome em places/ ou devices/
            im.save(outro)
    return len(icones_desenho.NO_PC)


def icone_do_menu():
    """'>_' azul para o botao do menu (no lugar do logo do Bazzite)."""
    px = {(2 * x + 1 + a, 2 * y + 1 + b) for y, l in enumerate(MENU) for x, c in enumerate(l) if c == "#" for a in (0, 1) for b in (0, 1)}
    destino = TEMA / "apps" / str(GRADE_GLIFO) / "univo-menu.svg"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(svg_de_pixels(px), encoding="utf-8")


def index_theme():
    contexto = {"apps": "Applications", "places": "Places", "devices": "Devices", "mimetypes": "MimeTypes",
                "status": "Status", "actions": "Actions"}
    dirs = [f"apps/{n}" for n in TAMANHOS]  # primeiro: no tamanho exato o desenho sai sem reducao (pixel inteiro)
    dirs += [f"{g}/{LADO}" for g in ("apps", "places", "devices", "mimetypes", "status")]
    dirs += [f"{g}/{GRADE_GLIFO}" for g in ("status", "actions", "apps")]
    txt = "[Icon Theme]\nName=UnivoPixel\nComment=Pixel art preto e azul do Univo\nInherits=breeze-dark,hicolor\n"
    txt += "FollowsColorScheme=true\nDirectories=" + ",".join(dirs) + "\n"
    for d in dirs:
        g, lado = d.split("/")
        if d in (f"apps/{n}" for n in TAMANHOS):
            txt += f"\n[{d}]\nSize={lado}\nContext={contexto[g]}\nType=Fixed\n"
            continue
        txt += f"\n[{d}]\nSize={lado}\nContext={contexto[g]}\nType=Scalable\nMinSize={16 if int(lado) == LADO else 8}\nMaxSize=512\n"
    (TEMA / "index.theme").write_text(txt, encoding="utf-8")


def aplicar():
    itens, sem = lista()
    feitos, ruins = 0, []
    prontos = {}
    for grupo, nome, origem in itens:
        destino = TEMA / grupo / str(LADO) / (nome + ".png")
        destino.parent.mkdir(parents=True, exist_ok=True)
        real = origem.resolve()
        try:
            if real not in prontos:
                prontos[real] = _iu.univo(rasteriza(origem))
            prontos[real].save(destino)
            feitos += 1
        except Exception as e:  # um icone estragado nao para os outros
            ruins.append(f"{nome}: {str(e)[:50]}")
    feitos += desenhados()
    feitos += icones_de_som()
    feitos += glifos()
    icone_do_menu()
    index_theme()
    antes = tema_atual()
    if antes != "UnivoPixel":
        ANTES.parent.mkdir(parents=True, exist_ok=True)
        ANTES.write_text(antes, encoding="utf-8")
    print(f"{feitos} icones em {TEMA}; {len(ruins)} com erro; {len(sem)} sem arquivo. Tema ativo: {ativa('UnivoPixel')}")
    for r in ruins[:8]:
        print("  " + r)
    return 0


def main(args):
    if args == ["--aplicar"]:
        return aplicar()
    if args == ["--desfazer"]:
        print("tema ativo: " + ativa(ANTES.read_text(encoding="utf-8").strip() if ANTES.exists() else "breeze-dark"))
        return 0
    if args:
        print(__doc__)
        return 2
    itens, sem = lista()
    print(f"SIMULACAO: {len(itens)} icones a converter; sem arquivo: {len(sem)} {sem[:10]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
