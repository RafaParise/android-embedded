#!/usr/bin/env python3
"""Monta o modulo Magisk "a12-embeeded" (fonte em scripts/root/modulo-a12/) num .zip instalavel. Padrao = SIMULACAO.

  python3 scripts/root/montar-modulo.py                       simulacao: mostra a lista do debloat e o conteudo do zip
  python3 scripts/root/montar-modulo.py --ler-aparelho        idem, lendo o estado dos pacotes do A12 pelo adb (SO LEITURA:
                                                              3x "pm list packages"; serial em -s, padrao ANDROID_SERIAL)
  python3 scripts/root/montar-modulo.py --estado PASTA        idem, com o estado salvo antes (pacotes-u-f.txt, pacotes-d.txt,
                                                              pacotes-instalados.txt = saidas de pm list packages -u -f / -d / sem flag)
  ... --aplicar                                               GRAVA em diagnostico/root-modulo/ (fora do git): o zip
                                                              a12-embeeded-vN.zip, debloat-lista.txt (revisavel, com os
                                                              excluidos e o motivo) e o estado lido. Nao toca o celular.

O que entra no debloat (pastas escondidas pelo Magisk com .replace, sem gravar a particao): so pacote de lote APROVADO
(aplicavel) do scripts/lotes-bloatware.json que JA esta desativado ou removido no aparelho, com APK em
/system|/product|/system_ext|/vendor (app ou priv-app), e que NAO casa com os PROTEGIDOS do lote-pacotes.py nem
com a lista extra do CLAUDE.md (aqui os "permitidos"/"substitutos" dos lotes NAO liberam: esconder a pasta e mais
forte que pm disable). O SDHMS fica fora do debloat: vai para calor.lista (chave CALOR_SDHMS, com risco).
O modulo instala com TUDO DESLIGADO (APLICAR=0, DEBLOAT=0 no ajustes.conf).

DESFAZER: apagar o zip de diagnostico/root-modulo/ (este script nao muda mais nada). No celular, ver o cabecalho do
modulo-a12/post-fs-data.sh (desligar a chave, desativar o modulo no Magisk ou o modo de seguranca do Android).
"""
import argparse
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]

AQUI = pathlib.Path(__file__).resolve().parent
FONTE = AQUI / "modulo-a12"
RAIZ = AQUI.parent.parent          # os testes trocam por uma pasta temporaria
LOTE_PACOTES = AQUI.parent / "lote-pacotes.py"

# lista "nunca desativar" do CLAUDE.md alem dos PROTEGIDOS do lote-pacotes.py (vending, bips, kgclient...) e
# o que sustenta Wi-Fi da escola (captive portal), chamada (IMS/VoLTE/Wi-Fi calling), instalacao e primeiro uso
EXTRA_PROTEGIDOS = [r"vending", r"^com\.google\.android\.gsf", r"bips", r"kgclient", r"appsedge", r"captive",
                    r"networkstack", r"tethering", r"\bims\b|imsservice|volte|wfc|epdg", r"setupwizard",
                    r"emergency", r"packageinstaller", r"permissioncontroller", r"providers?\.", r"sdhms",
                    r"^com\.samsung\.android\.app\.telephonyui", r"\.mtp$|mtp\b",
                    # radio e o game.gos (o uninstall de 30/10 "dava Success" e ele voltava: preso ao framework)
                    r"ril|modem", r"game\.gos"]
SDHMS = "com.sec.android.sdhms"
PREFIXOS = ("/system/app/", "/system/priv-app/", "/product/app/", "/product/priv-app/", "/system_ext/app/",
            "/system_ext/priv-app/", "/vendor/app/", "/vendor/priv-app/")
ARQ_ESTADO = {"u_f": "pacotes-u-f.txt", "d": "pacotes-d.txt", "inst": "pacotes-instalados.txt"}


def protegidos():
    """PROTEGIDOS do lote-pacotes.py (fonte unica) + EXTRA_PROTEGIDOS."""
    spec = importlib.util.spec_from_file_location("lote_pacotes_ro", LOTE_PACOTES)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return list(mod.PROTEGIDOS) + EXTRA_PROTEGIDOS


def e_protegido(pacote, regras):
    return any(re.search(rx, pacote, re.I) for rx in regras)


