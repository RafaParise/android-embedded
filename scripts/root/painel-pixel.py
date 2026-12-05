#!/usr/bin/env python3
"""painel-pixel.py - botoes do painel de cima e barra de status do A12 em pixel art (Rafael, 02/12/2026; precisa do root).

  python3 scripts/root/painel-pixel.py gerar       le o SystemUI.apk do aparelho, pixeliza e monta o overlay (nada no celular)
  python3 scripts/root/painel-pixel.py instalar    poe o modulo Magisk a12-painel (liga sozinho no proximo reinicio, com trava)
  python3 scripts/root/painel-pixel.py ligar       liga o overlay e confere se o SystemUI seguiu vivo; se cair, desliga sozinho
  python3 scripts/root/painel-pixel.py montar      so remonta os overlays (cores, fonte, tamanhos) sem redesenhar
  python3 scripts/root/painel-pixel.py desligar    volta os icones da Samsung na hora
  python3 scripts/root/painel-pixel.py remover     tira o modulo (vale depois de reiniciar)

O SystemUI nao e alterado: e uma sobreposicao de recursos (RRO) so com desenhos; as cores continuam sendo as do Android.
A arte derivada fica em diagnostico/painel-pixel (fora do git).
"""
import io
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cores_univo  # noqa: E402
import painel_desenho  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[2]
OBRA = RAIZ / "diagnostico" / "painel-pixel"
PKG = "br.embeeded.painel"
PKG_INICIO = "br.embeeded.inicio"  # data da tela inicial (Lawnchair)
FONTE = OBRA / "univo.ttf"
NOMES = re.compile(r"^(tw_ic_ab_(power|search|setting|more)_mtrl$|ic_samsung_sysbar_(back|home|recent)(_dark)?$|sec_quickpannel_wifi_signal_\d$|"
                   r"quick_panel_icon_|ic_qs_|"
                   # 04/12/2026 (Rafael): a barra de status (stat_sys_*, setas de atividade) volta a ser a ORIGINAL da Samsung,
                   # branca e com os triangulos de subida/descida dela: a bateria nao aceita azul e as setas pixel ficaram feias.
                   # 03/12/2026: desligar/reiniciar (menu de energia) e X de fechar app (recentes)
                   r"ic_deviceoption_(poweroff|restart)$|ic_sidecover_btn_(power_off|restart)$|dismiss_button_x_mtrl$)")
GRADE = 24
SDK = pathlib.Path(os.environ.get("ANDROID_HOME") or pathlib.Path.home() / ".local/share/android-sdk")
FERR = SDK / "build-tools" / "34.0.0"
CHAVES = pathlib.Path.home() / "Projetos" / "ferramentas" / "android-sdk"
JAVA = pathlib.Path(os.environ.get("JAVA_HOME") or "/home/linuxbrew/.linuxbrew/opt/openjdk@21") / "bin" / "java"


AZUL, BRANCO = "#ff0078d4", "#ffffffff"
# Setas de atividade (tráfego subindo/descendo): ficam BRANCAS para destacar sobre os ícones azuis (Rafael, 03/12/2026).
E_SETA = re.compile(r"(stat_sys_(data|wifi_signal)_(in|out|inout)|wifi_signal_lgt_(in|out|inout)|ic_qs_signal_(in|out)|ic_activity_(up|down))$")


def cor_do_icone(nome):
    """Ícones da barra de cima (bateria, sinal, Wi-Fi, avião...) em AZUL; as setas de atividade em BRANCO para destacar."""
    if E_SETA.search(nome):
        return BRANCO
    if re.match(r"(sec_)?stat_sys_", nome):
        return AZUL
    return BRANCO


def roda(*c, limite=120):
    r = subprocess.run([str(x) for x in c], capture_output=True, text=True, timeout=limite)
    return r.returncode, (r.stdout + r.stderr).strip()


def su(cmd):
    return roda("adb", "shell", f"su -c '{cmd}'")[1]


# ---- leitura dos desenhos ------------------------------------------------------------------------------------------
def recursos(texto):
    """nome -> [(configuracao, arquivo)] dos drawables que interessam (saida do aapt2 dump resources)."""
    achados, nome = {}, None
    for l in texto.splitlines():
        m = re.match(r"\s+resource 0x[0-9a-f]+ (\w+)/(\S+)", l)
        if m:
            nome = m.group(2) if m.group(1) == "drawable" and NOMES.match(m.group(2)) else None
            continue
        m = re.match(r"\s+\(([^)]*)\) \(file\) (\S+)", l)
        if m and nome:
            achados.setdefault(nome, []).append((m.group(1), m.group(2)))
    return achados


