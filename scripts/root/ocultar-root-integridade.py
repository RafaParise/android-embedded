#!/usr/bin/env python3
"""ocultar-root-integridade.py - Play Integrity do A12 com root: fazer Santander, gov.br, SOU.SP, SED, Teams etc. voltarem.

Versao ADAPTADA (03/12/2026) dos 3 scripts do Gemini em guia_e_prompt_para_o_claude_code.md + script_01/02/03 (raiz do projeto).
O que mudou e por que (regras do projeto):
  - O ORIGINAL dava `pm clear` em TODOS os apps alvo: IRREVERSIVEL (apaga logins do banco e do gov.br). Aqui so com
    o subcomando `limpar PKG...` explicito e o "sim" do Rafael; o `aplicar` NUNCA limpa dados.
  - O original punha `com.google.android.gms` e `com.android.vending` na DenyList e dava `pm clear` na Play Store. Regra do
    projeto: nunca mexer em gms/vending. O Play Integrity Fork ja cuida do GMS sozinho; aqui esses pacotes ficam de fora (PROTEGIDOS).
  - O original BAIXAVA outro fork do PIF + TrickyStore. O A12 ja tem o Play Integrity Fork v19; dois forks brigam. Aqui so
    uso o que ja esta instalado e gero a impressao digital pelo proprio gerador do modulo (autopif4.sh, impressao de Pixel Beta).
  - O original abortava com "mais de um dispositivo"; o A12 aparece em 2 enderecos (Wi-Fi + DMZ): aqui escolho 1 com -s.
  - TrickyStore + keybox (integridade FORTE, p/ Santander teimoso): NAO faço. Uma keybox valida e item cinza (o Google revoga
    as vazadas); decisao e busca sao do Rafael. Explico no fim.

  python ocultar-root-integridade.py estado [-s SERIAL]        so le: Magisk, Zygisk, DenyList, PIF, impressao, bootloader, alvos
  python ocultar-root-integridade.py aplicar [-s SERIAL] [--impressao-nova]   REVERSIVEL: DenyList dos alvos instalados,
        garante Zygisk/Enforce, gera a impressao do PIF se faltar (--impressao-nova forca nova), reinicia o GMS e o PIF
  python ocultar-root-integridade.py --desfazer [-s SERIAL]    volta DenyList, impressao e ajustes ao backup
  python ocultar-root-integridade.py limpar PKG [PKG...] -s SERIAL --sim   IRREVERSIVEL: `pm clear` SO nos pacotes dados
        (apaga os dados/login daquele app). Exige --sim na linha. Nunca use com.android.*/gms/vending.

Backup antes de aplicar: diagnostico/root-integridade-antes-AAAAMMDD-HHMM.json. So o Claude local roda (root).
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

# Pacotes que NUNCA entram na DenyList nem levam `pm clear` (quebram o aparelho / regra do projeto).
PROTEGIDOS = {"com.google.android.gms", "com.google.android.gsf", "com.android.vending",
              "com.google.android.gms.unstable", "com.osp.app.signin"}

# Alvos legitimos (gov, bancos, corporativo) do pedido; so os INSTALADOS entram. Variantes por regex.
ALVOS_FIXOS = [
    "br.gov.meugovbr", "br.gov.sp.prodesp.sousp", "br.gov.sp.educacao.saladofuturo",
    "br.gov.sp.educacao.saladofuturo.professores", "br.gov.sp.educacao.sed.android",
    "br.gov.dataprev.carteiradigital", "br.gov.serpro.cnhe", "br.jus.tse.eleitoral.etitulo",
    "com.santander.app", "br.com.bradesco.next", "com.mercadopago.wallet", "com.mercadolibre",
    "com.microsoft.teams", "com.azure.authenticator", "com.microsoft.windowsintune.companyportal",
]
ALVOS_REGEX = re.compile(r"(santander|bradesco|next|meugovbr|prodesp|educacao|saladofuturo|mercadopago|mercadolibre|"
                         r"\bnubank|\bitau|caixa|bb\.android|\binter\b|c6bank|picpay|sodexo|teams|authenticator|carteiradigital)",
                         re.I)
PIF_DIR = "/data/adb/modules/playintegrityfix"
BASE = pathlib.Path(__file__).resolve().parents[2] / "diagnostico"


def sh(serial, cmd, timeout=180, root=True):
    """Roda no A12. root=True envolve em su -c. Devolve (codigo, texto)."""
    full = f"su -c {json_arg(cmd)}" if root else cmd
    p = subprocess.run(["adb", "-s", serial, "shell", full], capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).replace("\r", "")


def json_arg(cmd):
    """Aspas simples seguras para passar um comando ao su -c (sem precisar escapar aspas duplas internas)."""
    return "'" + cmd.replace("'", "'\\''") + "'"


def conectado(serial):
    subprocess.run(["adb", "connect", serial], capture_output=True, text=True)
    p = subprocess.run(["adb", "-s", serial, "shell", "true"], capture_output=True, text=True)
    return p.returncode == 0


def tem_root(serial):
    return "uid=0" in sh(serial, "id")[1]


def denylist_atual(serial):
    _c, out = sh(serial, "magisk --denylist ls")
    return sorted({l.split("|")[0] for l in out.splitlines() if "|" in l})


def instalados(serial):
    _c, out = sh(serial, "pm list packages", root=False)
    return sorted(l.split(":", 1)[1] for l in out.splitlines() if l.startswith("package:"))


def alvos_instalados(apps):
    apps = set(apps)
    achados = {p for p in ALVOS_FIXOS if p in apps}
    achados |= {p for p in apps if ALVOS_REGEX.search(p)}
    return sorted(achados - PROTEGIDOS)


def estado(serial):
    linhas = []
    _c, mv = sh(serial, "magisk -V")
    linhas.append(f"Magisk: {mv.strip()}")
    _c, st = sh(serial, "magisk --sqlite 'SELECT key,value FROM settings'")
    conf = dict(re.findall(r"key=(\w+)\|value=(\S+)", st))
    linhas.append(f"Zygisk: {conf.get('zygisk', '?')}  |  Enforce DenyList: {conf.get('denylist', '?')}")
    _c, mods = sh(serial, "ls /data/adb/modules")
    linhas.append(f"Modulos: {' '.join(mods.split())}")
    _c, pifv = sh(serial, f"grep -E '^(name|version)=' {PIF_DIR}/module.prop 2>/dev/null")
    linhas.append("PIF: " + pifv.replace(chr(10), "  ").strip())
    _c, imp = sh(serial, f"for f in {PIF_DIR}/custom.pif.prop {PIF_DIR}/custom.pif.json; do [ -f $f ] && echo $f; done")
    linhas.append(f"Impressao configurada: {imp.strip() or 'NENHUMA (provavel causa das reprovacoes)'}")
    _c, trk = sh(serial, "[ -d /data/adb/tricky_store ] && echo sim || echo nao")
    _c, kb = sh(serial, "[ -f /data/adb/tricky_store/keybox.xml ] && echo sim || echo nao")
    linhas.append(f"TrickyStore: {trk.strip()}  |  keybox: {kb.strip()}")
    _c, bl = sh(serial, "getprop ro.boot.verifiedbootstate; getprop ro.boot.flash.locked")
    linhas.append(f"Bootloader informado: verifiedboot={bl.split()[0] if bl.split() else '?'} "
                  f"flash.locked={bl.split()[1] if len(bl.split()) > 1 else '?'}")
    dl = denylist_atual(serial)
    alvos = alvos_instalados(instalados(serial))
    faltam = [a for a in alvos if a not in dl]
    linhas.append(f"DenyList: {len(dl)} apps. Alvos instalados: {len(alvos)}. Alvos FORA da DenyList: {faltam or 'nenhum'}")
    return "\n".join(linhas), {"denylist": dl, "alvos": alvos, "faltam": faltam, "conf": conf, "impressao": imp.strip()}


def backup(serial, info):
    BASE.mkdir(exist_ok=True)
    _c, pif_antes = sh(serial, f"cat {PIF_DIR}/custom.pif.prop 2>/dev/null")
    dados = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "serial": serial,
             "denylist": info["denylist"], "zygisk": info["conf"].get("zygisk"),
             "enforce": info["conf"].get("denylist"), "impressao_antes": info["impressao"],
             "custom_pif_prop": pif_antes}
    arq = BASE / f"root-integridade-antes-{datetime.datetime.now():%Y%m%d-%H%M}.json"
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2))
    return arq


def aplicar(serial, impressao_nova):
    txt, info = estado(serial)
    print(txt)
    arq = backup(serial, info)
    print(f"\nBackup: {arq}")
    # 1. Zygisk + Enforce DenyList (so liga se estiver desligado)
    if info["conf"].get("zygisk") != "1":
        sh(serial, "magisk --sqlite \"REPLACE INTO settings (key,value) VALUES('zygisk','1')\"")
        print("  Zygisk ligado (precisa reiniciar para valer).")
    if info["conf"].get("denylist") != "1":
        sh(serial, "magisk --denylist enable")
        print("  Enforce DenyList ligado.")
    # 2. DenyList dos alvos que faltam (nunca os PROTEGIDOS)
    add = [a for a in info["faltam"] if a not in PROTEGIDOS]
    for p in add:
        sh(serial, f"magisk --denylist add {p}")
    print(f"  DenyList: +{len(add)} app(s): {' '.join(add) or 'nada a adicionar'}")
    # 3. Impressao digital do PIF (gera pelo proprio modulo se faltar, ou se --impressao-nova)
    tem_imp = bool(info["impressao"])
    if impressao_nova or not tem_imp:
        print("  Gerando impressao digital (Pixel Beta) pelo autopif4.sh do modulo... (ate ~40 s)")
        # PATH do Magisk e preciso: o autopif usa o wget/busybox de /data/adb/magisk (sem ele, sai vazio; medido 03/12)
        cod, out = sh(serial, f"cd {PIF_DIR} && PATH=/data/adb/magisk:$PATH sh autopif4.sh 2>&1 | tail -6", timeout=120)
        print("    " + out.strip().replace("\n", "\n    "))
        _c, agora = sh(serial, f"[ -f {PIF_DIR}/custom.pif.prop ] && echo ok")
        if "ok" not in agora:
            print("  [AVISO] a impressao NAO foi gerada (autopif sem internet ou endpoint mudou). O resto foi aplicado.")
    else:
        print("  Impressao ja existia; mantida (use --impressao-nova para trocar).")
    # 4. Reinicia o GMS e o PIF para reler (NAO e pm clear: nada de dados apagados)
    sh(serial, "killall com.google.android.gms.unstable com.google.android.gms 2>/dev/null; true")
    print("  GMS reiniciado para reler a impressao.")
    print("\nPronto (reversivel). TESTE agora: abra o Santander e o gov.br. Se um app disser 'dispositivo nao seguro',")
    print("reinicie o A12 (voce digita o PIN) e teste de novo. Se persistir, veja a observacao sobre keybox no fim do relatorio.")
    return 0


def desfazer(serial):
    arqs = sorted(BASE.glob("root-integridade-antes-*.json"))
    if not arqs:
        print("Sem backup para desfazer.")
        return 1
    d = json.loads(arqs[-1].read_text())
    print(f"Desfazendo pelo backup {arqs[-1].name} ({d['ts']})")
    atual = denylist_atual(serial)
    adicionados = [p for p in atual if p not in d["denylist"]]
    for p in adicionados:
        sh(serial, f"magisk --denylist rm {p}")
    print(f"  DenyList: -{len(adicionados)} app(s) que eu tinha somado.")
    if d.get("custom_pif_prop"):
        sh(serial, f"cat > {PIF_DIR}/custom.pif.prop << 'FIM'\n{d['custom_pif_prop']}\nFIM")
        print("  Impressao digital voltou ao backup.")
    elif not d.get("impressao_antes"):
        sh(serial, f"rm -f {PIF_DIR}/custom.pif.prop {PIF_DIR}/custom.pif.json")
        print("  Impressao digital removida (nao havia antes).")
    sh(serial, "killall com.google.android.gms.unstable com.google.android.gms 2>/dev/null; true")
    print("  GMS reiniciado.")
    return 0


def limpar(serial, pacotes, sim):
    perigo = [p for p in pacotes if p in PROTEGIDOS or p.startswith("com.android.")]
    if perigo:
        print(f"RECUSADO: {perigo} sao protegidos (gms/vending/sistema). Nunca limpar esses.")
        return 2
    if not sim:
        print("IRREVERSIVEL: `pm clear` apaga os dados e o login desses apps. Repita com --sim para confirmar:")
        print("  " + " ".join(pacotes))
        return 2
    for p in pacotes:
        sh(serial, f"am force-stop {p}", root=False)
        c, _o = sh(serial, f"pm clear {p}", root=False)
        print(f"  pm clear {p}: {'ok' if c == 0 else 'falhou'}")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("acao", nargs="?", default="estado", choices=["estado", "aplicar", "limpar"])
    ap.add_argument("pacotes", nargs="*")
    ap.add_argument("-s", "--serial", default=os.environ.get("ANDROID_SERIAL", "192.168.1.46:5555"))
    ap.add_argument("--impressao-nova", action="store_true")
    ap.add_argument("--desfazer", action="store_true")
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("-h", "--help", action="store_true")
    a = ap.parse_args(argv)
    if a.help:
        print(__doc__)
        return 0
    if not conectado(a.serial):
        print(f"A12 ({a.serial}) nao respondeu ao adb.")
        return 1
    if not tem_root(a.serial):
        print("Sem root no shell (conceda Superusuario ao Shell no Magisk).")
        return 1
    if a.desfazer:
        return desfazer(a.serial)
    if a.acao == "estado":
        print(estado(a.serial)[0])
        return 0
    if a.acao == "aplicar":
        return aplicar(a.serial, a.impressao_nova)
    if a.acao == "limpar":
        return limpar(a.serial, a.pacotes, a.sim)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
