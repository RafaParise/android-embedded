#!/usr/bin/env python3
"""Icones estilo Univo (pedido do Rafael, 05/11/2026): todos os apps do A12 em pixel, verde puro sobre preto.

  python scripts/icones-univo.py exportar   o celular desenha o icone de cada app (app do papel rolante) e o PC copia
  python scripts/icones-univo.py gerar      faz a versao Univo de cada um + uma folha de amostra (amostra.png)
  python scripts/icones-univo.py celular    manda os icones Univo para Pictures/Icones-univo no celular
  python scripts/icones-univo.py tudo       os tres

Pasta: diagnostico/icones-Univo/ (fora do git: os originais sao arte de terceiros).
Cores: so preto #000000, azul do Windows #0078D4, cinza #909090 e branco #FFFFFF (12/11: azul do Windows no lugar do verde puro; sem tom escuro).
Como aplicar: a tela inicial da Samsung NAO aceita pacote de icones de terceiros [Provavel]; caminhos possiveis em
memoria/PLANO-UNIVO.md (Theme Park do Good Lock, que pede conta Samsung, ou um launcher com pacote de icones).
"""

# parise-linux: caminhos do PC valem no Windows e no Linux (portar-caminhos-py.py, 30/11/2026)
def _CAMINHO_PC(*partes):
    import os as _os
    _raiz = _os.environ.get("PROJETOS_DIR") or (r"C:\Projetos" if _os.name == "nt" else _os.path.expanduser("~/Projetos"))
    if partes and partes[0] == "Android Embeeded" and not _os.environ.get("PROJETOS_DIR") and _os.name == "nt":
        return _os.path.join("C:\\", *partes)
    if partes and partes[0] == "Projetos":
        partes = partes[1:]
    return _os.path.join(_raiz, *partes)

import os
import pathlib
import subprocess
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PASTA = RAIZ / "diagnostico" / "icones-Univo"
ORIG, UNIVO = PASTA / "originais", PASTA / "Univo"
NO_CELULAR = "/sdcard/Android/data/br.embeeded.papel/files/icones"
DESTINO_CELULAR = "/sdcard/Pictures/Icones-univo"
PRETO, VERDE, CINZA, BRANCO = (0, 0, 0, 255), (0, 120, 212, 255), (144, 144, 144, 255), (255, 255, 255, 255)
GRADE, MIOLO, ESCALA = 48, 36, 4  # v2 (02/12): 48x48 pixels "grandes"; desenho em 36x36 no meio; 48*4 = 192 px
_executa = subprocess.run


def adb(*a, limite=120):
    p = _executa(["adb", *a], capture_output=True, text=True, timeout=limite)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def exportar():
    adb("shell", "rm -r " + NO_CELULAR + " 2>/dev/null; true")
    rc, s = adb("shell", "am broadcast -n br.embeeded.papel/.Icones")
    if rc != 0:
        print("Falhou o pedido ao celular: " + s[-200:])
        return 1
    for _ in range(90):
        time.sleep(1)
        rc, s = adb("shell", "ls " + NO_CELULAR + "/indice.tsv 2>/dev/null")
        if "indice.tsv" in s:
            break
    else:
        print("O celular nao terminou os icones em 90 s.")
        return 1
    ORIG.mkdir(parents=True, exist_ok=True)
    rc, s = adb("pull", NO_CELULAR + "/.", str(ORIG), limite=300)
    n = len(list(ORIG.glob("*.png")))
    print(f"{n} icones copiados do celular para {ORIG}")
    return 0 if n else 1


