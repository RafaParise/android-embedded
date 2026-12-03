#!/usr/bin/env python3
"""Roteiro conferido do dia seguinte ao root (memoria/ROOT-PLANO.md, secoes 5 e 6). Roda no PC; SO LE o celular.

  python3 scripts/root/pos-root.py                 SIMULACAO: mostra o roteiro e o comando que confere cada passo
  python3 scripts/root/pos-root.py --conferir      confere no celular (so leitura) e marca cada passo ok / falta
  python3 scripts/root/pos-root.py --conferir --json   o mesmo, em JSON (para o cel/painel)
  opcoes: --serial 10.0.10.50:5555 (padrao: ANDROID_SERIAL)

Nao instala, nao liga e nao desliga nada: o que estiver "falta" vem com a dica de como fazer (pelo F-Droid, pelo app
Magisk ou pelo script do projeto). Sem `su` no celular: "precisa de root (etapa 2)", codigo 3.
Codigos: 0 = tudo ok; 1 = algum passo em falta; 3 = sem root.

DESFAZER: nada a desfazer (o script so le o celular e nao grava arquivo).
"""
import argparse
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]

SEM_ROOT = 3
MAGISK_MINIMO = 31100            # v31.1 (ROOT-PLANO secao 2)
COPIA_A12 = pathlib.Path(os.environ.get("A12_COPIA", str(pathlib.Path.home() / "Backups" / "A12-copia")))

# DenyList: banco, governo, SEDUC, WhatsApp, autenticador e carteira. So nomes de pacote publicos (Play Store).
# O que nao estiver instalado e ignorado; o que estiver e precisa constar na DenyList.
DENYLIST = (
    "br.gov.meugovbr",                              # gov.br
    "br.gov.sp.educacao.sed.android",               # SED (SEDUC-SP)
    "br.gov.sp.educacao.saladofuturo.professores",  # Sala do Futuro (professores)
    "br.gov.sp.prodesp.pptdigital",                 # Poupatempo Digital
    "br.gov.sp.detran.consultas",                   # Detran-SP
    "br.gov.caixa.tem",                             # Caixa Tem
    "com.santander.app",                            # Santander
    "br.com.bradesco.next",                         # Next
    "com.whatsapp",
    "com.whatsapp.w4b",                             # WhatsApp Business
    "com.azure.authenticator",                      # Microsoft Authenticator
    "com.google.android.apps.walletnfcrel",         # Google Wallet
)
# Modulos esperados (id da pasta em /data/adb/modules ou trecho do nome no module.prop).
MOD_NEOZYGISK = ("neozygisk", "zygisksu")
MOD_PIF = ("playintegrityfix", "play integrity fork")
MOD_PROJETO = "a12-embeeded"
# Apps livres do F-Droid (so confere; ROOT-PLANO secao 6).
FDROID_APPS = {"dev.ukanth.ufirewall": "AFWall+", "org.adaway": "AdAway", "com.machiav3lli.backup": "Neo Backup"}
LOJAS_FDROID = {"org.fdroid.fdroid", "org.fdroid.basic", "com.looker.droidify", "com.machiav3lli.fdroid", "com.aurora.store"}
TERMUX = "/data/data/com.termux/files"
KIT_CAMINHOS = (TERMUX + "/usr/bin/cel", TERMUX + "/home/bin/cel", TERMUX + "/home/kit/bin/cel", TERMUX + "/home/.local/bin/cel")

SERIAL = {"valor": os.environ.get("ANDROID_SERIAL") or None}

# Roteiro: (chave, titulo, como conferir na mao, o que fazer se faltar)
PASSOS = (
    ("magisk", "Magisk instalado e versao >= 31.1", "su -c 'magisk -v; magisk -V'",
     "app Magisk > Instalar (ROOT-PLANO secao 3, passo 5)"),
    ("zygisk", "Zygisk ligado (embutido ou NeoZygisk)", "su -c 'magisk --sqlite \"SELECT value FROM settings WHERE key=\\\"zygisk\\\"\"'",
     "Magisk > Configuracoes > Zygisk, ou o modulo NeoZygisk (e o embutido desligado)"),
    ("denylist", "DenyList com banco/governo/SEDUC/WhatsApp", "su -c 'magisk --denylist status; magisk --denylist ls'",
     "Magisk > Configuracoes > Configurar DenyList > marcar os pacotes que faltam"),
    ("pif", "PlayIntegrityFork ativo", "su -c 'ls /data/adb/modules'", "modulo PlayIntegrityFork (osm0sis, GitHub) pelo app Magisk"),
    ("modulo", "Modulo a12-embeeded ativo", "su -c 'cat /data/adb/modules/a12-embeeded/module.prop'",
     "instalar o zip do modulo do projeto pelo app Magisk"),
    ("tsu", "Termux com tsu", "su -c 'ls %s/usr/bin/tsu'" % TERMUX, "no Termux: pkg install tsu"),
    ("copia", "copia-a12 restaurar feito (apps da copia de volta)", "pm list packages -3",
     "python3 scripts/copia-a12.py restaurar --aplicar"),
    ("kit", "Kit do Termux reinstalado (cel)", "su -c 'ls <caminhos do cel>'", "ponte-pc (instala o kit de novo)"),
    ("tailscale", "Tailscale instalado e VPN sempre ativada", "settings get secure always_on_vpn_app",
     "instalar a Tailscale e ligar 'VPN sempre ativada' (memoria/VPN-SEMPRE-ATIVA.md)"),
    ("fdroid", "AFWall+, AdAway e Neo Backup pelo F-Droid", "pm list packages -i -3",
     "instalar pelo F-Droid (este script nao instala)"),
)


