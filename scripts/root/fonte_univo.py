#!/usr/bin/env python3
"""fonte_univo.py - fonte "Univo 5x7" desenhada por CODIGO para a data, a hora e os botoes do A12 (Rafael, 02/12/2026).

  uv run --no-project --managed-python --python 3.13 --with fonttools --with skia-pathops python scripts/root/fonte_univo.py saida.ttf [--mono]
  --mono = largura fixa (Termux); sem ela, proporcional (sistema, data, hora e botoes)
Cada letra = 5 colunas de bits (bit 0 em cima; bit 7 = descida). Corpo de 13 celulas: em 13, 26, 39 px cada celula vira 1, 2, 3
pixels inteiros (por isso o painel usa 26 px). Acentos sao compostos por codigo. Letra que faltar cai na fonte seguinte do Android.
"""
import sys
import unicodedata

CEL, ALTO, BAIXO = 100, 10, 3
TAB = """0000000000 00005F0000 0007000700 147F147F14 242A7F2A12 2313086462 3649562050 0008070300 001C224100 0041221C00 2A1C7F1C2A 08083E0808
0080703000 0808080808 0000606000 2010080402 3E5149453E 00427F4000 7249494946 2141494D33 1814127F10 2745454539 3C4A494931 4121110907 3649494936
464949291E 0000140000 0040340000 0008142241 1414141414 0041221408 0201590906 3E415D594E 7C1211127C 7F49494936 3E41414122 7F4141413E 7F49494941
7F09090901 3E41415173 7F0808087F 00417F4100 2040413F01 7F08142241 7F40404040 7F021C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E 7F09192946
2649494932 03017F0103 3F4040403F 1F2040201F 3F4038403F 6314081463 0304780403 6159494D43 007F414141 0204081020 004141417F 0402010204 4040404040
0003070800 2054547840 7F28444438 3844444428 384444287F 3854545418 00087E0902 18A4A49C78 7F08040478 00447D4000 2040403D00 7F10284400 00417F4000
7C04780478 7C08040478 3844444438 FC18242418 18242418FC 7C08040408 4854545424 04043F4424 3C4040207C 1C2040201C 3C4030403C 4428102844 4C9090907C
4464544C44 0008364100 0000770000 0041360800 0201020402""".split()
ACENTO = {"́": ((3, 0), (2, 1)), "̀": ((1, 0), (2, 1)), "̂": ((2, 0), (1, 1), (3, 1)), "̃": ((1, 1), (2, 0), (3, 1), (4, 0)),
          "̈": ((1, 0), (3, 0)), "̧": ((2, 7), (1, 8))}
IGUAIS = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', " ": " ", "∶": ":"}
EXTRAS = {"°": {(1, 0), (2, 0), (0, 1), (3, 1), (0, 2), (3, 2), (1, 3), (2, 3)}, "…": {(0, 6), (2, 6), (4, 6)}, "·": {(2, 3)},
          "•": {(1, 2), (2, 2), (1, 3), (2, 3)}}
EXTRAS["º"] = EXTRAS["°"] | {(0, 5), (1, 5), (2, 5), (3, 5)}
EXTRAS["ª"] = {(1, 0), (2, 0), (3, 1), (1, 2), (2, 2), (3, 2), (0, 2), (1, 3), (2, 3), (3, 3), (0, 5), (1, 5), (2, 5), (3, 5)}


# 07/12/2026 (Rafael: "no navegador maiusculas e minusculas ficam iguais"): c, e, o, s minusculas com 4 colunas (as
# maiusculas tem 5): no tamanho do navegador elas pareciam a maiuscula encolhida.
ESTREITAS = {"c": "3844442800", "e": "3854541800", "o": "3844443800", "s": "4854542400"}


