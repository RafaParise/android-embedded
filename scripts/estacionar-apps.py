"""Estacionar apps sem cortar o que importa (pedido do Rafael, 09/12/2026, para o Redmi 9i Sport da esposa).

Ideia: liberar CPU e RAM para o app da frente e deixar as notificações IMPORTANTES chegando melhor do que antes,
porque o sistema não fica sobrecarregado com apps rodando escondidos. Três grupos (uma lista por aparelho em
PERFIS; app que não está instalado é pulado):

  protegidos   notificação sempre: isento do Doze (`cmd deviceidle whitelist +P`) e fundo liberado
               (`appops RUN_ANY_IN_BACKGROUND allow`). Mensagens, banco, governo, autenticador, trabalho.
  estacionados grupo de espera "rare" agora (`am set-standby-bucket P rare`): tarefas e alarmes adiados, o app abre
               normal e as notificações continuam (o próprio Android e o MIUI já levam apps sem uso para lá com o
               tempo; aqui é já). Redes sociais, compras, transporte.
  sem_fundo    sem rodar escondido (`appops RUN_ANY_IN_BACKGROUND ignore` + `RUN_IN_BACKGROUND ignore` + "rare"):
               abre normal quando tocado, mas não acorda sozinho nem fica na RAM. Só apps cujo aviso é propaganda.

Tudo persiste depois de desligar o cabo e o modo de desenvolvedor (appops e a lista do Doze ficam gravados no
sistema; o grupo de espera o sistema reavalia pelo uso). O estado de ANTES vai para um JSON e `--desfazer` o devolve.
Nunca mexe em app do sistema da lista NUNCA (telefone, SMS, relógio, tela inicial, teclado, Google Play/GMS).

Uso:
  ANDROID_SERIAL=X python3 scripts/estacionar-apps.py [--perfil redmi9i]            simulação (mostra o que faria)
  ANDROID_SERIAL=X python3 scripts/estacionar-apps.py --perfil redmi9i --aplicar    aplica e guarda o desfazer
  ANDROID_SERIAL=X python3 scripts/estacionar-apps.py --perfil redmi9i --desfazer   volta ao estado guardado
  ANDROID_SERIAL=X python3 scripts/estacionar-apps.py --perfil redmi9i --estado     mostra grupo e fundo de cada app
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERIAL = os.environ.get("ANDROID_SERIAL", "")

NUNCA = {
    "com.android.phone", "com.android.mms", "com.android.deskclock", "com.miui.home", "com.android.systemui",
    "com.google.android.gms", "com.google.android.gsf", "com.android.vending", "com.google.android.inputmethod.latin",
    "com.android.contacts", "com.android.incallui", "com.android.server.telecom", "android",
}

PERFIS = {
    # Redmi 9i Sport (MIUI 12.5, Android 11) da esposa do Rafael, 09/12/2026. Só pacotes, nenhum dado pessoal.
    "redmi9i": {
        "protegidos": [
            "com.whatsapp", "com.google.android.gm", "com.azure.authenticator", "com.microsoft.teams",
            "br.com.bb.android", "br.com.bradesco.next", "com.bradesco", "com.santander.app", "com.mercadopago.wallet",
            "br.gov.meugovbr", "br.gov.sp.educacao.saladofuturo.professores", "com.primety.sodexomobile",
        ],
        "estacionados": [
            "com.instagram.android", "com.facebook.katana", "com.shopee.br", "com.mercadolibre", "br.com.brainweb.ifood",
            "com.taxis99", "com.comuto", "com.infojobs.phone", "br.com.serasaexperian.consumidor", "br.com.vivo",
            "br.com.mobilebus", "br.com.pmb.abt.piracicabana", "br.com.uvarosa.mobile.new", "br.estacio.estaciomobile",
            "br.com.swa.jacad_mobile", "br.gov.caixa.fgts.trabalhador", "br.gov.dataprev.carteiradigital",
            "br.gov.dataprev.meuinss", "br.gov.economia.receita.rfb", "br.gov.serpro.sougov", "br.gov.sp.policiamilitar.sp190",
            "br.gov.sp.prodesp.souconectado", "br.jus.tse.eleitoral.etitulo", "br.com.vidaas.sp",
            "br.gov.sp.educacao.saladofuturo", "br.gov.sp.educacao.sed.android", "com.microsoft.office.word",
            "com.microsoft.office.excel", "com.microsoft.office.powerpoint", "com.google.android.apps.docs",
            "com.google.android.apps.photos", "com.google.android.apps.bard", "com.anthropic.claude",
            "com.google.android.youtube", "com.google.android.apps.maps", "com.dywx.larkplayer",
        ],
        "sem_fundo": [
            "com.lemon.lvoverseas", "com.meitu.makeup", "io.faceapp", "breastenlarger.bodyeditor.photoeditor",
            "com.studiosol.afinadorlite", "com.zzkko", "com.zhiliaoapp.musically", "br.com.flashapp",
        ],
    },
}


def sh(cmd: str) -> str:
    base = ["adb"] + (["-s", SERIAL] if SERIAL else [])
    r = subprocess.run(base + ["shell", cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return (r.stdout or "").strip()


def instalados() -> set[str]:
    return {l.removeprefix("package:").strip() for l in sh("pm list packages").splitlines() if l.startswith("package:")}


def doze_usuario() -> set[str]:
    return {l.split(",")[1] for l in sh("cmd deviceidle whitelist").splitlines() if l.startswith("user,")}


def appop(pkg: str, op: str) -> str:
    m = re.search(rf"{op}: (\w+)", sh(f"cmd appops get {pkg} {op}"))
    return m.group(1) if m else "default"


def bucket(pkg: str) -> str:
    return sh(f"am get-standby-bucket {pkg}").strip()


NOMES_BUCKET = {"5": "isento", "10": "ativo", "20": "em uso", "30": "frequente", "40": "raro", "45": "restrito", "50": "nunca"}


def plano(perfil: dict, tem: set[str]) -> list[tuple[str, str]]:
    """(grupo, pacote) só dos instalados, sem os da lista NUNCA; um pacote em dois grupos = erro de lista."""
    vistos: dict[str, str] = {}
    out = []
    for grupo in ("protegidos", "estacionados", "sem_fundo"):
        for p in perfil[grupo]:
            if p in vistos:
                raise SystemExit(f"lista com {p} em {vistos[p]} e {grupo}")
            vistos[p] = grupo
            if p in tem and p not in NUNCA:
                out.append((grupo, p))
    return out


def arquivo_desfazer(nome: str) -> Path:
    return RAIZ / "diagnostico" / f"estacionar-{nome}-desfazer.json"


def aplicar(nome: str, itens: list[tuple[str, str]]) -> None:
    doze = doze_usuario()
    antes = {p: {"bucket": bucket(p), "fundo": appop(p, "RUN_ANY_IN_BACKGROUND"), "fundo2": appop(p, "RUN_IN_BACKGROUND"),
                 "doze": p in doze} for _, p in itens}
    f = arquivo_desfazer(nome)
    if not f.exists():  # o 1º estado é o que vale para desfazer (aplicar de novo não o sobrescreve)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"quando": dt.datetime.now().isoformat(timespec="seconds"), "antes": antes}, indent=1), encoding="utf-8")
    for grupo, p in itens:
        if grupo == "protegidos":
            sh(f"cmd deviceidle whitelist +{p}")
            sh(f"cmd appops set {p} RUN_ANY_IN_BACKGROUND allow")
            sh(f"cmd appops set {p} RUN_IN_BACKGROUND allow")
        elif grupo == "estacionados":
            sh(f"am set-standby-bucket {p} rare")
        else:
            sh(f"cmd appops set {p} RUN_ANY_IN_BACKGROUND ignore")
            sh(f"cmd appops set {p} RUN_IN_BACKGROUND ignore")
            sh(f"am set-standby-bucket {p} rare")
            sh(f"am kill {p}")  # só processo em cache (não mata o que está na frente)
    print(f"aplicado em {len(itens)} apps; desfazer guardado em {f}")


def desfazer(nome: str) -> None:
    f = arquivo_desfazer(nome)
    if not f.exists():
        raise SystemExit(f"sem {f}: nada a desfazer")
    antes = json.loads(f.read_text(encoding="utf-8"))["antes"]
    for p, a in antes.items():
        sh(f"cmd appops set {p} RUN_ANY_IN_BACKGROUND {a['fundo']}")
        sh(f"cmd appops set {p} RUN_IN_BACKGROUND {a['fundo2']}")
        if a["doze"]:
            sh(f"cmd deviceidle whitelist +{p}")
        else:
            sh(f"cmd deviceidle whitelist -{p}")
        b = {"10": "active", "20": "working_set", "30": "frequent", "40": "rare", "45": "restricted"}.get(a["bucket"])
        if b:
            sh(f"am set-standby-bucket {p} {b}")
    f.rename(f.with_suffix(".desfeito.json"))
    print(f"desfeito em {len(antes)} apps (o arquivo virou {f.with_suffix('.desfeito.json').name})")


def main() -> int:
    a = sys.argv[1:]
    nome = a[a.index("--perfil") + 1] if "--perfil" in a else "redmi9i"
    if nome not in PERFIS:
        raise SystemExit(f"perfil desconhecido: {nome} (há: {', '.join(PERFIS)})")
    if "--desfazer" in a:
        desfazer(nome)
        return 0
    itens = plano(PERFIS[nome], instalados())
    if "--aplicar" in a:
        aplicar(nome, itens)
        return 0
    doze = doze_usuario()
    for grupo, p in itens:
        if "--estado" in a:
            print(f"{grupo:12} {p:48} grupo={NOMES_BUCKET.get(bucket(p), '?'):9} fundo={appop(p, 'RUN_ANY_IN_BACKGROUND'):7} doze_isento={'sim' if p in doze else 'nao'}")
        else:
            print(f"{grupo:12} {p}")
    if "--estado" not in a:
        print(f"SIMULAÇÃO: {len(itens)} apps. Para aplicar: --aplicar (o estado de antes fica guardado para --desfazer).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