def svg_do_vetor(arvore):
    """aapt2 dump xmltree de um <vector> simples -> (svg, largura dp, altura dp); None se nao for vetor simples."""
    linhas = arvore.splitlines()
    els = [(len(l) - len(l.lstrip()), l.strip()) for l in linhas]
    if not any(t.startswith("E: vector") for _, t in els) or any(re.match(r"E: (clip-path|aapt|animated|gradient)", t) for _, t in els):
        return None
    at, itens = {}, []
    atual = None
    for rec, t in els:
        if t.startswith("E: "):
            atual = {"tag": t.split()[1], "rec": rec}
            itens.append(atual)
        elif t.startswith("A: ") and atual is not None:
            m = re.match(r'A: (?:\S+:)?(\w+)\(0x[0-9a-f]+\)=(.*)$', t)
            if m:
                v = m.group(2)
                atual[m.group(1)] = v[1:v.index('"', 1)] if v.startswith('"') else v.split()[0]
    at = next(i for i in itens if i["tag"] == "vector")
    if any(i["tag"] not in ("vector", "path", "group") for i in itens):
        return None
    cores = {i[k].lower()[-6:] for i in itens for k in ("fillColor", "strokeColor") if re.match(r"#(?!00[0-9a-f]{6}$)", i.get(k, ""), re.I)}
    if len(cores) > 1:  # desenho de varias cores (eSIM, sinal com fundo): em uma cor so viraria um bloco
        return None
    corpo, abertos = [], []
    for i in itens:
        while abertos and i["rec"] <= abertos[-1]:
            corpo.append("</g>")
            abertos.pop()
        if i["tag"] == "group":
            f = lambda k, d=0.0: float(i.get(k, d))
            px, py = f("pivotX"), f("pivotY")
            corpo.append(f'<g transform="translate({f("translateX") + px} {f("translateY") + py}) rotate({f("rotation")}) '
                         f'scale({f("scaleX", 1)} {f("scaleY", 1)}) translate({-px} {-py})">')
            abertos.append(i["rec"])
        elif i["tag"] == "path" and "pathData" in i:
            pinta = "fillColor" in i and not re.match(r"#00", i["fillColor"])
            risca = "strokeColor" in i and float(i.get("strokeWidth", 0)) > 0
            regra = "evenodd" if i.get("fillType") in ("1", "evenOdd") else "nonzero"
            opac = float(i.get("fillAlpha", 1))
            corpo.append(f'<path d="{i["pathData"]}" fill="{"#000" if pinta else "none"}" fill-opacity="{opac}" fill-rule="{regra}"'
                         + (f' stroke="#000" stroke-width="{i["strokeWidth"]}"' if risca else "") + "/>")
    corpo += ["</g>"] * len(abertos)
    w, h = float(at["viewportWidth"]), float(at["viewportHeight"])
    dp = lambda v: float(re.match(r"[0-9.]+", v).group(0))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(corpo)}</svg>',
            dp(at["width"]), dp(at["height"]))


def pixels(im, gx, gy, corte=0.40):
    """alfa -> {(x, y): opacidade 1 ou 0.4} (o tom fraco e o "apagado" das barras de sinal)."""
    from PIL import Image
    a = im.convert("RGBA").getchannel("A").resize((gx, gy), Image.BOX)
    r = {}
    for y in range(gy):
        for x in range(gx):
            v = a.getpixel((x, y)) / 255
            if v >= 0.62:
                r[(x, y)] = 1
            elif v >= 0.18 and corte <= 0.40:
                r[(x, y)] = 0.4 if v < corte else 1
    return r


def vetor(px, gx, gy, w, h, cor="#ffffffff"):
    """Vetor do Android so com quadradinhos; preto (o SystemUI pinta por cima)."""
    partes = []
    for op in (1, 0.4):
        d = []
        for y in range(gy):
            x = 0
            while x < gx:
                n = 0
                while px.get((x + n, y)) == op:
                    n += 1
                if n:
                    d.append(f"M{x},{y}h{n}v1h-{n}z")
                x += n or 1
        if d:
            partes.append(f'<path android:fillColor="{cor}" android:fillAlpha="{op}" android:pathData="{"".join(d)}"/>')
    return ('<vector xmlns:android="http://schemas.android.com/apk/res/android" '
            f'android:width="{w:g}dp" android:height="{h:g}dp" android:viewportWidth="{gx}" android:viewportHeight="{gy}">{"".join(partes)}</vector>')