def _nomes(texto):
    return {l.split(":", 1)[1].strip() for l in texto.splitlines() if l.startswith("package:")}


def ler_estado_texto(u_f, d, inst):
    """caminhos {pacote: apk} de -u -f; desligados = desativados + removidos para o usuario 0."""
    caminhos = {}
    for l in u_f.splitlines():
        if not l.startswith("package:") or "=" not in l:
            continue
        apk, pac = l[len("package:"):].rsplit("=", 1)
        caminhos[pac.strip()] = apk.strip()
    desligados = _nomes(d) | (set(caminhos) - _nomes(inst))
    return {"caminhos": caminhos, "desligados": desligados}


def ler_estado_pasta(pasta):
    p = pathlib.Path(pasta)
    t = {k: (p / v).read_text(encoding="utf-8", errors="replace") for k, v in ARQ_ESTADO.items()}
    return ler_estado_texto(t["u_f"], t["d"], t["inst"]), t


def ler_aparelho(serial):
    """SO LEITURA: tres pm list packages."""
    t = {}
    for k, flag in (("u_f", "-u -f"), ("d", "-d"), ("inst", "")):
        r = subprocess.run(["adb", "-s", serial, "shell", f"pm list packages {flag}".strip()], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=60)
        if r.returncode != 0:
            sys.exit(f"ABORTADO: adb falhou ({r.stderr.strip()[:200]})")
        t[k] = r.stdout
    return ler_estado_texto(t["u_f"], t["d"], t["inst"]), t


def pasta_do_apk(apk):
    """/system/priv-app/X/X.apk -> /system/priv-app/X (None se fora de app/priv-app ou APK solto)."""
    if not apk.startswith(PREFIXOS) or ".." in apk or " " in apk:
        return None
    partes = apk.split("/")
    if len(partes) < 5:   # ["", "system", "app", "X", "X.apk"]: precisa da pasta do app
        return None
    return "/".join(partes[:4])


def candidatos(lotes, estado, regras):
    incluidos, excluidos, vistos = [], [], set()
    for nome, lote in lotes.items():
        if not isinstance(lote, dict) or not lote.get("aplicavel", False):
            continue
        for pac in lote.get("pacotes", []):
            if pac in vistos:
                continue
            vistos.add(pac)
            if pac == SDHMS:
                excluidos.append((pac, nome, "fica na chave CALOR_SDHMS (calor.lista)"))
            elif e_protegido(pac, regras):
                excluidos.append((pac, nome, "protegido (lote-pacotes.py PROTEGIDOS ou lista do CLAUDE.md)"))
            elif estado is None:
                excluidos.append((pac, nome, "sem estado do aparelho (use --ler-aparelho ou --estado)"))
            elif pac not in estado["caminhos"]:
                excluidos.append((pac, nome, "nao existe no aparelho"))
            elif pac not in estado["desligados"]:
                excluidos.append((pac, nome, "ainda ATIVO no aparelho (so entra o que ja foi desativado)"))
            else:
                pasta = pasta_do_apk(estado["caminhos"][pac])
                if pasta is None:
                    excluidos.append((pac, nome, f"fora de app/priv-app do sistema ({estado['caminhos'][pac][:60]})"))
                elif any(i["pasta"] == pasta for i in incluidos):
                    excluidos.append((pac, nome, f"pasta ja listada ({pasta})"))
                else:
                    incluidos.append({"pacote": pac, "lote": nome, "pasta": pasta})
    return incluidos, excluidos


def linha_calor(estado):
    if estado and SDHMS in estado["caminhos"]:
        pasta = pasta_do_apk(estado["caminhos"][SDHMS])
        if pasta:
            return f"{pasta}|{SDHMS}|CALOR\n"
    return ""


def texto_lista(incluidos):
    cab = ("# debloat.lista - pastas que o modulo a12-embeeded esconde com DEBLOAT=1 (gerado por montar-modulo.py)\n"
           "# formato: pasta|pacote|lote. Revise; para tirar um item, apague a linha e monte de novo.\n")
    return cab + "".join(f"{i['pasta']}|{i['pacote']}|{i['lote']}\n" for i in incluidos)