def pontos(ch):
    """Celulas acesas {(coluna, linha)}; linha 0 = topo da maiuscula, 6 = linha de base, 7 e 8 = descida, negativas = acento."""
    if ch in EXTRAS:
        return set(EXTRAS[ch])
    ch = IGUAIS.get(ch, ch)
    if 32 <= ord(ch) < 127:
        h = ESTREITAS.get(ch, TAB[ord(ch) - 32])
        return {(x, y) for x in range(5) for y in range(8) if int(h[2 * x:2 * x + 2], 16) >> y & 1}
    partes = unicodedata.normalize("NFD", ch)
    if len(partes) != 2 or partes[1] not in ACENTO or ord(partes[0]) > 126:
        return None
    base = pontos(partes[0])
    sobe = 0
    if partes[1] != "̧":
        # 07/12/2026 (Rafael: "o í parece um 1 com um risco"): UMA linha de folga entre o acento e a letra (minúscula
        # sobe 1: o acento fica nas linhas -1 e 0 e a letra comeca na 2; maiuscula sobe 3, acima da linha 0)
        sobe = 3 if partes[0].isupper() else 1
        if partes[0] == "i":
            base = {(x, y) for x, y in base if y >= 2}
    return base | {(x, y - sobe) for x, y in ACENTO[partes[1]]}


def letras():
    r = {chr(c): pontos(chr(c)) for c in range(32, 127)}
    for c in list(range(0xA0, 0x100)) + [ord(k) for k in (*IGUAIS, *EXTRAS)]:
        p = pontos(chr(c))
        if p is not None:
            r[chr(c)] = p
    return r


def largura(ch, p, mono=False):
    """(deslocamento, avanco em celulas): digitos fixos (a hora nao danca), o resto proporcional.
    mono=True (03/12/2026, Termux): tudo com 6 celulas, o desenho na posicao da tabela (colunas 0 a 4)."""
    if mono:
        return 0, 6
    if ch.isdigit() and ch.isascii():
        return 0, 6
    if not p:
        return 0, 4
    xs = [x for x, _ in p]
    return -min(xs), max(xs) - min(xs) + 2


def fonte(saida, nome="Univo 5x7", mono=False):
    import pathops
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    ordem, mapa, glifos, met = [".notdef"], {}, {}, {}

    def glifo(p, dx):
        c = pathops.Path()
        for x, y in p:
            x0, y0 = (x + dx) * CEL, (6 - y) * CEL
            q = pathops.Path()
            pen = q.getPen()
            pen.moveTo((x0, y0)), pen.lineTo((x0, y0 + CEL)), pen.lineTo((x0 + CEL, y0 + CEL)), pen.lineTo((x0 + CEL, y0)), pen.closePath()
            c = pathops.op(c, q, pathops.PathOp.UNION)
        t = TTGlyphPen(None)
        c.draw(t)
        return t.glyph()

    glifos[".notdef"], met[".notdef"] = glifo({(x, y) for x in range(5) for y in range(7) if x in (0, 4) or y in (0, 6)}, 0), (600, 0)
    for ch, p in letras().items():
        n = f"uni{ord(ch):04X}"
        dx, av = largura(ch, p, mono)
        ordem.append(n)
        mapa[ord(ch)] = n
        glifos[n] = glifo(p, dx)
        met[n] = (av * CEL, 0)
    fb = FontBuilder((ALTO + BAIXO) * CEL, isTTF=True)
    fb.setupGlyphOrder(ordem)
    fb.setupCharacterMap(mapa)
    fb.setupGlyf(glifos)
    fb.setupHorizontalMetrics({n: (a, glifos[n].xMin if glifos[n].numberOfContours else 0) for n, (a, _) in met.items()})
    fb.setupHorizontalHeader(ascent=ALTO * CEL, descent=-BAIXO * CEL)
    fb.setupNameTable({"familyName": nome, "styleName": "Regular", "uniqueFontIdentifier": nome.lower().replace(" ", ""), "fullName": nome, "psName": nome.replace(" ", "") + "-Regular", "version": "1.0"})
    fb.setupOS2(sTypoAscender=ALTO * CEL, sTypoDescender=-BAIXO * CEL, sTypoLineGap=0, usWinAscent=ALTO * CEL, usWinDescent=BAIXO * CEL, sxHeight=500, sCapHeight=700)
    fb.setupPost(isFixedPitch=int(mono))
    fb.save(saida)
    print(f"{len(ordem)} letras em {saida}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--mono"]):
        print(__doc__)
        sys.exit(2)
    if sys.argv[2:] == ["--mono"]:
        fonte(sys.argv[1], "Univo 5x7 Mono", mono=True)
    else:
        fonte(sys.argv[1])