DENS = {"mdpi": 160, "hdpi": 240, "xhdpi": 320, "xxhdpi": 480, "xxxhdpi": 640, "": 160, "nodpi": 160}


def gerar():
    from PIL import Image
    OBRA.mkdir(parents=True, exist_ok=True)
    apk = OBRA / "SystemUI.apk"
    caminho = roda("adb", "shell", "pm path com.android.systemui")[1].splitlines()[0].replace("package:", "").strip()
    igual = apk.exists() and roda("adb", "shell", f"stat -c %s {caminho}")[1].strip() == str(apk.stat().st_size)  # 59 MB por Wi-Fi derruba a TV
    if not caminho.endswith(".apk") or (not igual and roda("adb", "pull", caminho, apk)[0]):
        print("nao consegui copiar o SystemUI do aparelho")
        return 1
    res = OBRA / "res"
    if res.exists():
        shutil.rmtree(res)
    (res / "drawable").mkdir(parents=True)
    achados = recursos(roda(FERR / "aapt2", "dump", "resources", apk)[1])
    z = zipfile.ZipFile(apk)
    feitos, fora, por_codigo, nomes_fora = {}, 0, 0, []
    for nome, arquivos in sorted(achados.items()):
        conf, arq = next(((c, a) for c, a in arquivos if c == ""), arquivos[0])
        try:
            cor = cor_do_icone(nome)
            if arq.endswith(".xml"):
                arvore = roda(FERR / "aapt2", "dump", "xmltree", "--file", arq, apk)[1]
                if "sysbar" in nome:  # botoes de navegacao: a cor vem do proprio desenho (o preenchimento mais claro; o outro e o contorno preto)
                    cor = max(re.findall(r"fillColor\(0x[0-9a-f]+\)=(#ff[0-9a-f]{6})", arvore) or [cor])
                r = svg_do_vetor(arvore)
                if not r and painel_desenho.desenho(nome) and re.search(r"E: (\w[\w-]*)", arvore).group(1) == "vector" and not re.search(r"_\d{3}$", nome):
                    m = {k: float(v) for k, v in re.findall(r"android:(width|height)\(0x[0-9a-f]+\)=([0-9.]+)dp", arvore)}
                    r = ("<svg xmlns='http://www.w3.org/2000/svg' width='1' height='1'/>", m["width"], m["height"]) if len(m) == 2 else None
                if not r:
                    nomes_fora.append(f"{nome} {arq}")
                    fora += 1  # lista de estados ou animacao: os quadros dela sao trocados um a um
                    continue
                svg, w, h = r
                if painel_desenho.desenho(nome):
                    svg = ""
                p = not svg or subprocess.run(["magick", "-background", "none", "-density", "768", "svg:-", "-resize", "384x384", "png:-"],
                                   input=svg.encode(), capture_output=True, timeout=60)
                im = Image.open(io.BytesIO(p.stdout)) if svg else None
            elif arq.endswith((".png", ".webp")) and not arq.endswith(".9.png"):
                im = Image.open(io.BytesIO(z.read(arq)))
                d = DENS.get(next((q for q in conf.split("-") if q in DENS and q), ""), 160)
                w, h = im.width * 160 / d, im.height * 160 / d
            elif nome.startswith("quick_panel_icon_") and arq.endswith(".spr") and painel_desenho.desenho(nome):
                im, w, h = None, 42.0, 42.0  # formato da Samsung que nao se le: o desenho por codigo entra no lugar
            else:
                fora += 1
                nomes_fora.append(f"{nome} {arq}")
                continue
            proprio = painel_desenho.desenho(nome)
            if proprio:  # 13x13 por codigo: botao com metade de margem, barra de status quase sem margem
                alto = 26 if nome.startswith("quick_panel") else 22 if "sysbar" in nome else 17 if nome.startswith(("ic_qs", "tw_ic", "sec_quick")) else 13
                larg = max(13, round(alto * w / h))
                px = painel_desenho.no_quadro(proprio, larg, alto)
                (res / "drawable" / f"{nome}.xml").write_text(vetor(px, larg, alto, w, h, cor), encoding="utf-8")
                feitos[nome] = (px, larg, alto)
                por_codigo += 1
                continue
            maior = max(w, h)
            grade = 38 if nome.startswith("quick_panel") else GRADE  # os botoes tem ~50 % de margem em volta do desenho
            gx, gy = max(4, round(grade * w / maior)), max(4, round(grade * h / maior))
            px = pixels(im, gx, gy)
            if not px or len(px) > 0.8 * gx * gy:
                fora += 1
                continue
            (res / "drawable" / f"{nome}.xml").write_text(vetor(px, gx, gy, w, h, cor), encoding="utf-8")
            feitos[nome] = (px, gx, gy)
        except Exception as e:
            fora += 1
            print("pulado", nome, type(e).__name__, str(e)[:60])
    amostra(feitos)
    (OBRA / "fora.txt").write_text("\n".join(nomes_fora), encoding="utf-8")
    print(f"{len(feitos)} desenhos, {por_codigo} por codigo; {fora} fora (listas, animacoes e imagens esticaveis)")
    return montar(res)


