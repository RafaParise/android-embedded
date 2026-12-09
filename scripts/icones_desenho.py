#!/usr/bin/env python3
"""icones_desenho.py - cada icone do A12 desenhado por CODIGO (pedido do Rafael, 02/12/2026): nada vem de imagem.

Tela de 24x24 pixels grandes (x8 = 192 px, sem suavizar); moldura na borda e desenho no miolo de 20x20 (0..19).
Cores: p preto, a azul #0078D4, b branco, c cinza. Um desenho por pacote em ICONES.
  python3 scripts/icones_desenho.py amostra [arquivo.png]   folha com todos, para conferir com os olhos
Quem usa: icones-univo.py (pacote do celular) e icones-linux.py (apps iguais no PC).
"""
import sys

LADO, MIOLO, ESCALA = 24, 20, 8
CORES = {"p": (0, 0, 0, 255), "a": (0, 120, 212, 255), "b": (255, 255, 255, 255), "c": (144, 144, 144, 255)}

# fonte 3x5 (cada linha = 3 bits)
F35 = {k: v for k, v in (x.rsplit(":", 1) for x in """0:75557 1:26227 2:71747 3:71717 4:55711 5:74717 6:74757 7:71111 8:75757 9:75717
A:25755 B:65656 C:34443 D:65556 E:74647 F:74644 G:34553 H:55755 I:72227 J:11152 K:55655 L:44447 M:57755 N:57775 O:25552
P:65644 Q:25573 R:65655 S:74717 T:72222 U:55557 V:55522 W:55577 X:55255 Y:55222 Z:71247 +:02720 -:00700 .:00002 _:00007
::02020 /:11244 %:51245 !:22202 ?:71202""".split())}