def fundo_da_borda(im):
    """Cor de fundo do icone = a mais comum num anel um pouco para dentro da borda (os icones da Samsung tem fundo
    arredondado com os cantos transparentes); None se o anel for transparente (icone recortado, sem fundo)."""
    w, h = im.size
    m1, m2 = int(w * 0.09), w - 1 - int(w * 0.09)
    borda = [im.getpixel((x, y)) for x in range(m1, m2 + 1) for y in (m1, m2)] + \
            [im.getpixel((x, y)) for y in range(m1, m2 + 1) for x in (m1, m2)]
    opacos = [p for p in borda if p[3] > 200]
    if len(opacos) < len(borda) * 0.6:
        return None
    contagem = {}
    for p in opacos:
        k = (p[0] // 24, p[1] // 24, p[2] // 24)
        contagem[k] = contagem.get(k, 0) + 1
    k = max(contagem, key=contagem.get)
    if contagem[k] < len(opacos) * 0.5:
        return None  # borda de varias cores (Chromium): o desenho e o proprio icone, sem fundo para tirar
    return tuple(min(255, v * 24 + 12) for v in k)


def borda_de_cor(im, x, y, limiar=0.22):
    """Este pixel fica do lado mais escuro de uma troca de cor com o vizinho da direita ou de baixo?"""
    r, g, b, _ = im.getpixel((x, y))
    for dx, dy in ((1, 0), (0, 1)):
        if x + dx >= im.size[0] or y + dy >= im.size[1]:
            continue
        r2, g2, b2, a2 = im.getpixel((x + dx, y + dy))
        if a2 > 170 and (abs(r - r2) + abs(g - g2) + abs(b - b2)) / 765 > limiar / 3 and r + g + b <= r2 + g2 + b2:
            return True
    return False


def lum(p):
    return (0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255


def troca_de_matiz(p, q):
    """Duas cores saturadas de matiz bem diferente (blocos de jogo, setores): pede contorno entre elas."""
    import colorsys
    h1, l1, s1 = colorsys.rgb_to_hls(p[0] / 255, p[1] / 255, p[2] / 255)
    h2, l2, s2 = colorsys.rgb_to_hls(q[0] / 255, q[1] / 255, q[2] / 255)
    if s1 < 0.35 or s2 < 0.35 or not (0.15 < l1 < 0.85 and 0.15 < l2 < 0.85):
        return False
    d = abs(h1 - h2) * 360
    return min(d, 360 - d) > 35


def maioria(im, n):
    """Reduz para n x n pela cor MAIS FREQUENTE de cada celula (bordas nitidas; a media do BOX borrava o desenho)."""
    from PIL import Image
    w, h = im.size
    q = im.convert("RGB").quantize(colors=12, method=Image.Quantize.FASTOCTREE).convert("RGB")
    alfa = im.split()[3]
    out = Image.new("RGBA", (n, n))
    for cy in range(n):
        for cx in range(n):
            cont = {}
            for y in range(cy * h // n, max((cy + 1) * h // n, cy * h // n + 1)):
                for x in range(cx * w // n, max((cx + 1) * w // n, cx * w // n + 1)):
                    r, g, b = q.getpixel((x, y))
                    k = (r // 8, g // 8, b // 8, 1 if alfa.getpixel((x, y)) > 128 else 0)
                    cont[k] = cont.get(k, 0) + 1
            k = max(cont, key=cont.get)
            out.putpixel((cx, cy), (k[0] * 8 + 4, k[1] * 8 + 4, k[2] * 8 + 4, 255 if k[3] else 0))
    return out


def univo(origem):
    """Um icone -> versao Univo v2 (02/12, 'pixel art nitida que de para reconhecer'): o desenho em azul, o detalhe
    mais claro em branco, sombras e trocas de cor em preto (como as paletas de 4 tons dos consoles antigos)."""
    from PIL import Image

    im = Image.open(origem).convert("RGBA")
    fundo = fundo_da_borda(im)
    if fundo:  # icone de fundo cheio (o fundo some): olha so o miolo, onde fica o desenho
        m = int(im.size[0] * 0.14)
        im = im.crop((m, m, im.size[0] - m, im.size[1] - m))
    peq = maioria(im, MIOLO)
    pix = [[peq.getpixel((x, y)) for x in range(MIOLO)] for y in range(MIOLO)]
    cls = [[0] * MIOLO for _ in range(MIOLO)]  # 0 preto, 1 azul, 2 branco
    if fundo:
        alvo = [(x, y) for y in range(MIOLO) for x in range(MIOLO) if pix[y][x][3] >= 128 and
                sum(abs(pix[y][x][i] - fundo[i]) for i in range(3)) / 765 > 0.12]
        ls = sorted(lum(pix[y][x]) for x, y in alvo)
        corte = None
        if ls and ls[int(len(ls) * 0.85)] - ls[int(len(ls) * 0.15)] > 0.22:
            corte = (ls[int(len(ls) * 0.85)] + ls[int(len(ls) * 0.15)]) / 2  # desenho de dois tons: o claro vira branco
        desenho_escuro = bool(ls) and ls[len(ls) // 2] < 0.10  # desenho preto em fundo claro (Seal, CPU Info)
        for x, y in alvo:
            l = lum(pix[y][x])
            if l >= 0.10 or desenho_escuro:  # quase preto dentro de desenho colorido fica preto (linha interna)
                cls[y][x] = 2 if (corte is not None and l > corte) else 1
    else:  # icone sem fundo liso (jogos, gradientes): 3 tons pela luminancia
        fg = sorted(lum(pix[y][x]) for y in range(MIOLO) for x in range(MIOLO) if pix[y][x][3] >= 128)
        if fg:
            t_esc, t_cla = fg[int(len(fg) * 0.18)], max(0.78, fg[int(len(fg) * 0.85)])
            for y in range(MIOLO):
                for x in range(MIOLO):
                    if pix[y][x][3] >= 128:
                        l = lum(pix[y][x])
                        cls[y][x] = 0 if (l < 0.24 or (l < t_esc and l < 0.35)) else (2 if l >= t_cla else 1)
    saida = Image.new("RGBA", (GRADE, GRADE), PRETO)
    o = (GRADE - MIOLO) // 2
    for y in range(MIOLO):
        for x in range(MIOLO):
            c = cls[y][x]
            if c == 1:  # contorno de 1 pixel do lado mais escuro de uma troca forte de cor dentro do azul
                p = pix[y][x]
                for dx, dy in ((1, 0), (0, 1)):
                    if x + dx < MIOLO and y + dy < MIOLO and cls[y + dy][x + dx] == 1:
                        q = pix[y + dy][x + dx]
                        forte = sum(abs(p[i] - q[i]) for i in range(3)) / 765 > 0.20
                        if (forte or troca_de_matiz(p, q)) and lum(p) <= lum(q):
                            c = 0
                            break
            if c:
                saida.putpixel((o + x, o + y), VERDE if c == 1 else BRANCO)
    # moldura de terminal: cinza com cantos cortados (pixel), e o cursor "_" azul no canto de baixo
    for i in range(2, GRADE - 2):
        for x, y in ((i, 0), (i, GRADE - 1), (0, i), (GRADE - 1, i)):
            saida.putpixel((x, y), CINZA)
    for x, y in ((1, 1), (GRADE - 2, 1), (1, GRADE - 2), (GRADE - 2, GRADE - 2)):
        saida.putpixel((x, y), CINZA)
    for x in range(GRADE - 8, GRADE - 4):
        saida.putpixel((x, GRADE - 4), VERDE)
    return saida.resize((GRADE * ESCALA, GRADE * ESCALA), Image.NEAREST)


def gerar():
    from PIL import Image

    arquivos = sorted(ORIG.glob("*.png"))
    if not arquivos:
        print("Sem originais: rode antes  python scripts\\icones-univo.py exportar")
        return 1
    UNIVO.mkdir(parents=True, exist_ok=True)
    feitos = []
    nomes = {}  # arquivo -> (pacote, rotulo)
    if (ORIG / "indice.tsv").exists():
        for linha in (ORIG / "indice.tsv").read_text(encoding="utf-8").splitlines():
            partes = linha.split("\t")
            if len(partes) > 2:
                nomes[partes[1]] = (partes[0].split("/")[0], partes[2])
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import icones_desenho
    sem = []
    for a in arquivos:  # 02/12: desenho por codigo (icones_desenho.py); a conversao da imagem so serve a app sem desenho
        pac, rotulo = nomes.get(a.name, ("", ""))
        if pac in icones_desenho.ICONES:
            m = icones_desenho.png(pac, rotulo)
        else:
            m = univo(a)
            sem.append(rotulo or a.name)
        m.save(UNIVO / a.name)
        feitos.append(m)
    col = 10
    lin = (len(feitos) + col - 1) // col
    folha = Image.new("RGBA", (col * 100, lin * 100), PRETO)
    for i, m in enumerate(feitos):
        folha.paste(m.resize((96, 96), Image.NEAREST), ((i % col) * 100 + 2, (i // col) * 100 + 2))
    folha.save(PASTA / "amostra.png")
    if sem:
        print("Sem desenho por codigo (imagem convertida): " + ", ".join(sem))
    print(f"{len(feitos)} icones Univo em {UNIVO}; amostra: {PASTA / 'amostra.png'}")
    return 0


def celular():
    arquivos = sorted(UNIVO.glob("*.png"))
    if not arquivos:
        print("Sem icones Univo: rode antes  gerar")
        return 1
    adb("shell", "mkdir -p " + DESTINO_CELULAR)
    rc, s = adb("push", str(UNIVO) + "/.", DESTINO_CELULAR, limite=300)
    print(f"{len(arquivos)} icones em {DESTINO_CELULAR} no celular" if rc == 0 else "falhou: " + s[-200:])
    return rc


def pacote():
    """Pacote de icones no formato ADW/Nova (appfilter.xml + PNG), que Lawnchair, Nova, Neo e outros launchers aceitam.
    Monta com as ferramentas oficiais ja baixadas (compilar.ps1 do papel) e assina com a mesma chave local."""
    import json
    import re
    import shutil
    sdk = pathlib.Path(_CAMINHO_PC('Projetos', 'ferramentas', 'android-sdk'))
    dex = pathlib.Path(_CAMINHO_PC('Projetos', 'ferramentas', 'compilar-dex'))
    aapt2, zipalign = sdk / "bt" / "android-14" / "aapt2.exe", sdk / "bt" / "android-14" / "zipalign.exe"
    apksigner, android_jar = sdk / "bt" / "android-14" / "lib" / "apksigner.jar", sdk / "plat" / "android-12" / "android.jar"
    java, chave, senha = dex / "jdk" / "bin" / "java.exe", sdk / "chave-papel.jks", sdk / "chave-papel.senha"
    if os.name != "nt":  # Linux (30/11/2026): mesmas ferramentas do compilar.ps1 no Linux (chave igual, em ferramentas)
        ah = pathlib.Path(os.environ.get("ANDROID_HOME") or pathlib.Path.home() / ".local" / "share" / "android-sdk")
        aapt2, zipalign = ah / "build-tools" / "34.0.0" / "aapt2", ah / "build-tools" / "34.0.0" / "zipalign"
        apksigner, android_jar = ah / "build-tools" / "34.0.0" / "lib" / "apksigner.jar", ah / "platforms" / "android-31" / "android.jar"
        java = pathlib.Path(os.environ.get("JAVA_HOME") or "/home/linuxbrew/.linuxbrew/opt/openjdk@21") / "bin" / "java"
    for f in (aapt2, zipalign, apksigner, android_jar, java, chave, senha):
        if not f.exists():
            print("Falta " + str(f) + " (rode antes scripts\\celular-kit\\papel\\compilar.ps1)")
            return 2
    indice = ORIG / "indice.tsv"
    if not indice.exists() or not list(UNIVO.glob("*.png")):
        print("Rode antes: exportar e gerar")
        return 1
    obra = PASTA / "pacote"
    if obra.exists():
        shutil.rmtree(obra)
    (obra / "res" / "drawable-nodpi").mkdir(parents=True)
    (obra / "res" / "drawable").mkdir(parents=True)
    import icones_desenho  # 03/12/2026: app com desenho por codigo vai como VETOR (nitido no tamanho exato do launcher)
    vetores = 0
    (obra / "res" / "xml").mkdir(parents=True)
    itens, relogios = [], []
    for linha in indice.read_text(encoding="utf-8").splitlines():
        partes = linha.split("\t")
        if len(partes) < 2 or not (UNIVO / partes[1]).exists():
            continue
        comp, arq = partes[0], partes[1]
        nome = "m_" + re.sub(r"[^a-z0-9_]", "_", comp.lower())[:90]
        pacote_, atividade = comp.split("/", 1)
        if pacote_ in icones_desenho.RELOGIOS:  # 04/12/2026: relogio com ponteiros que acompanham a hora do celular
            for arquivo, xml in icones_desenho.relogio_dinamico(nome).items():
                (obra / "res" / "drawable" / arquivo).write_text(xml, encoding="utf-8")
            relogios.append(nome)
            vetores += 1
        elif comp in icones_desenho.ICONES or pacote_ in icones_desenho.ICONES:
            # 08/12/2026: chave por COMPONENTE vence (ex.: os atalhos web do Botoes, um icone para cada)
            chave_icone = comp if comp in icones_desenho.ICONES else pacote_  # NAO usar "chave": e o .jks da assinatura
            (obra / "res" / "drawable" / (nome + ".xml")).write_text(icones_desenho.vetor(chave_icone), encoding="utf-8")
            vetores += 1
        else:
            shutil.copyfile(UNIVO / arq, obra / "res" / "drawable-nodpi" / (nome + ".png"))
        itens.append((f"ComponentInfo{{{pacote_}/{atividade}}}", nome))
    filtro = "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<resources>\n" + "".join(
        f"    <item component=\"{c}\" drawable=\"{d}\" />\n" for c, d in itens) + "".join(
        icones_desenho.linha_relogio(n) for n in relogios) + "</resources>\n"
    (obra / "res" / "xml" / "appfilter.xml").write_text(filtro, encoding="utf-8")
    (obra / "assets").mkdir()
    (obra / "assets" / "appfilter.xml").write_text(filtro, encoding="utf-8")
    acoes = ["org.adw.launcher.THEMES", "com.novalauncher.THEME", "com.gau.go.launcherex.theme", "com.fede.launcher.THEME_ICONPACK",
             "com.anddoes.launcher.THEME", "com.teslacoilsw.launcher.THEME", "org.adw.launcher.icons.ACTION_PICK_ICON"]
    filtros = "".join(f"            <intent-filter><action android:name=\"{a}\" /><category android:name=\"android.intent.category.DEFAULT\" /></intent-filter>\n" for a in acoes)
    (obra / "AndroidManifest.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="br.embeeded.icones">
    <application android:label="Icones Univo" android:icon="@drawable/{itens[0][1]}" android:hasCode="false" android:allowBackup="false">
        <activity android:name="android.app.Activity" android:exported="true">
{filtros}        </activity>
    </application>
</manifest>
""", encoding="utf-8")
    def roda(cmd):
        p = _executa([str(c) for c in cmd], capture_output=True, text=True, timeout=600)
        if p.returncode != 0:
            raise SystemExit("falhou: " + " ".join(map(str, cmd[:2])) + "\n" + (p.stdout or "") + (p.stderr or ""))
    roda([aapt2, "compile", "--dir", obra / "res", "-o", obra / "res.zip"])
    roda([aapt2, "link", "-o", obra / "cru.apk", "-I", android_jar, "--manifest", obra / "AndroidManifest.xml", "-A", obra / "assets",
          "--min-sdk-version", "26", "--target-sdk-version", "31", "--version-code", str(int(time.time() // 60)), "--version-name", time.strftime("%Y.%m.%d"), obra / "res.zip"])
    roda([zipalign, "-f", "4", obra / "cru.apk", obra / "alinhado.apk"])
    saida = PASTA / "icones-Univo.apk"
    roda([java, "-jar", apksigner, "sign", "--ks", chave, "--ks-key-alias", "papel", "--ks-pass", "file:" + str(senha), "--out", saida, obra / "alinhado.apk"])
    print(f"Pacote de icones: {saida} ({saida.stat().st_size // 1024} KB, {len(itens)} apps, {vetores} em vetor). Instalar: adb install -r \"{saida}\"")
    (PASTA / "pacote.json").write_text(json.dumps({"apps": len(itens)}), encoding="utf-8")
    return 0


def main(args):
    cmd = args[0] if args else ""
    if cmd == "pacote":
        return pacote()
    if cmd == "exportar":
        return exportar()
    if cmd == "gerar":
        return gerar()
    if cmd == "celular":
        return celular()
    if cmd == "tudo":
        return exportar() or gerar() or celular()
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