def amostra(feitos):
    from PIL import Image
    n = [k for k in feitos if not re.search(r"_\d{2,3}$", k)] or list(feitos)
    f = Image.new("RGB", (20 * 80, (len(n) + 19) // 20 * 80), (0, 0, 0))
    for i, k in enumerate(n):
        px, _, _ = feitos[k]
        for (x, y), op in px.items():
            c = (255, 255, 255) if op == 1 else (90, 90, 90)
            f.paste(c, (i % 20 * 80 + 2 + 2 * x, i // 20 * 80 + 2 + 2 * y, i % 20 * 80 + 4 + 2 * x, i // 20 * 80 + 4 + 2 * y))
    f.save(OBRA / "amostra.png")


TEXTOS = {"status_bar_clock_size": "26px", "qs_time_collapsed_size": "26px", "qs_date_collapsed_size": "26px", "sec_style_qs_tile_text_size": "26px"}
TEXTOS_INICIO = {"enhanced_smartspace_title_size": "26px", "enhanced_smartspace_subtitle_size": "26px",
                 "smartspace_page_title_size": "26px", "smartspace_page_subtitle_size": "26px"}


def tamanhos(res, dimens):
    """26 px = 13 celulas x 2: a fonte Univo 5x7 cai em pixel inteiro e fica menor que a original."""
    (res / "values").mkdir(parents=True, exist_ok=True)
    (res / "values" / "dimens.xml").write_text("<resources>" + "".join(f'<dimen name="{k}">{v}</dimen>' for k, v in dimens.items()) + "</resources>", encoding="utf-8")


def montar(res):
    if not FONTE.exists():
        print("falta a fonte: veja o topo de fonte_univo.py (saida:", FONTE, ")")
        return 1
    tamanhos(res, TEXTOS)
    tab = OBRA / "tabelas"
    cores_sysui = cores_univo.trocas((tab / "com.android.systemui.txt").read_text())
    # 04/12/2026 (Rafael): barra de cima BRANCA original; o tint azul dos icones de cima saiu do overlay.
    (res / "values" / "cores.xml").write_text(cores_univo.xml(cores_sysui), encoding="utf-8")
    extras = []
    for nome, alvo, f in (("UnivoAjustes", "com.android.settings", cores_univo.trocas), ("UnivoCores", "android", cores_univo.paleta)):
        r = OBRA / ("res-" + nome)
        (r / "values").mkdir(parents=True, exist_ok=True)
        c = f((tab / (alvo + ".txt")).read_text())
        (r / "values" / "cores.xml").write_text(cores_univo.xml(c), encoding="utf-8")
        print(f"{nome}: {len(c)} cores em {alvo}")
        extras.append((r, "br.embeeded." + nome[5:].lower(), alvo, nome))
    ini = OBRA / "res-inicio"
    if ini.exists():
        shutil.rmtree(ini)
    (ini / "font").mkdir(parents=True)
    for n in ("inter_regular", "inter_medium", "inter_semi_bold", "inter_bold"):
        shutil.copyfile(FONTE, ini / "font" / f"{n}.ttf")
    tamanhos(ini, TEXTOS_INICIO)
    return montar_um(res, PKG, "com.android.systemui", "UnivoPainel") or montar_um(ini, PKG_INICIO, "app.lawnchair", "UnivoInicio") or \
        next((1 for e in extras if montar_um(*e)), 0)


def montar_um(res, pkg, alvo, nome):
    man = OBRA / "AndroidManifest.xml"
    man.write_text(f'<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{pkg}" android:versionCode="{int(time.time()) // 60 - 29000000}" '
                   'android:versionName="2.0"><uses-sdk android:minSdkVersion="28" android:targetSdkVersion="28"/>'
                   f'<overlay android:targetPackage="{alvo}" android:priority="10" android:isStatic="false"/>'
                   f'<application android:label="Univo: {nome}" android:hasCode="false"/></manifest>', encoding="utf-8")
    base, alin, saida = OBRA / "base.apk", OBRA / "alin.apk", OBRA / f"{nome}.apk"
    for passo in ((FERR / "aapt2", "compile", "--dir", res, "-o", OBRA / "res.zip"),
                  (FERR / "aapt2", "link", "-o", base, "--manifest", man, "-I", SDK / "platforms/android-31/android.jar",
                   "--auto-add-overlay", "--no-resource-deduping", OBRA / "res.zip"),
                  (FERR / "zipalign", "-f", "4", base, alin),
                  (JAVA, "-jar", FERR / "lib/apksigner.jar", "sign", "--ks", CHAVES / "chave-papel.jks", "--ks-pass",
                   f"file:{CHAVES / 'chave-papel.senha'}", "--min-sdk-version", "28", "--out", saida, alin)):
        rc, t = roda(*passo)
        if rc:
            print("falhou:", pathlib.Path(passo[0]).name, t[-400:])
            return 1
    print("overlay:", saida, saida.stat().st_size // 1024, "KB")
    return 0


# ---- aparelho ------------------------------------------------------------------------------------------------------
def instalar():
    apk = OBRA / "UnivoPainel.apk"
    if not apk.exists():
        print("rode antes: gerar")
        return 1
    mod = pathlib.Path(__file__).with_name("modulo-painel")
    roda("adb", "shell", "rm -r /data/local/tmp/painel; mkdir -p /data/local/tmp/painel")
    outros = [OBRA / f"{n}.apk" for n in ("UnivoInicio", "UnivoAjustes", "UnivoCores")]
    for f in (apk, *outros, mod / "module.prop", mod / "service.sh"):
        roda("adb", "push", f, "/data/local/tmp/painel/")
    d = "/data/adb/modules/a12-painel"
    print(su(f"mkdir -p {d}/system/product/overlay/UnivoPainel && cp /data/local/tmp/painel/module.prop /data/local/tmp/painel/service.sh {d}/ && chmod 755 {d}/service.sh && rm -f /data/adb/a12-painel.falhou && "
             f"cp /data/local/tmp/painel/UnivoPainel.apk {d}/system/product/overlay/UnivoPainel/ && chmod -R a+rX {d} && "
f"for n in UnivoInicio UnivoAjustes UnivoCores; do mkdir -p {d}/system/product/overlay/$n; cp /data/local/tmp/painel/$n.apk {d}/system/product/overlay/$n/; done; chmod -R a+rX {d} && "
             f"chcon -R u:object_r:system_file:s0 {d}/system && ls {d}/system/product/overlay/UnivoPainel"))
    print("instalado; no proximo reinicio o service.sh liga sozinho (e desliga se o SystemUI cair; log em /data/adb/a12-painel.log)")
    return 0


def ligar():
    if PKG not in su("cmd overlay list"):
        print("o Android ainda nao ve o overlay: reinicie o celular antes")
        return 1
    pid = su("pidof com.android.systemui")
    print(su(f"rm -f /data/adb/a12-painel.falhou; cmd overlay enable --user 0 {PKG}"))
    time.sleep(12)
    antes = su("pidof com.android.systemui")
    time.sleep(15)
    depois = su("pidof com.android.systemui")
    quedas = su("logcat -d -b crash -t 80 | grep -c com.android.systemui")
    if not depois or antes != depois:
        su(f"touch /data/adb/a12-painel.falhou; cmd overlay disable --user 0 {PKG}")
        print(f"SystemUI instavel ({antes} -> {depois}): overlay DESLIGADO")
        return 1
    print(f"ligado; SystemUI vivo (pid {pid} -> {depois}); linhas de queda no log: {quedas}")
    return 0


def main(a):
    acoes = {"gerar": gerar, "instalar": instalar, "ligar": ligar,
             "montar": lambda: montar(OBRA / "res"),
             "desligar": lambda: print(su(f"touch /data/adb/a12-painel.falhou; cmd overlay disable --user 0 {PKG}") or "desligado (e nao volta no boot)"),
             "remover": lambda: print(su("touch /data/adb/modules/a12-painel/remove") or "sai no proximo reinicio")}
    if len(a) == 1 and a[0] in acoes:
        return acoes[a[0]]() or 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