def texto_revisao(incluidos, excluidos):
    t = texto_lista(incluidos) + f"\n# EXCLUIDOS ({len(excluidos)}): pacote | lote | motivo\n"
    return t + "".join(f"# {p} | {l} | {m}\n" for p, l, m in excluidos)


def versao():
    prop = (FONTE / "module.prop").read_text(encoding="utf-8")
    m = re.search(r"^versionCode=(\d+)", prop, re.M)
    return m.group(1) if m else "0"


def arquivos_fonte():
    return sorted(p for p in FONTE.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


def montar_zip(lista, calor):
    """Zip em memoria: fonte + debloat.lista + calor.lista. Scripts com 0755 e fim de linha LF."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in arquivos_fonte():
            nome = p.relative_to(FONTE).as_posix()
            dados = p.read_bytes()
            if b"\r\n" in dados:
                sys.exit(f"ABORTADO: {nome} tem fim de linha CRLF (o sh do Android quebra); converta para LF")
            info = zipfile.ZipInfo(nome, date_time=(2026, 12, 1, 0, 0, 0))
            executavel = nome.endswith(".sh") or nome.endswith("update-binary")
            info.external_attr = (0o100755 if executavel else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, dados)
        for nome, texto in (("debloat.lista", lista), ("calor.lista", calor or "# SDHMS nao encontrado no estado\n")):
            info = zipfile.ZipInfo(nome, date_time=(2026, 12, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, texto.encode("utf-8"))
    return buf.getvalue()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Monta o modulo Magisk a12-embeeded (padrao: simulacao)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--ler-aparelho", action="store_true", help="le o estado dos pacotes pelo adb (so leitura)")
    g.add_argument("--estado", help="pasta com pacotes-u-f.txt, pacotes-d.txt, pacotes-instalados.txt")
    ap.add_argument("-s", "--serial", default=os.environ.get("ANDROID_SERIAL", "10.0.10.50:5555"))
    ap.add_argument("--aplicar", action="store_true", help="grava o zip e as listas em diagnostico/root-modulo/")
    a = ap.parse_args(argv)

    lotes = json.loads((RAIZ / "scripts" / "lotes-bloatware.json").read_text(encoding="utf-8"))
    estado, brutos = None, None
    if a.ler_aparelho:
        estado, brutos = ler_aparelho(a.serial)
    elif a.estado:
        estado, brutos = ler_estado_pasta(a.estado)
    incluidos, excluidos = candidatos(lotes, estado, protegidos())
    lista, calor = texto_lista(incluidos), linha_calor(estado)
    dados = montar_zip(lista, calor)

    print(f"debloat: {len(incluidos)} pasta(s) entram, {len(excluidos)} pacote(s) ficam fora")
    for i in incluidos:
        print(f"  + {i['pasta']}  ({i['pacote']}, lote {i['lote']})")
    motivos = {}
    for _, _, m in excluidos:
        chave = m.split(" (")[0]
        motivos[chave] = motivos.get(chave, 0) + 1
    for m, n in sorted(motivos.items(), key=lambda x: -x[1]):
        print(f"  - {n:>3} fora: {m}")
    print(f"calor.lista: {calor.strip() or '(vazio: SDHMS sem estado)'}")
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        print(f"zip ({len(dados)} bytes):")
        for info in z.infolist():
            print(f"  {oct(info.external_attr >> 16)[-3:]}  {info.filename}")

    destino = RAIZ / "diagnostico" / "root-modulo"
    nome_zip = destino / f"a12-embeeded-v{versao()}.zip"
    if not a.aplicar:
        print(f"SIMULACAO: nada gravado. Com --aplicar: {nome_zip} e {destino / 'debloat-lista.txt'}")
        return 0
    destino.mkdir(parents=True, exist_ok=True)
    nome_zip.write_bytes(dados)
    (destino / "debloat-lista.txt").write_bytes(texto_revisao(incluidos, excluidos).encode("utf-8"))
    if brutos:
        (destino / "estado").mkdir(exist_ok=True)
        for k, v in ARQ_ESTADO.items():
            (destino / "estado" / v).write_bytes(brutos[k].encode("utf-8"))
    print(f"gravado: {nome_zip}")
    print(f"revisar: {destino / 'debloat-lista.txt'}  (o modulo instala com DEBLOAT=0 e APLICAR=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