def _adb_base():
    return ["adb"] + (["-s", SERIAL["valor"]] if SERIAL["valor"] else [])


def sh(cmd, timeout=60):
    try:
        r = subprocess.run(_adb_base() + ["shell", cmd], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")


def su(cmd, timeout=60):
    return sh("su -c " + shlex.quote(cmd), timeout=timeout)


def tem_root():
    cod, out = su("id -u", timeout=30)
    return cod == 0 and out.strip().splitlines()[-1:] == ["0"]


# --- leitura de saidas (puras, testadas) ---------------------------------------------------------------------------------
def le_magisk(texto):
    """'31.1:MAGISK:R\\n31100' -> ('31.1', 31100)."""
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    nome = linhas[0].split(":")[0] if linhas else ""
    codigo = next((int(l) for l in linhas[1:] if l.isdigit()), 0)
    return nome, codigo


def le_modulos(texto):
    """Linhas 'id|nome|versao|on/off' -> {id: {nome, versao, ligado}}."""
    mods = {}
    for linha in texto.splitlines():
        p = linha.strip().split("|")
        if len(p) == 4 and p[0]:
            mods[p[0]] = {"nome": p[1].replace("name=", ""), "versao": p[2].replace("version=", ""), "ligado": p[3] == "on"}
    return mods


def acha_modulo(mods, chaves):
    for mid, m in mods.items():
        alvo = (mid + " " + m["nome"]).lower()
        if any(c in alvo for c in chaves):
            return mid, m
    return None, None


def le_denylist(texto):
    """'pacote|processo' por linha -> conjunto de pacotes."""
    return {l.split("|", 1)[0].strip() for l in texto.splitlines() if "|" in l}


def le_pacotes(texto):
    """Saida do pm list packages [-i] -> {pacote: instalador}."""
    out = {}
    for l in texto.splitlines():
        m = re.match(r"^package:(\S+)(?:\s+installer=(\S+))?", l.strip())
        if m:
            out[m.group(1)] = m.group(2) or ""
    return out


def apps_da_copia(pasta=None):
    p = (pasta or COPIA_A12) / "estado.json"
    try:
        return set(json.loads(p.read_text(encoding="utf-8"))["pacotes"]["terceiros"])
    except (OSError, ValueError, KeyError):
        return None


# --- avaliacao (pura: recebe as saidas lidas e devolve os passos) --------------------------------------------------------
def avalia(lido, copia=None):
    """lido: dicionario com as saidas cruas do celular. Devolve [(chave, titulo, 'ok'|'falta', detalhe, dica)]."""
    res = []

    def marca(chave, ok, detalhe):
        titulo, dica = next((t, d) for c, t, _, d in PASSOS if c == chave)
        res.append((chave, titulo, "ok" if ok else "falta", detalhe, "" if ok else dica))

    nome, codigo = le_magisk(lido.get("magisk", ""))
    marca("magisk", codigo >= MAGISK_MINIMO, "versao %s (%d)" % (nome or "?", codigo) if codigo else "magisk nao respondeu")

    mods = le_modulos(lido.get("modulos", ""))
    zy_embutido = lido.get("zygisk", "").strip().endswith("1")
    nid, nz = acha_modulo(mods, MOD_NEOZYGISK)
    nz_on = bool(nz and nz["ligado"])
    detalhe = "embutido %s, NeoZygisk %s" % ("ligado" if zy_embutido else "desligado", "ligado" if nz_on else ("desligado" if nz else "ausente"))
    if zy_embutido and nz_on:
        detalhe += " (ATENCAO: os dois juntos conflitam; deixe so o NeoZygisk)"
    marca("zygisk", (zy_embutido or nz_on) and not (zy_embutido and nz_on), detalhe)

    pacotes = le_pacotes(lido.get("pacotes", ""))
    na_lista = le_denylist(lido.get("denylist", ""))
    instalados = [p for p in DENYLIST if p in pacotes]
    faltam = [p for p in instalados if p not in na_lista]
    forcada = lido.get("denylist_status", "").strip() == "ATIVA"
    marca("denylist", forcada and not faltam,
          ("DenyList %s; " % ("ativa" if forcada else "DESLIGADA")) +
          ("faltam: " + ", ".join(faltam) if faltam else "%d pacote(s) instalados, todos na lista" % len(instalados)))

    pid, pif = acha_modulo(mods, MOD_PIF)
    marca("pif", bool(pif and pif["ligado"]), ("%s %s" % (pif["nome"], pif["versao"])) if pif else "modulo ausente")

    proj = mods.get(MOD_PROJETO)
    marca("modulo", bool(proj and proj["ligado"]), ("versao %s%s" % (proj["versao"], "" if proj["ligado"] else ", DESLIGADO")) if proj else "ausente")

    marca("tsu", "tsu" in lido.get("tsu", ""), "tsu presente" if "tsu" in lido.get("tsu", "") else "tsu ausente")

    if copia is None:
        marca("copia", False, "sem %s/estado.json no PC (rode copia-a12.py copiar antes do root)" % COPIA_A12)
    else:
        faltando = sorted(copia - set(pacotes))
        marca("copia", not faltando, "todos os %d apps da copia voltaram" % len(copia) if not faltando
              else "%d app(s) da copia ainda faltam (ex.: %s)" % (len(faltando), ", ".join(faltando[:3])))

    kit = lido.get("kit", "").strip()
    marca("kit", bool(kit), ("cel em " + kit.splitlines()[0]) if kit else "cel nao encontrado no Termux")

    ts_inst = "com.tailscale.ipn" in pacotes
    sempre = lido.get("vpn", "").strip() == "com.tailscale.ipn"
    marca("tailscale", ts_inst and sempre, "instalada %s, VPN sempre ativada %s" % ("sim" if ts_inst else "nao", "sim" if sempre else "nao"))

    partes, ok = [], True
    for p, nome_app in FDROID_APPS.items():
        if p not in pacotes:
            ok = False
            partes.append(nome_app + " ausente")
        elif pacotes[p] not in LOJAS_FDROID:
            partes.append("%s instalado por %s (nao e F-Droid)" % (nome_app, pacotes[p] or "adb/desconhecido"))
        else:
            partes.append(nome_app + " ok")
    marca("fdroid", ok, "; ".join(partes))
    return res


def le_celular():
    """Le tudo de uma vez (poucos comandos, so leitura)."""
    lido = {}
    lido["magisk"] = su("magisk -v; magisk -V")[1]
    lido["zygisk"] = su("magisk --sqlite \"SELECT value FROM settings WHERE key='zygisk'\"")[1]
    lido["modulos"] = su("for d in /data/adb/modules/*; do [ -f $d/module.prop ] && echo \"$(basename $d)|$(grep -m1 ^name= $d/module.prop)|"
                         "$(grep -m1 ^version= $d/module.prop)|$( [ -f $d/disable ] && echo off || echo on)\"; done")[1]
    lido["denylist_status"] = su("magisk --denylist status >/dev/null 2>&1 && echo ATIVA || echo DESLIGADA")[1]
    lido["denylist"] = su("magisk --denylist ls 2>/dev/null")[1]
    lido["tsu"] = su("ls %s/usr/bin/tsu 2>/dev/null" % TERMUX)[1]
    lido["kit"] = su("ls %s 2>/dev/null" % " ".join(KIT_CAMINHOS))[1]
    lido["pacotes"] = sh("pm list packages -i -3")[1]
    lido["vpn"] = sh("settings get secure always_on_vpn_app")[1]
    return lido


def mostra_roteiro():
    print("Roteiro do dia seguinte ao root (SIMULACAO: nada foi lido do celular). Para conferir: --conferir")
    for i, (_, titulo, como, dica) in enumerate(PASSOS, 1):
        print("%2d. %s\n      confere: %s\n      se faltar: %s" % (i, titulo, como, dica))
    print("DenyList esperada (se instalados): " + ", ".join(DENYLIST))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Conferencia pos-root do A12 (so leitura).")
    ap.add_argument("--conferir", action="store_true", help="le o celular e marca ok/falta")
    ap.add_argument("--json", action="store_true", help="saida em JSON (com --conferir)")
    ap.add_argument("--serial")
    a = ap.parse_args(argv)
    if a.serial:
        SERIAL["valor"] = a.serial
    if not a.conferir:
        return mostra_roteiro()
    if not tem_root():
        print("precisa de root (etapa 2): o celular nao respondeu ao su. Nada foi feito.")
        return SEM_ROOT
    res = avalia(le_celular(), apps_da_copia())
    if a.json:
        print(json.dumps([dict(zip(("passo", "titulo", "estado", "detalhe", "dica"), r)) for r in res], ensure_ascii=False, indent=1))
    else:
        for chave, titulo, estado, detalhe, dica in res:
            print("  [%-5s] %-48s %s" % (estado, titulo, detalhe))
            if dica:
                print("          -> " + dica)
        print("Resultado: %d ok, %d em falta." % (sum(r[2] == "ok" for r in res), sum(r[2] == "falta" for r in res)))
    return 0 if all(r[2] == "ok" for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
