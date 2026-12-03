"""cores_univo.py - cores do Univo (preto e #0078D4) para as sobreposicoes do painel-pixel.py (Rafael, 02/12/2026).

Le a tabela de recursos do app (saida do `aapt2 dump resources`, em diagnostico/painel-pixel/tabelas) e devolve so as cores que tem um
azul da Samsung ou um cinza escuro de fundo do modo escuro. Cor de tema claro nao e tocada.
"""
import re

AZUL, PRETO = "#ff0078d4", "#ff000000"
AZUIS = {"3e91ff", "0381fe", "008cff", "4297ff", "3c64ff", "3a64ff", "4a7bff", "4285f4", "3695dd", "0072de", "457ae5", "3e79eb", "387aff", "1a73e8", "2196f3"}
FUNDOS = {"171717", "010101", "121212", "1b1b1b", "252525"}
FUNDO = re.compile(r"background|bgcolor|bg_color|_bg$|surface|container")
# paleta do Android 12 (apps que seguem o sistema: Fossify, KDE Connect, Lawnchair)
TONS = {"0": "ffffff", "10": "f5faff", "50": "dceefb", "100": "3da0ea", "200": "1b8ae0", "300": "0a80da", "400": "0078d4", "500": "0078d4", "600": "0067b6",
        "700": "00518f", "800": "00345c", "900": "001a2e", "1000": "000000"}
NEUTROS = {"700": "1c1c1c", "800": "0d0d0d", "900": "000000", "1000": "000000"}


def tabela(texto):
    """nome da cor -> [(configuracao, valor literal)]"""
    r, nome = {}, None
    for l in texto.splitlines():
        m = re.match(r"\s+resource 0x[0-9a-f]+ (\w+)/(\S+)", l)
        if m:
            nome = m.group(2) if m.group(1) == "color" else None
            continue
        m = re.match(r"\s+\(([^)]*)\) #([0-9a-f]{8})\s*$", l)
        if m and nome:
            r.setdefault(nome, []).append((m.group(1), m.group(2)))
    return r


def trocas(texto):
    t, r = tabela(texto), {}
    for nome, valores in t.items():
        v = dict(valores)
        escuro = v.get("night") or v.get("")
        if not escuro:
            continue
        alfa, rgb = escuro[:2], escuro[2:]
        if rgb in AZUIS or re.match(r"(sec_dashboard|homepage)_\w+(_color|_background)$", nome):
            r[nome] = f"#{alfa}{AZUL[3:]}"
        elif alfa == "ff" and rgb in FUNDOS and FUNDO.search(nome) and ("night" in v or "dark" in nome):
            r[nome] = PRETO
    return r


def paleta(texto):
    t, r = tabela(texto), {}
    for n in t:
        m = re.match(r"system_(accent[123]|neutral[12])_(\d+)$", n)
        if m:
            v = (TONS if m.group(1).startswith("accent") else NEUTROS).get(m.group(2))
            if v:
                r[n] = "#ff" + v
    return r


def barra_azul():
    """Icones da barra de status em azul (Rafael, 03/12/2026). O SystemUI pinta cada icone da barra por cima (tint) com estas
    cores quando o fundo e escuro; a cor dentro do desenho e ignorada. Mantem o alfa original da Samsung (fundo da bateria
    e do sinal a 30-40%). O lado "dark_mode" (icone escuro em fundo claro) nao e tocado."""
    return {f"light_mode_{n}": f"#{a}{AZUL[3:]}" for n, a in (
        ("icon_color_single_tone", "ff"), ("icon_color_dual_tone_fill", "ff"),
        ("icon_color_dual_tone_background", "4d"), ("battery_icon_color_dual_tone_background", "66"))}


def xml(cores):
    return "<resources>" + "".join(f'<color name="{k}">{v}</color>' for k, v in sorted(cores.items())) + "</resources>"