class Tela:
    def __init__(self):
        self.g = [["p"] * MIOLO for _ in range(MIOLO)]

    def ponto(self, x, y, c="a"):
        if 0 <= x < MIOLO and 0 <= y < MIOLO:
            self.g[y][x] = c
        return self

    def r(self, x, y, w, h, c="a"):  # retangulo cheio
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.ponto(i, j, c)
        return self

    def q(self, x, y, w, h, c="a"):  # contorno com os 4 cantos cortados
        self.r(x + 1, y, w - 2, 1, c).r(x + 1, y + h - 1, w - 2, 1, c)
        return self.r(x, y + 1, 1, h - 2, c).r(x + w - 1, y + 1, 1, h - 2, c)

    def k(self, x, y, w, h, c="a"):  # cheio com os 4 cantos cortados
        return self.r(x + 1, y, w - 2, h, c).r(x, y + 1, w, h - 2, c)

    def l(self, x0, y0, x1, y1, c="a", e=1):  # linha (Bresenham), espessura e
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy, er = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1), dx + dy
        while True:
            self.r(x0, y0, e, e, c)
            if (x0, y0) == (x1, y1):
                return self
            e2 = 2 * er
            if e2 >= dy:
                er += dy
                x0 += sx
            if e2 <= dx:
                er += dx
                y0 += sy

    def d(self, x, y, n, c="a", furo=0):  # disco de n pixels de diametro no quadrado que comeca em x,y (furo = diametro vazio)
        m = (n - 1) / 2
        for j in range(n):
            for i in range(n):
                q = (i - m) ** 2 + (j - m) ** 2
                if q <= (n / 2) ** 2 - 0.15 and (not furo or q > (furo / 2) ** 2 - 0.15):
                    self.ponto(x + i, y + j, c)
        return self

    def t(self, texto, x, y, c="b", e=1):  # texto 3x5, escala e
        for ch in texto:
            for j, linha in enumerate(F35[ch]):
                for i in range(3):
                    if int(linha) >> (2 - i) & 1:
                        self.r(x + i * e, y + j * e, e, e, c)
            x += 4 * e
        return self

    def m(self, x, y, desenho):  # matriz: letras a b c p; ponto = nao mexe
        for j, linha in enumerate(desenho.split()):
            for i, ch in enumerate(linha):
                if ch != ".":
                    self.ponto(x + i, y + j, ch)
        return self

    def esp(self):  # copia a metade esquerda espelhada para a direita
        for linha in self.g:
            for i in range(MIOLO // 2):
                linha[MIOLO - 1 - i] = linha[i]
        return self


def T():
    return Tela()


def tri(t, x, y, h, c="a"):  # triangulo de "tocar", h impar, apontando para a direita
    for j in range(h):
        t.r(x, y + j, min(j, h - 1 - j) * 2 + 2 if h > 5 else min(j, h - 1 - j) + 1, 1, c)
    return t


def doc(letra, c="a"):
    return T().r(4, 1, 9, 18, c).r(13, 5, 3, 14, c).m(13, 1, "b.. bb. bbb bbb").t(letra, 7, 8, "b", 2)


def casa():
    return T().m(0, 2, """.........aa......... ........aaaa........ .......aaaaaa....... ......aaaaaaaa...... .....aaaaaaaaaa.....
        ....aaaaaaaaaaaa.... ...aaaaaaaaaaaaaa... ..aaaaaaaaaaaaaaaa..""").r(4, 10, 12, 8)


def nuvem(t, x, y, c="a"):
    return t.m(x, y, """.....aaaa..... ...aaaaaaaa... ..aaaaaaaaaaa. .aaaaaaaaaaaaa aaaaaaaaaaaaaa aaaaaaaaaaaaaa .aaaaaaaaaaaa.""".replace("a", c))


def engrenagem():
    t = T().d(2, 2, 16, "a").r(8, 0, 4, 20).r(0, 8, 20, 4)
    for x, y in ((2, 2), (15, 2), (2, 15), (15, 15)):
        t.r(x, y, 3, 3)
    return t.d(6, 6, 8, "p").d(8, 8, 4, "b")


def saladofuturo(prof):
    t = T().m(1, 1, """........aa........ ......aaaaaa...... ....aaaaaaaaaa.... ..aaaaaaaaaaaaaa.. aaaaaaaaaaaaaaaaaa ..aaaaaaaaaaaaaa..
        ....aaaaaaaaaa...b ......aaaaaa.....b ........aa.......b""")
    t.r(4, 9, 12, 4, "a").r(6, 9, 8, 1, "p")
    return t.t("PROF" if prof else "SALA", 2, 14, "b")


def balao(c="a"):
    return T().d(1, 0, 18, c).m(0, 14, """....... aaa.... aaaaa.. aaaaaa. aaaaa..""".replace("a", c))


FONE = """bb...... bbb..... bbb..... bb...... .bb..... .bbb..b. ..bbbbbb ....bbbb .....bb."""


def whats(negocio):
    t = balao().d(3, 2, 14, "p")
    return t.t("B", 7, 4, "b", 2) if negocio else t.m(6, 5, FONE)


def camera(t=None, lente="b"):
    return (t or T()).k(0, 4, 20, 14).r(6, 2, 8, 2).d(5, 6, 10, "p").d(7, 8, 6, lente).r(16, 6, 2, 2, "b")


def bolha(x):
    return T().q(1, 2, 18, 15).r(2, 3, 16, 1)


def barras():
    t = T()
    for i, h in enumerate((5, 9, 13, 17)):
        t.r(1 + i * 5, 18 - h, 3, h, "b" if i == 3 else "a")
    return t


def cartao(nome, x=2):
    return T().k(0, 3, 20, 14).r(0, 6, 20, 2, "p").t(nome, x, 10, "b")


def alvo_qr():
    t = T()
    for x, y in ((0, 0), (13, 0), (0, 13)):
        t.r(x, y, 7, 7).r(x + 1, y + 1, 5, 5, "p").r(x + 2, y + 2, 3, 3, "b")
    for x, y in ((9, 1), (9, 4), (8, 8), (11, 9), (1, 9), (4, 10), (14, 9), (17, 8), (9, 13), (12, 12), (15, 14), (18, 12), (10, 17), (14, 18), (17, 17)):
        t.r(x, y, 2, 2)
    return t


def termux(extra=""):
    t = T().q(0, 1, 20, 17, "c").m(3, 4, "aa.... .aa... ..aa.. ...aa. ..aa.. .aa... aa....").r(10, 10, 6, 1, "b")
    return t.t(extra, 10 - 2 * len(extra) + (1 if extra else 0), 12, "b") if extra else t


def mapa():
    return (T().r(0, 8, 20, 11).l(6, 8, 6, 18, "p").l(13, 8, 13, 18, "p").l(0, 16, 19, 11, "p")
            .d(5, 0, 10, "b").m(6, 8, "bbbbbbbb .bbbbbb. ..bbbb.. ...bb...").d(8, 3, 4, "p"))


def onibus(pay=False):
    t = T().k(2, 1, 16, 15).r(4, 4, 12, 6, "b").r(9, 4, 2, 6, "a").r(5, 2, 10, 1, "p")
    t.r(4, 12, 2, 2, "b").r(14, 12, 2, 2, "b").r(4, 16, 3, 3).r(13, 16, 3, 3)
    return t.k(9, 9, 11, 10, "p").k(10, 10, 10, 9, "b").t("R", 12, 12, "a") if pay else t


def nota(t, x, y, c="b"):
    return t.r(x + 3, y, 8, 3, c).r(x + 3, y, 2, 11, c).r(x + 9, y, 2, 9, c).d(x, y + 9, 5, c).d(x + 6, y + 7, 5, c)


def escudo(c="a"):
    return T().m(2, 1, """.......aa....... ....aaaaaaaa.... aaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaa
        aaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaa .aaaaaaaaaaaaaa. .aaaaaaaaaaaaaa. ..aaaaaaaaaaaa.. ..aaaaaaaaaaaa..
        ...aaaaaaaaaa... ....aaaaaaaa.... .....aaaaaa..... .......aa.......""".replace("a", c))


def letra(s, c="b", fundo="a"):
    t = T().k(0, 0, 20, 20, fundo)
    e = 3 if len(s) == 1 else 2
    larg = (4 * len(s) - 1) * e
    return t.t(s, (20 - larg) // 2 if larg % 2 == 0 else (19 - larg) // 2 + 1, (20 - 5 * e + 1) // 2, c, e)


def blocos():
    t = T()
    for x, y, c in ((0, 14, "a"), (7, 14, "a"), (14, 14, "b"), (0, 7, "b"), (14, 7, "a"), (7, 0, "a"), (7, 7, "a")):
        t.r(x, y, 6, 6, c).r(x + 1, y + 1, 4, 1, "b" if c == "a" else "a").r(x + 1, y + 1, 1, 4, "b" if c == "a" else "a")
    return t


def tijolos():
    t = T()
    for x, y, c in ((0, 5, "a"), (5, 5, "a"), (10, 5, "a"), (5, 0, "a"), (15, 10, "b"), (15, 15, "b"), (10, 15, "b"), (5, 15, "b"), (0, 15, "a"), (0, 10, "a")):
        t.r(x, y, 4, 4, c).r(x + 1, y + 1, 2, 2, "p")
    return t


def envelope(c="a", letra_=""):
    t = T().r(0, 3, 20, 14, c).l(0, 4, 9, 12, "b").l(19, 4, 10, 12, "b").l(0, 3, 9, 11, "b").l(19, 3, 10, 11, "b")
    return t.k(0, 8, 9, 11, "p").k(0, 9, 8, 10, "b").t(letra_, 3, 11, "a") if letra_ else t


def monitor(dentro=None):
    t = T().q(0, 1, 20, 13).q(1, 2, 18, 11).r(7, 14, 6, 2).r(4, 16, 12, 2)
    return dentro(t) if dentro else t


def celular():
    return T().k(5, 0, 10, 20).r(6, 2, 8, 14, "p").r(9, 17, 2, 2, "b")


def ponta(t, x, y, c="b"):
    return t.m(x, y, "b.... bb... bbb.. bbbb. bbbbb bbb.. b.bb. ..bb.".replace("b", c))


def gato():
    return T().m(1, 1, """..bb..........bb.. ..bbb........bbb.. ..bbbbbbbbbbbbbb.. .bbbbbbbbbbbbbbbb. .bbbbbbbbbbbbbbbb. .bbaaaaaaaaaaaabb.
        .bbaapaaaaaapaabb. .bbaapaaaaaapaabb. .bbaaaaaaaaaaaabb. ..bbaaaaaaaaaabb.. ...bbbbbbbbbbbb... bb....bbbbbb...... .bb..bbbbbbbb.....
        ..bbbbbbbbbbbb.... .....bbbbbbbb..... .....bb.bb.bb..... .....bb.bb.bb.....""")


def claude():
    t = T()
    for a, b, c, d in ((9, 0, 9, 19), (0, 9, 19, 9), (3, 3, 16, 16), (16, 3, 3, 16), (6, 0, 13, 19), (13, 0, 6, 19), (0, 6, 19, 13), (0, 13, 19, 6)):
        t.l(a, b, c, d, "a")
    return t.r(10, 0, 1, 20).r(0, 10, 20, 1).d(6, 6, 8, "a").r(8, 8, 4, 4, "b")


def raposa():
    return T().m(0, 1, """a........ aa....... aaa...... aaaa..... aabaa...a aabbaaaaa abbaaaaaa .aaaaaaaa .aaaaaaaa .aaappaaa .aaappaaa bbaaaaaaa
        bbbbaaaaa .bbbbbaaa ..bbbbbba ...bbbbbb ....bbbbb .....bbbb""").r(9, 5, 1, 10).r(9, 14, 1, 5, "b").r(8, 16, 2, 2, "p").esp()


def relogio():
    return T().d(0, 0, 20).d(2, 2, 16, "p").r(9, 4, 2, 7, "b").r(9, 9, 6, 2, "b").r(9, 2, 2, 1).r(9, 17, 2, 1).r(2, 9, 1, 2).r(17, 9, 1, 2)


def calendario():
    t = T().r(1, 3, 18, 16).r(4, 1, 2, 4, "b").r(14, 1, 2, 4, "b").r(2, 7, 16, 11, "p")
    for j in range(3):
        for i in range(4):
            t.r(3 + i * 4, 8 + j * 3 + (j > 0) * 0, 2, 2, "b" if (i, j) == (2, 1) else "a")
    return t


def calculadora():
    t = T().k(2, 0, 16, 20).r(4, 2, 12, 4, "b").t("", 0, 0)
    for j in range(3):
        for i in range(3):
            t.r(4 + i * 5, 8 + j * 4, 2, 2, "p" if i < 2 else "b")
    return t


def pessoa(t, x, y, c="a"):
    return t.d(x + 3, y, 8, c).m(x, y + 9, "...aaaaaaaa... .aaaaaaaaaaaa. aaaaaaaaaaaaaa aaaaaaaaaaaaaa aaaaaaaaaaaaaa".replace("a", c))


def chip():
    t = T().r(4, 4, 12, 12)
    for i in (5, 8, 11, 14):
        t.r(i, 1, 1, 3, "c").r(i, 16, 1, 3, "c").r(1, i, 3, 1, "c").r(16, i, 3, 1, "c")
    return t.r(6, 6, 8, 8, "p").r(8, 8, 4, 4, "b")


def pizza():
    t = T().d(0, 1, 18, "a")
    t.r(9, 1, 11, 9, "p")
    for j in range(8):
        for i in range(8):
            if i * i + (7 - j) ** 2 <= 56:
                t.ponto(11 + i, j, "b")
    return t


def gota():
    return T().m(3, 0, """......aa...... ......aa...... .....aaaa..... .....aaaa..... ....aaaaaa.... ....aaaaaa.... ...aaaaaaaa... ..aaaaaaaaaa..
        ..aaaaaaaaaa.. .aaaaaaaaaaaa. .abaaaaaaaaaa. aabaaaaaaaaaaa aabaaaaaaaaaaa aabbaaaaaaaaaa aaabaaaaaaaaaa .aabbaaaaaaaa.
        .aaabbaaaaaaa. ..aaaaaaaaaa.. ....aaaaaa....""")


def raio(t, x, y, c="b"):
    return t.m(x, y, ".....bbb. ....bbb.. ...bbb... ..bbbbbb. .bbbbbb.. ....bbb.. ...bbb... ..bbb.... ..bb..... .bb......".replace("b", c))


def concha():
    t = T().m(1, 2, """.......aaaa....... .....aaaaaaaa..... ...aaaaaaaaaaaa... ..aaaaaaaaaaaaaa.. .aaaaaaaaaaaaaaaa. aaaaaaaaaaaaaaaaaa
        aaaaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaaaa .aaaaaaaaaaaaaaaa. ..aaaaaaaaaaaaaa.. ...aaaaaaaaaaaa...
        ....aaaaaaaaaa.... ....aaaaaaaaaa.... ....aaaaaaaaaa....""")
    for x in (1, 5, 14, 18):
        t.l(x, 5 if x in (1, 18) else 3, 8 if x < 10 else 11, 14, "b")
    return t.r(9, 3, 2, 12, "b")


def sacola(c="S"):
    return T().q(6, 0, 8, 8).r(2, 5, 16, 14).r(6, 5, 1, 2, "b").r(13, 5, 1, 2, "b").t(c, 7, 8, "b", 2)


def martelo():
    return T().q(1, 0, 18, 14).r(3, 2, 14, 10, "a").t("TV", 7, 5, "b").l(6, 18, 9, 14).l(13, 18, 10, 14)


def mascara():  # Magisk
    return T().m(1, 4, """aa..............aa aaaa..........aaaa aaaaaa.aaaa.aaaaaa aaaaaaaaaaaaaaaaaa aaappppaaaappppaaa aapbbbbpaapbbbbpaa
        aaappppaaaappppaaa .aaaaaaaaaaaaaaaa. ..aaaaaaaaaaaaaa.. ...aaaaa..aaaaa... ....aaa....aaa....""")


def peca():
    t = T().r(4, 1, 13, 16, "c").r(2, 3, 13, 16).r(4, 5, 9, 12, "b")
    return t.d(5, 7, 7, "a").d(7, 9, 3, "b").r(8, 5, 1, 12, "a")


def controle():
    return T().m(0, 4, """...aaaa......aaaa... ..aaaaaaaaaaaaaaaa.. .aaaaaaaaaaaaaaaaaa. .aaabaaaaaaaaaabaaa. .aabbbaaaaaaaabaaba. .aaabaaaaaaaaaabaaa.
        aaaaaaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaaaaaa aaaaaa........aaaaaa aaaaa..........aaaaa .aaa............aaa.""")


def tiktok(c="b"):
    t = T()
    for dx, cor in ((-1, "a"), (1, "a"), (0, c)):
        t.r(10 + dx, 1, 3, 12, cor).d(4 + dx, 9, 9, cor).m(13 + dx, 1, "b... bb.. bbbb bbbb ..bb".replace("b", cor))
    return t.d(7, 12, 3, "p")


def olho():
    return T().m(0, 4, """......aaaaaaaa...... ...aaaaaaaaaaaaaa... ..aaaaaaaaaaaaaaaa.. .aaaaaaaaaaaaaaaaaa. aaaaaaaaaaaaaaaaaaaa aaaaaaaaaaaaaaaaaaaa
        .aaaaaaaaaaaaaaaaaa. ..aaaaaaaaaaaaaaaa.. ...aaaaaaaaaaaaaa... ......aaaaaaaa......""").d(6, 5, 8, "p").r(7, 6, 1, 6, "b").r(9, 6, 2, 6, "b").r(12, 6, 1, 6, "b")


def teclado():
    t = T().k(0, 3, 20, 14)
    for j in range(3):
        for i in range(5):
            t.r(2 + i * 3 + (j % 2) + (i > 0) * 0, 5 + j * 3, 2, 2, "b" if j == 1 and i == 2 else "p")
    return t.r(5, 14, 10, 1, "b")


def ondas(t, cx, cy, c="a"):
    return t.d(cx - 10, cy - 10, 20, c, 16).d(cx - 6, cy - 6, 12, c, 8)


def antena():
    t = ondas(T(), 10, 8)
    for x in range(20):
        for y in range(14, 20):
            t.ponto(x, y, "p")
    for y in range(0, 20):
        for x in range(7, 13):
            t.ponto(x, y, "p")
    return t.d(8, 6, 4, "b").r(9, 9, 2, 10, "b").r(6, 17, 8, 2, "b")


def claquete():
    t = T().r(1, 8, 18, 11).r(1, 3, 18, 4, "b")
    for x in (3, 8, 13):
        t.l(x, 6, x + 3, 3, "p", 2)
    t.r(0, 7, 20, 1, "p")
    return tri(t, 8, 10, 7, "b")


def gamesir():  # 08/12/2026 refeito a partir do logo original (pedido do Rafael): G branco com a cabeca de aguia (rascunho do logo, limpo a mao)
    return T().m(0, 0, """aaaaaaaaaaaaaaaaaaaa
aaaaaaaaabbbaaaaaaaa
aaaaaabbbbaaabaaaaaa
aaaaabbbaaaaaaaaaaaa
aaaabbaaabbbbbbaaaaa
aaabbbaabbbbbbbbaaaa
aabbbaabbbbbbbbbaaaa
aabbbabbbbbbbbbbaaaa
aabbaabbbbbbbbbaaaaa
aabbaaaaaaaaaaaaaaaa
aabbbaaaaaabbbbbbaaa
aabbbaaaaabbbabbbbaa
aabbbaaaaaabbbbbbbaa
aabbbbaaaaabbbbbbbaa
aaabbbaaaaabbbbbbbaa
aaabbbbbaaabbbbbbaaa
aaaabbbbbbbbbbbbaaaa
aaaaaabbbbbbbbbaaaaa
aaaaaaaabbbbaaaaaaaa
aaaaaaaaaaaaaaaaaaaa""")


def vlc():  # 03/12/2026: cone de transito com faixas
    t = T()
    for y in range(1, 16):
        w = 2 + (y * 12) // 15
        t.r(10 - w // 2 - w % 2, y, w + w % 2, 1, "b" if y % 5 in (3, 4) else "a")
    return t.k(1, 16, 18, 3, "c")


def mercadolivre():  # 03/12/2026: "ML" em traco grosso no oval (o aperto de maos nao cabe legivel; o M da fonte 3x5 vira H)
    return T().k(0, 3, 20, 14).k(1, 2, 18, 16).m(2, 6, """bb.....bb.bb... bbb...bbb.bb... bbbb.bbbb.bb... bb.bbb.bb.bb...
        bb..b..bb.bb... bb.....bb.bb... bb.....bb.bbbbb bb.....bb.bbbbb""")


def vpnhotspot():  # 03/12/2026: ondas de hotspot com cadeado (o hotspot dos professores pela VPN)
    t = ondas(T(), 10, 9)
    for y in range(9, 20):
        for x in range(4, 16):
            t.ponto(x, y, "p")
    return t.q(7, 6, 6, 7, "b").r(6, 10, 8, 8, "b").r(9, 12, 2, 3, "a")


def univo_chat():  # 03/12/2026: o app do Univo (balao de conversa com o U grosso)
    t = T().k(1, 1, 18, 14).r(3, 15, 4, 1).r(3, 16, 3, 1).r(3, 17, 2, 1).r(3, 18, 1, 1)
    return t.m(6, 3, """bb...bb bb...bb bb...bb bb...bb bb...bb bbb.bbb .bbbbb.""")


def arena():  # 08/12/2026 refeito a partir do logo original (pedido do Rafael)
    t = T().r(2, 0, 4, 1, "c").r(8, 0, 4, 1, "a").r(14, 0, 4, 1, "c")
    t.k(0, 1, 20, 13, "b").k(0, 12, 6, 8, "b").k(7, 12, 6, 7, "b").k(14, 12, 6, 8, "b").r(1, 12, 18, 2, "b")
    t.r(3, 3, 1, 5, "p").r(1, 5, 5, 1, "p")                      # direcional
    t.d(7, 2, 7, "a").t("A", 9, 3, "b")                           # o A no meio
    t.r(15, 2, 2, 2, "a").r(17, 4, 2, 2, "a").r(15, 6, 2, 2, "a")  # botoes
    t.d(2, 8, 4, "p").r(3, 9, 2, 2, "c")                          # analogico esquerdo
    t.d(15, 9, 3, "a")                                            # botao grande
    t.d(8, 13, 4, "p").r(9, 14, 2, 2, "c")                        # analogico do meio
    return t


def mercadopago():  # 08/12/2026 (o Rafael escolheu esta versao, em diagonal) refeito a partir do logo original (pedido do Rafael): oval azul de borda branca; duas maos em diagonal que se apertam no meio
    t = T().m(0, 0, """....................
....................
......bbbbbbbb......
...bbbaaaaaaaabbb...
.bbaaaaaaaaaaaaaabb.
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
baaaaaaaaaaaaaaaaaab
.baaaaaaaaaaaaaaaab.
..bbaaaaaaaaaaaaabb.
....bbbaaaaaaabbb...
.......bbbbbbb......""")
    t.l(1, 11, 9, 7, "b", 3).l(18, 6, 10, 10, "b", 3)      # os dois bracos
    t.r(8, 7, 5, 4, "b")                                     # as maos juntas
    return t.ponto(9, 9, "p").ponto(11, 9, "p").ponto(10, 10, "p").ponto(12, 10, "p")


def ordoc():  # 08/12/2026 refeito a partir do logo original (pedido do Rafael): anel cortado em 3 com o circulo no meio
    t = T().d(0, 0, 20, "b", 12)
    t.l(10, 0, 10, 5, "p", 2).l(1, 15, 5, 12, "p", 2).l(19, 15, 15, 12, "p", 2)
    return t.d(6, 6, 8, "a")


def radio():
    t = T().l(4, 5, 15, 0, "c").k(0, 5, 20, 14).d(2, 8, 8, "p").d(4, 10, 4, "b").r(12, 8, 6, 2, "b")
    return t.r(12, 12, 2, 2, "p").r(16, 12, 2, 2, "p").r(12, 16, 6, 1, "p")


def mao():
    t = escudo().r(7, 5, 2, 8, "b").r(9, 4, 2, 8, "b").r(11, 5, 2, 8, "b").r(13, 7, 1, 5, "b").r(5, 9, 2, 3, "b")
    return t.r(6, 11, 7, 3, "b")


def folha(t, x, y, w, h, linhas, c="a"):
    t.r(x, y, w, h, c)
    for i in range(linhas):
        t.r(x + 2, y + 3 + i * 3, w - 4 - (i == linhas - 1) * 3, 1, "b")
    return t


def robo():  # F-Droid
    return (T().l(3, 0, 6, 3).l(16, 0, 13, 3).k(1, 3, 18, 6).r(5, 5, 2, 2, "b").r(13, 5, 2, 2, "b").k(1, 10, 18, 10)
            .d(6, 11, 8, "b").d(8, 13, 4, "a"))


def pasta():
    return T().r(0, 3, 8, 3).r(0, 5, 20, 13).r(1, 7, 18, 1, "b")


def foto():
    t = T().r(0, 2, 20, 16).r(1, 3, 18, 14, "p").d(13, 4, 4, "b")
    for x in range(1, 19):
        h = max(0, 8 - abs(x - 7)), max(0, 5 - abs(x - 14))
        t.r(x, 17 - max(h), 1, max(h))
    return t


def fone_ouvido():
    return T().d(1, 1, 18, "a", 14).r(0, 12, 20, 8, "p").r(1, 10, 4, 8, "a").r(15, 10, 4, 8, "a").r(2, 11, 2, 6, "b").r(16, 11, 2, 6, "b")


def kdec():
    return T().k(0, 2, 9, 16).r(1, 4, 7, 11, "p").r(4, 16, 1, 1, "b").r(11, 5, 9, 10).r(12, 6, 7, 7, "p").r(8, 9, 5, 2, "b").r(14, 16, 4, 1)


def localsend():  # 08/12/2026 refeito a partir do logo original (pedido do Rafael): anel tracejado (8 pedacos) e o circulo grande no meio
    t = T().d(0, 0, 20, "a", 16).d(5, 5, 10, "a")
    for x0, y0, x1, y1 in ((10, 0, 10, 3), (10, 16, 10, 19), (0, 10, 3, 10), (16, 10, 19, 10),
                           (2, 2, 5, 5), (17, 2, 14, 5), (2, 17, 5, 14), (17, 17, 14, 14)):
        t.l(x0, y0, x1, y1, "p", 2)
    return t


def microfone():
    return T().k(6, 0, 8, 12).r(8, 2, 1, 6, "b").r(3, 8, 1, 5, "b").r(16, 8, 1, 5, "b").r(4, 13, 2, 2, "b").r(14, 13, 2, 2, "b").r(6, 15, 8, 1, "b").r(9, 16, 2, 3, "b").r(6, 19, 8, 1, "b")


def tailscale():
    t = T()
    for j in range(3):
        for i in range(3):
            t.d(i * 7, j * 7, 6, "b" if j == 1 or (j, i) == (2, 1) else "a")
    return t


def lua():
    return T().d(0, 0, 20).d(6, -2, 16, "p").r(13, 10, 1, 5, "b").r(11, 12, 5, 1, "b")


def foca():
    return T().m(1, 3, """.......aaaa....... .....aaaaaaaa..... ....aaaaaaaaaa.... ...aabaaaaaabaa... ...aaaaappaaaaa... ...aabbbppbbbaa...
        ...abbbbbbbbbba... ....abbppppbba.... ...aaabbbbbbaaa... ..aaaaaaaaaaaaaa.. .aaaaaaaaaaaaaaaa. aaa.aaaaaaaaaa.aaa aa..aaaaaaaaaa..aa""")


def mahjong():
    t = T().k(4, 1, 14, 18).k(2, 0, 14, 18, "b").d(5, 1, 8, "a").d(7, 3, 4, "b")
    return t.r(4, 11, 2, 5, "a").r(8, 11, 2, 5, "a").r(12, 11, 2, 5, "a")


def seta_baixo():
    return T().d(0, 0, 20).r(8, 3, 4, 7, "b").m(4, 10, "bbbbbbbbbbbb .bbbbbbbbbb. ..bbbbbbbb.. ...bbbbbb... ....bbbb.... .....bb.....")


def eleitor():  # 08/12/2026 refeito a partir do logo original (pedido do Rafael): e-Titulo: celular com o cartao (pessoa + linhas) e a digital
    t = T().k(4, 0, 12, 20, "a").r(5, 2, 10, 14, "b")
    t.d(6, 3, 3, "a").r(6, 6, 3, 2, "a")                         # pessoa
    t.r(10, 4, 4, 1, "a").r(10, 6, 4, 1, "a").r(10, 8, 3, 1, "a")
    t.d(7, 10, 6, "a", 4).r(9, 12, 2, 2, "a").r(9, 15, 2, 1, "b")  # digital
    return t.r(8, 17, 4, 1, "b")


def carteira():
    return T().k(0, 0, 20, 20).d(7, 3, 6, "b").r(5, 10, 10, 1, "b").t("CTPS", 2, 13, "b")


def habilitacao():
    return T().k(0, 3, 20, 15).d(2, 5, 5, "b").r(2, 11, 5, 4, "b").t("CNH", 8, 6, "b").r(9, 13, 8, 1, "b").r(9, 15, 5, 1, "b")


def santander():
    return T().m(2, 0, """.......a........ .......aa....... ......aaa....... ......aaaa...... .....aaaaa..a... .....aaaaaa.aa.. ..a...aaaaa.aa.. .aa...aaaaaaaa..
        aaa....aaaaaaaa. aaaa....aaaaaaaa aaaaa....aaaaaaa aaaaaa...aaaaaaa .aaaaaaaaaaaaaa. ..aaaaaaaaaaaa.. ....aaaaaaaa....""").r(3, 17, 14, 2, "b")


def pino():  # 05/12/2026: Google Maps = o pino de localizacao (o Organic Maps ja e o mapa dobrado)
    return T().m(3, 0, """....aaaaaa.... ..aaaaaaaaaa.. .aaaaaaaaaaaa. .aaaaabbaaaaa. aaaaabbbbaaaaa aaaabbbbbbaaaa aaaabbbbbbaaaa
        aaaaabbbbaaaaa .aaaaabbaaaaa. .aaaaaaaaaaaa. ..aaaaaaaaaa.. ...aaaaaaaa... ....aaaaaa.... .....aaaa.....
        .....aaaa..... ......aa...... ......aa......""").r(5, 18, 10, 1, "c")


def onedrive():  # 05/12/2026: as duas nuvens da marca (atras cinza, na frente azul com borda branca)
    t = nuvem(T(), 0, 3, "c")
    return nuvem(nuvem(t, 5, 8, "b").r(6, 13, 13, 2, "b"), 6, 9, "a")


def ardp():  # 08/12/2026 refeito a partir do logo (pedido do Rafael): circulo cinza, 4 quadrados, porta de rede e o cabo
    t = T().d(0, 0, 20, "c").r(4, 3, 5, 5).r(10, 3, 5, 5).r(4, 9, 5, 5).r(10, 9, 5, 5)
    t.r(7, 6, 5, 4, "p").r(8, 7, 3, 1, "b")                       # porta de rede (com os contatos)
    return t.r(11, 13, 4, 3, "b").l(12, 16, 8, 18, "b").l(8, 18, 3, 17, "b").l(3, 17, 2, 15, "b")  # o cabo plugado


def miracast():  # 05/12/2026: o simbolo de transmitir para a TV (tela com o canto aberto + ponto e 2 arcos no canto de baixo)
    t = T().r(0, 1, 20, 2).r(18, 1, 2, 15).r(11, 14, 9, 2).r(0, 1, 2, 7)
    for y in range(MIOLO):
        for x in range(MIOLO):
            r = ((x + 0.5) ** 2 + (19.5 - y) ** 2) ** 0.5
            if r <= 3.2 or 5.6 <= r <= 7.6 or 9.6 <= r <= 11.6:
                t.ponto(x, y, "a")
    return t



def afreerdp():  # o bichinho azul espiando: orelha alta, olho grande, focinho
    return T().m(0, 0, """.........aa.........
........aaa.........
.......aaaa.........
......aaaca.........
......aaaca.........
.....aaaaca.........
.....aaaaca..a......
.....aaaaaa.aaa.....
....aaaaaaaaaaa.....
...aaaaaaaaaaaaa....
..aaaaaaaaaaaaaaa...
..abbbbaaaaaaaaaa...
.abbbbbbaaaaaaaaaa..
.abbppbbaaaaaaapaa..
.abbppbbaaaaaaaaaa..
.abbbbbbaaaaaaaaaa..
..abbbbaaaaaaaaaaa..
..aaaaaaaaaaaaaaaa..
..aaaaaaaaaaaaaaaa..
..aaaaaaaaaaaaaaaa..""")


def binaryeye():  # olho branco com as barras do codigo no fundo azul
    t = T().k(0, 0, 20, 20, "a").d(2, 2, 16, "b")
    for x, w in ((5, 1), (7, 2), (10, 1), (12, 2), (15, 1)):
        for i in range(x, x + w):
            for y in range(20):
                if (i - 9.5) ** 2 + (y - 9.5) ** 2 <= 5.6 ** 2:
                    t.ponto(i, y, "p")
    return t


def meuinss():  # o losango do INSS (escudo azul) com a sigla
    t = T().k(0, 0, 20, 20, "a")
    t.m(4, 2, """.....bb..... ....bbbb.... ...bbaabb... ..bbaaaabb.. .bbaaaaaabb. bbaaaaaaaabb
        .bbaaaaaabb. ..bbaaaabb.. ...bbaabb... ....bbbb.... .....bb.....""")
    return t.t("INSS", 2, 14, "b")


def detran():  # o D do Detran-SP com a seta de "tocar"
    t = T().k(1, 1, 18, 18, "b")
    t.m(4, 3, """aaaaaaa..... aaaaaaaaa... aa.....aaa.. aa......aa.. aa......aaa. aa.......aa aa.......aa aa......aaa
        aa......aa.. aa.....aaa.. aaaaaaaaa... aaaaaaa.....""")
    return t.m(7, 6, "a.. aa. aaa aa. a..")


ICONES = {
    "com.google.android.apps.maps": pino,
    "com.microsoft.skydrive": onedrive,
    "com.iiordanov.freeaRDP": ardp,
    "com.mattgmg.miracastwidget": miracast,
    "com.android.settings": engrenagem,
    "com.android.vending": lambda: tri(T(), 2, 0, 19).l(2, 0, 11, 9, "b").l(2, 18, 11, 9, "b"),
    "com.google.android.gm": lambda: T().r(0, 3, 20, 14, "b").r(0, 3, 4, 14).r(16, 3, 4, 14).l(1, 3, 9, 11, "a", 2).l(17, 3, 9, 11, "a", 2).r(4, 14, 12, 3, "p"),
    "app.lawnchair": lambda: casa().r(8, 12, 4, 6, "b"),
    "com.akylas.enforcedoze": lambda: T().t("Z", 1, 8, "a", 2).t("Z", 8, 1, "b", 3).r(1, 18, 6, 1, "p"),
    "com.google.android.apps.docs": lambda: T().m(0, 2, """......aaaaaaaa...... .....aapaaaaaaa..... ....aaaapaaaaaaa.... ....aaaaapaaaaaa.... ...aaaaaaapaaaaaa...
        ..aaaaaaa..paaaaaa.. ..aaaaaa....aaaaaa.. .aaaaaa......aaaaaa. .aaaaaapppppppppppp. aaaaaapbbbbbbbbbbbbb aaaaapbbbbbbbbbbbbbb aaaapbbbbbbbbbbbbbb.
        .aapbbbbbbbbbbbbbb.. ..pbbbbbbbbbbbbbb... ..bbbbbbbbbbbbbbb..."""),
    "com.microsoft.office.outlook": lambda: envelope("a", "O"),
    "com.santander.app": santander,
    "dev.ukanth.ufirewall": lambda: T().r(0, 8, 20, 11).r(0, 11, 20, 1, "p").r(0, 15, 20, 1, "p").r(6, 8, 1, 3, "p").r(13, 8, 1, 3, "p").r(3, 12, 1, 3, "p").r(
        10, 12, 1, 3, "p").r(16, 12, 1, 3, "p").r(6, 16, 1, 3, "p").r(13, 16, 1, 3, "p").m(6, 0, "...b.... ..bb..b. .bbbb.b. .bbbbbbb bbbabbbb bbaaabbb bbaaaabb .bbaabb."),
    "net.sourceforge.opencamera": camera,
    "net.thunderbird.android": lambda: T().d(0, 0, 20).d(4, 5, 14, "p").r(5, 7, 12, 8, "b").l(5, 7, 10, 11, "a").l(16, 7, 11, 11, "a").m(0, 0, "aaaa aaa."),
    "com.sec.android.app.fm": radio,
    "app.organicmaps": mapa,
    "br.com.bradesco.next": lambda: T().k(0, 0, 20, 20).r(4, 4, 3, 12, "b").r(13, 4, 3, 12, "b").l(6, 5, 12, 13, "b", 2),
    "br.com.mksolutions.mksac.eteccnet": lambda: antena(),
    "br.com.mobilebus": onibus,
    "br.com.pmb.abt.piracicabana": lambda: onibus(True),
    "br.com.sabesp.android.sabespmobile": gota,
    "br.com.swa.jacad_mobile": lambda: T().m(0, 1, """.........aa......... ......aaaaaaaa...... ...aaaaaaaaaaaaaa... aaaaaaaaaaaaaaaaaaaa ...aaaaaaaaaaaaaa...
        ......aaaaaaaa......""").t("EDU", 1, 10, "b").r(15, 12, 5, 1).r(17, 10, 1, 5).r(1, 17, 18, 1),
    "br.com.vivo": lambda: T().d(8, 0, 5, "b").m(1, 5, """aaa...........aaa. aaaa.........aaaa. .aaaa.......aaaa.. ..aaaa.....aaaa... ..aaaaa...aaaaa... ...aaaaa.aaaaa....
        ....aaaaaaaaa..... ....aaaaaaaaa..... .....aaaaaaa...... ......aaaaa....... ......aaaaa....... .......aaa........"""),
    "br.gov.dataprev.carteiradigital": carteira,
    "br.gov.dataprev.meuinss": meuinss,
    # 08/12/2026: Cromite (navegador padrao; medido: metade da CPU do Fennec): disco, anel branco e a haste em diagonal
    "org.cromite.cromite": lambda: T().d(0, 0, 20).d(3, 4, 13, "b", 7).l(12, 7, 17, 2, "b", 3).d(6, 7, 7, "a"),
    "de.felixnuesse.extract": lambda: T().k(0, 0, 20, 20).t("RS", 2, 5, "b", 2),  # Round Sync (08/12/2026)
    # 08/12/2026: Outlook, OneDrive e Google Drive no navegador do Ordoc (atalhos do app Botoes; os apps sairam)
    "br.kit.botoes/br.kit.botoes.WebOutlook": lambda: ICONES["com.microsoft.office.outlook"](),
    "br.kit.botoes/br.kit.botoes.WebOneDrive": lambda: ICONES["com.microsoft.skydrive"](),
    "br.kit.botoes/br.kit.botoes.WebDrive": lambda: ICONES["com.google.android.apps.docs"](),
    "br.kit.botoes/br.kit.botoes.WebGmail": lambda: ICONES["com.google.android.gm"](),
    "br.kit.botoes/br.kit.botoes.WebTeams": lambda: ICONES["com.microsoft.teams"](),
    # 09/12/2026: o app do Instagram saiu (Meta); fica o site no navegador, com o mesmo ícone pixel
    "br.kit.botoes/br.kit.botoes.WebInstagram": lambda: ICONES["com.instagram.android"](),
    # 08/12/2026: OldBoard (leitor KW1281 do Gol pelo cabo KKL; projeto carro-diag)
    "com.oldboard.oldboard": lambda: T().k(0, 2, 20, 16).t("OBD", 5, 4, "b").t("GOL", 5, 11, "b"),
    # 08/12/2026: Univo Injecao (app proprio, 100% Rust, projeto carro-diag): "INJ" sobre o "U" do Univo
    # 09/12/2026 (pedido do Rafael): a "luz da injeção" do painel (o motor), em azul e pixel art
    "br.univo.injecao": lambda: T().m(0, 4, """......aaaaaa........ ........aa.......... ...aaaaaaaaaaaa..... ...aaaaaaaaaaaa.aa.. a..aaaaaaaaaaaaaaaa. aaaaaaaaaaaaaaaaaaa. a..aaaaaaaaaaaaaaaa. a..aaaaaaaaaaaaaaaa. aaaaaaaaaaaaaaaaaaa. a..aaaaaaaaaaaaaaaa. ...aaaaaaaaaaaa.aa.. ...aaaaaaaaaaaa....."""),
    "br.gov.sp.detran.consultas": detran,
    "br.gov.meugovbr": lambda: T().k(0, 2, 20, 16).t("GOV", 5, 4, "b").t("BR", 7, 11, "b"),
    "br.gov.serpro.cnhe": habilitacao,
    "br.gov.sp.educacao.saladofuturo": lambda: saladofuturo(False),
    "br.gov.sp.educacao.saladofuturo.professores": lambda: saladofuturo(True),
    "br.gov.sp.educacao.sed.android": lambda: T().q(0, 1, 20, 15).q(1, 2, 18, 13).t("SED", 5, 6, "b").l(5, 19, 8, 16).l(14, 19, 11, 16),
    "br.gov.sp.policiamilitar.sp190": lambda: escudo().t("190", 5, 6, "b"),
    "br.gov.sp.prodesp.sousp": lambda: T().k(0, 0, 20, 20).t("SOU", 5, 4, "b").t("SP", 7, 11, "b"),
    "br.jus.tse.eleitoral.etitulo": eleitor,
    "com.anthropic.claude": claude,
    "com.block.juggle": blocos,
    "com.brouken.player": lambda: tri(T().d(0, 0, 20).d(2, 2, 16, "p"), 7, 5, 10 - 1, "b"),
    "com.elektro.elektrofacil": lambda: raio(T().d(0, 0, 20), 5, 5),
    "com.facebook.katana": lambda: T().k(0, 0, 20, 20).r(10, 6, 3, 14, "b").r(7, 10, 9, 3, "b").r(11, 3, 5, 3, "b"),
    "com.freerdp.afreerdp": afreerdp,
    "com.github.android": gato,
    "com.gitlab.mudlej.MjPdfReader": lambda: T().r(2, 0, 16, 20).r(2, 7, 16, 7, "b").t("PDF", 5, 8, "a"),
    "com.google.android.diskusage": pizza,
    "com.valvesoftware.android.steam.community": lambda: steam(),  # 05/12/2026: o mesmo desenho do Steam do PC (reinstalado pela Play)
    "com.instagram.android": lambda: T().k(0, 0, 20, 20).k(2, 2, 16, 16, "p").d(5, 5, 10, "b").d(7, 7, 6, "p").r(14, 4, 2, 2, "b"),
    "com.junkfood.seal": foca,
    "com.kgurgul.cpuinfo": chip,
    "com.kwai.video": lambda: T().d(2, 0, 8, "a", 4).d(10, 0, 8, "a", 4).k(1, 8, 14, 11).r(5, 11, 6, 5, "b").m(15, 10, "...a .aaa aaaa aaaa aaaa .aaa ...a"),
    "com.limelight": lua,
    "com.mercadopago.wallet": mercadopago,
    "com.microsoft.office.word": lambda: doc("").m(5, 8, "b..b..b b..b..b b..b..b b.b.b.b b.b.b.b .b...b."),
    "com.microsoft.teams": lambda: pessoa(T(), 7, 2, "c").k(0, 6, 13, 13).t("T", 4, 8, "b", 2),
    "com.odete.samsung": lambda: T().k(0, 3, 20, 14).r(0, 6, 20, 2, "p").t("ITAU", 2, 10, "b"),
    "com.ordoc.app": ordoc,
    "com.primety.sodexomobile": lambda: T().d(0, 0, 20).r(5, 3, 1, 5, "b").r(7, 3, 1, 5, "b").r(9, 3, 1, 5, "b").r(5, 7, 5, 2, "b").r(7, 9, 1, 8, "b").m(12, 3, ".bb bbb bbb bbb bbb bbb ..b ..b ..b ..b ..b ..b ..b ..b"),
    "com.puzzlegames.puzzlebrickslegend": tijolos,
    "com.raizen.acelera": concha,
    "com.shopee.br": sacola,
    "com.ss.android.ttmd.video": lambda: T().m(4, 0, "b..b..b..b.. .b.b..b.b... ..bbbbbb....").d(3, 3, 14).l(4, 6, 13, 15, "p").l(8, 4, 15, 11, "p").l(15, 6, 6, 15, "p").l(11, 4, 4, 11, "p").m(8, 7, "b... bbb. bbbb bbb. b..."),
    "com.tailscale.ipn": tailscale,
    "com.taxis99": lambda: T().k(0, 0, 20, 20).t("99", 3, 5, "b", 2),
    "com.termux": termux,
    "com.termux.api": lambda: termux("API"),
    "com.termux.boot": lambda: termux("ON"),
    "com.termux.widget": lambda: termux("WG"),
    "com.topjohnwu.magisk": mascara,
    "com.vitastudio.mahjong": mahjong,
    "com.whatsapp": lambda: whats(False),
    "com.whatsapp.w4b": lambda: whats(True),
    "com.xiaoji.xtouch": gamesir,
    "br.embeeded.univo": univo_chat,
    "org.videolan.vlc": vlc,
    "com.mercadolibre": mercadolivre,
    "be.mygod.vpnhotspot": vpnhotspot,
    "com.zhiliaoapp.musically": tiktok,
    "de.markusfisch.android.binaryeye": binaryeye,
    "helium314.keyboard": teclado,
    "info.dvkr.screenstream": lambda: monitor(lambda t: t.d(8, 6, 4, "b").r(5, 5, 1, 5, "b").r(14, 5, 1, 5, "b")),
    "io.github.devhyper.openvideoeditor": claquete,
    "io.github.rafaparise.arena": arena,
    "net.programmierecke.radiodroid2": lambda: T().r(3, 5, 14, 13).q(0, 8, 3, 8).q(17, 8, 3, 8).l(5, 0, 7, 4).l(14, 0, 12, 4).r(6, 8, 2, 2, "b").r(12, 8, 2, 2, "b").r(5, 13, 10, 1, "b").r(7, 12, 1, 3, "b").r(12, 12, 1, 3, "b"),
    "org.adaway": mao,
    "org.documentfoundation.libreoffice": lambda: folha(T(), 3, 0, 14, 20, 5).m(12, 0, "pbbbb .pbbb ..pbb ...pb").m(13, 0, "pppp .ppp ..pp ...p"),
    "org.fdroid.fdroid": robo,
    "org.fossify.calendar": calendario,
    "org.fossify.clock": relogio,
    "org.fossify.contacts": lambda: pessoa(T(), 3, 2),
    "org.fossify.filemanager": pasta,
    "org.fossify.gallery": foto,
    "org.fossify.math": calculadora,
    "org.fossify.messages": lambda: T().k(0, 1, 20, 14).m(3, 15, "aaaaa aaa.. aa... a....").r(4, 7, 2, 2, "b").r(9, 7, 2, 2, "b").r(14, 7, 2, 2, "b"),
    "org.fossify.musicplayer": lambda: nota(T().k(0, 0, 20, 20), 4, 4),
    "org.fossify.notes": lambda: folha(T(), 2, 0, 15, 20, 5),
    "org.fossify.phone": lambda: T().m(1, 1, """.aaa.............. aaaaa............. aaaaaa............ aaaaaa............ aaaaaa............ aaaaa............. aaaa.............. .aaaa.............
        .aaaaa............ ..aaaaa........... ...aaaaa....aa.... ....aaaaa..aaaaa.. .....aaaaaaaaaaaa. ......aaaaaaaaaaaa .......aaaaaaaaaaa ........aaaaaaaaa.
        ..........aaaaaa..""").l(11, 1, 18, 8, "b").l(11, 5, 14, 8, "b"),
    "org.kde.kdeconnect_tp": kdec,
    "org.localsend.localsend_app": localsend,
    "org.mozilla.fennec_fdroid": raposa,
    "org.schabi.newpipe": lambda: tri(T().d(0, 0, 20), 7, 4, 11, "b"),
    "org.woheller69.whisper": microfone,
    # 08/12/2026: apps novos (pedido do Rafael: nenhum app sem icone proprio)
    "at.tomtasche.reader": lambda: doc("O"),  # OpenDocument Reader: folha com O
    "com.collabora.libreoffice": lambda: folha(T(), 3, 0, 14, 20, 2).r(13, 0, 4, 4, "p").m(13, 0, "bbb. bb.. b...").t("C", 7, 9, "b", 2),
    "com.kunzisoft.keepass.libre": lambda: T().d(0, 5, 10, "a", 4).r(9, 9, 11, 2).r(14, 11, 2, 3).r(18, 11, 2, 4),  # chave
    "com.x8bit.bitwarden": lambda: escudo().t("B", 7, 5, "b", 2),
    "net.typeblog.shelter": lambda: casa().r(9, 12, 3, 6, "p"),  # abrigo com porta
    "com.android.gpstest.osmdroid": lambda: T().r(0, 7, 6, 6).r(14, 7, 6, 6).r(6, 9, 2, 2, "b").r(12, 9, 2, 2, "b").k(8, 6, 4, 8).r(9, 14, 2, 2, "b").l(4, 19, 10, 16, "c").l(16, 19, 10, 16, "c").r(1, 9, 4, 1, "p").r(15, 9, 4, 1, "p"),  # satelite (GPSTest)
    "com.android.stk": lambda: T().k(3, 0, 14, 20).m(3, 0, "pppp ppp. pp.. p...").r(6, 8, 8, 8, "c").r(6, 11, 8, 1, "p").r(9, 8, 1, 8, "p").r(11, 8, 1, 8, "p"),  # chip SIM
    # sem app proprio na lista do launcher, mas usados no PC e no atalho da IA
    "univo-core": lambda: T().q(0, 0, 20, 20).r(4, 4, 3, 9).r(11, 4, 3, 9).k(4, 11, 10, 4).r(7, 11, 4, 1, "p").r(15, 15, 3, 2, "b"),
}


def disco():
    return T().k(1, 3, 18, 14).r(3, 5, 14, 6, "p").d(7, 5, 6, "b").r(14, 13, 2, 2, "b").r(4, 13, 6, 1, "p")


def planilha():
    t = T().r(2, 0, 16, 20).r(4, 4, 12, 12, "b")
    for i in (7, 11):
        t.r(i, 4, 1, 12).r(4, i, 12, 1)
    return t


def globo():
    return T().d(0, 0, 20).d(1, 1, 18, "p").d(5, 0, 10, "a").d(6, 1, 8, "p").r(1, 9, 18, 1).r(9, 1, 1, 18).r(5, 4, 1, 12).r(14, 4, 1, 12).r(2, 5, 16, 1).r(2, 14, 16, 1)


def lixeira():
    return T().r(7, 0, 6, 2, "b").r(2, 2, 16, 2, "b").r(3, 5, 14, 15).r(6, 7, 1, 11, "p").r(9, 7, 2, 11, "p").r(13, 7, 1, 11, "p")


def chromium():
    t = T().d(0, 0, 20).l(10, 5, 18, 5, "p").l(5, 12, 1, 5, "p").l(13, 13, 9, 19, "p")
    return t.d(4, 4, 12, "p").d(5, 5, 10, "b").d(7, 7, 6, "a")


def steam():
    return T().d(0, 0, 20).d(10, 3, 8, "b").d(12, 5, 4, "a").l(0, 10, 7, 13, "b", 2).l(8, 12, 12, 9, "b", 2).d(5, 11, 6, "b").d(7, 13, 2, "a")


def obs():
    t = T().d(0, 0, 20).d(1, 1, 18, "p")
    return t.d(6, 2, 8, "b").d(8, 4, 4, "a").d(2, 9, 8, "b").d(4, 11, 4, "a").d(10, 9, 8, "b").d(12, 11, 4, "a")


def cone():
    return T().m(4, 0, """.....bb..... .....bb..... ....aaaa.... ....aaaa.... ....aaaa.... ...bbbbbb... ...bbbbbb... ...aaaaaa... ..aaaaaaaa..
        ..aaaaaaaa.. ..bbbbbbbb.. .bbbbbbbbbb. .aaaaaaaaaa. .aaaaaaaaaa.""").r(1, 15, 18, 4)


def lapis(t):
    return t.l(9, 16, 16, 9, "p", 4).l(10, 16, 17, 9, "b", 2).r(8, 17, 2, 2, "b")


def impressora():
    return T().r(5, 0, 10, 6, "b").k(0, 6, 20, 9).r(15, 8, 2, 2, "b").r(4, 12, 12, 8, "b").r(6, 14, 8, 1).r(6, 17, 6, 1)


def usb():
    return T().r(6, 0, 8, 6, "b").r(8, 2, 1, 2).r(11, 2, 1, 2).k(3, 6, 14, 14).r(9, 9, 2, 7, "b")


def desfazer():
    return T().d(3, 3, 16, "a", 10).r(0, 3, 10, 9, "p").m(1, 2, ".....a .....a ...aaa .aaaaa aaaaaa aaaaaa .aaaaa ...aaa .....a").r(7, 4, 4, 3)


# desenho por nome de icone do PC (KDE); texto = o mesmo desenho do app do celular
NO_PC = {
    "utilities-terminal": "com.termux", "systemsettings": "com.android.settings", "preferences-system": "com.android.settings",
    "kdeconnect": "org.kde.kdeconnect_tp", "org.localsend.localsend_app": "org.localsend.localsend_app", "com.ordoc.app": "com.ordoc.app",
    "org.kde.dolphin": "org.fossify.filemanager", "system-file-manager": "org.fossify.filemanager", "folder": "org.fossify.filemanager",
    "org.kde.gwenview": "org.fossify.gallery", "org.kde.kcalc": "org.fossify.math", "org.kde.okular": "com.gitlab.mudlej.MjPdfReader",
    "org.kde.haruna": "com.brouken.player", "org.shotcut.Shotcut": "io.github.devhyper.openvideoeditor", "org.kde.filelight": "com.google.android.diskusage",
    "filelight": "com.google.android.diskusage", "dev.lizardbyte.app.Sunshine": "com.limelight", "waydroid": "org.fdroid.fdroid",
    "input-keyboard": "helium314.keyboard", "input-keyboard-virtual": "helium314.keyboard", "camera-web": "net.sourceforge.opencamera",
    "camera-photo": "net.sourceforge.opencamera", "spectacle": "net.sourceforge.opencamera", "audio-input-microphone": "org.woheller69.whisper",
    "applications-games": "com.xiaoji.xtouch", "io.github.antimicrox.antimicrox": "com.xiaoji.xtouch", "input-remapper": "com.xiaoji.xtouch",
    "net.lutris.Lutris": "com.xiaoji.xtouch", "map-globe": "app.organicmaps", "krdc": "com.freerdp.afreerdp", "krfb": "info.dvkr.screenstream",
    "preferences-system-time": "org.fossify.clock", "hwinfo": "com.kgurgul.cpuinfo", "io.github.ilya_zlobintsev.LACT": "com.kgurgul.cpuinfo",
    "firewall-config": "dev.ukanth.ufirewall", "preferences-system-users": "org.fossify.contacts", "org.kde.kontact": "net.thunderbird.android",
    "org.chromium.Chromium": chromium, "steam": steam, "com.obsproject.Studio": obs, "org.videolan.VLC": cone,
    "io.github.kolunmi.Bazaar": lambda: sacola("B"), "io.github.ublue_os.yafti_gtk": lambda: letra("B"), "arena-pixel": arena,
    "org.gnome.NetworkDisplays": martelo, "video-display": monitor, "smartphone": celular, "user-trash": lixeira, "user-trash-full": lixeira,
    "drive-harddisk": disco, "org.gnome.DiskUtility": disco, "btrfs-assistant": disco, "drive-removable-media": usb, "media-flash": usb,
    "security-high": lambda: escudo().l(6, 8, 9, 11, "b", 2).l(9, 11, 14, 6, "b", 2), "printer": impressora, "preferences-devices-printer": impressora,
    "edit-undo": desfazer, "document-save": lambda: T().k(0, 0, 20, 20).r(5, 0, 10, 7, "b").r(11, 1, 2, 5).r(3, 11, 14, 9, "b").r(5, 13, 10, 1).r(5, 16, 10, 1),
    "internet-web-browser": globo, "webapp-manager": globo, "nvtop": barras, "btop": barras, "utilities-system-monitor": barras,
    "org.kde.kate": lambda: lapis(folha(T(), 2, 0, 15, 20, 5)), "kate": lambda: lapis(folha(T(), 2, 0, 15, 20, 5)),
    "kwrite": lambda: lapis(folha(T(), 2, 0, 15, 20, 5)), "org.libreoffice.LibreOffice.writer": lambda: folha(T(), 2, 0, 15, 20, 5),
    "org.libreoffice.LibreOffice.calc": planilha, "org.libreoffice.LibreOffice.startcenter": "org.documentfoundation.libreoffice",
    "org.libreoffice.LibreOffice.impress": lambda: monitor(lambda t: t.r(4, 9, 3, 3, "b").r(8, 6, 3, 6, "b").r(12, 4, 3, 8, "b")),
    "org.libreoffice.LibreOffice.draw": lambda: T().q(1, 1, 18, 18).d(3, 3, 9, "b").r(9, 9, 8, 8),
    "org.libreoffice.LibreOffice.base": lambda: T().k(2, 1, 16, 5, "b").k(2, 7, 16, 5).k(2, 13, 16, 5),
    "org.libreoffice.LibreOffice.math": lambda: T().k(0, 0, 20, 20).r(3, 3, 14, 2, "b").l(3, 4, 9, 10, "b", 2).l(9, 10, 3, 16, "b", 2).r(3, 15, 14, 2, "b"),
}


# desenho usado quando o app nao tem um proprio: a inicial do nome em bloco


def desenhar(pacote, nome=""):
    """Matriz LADO x LADO de letras de cor (moldura + miolo)."""
    f = NO_PC[pacote] if pacote in NO_PC else ICONES.get(pacote)
    if isinstance(f, str):
        f = ICONES[f]
    if f is None:
        ini = "".join(c for c in nome.upper() if c in F35 and c.isalnum())[:1] or "?"
        t = letra(ini)
    else:
        t = f()
    g = [["p"] * LADO for _ in range(LADO)]
    for j in range(MIOLO):
        g[j + 2][2:2 + MIOLO] = t.g[j]
    return g


def png(pacote, nome="", escala=ESCALA):
    from PIL import Image
    im = Image.new("RGBA", (LADO, LADO))
    im.putdata([CORES[c] for linha in desenhar(pacote, nome) for c in linha])
    return im.resize((LADO * escala, LADO * escala), Image.NEAREST)


def vetor(pacote, nome=""):
    """O desenho como VectorDrawable do Android (03/12/2026, "por codigo, para ficarem perfeitos"): o PNG de 192 px era
    reduzido pelo launcher numa escala quebrada e borrava; o vetor e desenhado no tamanho exato. Fundo preto cheio e um
    caminho por cor, feito de trechos de 1 linha (todos no mesmo sentido: sem fresta entre linhas vizinhas)."""
    g = desenhar(pacote, nome)
    trechos = {}
    for y, linha in enumerate(g):
        x = 0
        while x < LADO:
            c, x0 = linha[x], x
            while x < LADO and linha[x] == c:
                x += 1
            if c != "p":
                trechos.setdefault(c, []).append(f"M{x0},{y}h{x - x0}v1h-{x - x0}z")
    cor = lambda c: "#FF%02X%02X%02X" % CORES[c][:3]
    caminhos = [(cor("p"), f"M0,0h{LADO}v{LADO}h-{LADO}z")] + [(cor(c), "".join(v)) for c, v in trechos.items()]
    corpo = "".join(f'\n    <path android:fillColor="{c}" android:pathData="{d}"/>' for c, d in caminhos)
    return ('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="48dp" android:height="48dp"'
            f' android:viewportWidth="{LADO}" android:viewportHeight="{LADO}">{corpo}\n</vector>\n')


# Relogio com ponteiros (04/12/2026, Rafael: "o icone do relogio deve acompanhar as horas do celular"). O Lawnchair 15 (e o
# Launcher3) so anima um <dynamic-clock> do appfilter se o desenho for um ICONE ADAPTATIVO cuja frente e um layer-list: a
# camada hourLayerIndex recebe o nivel hora*60+minuto (0..719) e a minuteLayerIndex o nivel hora*60+minuto tambem, mas
# girando uma volta por hora. Um <rotate> leva o nivel 0..10000 a fromDegrees..toDegrees, entao:
#   ponteiro das horas  : 360 graus em 720 niveis -> toDegrees = 360 * 10000 / 720 = 5000
#   ponteiro dos minutos: 360 graus em  60 niveis -> toDegrees = 360 * 10000 / 60  = 60000
# Os ponteiros sao desenhados apontando para o 12 (defaultHour=0, defaultMinute=0) e giram em torno do centro (12,12).
RELOGIOS = {"org.fossify.clock", "com.sec.android.app.clockpackage", "com.google.android.deskclock"}
GIRO_HORA, GIRO_MINUTO = 5000, 60000
_PONTEIROS = {"hora": (11, 7, 2, 6), "minuto": (11, 4, 2, 9)}  # x, y, largura, altura na grade de 24 (centro em 12)


def _vetor36(caminhos):
    """Vetor de 108 dp com o desenho de 24 no meio (borda de 6): a area visivel do icone adaptativo e o miolo de 72 dp."""
    corpo = "".join(f'\n    <path android:fillColor="{c}" android:pathData="{d}"/>' for c, d in caminhos if d)
    return ('<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp"'
            f' android:viewportWidth="36" android:viewportHeight="36">{corpo}\n</vector>\n')


def _trechos(g, deslocamento=6):
    por_cor = {}
    for y, linha in enumerate(g):
        x = 0
        while x < LADO:
            c, x0 = linha[x], x
            while x < LADO and linha[x] == c:
                x += 1
            if c != "p":
                por_cor.setdefault(c, []).append(f"M{x0 + deslocamento},{y + deslocamento}h{x - x0}v1h-{x - x0}z")
    cor = lambda c: "#FF%02X%02X%02X" % CORES[c][:3]
    return [(cor(c), "".join(v)) for c, v in por_cor.items()]


def mostrador():
    """O relogio() sem os ponteiros (marcas das 12, 3, 6 e 9 e o pino do centro)."""
    return T().d(0, 0, 20).d(2, 2, 16, "p").r(9, 2, 2, 1).r(9, 17, 2, 1).r(2, 9, 1, 2).r(17, 9, 1, 2).r(9, 9, 2, 2, "b")


def relogio_dinamico(nome):
    """{arquivo.xml: conteudo} do relogio animado: NOME (icone adaptativo), NOME_capas, NOME_mostrador, NOME_hora, NOME_minuto."""
    g = [["p"] * LADO for _ in range(LADO)]
    t = mostrador()
    for j in range(MIOLO):
        g[j + 2][2:2 + MIOLO] = t.g[j]
    azul = "#FF%02X%02X%02X" % CORES["b"][:3]
    arquivos = {f"{nome}_mostrador.xml": _vetor36(_trechos(g))}
    for p, (x, y, w, h) in _PONTEIROS.items():
        arquivos[f"{nome}_{p}.xml"] = _vetor36([(azul, f"M{x + 6},{y + 6}h{w}v{h}h-{w}z")])
    gira = lambda p, graus: (f'    <item><rotate android:drawable="@drawable/{nome}_{p}" android:fromDegrees="0"'
                             f' android:toDegrees="{graus}" android:pivotX="50%" android:pivotY="50%"/></item>\n')
    arquivos[f"{nome}_capas.xml"] = ('<layer-list xmlns:android="http://schemas.android.com/apk/res/android">\n'
                                     f'    <item android:drawable="@drawable/{nome}_mostrador"/>\n'
                                     + gira("hora", GIRO_HORA) + gira("minuto", GIRO_MINUTO) + "</layer-list>\n")
    arquivos[f"{nome}.xml"] = ('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                               '    <background android:drawable="@android:color/black"/>\n'
                               f'    <foreground android:drawable="@drawable/{nome}_capas"/>\n</adaptive-icon>\n')
    return arquivos


def linha_relogio(nome):
    """Linha do appfilter que liga o relogio animado (camada 1 = horas, 2 = minutos, sem segundos)."""
    return (f'    <dynamic-clock drawable="{nome}" hourLayerIndex="1" minuteLayerIndex="2" secondLayerIndex="-1"'
            ' defaultHour="0" defaultMinute="0" defaultSecond="0" />\n')


def no_tamanho(pacote, n):
    """Quadro n x n com o miolo 20x20 ampliado so por numero INTEIRO e centrado."""
    from PIL import Image
    g = desenhar(pacote)
    e = max(1, n // MIOLO)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    o = (n - MIOLO * e) // 2
    for j in range(MIOLO):
        for i in range(MIOLO):
            c = g[j + 2][i + 2]
            if c != "p":
                for y in range(e):
                    for x in range(e):
                        im.putpixel((o + i * e + x, o + j * e + y), CORES[c])
    return im


def amostra(arq):
    from PIL import Image
    nomes = list(ICONES) + [n for n, f in NO_PC.items() if not isinstance(f, str)]
    col, lado = 14, 24 * 5 + 6
    folha_ = Image.new("RGB", (col * lado, -(-len(nomes) // col) * lado), (40, 40, 40))
    for i, n in enumerate(nomes):
        folha_.paste(png(n, escala=5), ((i % col) * lado + 3, (i // col) * lado + 3))
    folha_.save(arq)
    print(f"{len(nomes)} desenhos em {arq}")


if __name__ == "__main__":
    if sys.argv[1:2] != ["amostra"]:
        print(__doc__)
        sys.exit(2)
    amostra(sys.argv[2] if len(sys.argv) > 2 else "amostra.png")
