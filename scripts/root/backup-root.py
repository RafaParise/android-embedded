#!/usr/bin/env python3
"""Backup e restauracao COM ROOT do Galaxy A12 (etapa 2 do memoria/ROOT-PLANO.md). Roda no PC, fala com o celular por
`adb -s SERIAL shell su -c ...`. Complementa o scripts/copia-a12.py (que segue valendo sem root).

  python3 scripts/root/backup-root.py apps                      mostra o que copiaria (SIMULACAO, nao grava nada)
  python3 scripts/root/backup-root.py apps --aplicar [--so PKG,PKG]
      tar.gz por pacote de /data/data/PKG e /data/user_de/0/PKG (sem cache, code_cache e lib), com dono, modo e
      contexto SELinux anotados no manifesto, mais os APKs; banco/governo/WhatsApp marcados "restaurar por conta e risco"
  python3 scripts/root/backup-root.py particoes [--aplicar]
      dd de LEITURA de cada particao de /dev/block/by-name (menos userdata, super, cache e o disco inteiro), com sha256
      conferido no celular e no PC. O script NUNCA escreve em particao.
  python3 scripts/root/backup-root.py conferir [--pasta P]       recalcula o sha256 de tudo que foi copiado (so o PC)
  python3 scripts/root/backup-root.py restaurar-apps [--pasta P] [--so PKG,...] [--incluir-risco] [--aplicar]
      instala o APK se faltar, para o app, guarda o estado ATUAL dele (desfazer), limpa (pm clear), extrai,
      corrige o dono pelo UID novo e roda restorecon

Destino: ~/Backups/A12-root/<AAAA-MM-DD>/ (fora do git e do Drive; tem dados de apps e IMEI nas particoes efs/nvdata;
pasta com modo 700). Variavel A12_ROOT troca a raiz. Sem `su` no celular: "precisa de root (etapa 2)", codigo 3.
Conexao: --serial (padrao: ANDROID_SERIAL; sem ele, o unico aparelho do `adb devices`).

DESFAZER:
  - apps/particoes/conferir: so leem o celular; desfazer = apagar a pasta do backup no PC.
  - restaurar-apps: antes de tocar cada app o script grava o estado dele em <pasta>/desfazer-<hora>/ (um backup completo,
    com manifesto). Para voltar:  backup-root.py restaurar-apps --aplicar --incluir-risco --pasta <pasta>/desfazer-<hora>
  - particoes: este script nao grava particao; voltar uma particao e trabalho do firmware original (Odin/samloader),
    nunca daqui.
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]

RAIZ_BACKUP = pathlib.Path(os.environ.get("A12_ROOT", str(pathlib.Path.home() / "Backups" / "A12-root")))
COPIA_A12 = pathlib.Path(os.environ.get("A12_COPIA", str(pathlib.Path.home() / "Backups" / "A12-copia")))
SEM_ROOT = 3
BATERIA_MINIMA = 3          # regra do Rafael (29/10): o trabalho so para com 3%
FOLGA_MINIMA = 4 * 1024**3  # 4 GB livres no PC antes de copiar
BLOCO = 1024 * 1024

# Pacote e particao entram em linha de comando do celular: so nomes simples (nada de espaco, aspas, barra ou ';').
PACOTE_OK = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
PARTICAO_OK = re.compile(r"^[A-Za-z0-9_]+$")

# Nunca copiadas: dados do usuario (o userdata se copia pelos apps), o super (sistema, vem do firmware), o cache e o
# disco inteiro/areas de boot do eMMC (duplicariam tudo).
PARTICOES_FORA = {"userdata", "super", "cache"}
PARTICOES_FORA_RX = re.compile(r"^mmcblk\d+(boot\d+|rpmb)?$")
# As que importam de verdade (efs/sec_efs/nvdata/nvram = IMEI e radio; boot/vbmeta/recovery/dtbo = boot). Faltar uma = aviso.
PARTICOES_ESSENCIAIS = ("boot", "vbmeta", "recovery", "dtbo", "efs", "sec_efs", "nvram", "nvdata", "persistent")

# Apps que se amarram ao aparelho/conta e costumam recusar dados restaurados (ou detectam root): banco, governo,
# WhatsApp, autenticador, carteira. So nomes de pacote publicos.
RISCO_RX = re.compile(r"^(br\.gov\.|com\.whatsapp|com\.santander|br\.com\.bradesco|br\.com\.itau|com\.nu\.|br\.com\.bb\.|"
                      r"com\.azure\.authenticator|com\.google\.android\.apps\.walletnfcrel|com\.samsung\.android\.spay)")
AVISO_RISCO = "restaurar por conta e risco (banco/governo/WhatsApp: prefira o login de novo ou o backup do proprio app)"
# Nao forcar parada durante a COPIA: derrubaria a propria conexao (Tailscale) ou o Termux em uso.
NAO_PARAR = {"com.tailscale.ipn", "com.termux"}
# Dentro de /data/data/PKG: fora do backup (cache se refaz; lib e link para /data/app, que muda a cada instalacao).
SUBPASTAS_FORA = ("cache", "code_cache", "lib", "no_backup/com.google.android.gms.appid-no-backup")


class SemRoot(Exception):
    pass


# --- adb ---------------------------------------------------------------------------------------------------------------
SERIAL = {"valor": os.environ.get("ANDROID_SERIAL") or None}


def _adb_base():
    return ["adb"] + (["-s", SERIAL["valor"]] if SERIAL["valor"] else [])


def adb(*a, timeout=600, entrada=None):
    r = subprocess.run(_adb_base() + list(a), capture_output=True, timeout=timeout, input=entrada)
    return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), r.stderr.decode("utf-8", "replace")


def sh(cmd, timeout=600):
    """Comando SEM root (adb shell)."""
    return adb("shell", cmd, timeout=timeout)[1]


def comando_su(cmd):
    """Texto que o adb manda ao shell do celular: su -c '<cmd>'."""
    return "su -c " + shlex.quote(cmd)


def su(cmd, timeout=600):
    """Comando COMO ROOT; devolve (codigo, saida)."""
    cod, out, _ = adb("shell", comando_su(cmd), timeout=timeout)
    return cod, out


def tem_root():
    try:
        cod, out = su("id -u", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return cod == 0 and out.strip().splitlines()[-1:] == ["0"]


def exige_root():
    if not tem_root():
        raise SemRoot()


def fluxo_root_para_arquivo(cmd, destino, timeout=3600):
    """Roda `cmd` como root e grava a saida BINARIA (adb exec-out) em `destino`, devolvendo (sha256, bytes)."""
    h, total = hashlib.sha256(), 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    with open(parcial, "wb") as f:
        p = subprocess.Popen(_adb_base() + ["exec-out", comando_su(cmd)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for bloco in iter(lambda: p.stdout.read(BLOCO), b""):
            f.write(bloco)
            h.update(bloco)
            total += len(bloco)
        p.wait(timeout=timeout)
        if p.returncode != 0:
            raise RuntimeError("falhou no celular (%s): %s" % (p.returncode, p.stderr.read().decode("utf-8", "replace")[-200:]))
    parcial.replace(destino)
    return h.hexdigest(), total


def sha256_arquivo(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(BLOCO), b""):
            h.update(bloco)
    return h.hexdigest()


# --- regras puras (testadas) --------------------------------------------------------------------------------------------
def valida_pacote(p):
    if not PACOTE_OK.match(p or ""):
        raise ValueError("nome de pacote recusado: %r" % p)
    return p


def valida_particao(n):
    if not PARTICAO_OK.match(n or ""):
        raise ValueError("nome de particao recusado: %r" % n)
    return n


def em_risco(pacote):
    return bool(RISCO_RX.match(pacote))


def particoes_a_copiar(nomes):
    """Da lista de /dev/block/by-name, o que entra no backup (ordenado) e o que fica fora."""
    entra, fora = [], []
    for n in sorted(set(nomes)):
        if not PARTICAO_OK.match(n) or n in PARTICOES_FORA or PARTICOES_FORA_RX.match(n):
            fora.append(n)
        else:
            entra.append(n)
    return entra, fora


def comando_leitura_particao(nome):
    """dd SO DE LEITURA (if=, nunca of=). A saida vai ao PC pelo exec-out."""
    valida_particao(nome)
    cmd = "dd if=/dev/block/by-name/%s bs=1048576 2>/dev/null" % nome
    assert " of=" not in cmd and "of=" not in cmd.replace("if=", "")
    return cmd


def pastas_do_app(pacote):
    valida_pacote(pacote)
    return ["/data/data/" + pacote, "/data/user_de/0/" + pacote]


def comando_tar_app(pacote, existentes):
    """tar.gz para a saida padrao, com caminhos relativos a / e as subpastas de SUBPASTAS_FORA fora."""
    valida_pacote(pacote)
    rel = [p.lstrip("/") for p in existentes]
    if not rel:
        raise ValueError("nenhuma pasta de dados para " + pacote)
    fora = " ".join("--exclude=%s" % shlex.quote("%s/%s" % (r, s)) for r in rel for s in SUBPASTAS_FORA)
    return "tar -czf - -C / %s %s" % (fora, " ".join(shlex.quote(r) for r in rel))


def gid_cache(uid):
    """Grupo do cache do app no Android (AID_CACHE_GID_START 20000 + appId - 10000)."""
    app_id = uid % 100000
    return 20000 + (app_id - 10000) if app_id >= 10000 else uid


def comandos_restaurar_app(pacote, uid, arquivo_no_celular):
    """Sequencia COMO ROOT que devolve os dados: extrai, corrige dono pelo UID novo e o contexto SELinux.
    `lib` nunca e tocado (link do sistema) e o chown usa -h (nao segue links)."""
    valida_pacote(pacote)
    if not isinstance(uid, int) or uid < 10000:
        raise ValueError("UID de app invalido: %r" % uid)
    cg = gid_cache(uid)
    cmds = ["tar -xzf %s -C /" % shlex.quote(arquivo_no_celular)]
    for d in pastas_do_app(pacote):
        cmds.append("[ -d {d} ] && find {d} -path {d}/lib -prune -o -exec chown -h {u}:{u} {{}} +".format(d=d, u=uid))
        cmds.append("for c in {d}/cache {d}/code_cache; do [ -d $c ] && chown -R {u}:{g} $c; done".format(d=d, u=uid, g=cg))
        cmds.append("[ -d {d} ] && restorecon -RF {d}".format(d=d))
    cmds.append("rm -f %s" % shlex.quote(arquivo_no_celular))
    return cmds


def le_meta_stat(texto):
    """Linhas 'caminho|uid|gid|modo|contexto' (do stat/ls -Zd) viram dicionario por caminho."""
    meta = {}
    for linha in texto.splitlines():
        partes = linha.strip().split("|")
        if len(partes) == 5 and partes[0].startswith("/data/"):
            meta[partes[0]] = {"uid": int(partes[1]), "gid": int(partes[2]), "modo": partes[3], "selinux": partes[4]}
    return meta


def filtra_pacotes(todos, so):
    if not so:
        return sorted(todos)
    pedidos = [valida_pacote(p.strip()) for p in so.split(",") if p.strip()]
    faltam = [p for p in pedidos if p not in todos]
    if faltam:
        print("  aviso: fora da lista (nao instalados ou nao estao no backup): " + ", ".join(faltam))
    return [p for p in pedidos if p in todos]


def pasta_do_dia(raiz=None, hoje=None):
    return (raiz or RAIZ_BACKUP) / (hoje or datetime.date.today()).isoformat()


def ultima_pasta(raiz=None):
    raiz = raiz or RAIZ_BACKUP
    datas = sorted(p for p in raiz.glob("????-??-??") if (p / "manifesto.json").exists()) if raiz.exists() else []
    return datas[-1] if datas else None


def le_manifesto(pasta):
    p = pasta / "manifesto.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"apps": {}, "particoes": {}}


def grava_manifesto(pasta, man):
    tmp = pasta / "manifesto.json.tmp"
    tmp.write_bytes(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8") + b"\n")
    tmp.replace(pasta / "manifesto.json")


def prepara_pasta(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(pasta, 0o700)
        os.chmod(pasta.parent, 0o700)
    except OSError:
        pass


def confere_pasta(pasta):
    """Recalcula o sha256 de cada arquivo do manifesto. Devolve (ok, divergentes, faltando)."""
    man = le_manifesto(pasta)
    ok, ruins, faltam = [], [], []
    itens = [(v["arquivo"], v["sha256"]) for v in man.get("particoes", {}).values()]
    for v in man.get("apps", {}).values():
        if v.get("arquivo"):
            itens.append((v["arquivo"], v["sha256"]))
        itens += [(a["arquivo"], a["sha256"]) for a in v.get("apks", [])]
    for rel, sha in itens:
        p = pasta / rel
        if not p.exists():
            faltam.append(rel)
        elif sha256_arquivo(p) != sha:
            ruins.append(rel)
        else:
            ok.append(rel)
    return ok, ruins, faltam


def tar_valido(p):
    """Le o tar.gz inteiro ate o fim (o gzip confere CRC e tamanho no rodape) e devolve quantos itens tem."""
    with gzip.open(p, "rb") as g:
        while g.read(BLOCO):
            pass
    with tarfile.open(p, "r:gz") as t:
        n = 0
        for _ in t:
            n += 1
    return n


# --- aparelho -----------------------------------------------------------------------------------------------------------
def bateria():
    m = re.search(r"level:\s*(\d+)", sh("dumpsys battery", timeout=30))
    return int(m.group(1)) if m else -1


def checa_antes_de_gravar(pasta):
    nivel = bateria()
    if 0 <= nivel < BATERIA_MINIMA:
        sys.exit("ABORTADO: bateria em %d%% (minimo %d%%)." % (nivel, BATERIA_MINIMA))
    livre = shutil.disk_usage(pasta if pasta.exists() else pasta.parent if pasta.parent.exists() else pathlib.Path.home()).free
    if livre < FOLGA_MINIMA:
        sys.exit("ABORTADO: so %.1f GB livres no PC (minimo %.0f GB)." % (livre / 1024**3, FOLGA_MINIMA / 1024**3))


def pacotes_terceiros():
    return sorted(l.split(":", 1)[1].strip() for l in sh("pm list packages -3").splitlines()
                  if l.startswith("package:") and PACOTE_OK.match(l.split(":", 1)[1].strip()))


def meta_do_app(pacote):
    pastas = " ".join(pastas_do_app(pacote))
    _, out = su("for d in %s; do [ -d $d ] && echo \"$d|$(stat -c '%%u|%%g|%%a' $d)|$(ls -Zd $d | cut -d' ' -f1)\"; done" % pastas)
    meta = le_meta_stat(out)
    _, vers = su("dumpsys package %s | grep -m1 -o 'versionCode=[0-9]*'" % pacote)
    return meta, vers.strip().replace("versionCode=", "")


def copia_apks(pacote, pasta):
    _, out = su("pm path %s" % pacote)
    apks = []
    for linha in out.splitlines():
        cam = linha.replace("package:", "").strip()
        if not cam.endswith(".apk") or "'" in cam:
            continue
        rel = "apps/%s/apk/%s" % (pacote, pathlib.PurePosixPath(cam).name)
        sha, tam = fluxo_root_para_arquivo("cat %s" % shlex.quote(cam), pasta / rel)
        if sha256_arquivo(pasta / rel) != sha:
            raise RuntimeError("APK gravado diferente do recebido: " + rel)
        apks.append({"arquivo": rel, "sha256": sha, "bytes": tam})
    return apks


def backup_app(pacote, pasta, parar=True):
    meta, versao = meta_do_app(pacote)
    if not meta:
        return {"pulado": "sem pasta de dados"}
    if parar and pacote not in NAO_PARAR:
        su("am force-stop %s" % pacote, timeout=30)
    rel = "apps/%s/dados.tar.gz" % pacote
    sha, tam = fluxo_root_para_arquivo(comando_tar_app(pacote, sorted(meta)), pasta / rel)
    if sha256_arquivo(pasta / rel) != sha:
        raise RuntimeError("tar gravado diferente do recebido: " + rel)
    itens = tar_valido(pasta / rel)
    reg = {"arquivo": rel, "sha256": sha, "bytes": tam, "itens": itens, "versao": versao, "pastas": meta,
           "apks": copia_apks(pacote, pasta), "risco": em_risco(pacote), "copiado_em": datetime.datetime.now().isoformat(timespec="seconds"),
           "selinux_nota": "o tar nao leva o contexto SELinux; a restauracao roda restorecon -RF"}
    if reg["risco"]:
        reg["aviso"] = AVISO_RISCO
    return reg


def cmd_apps(a):
    exige_root()
    todos = pacotes_terceiros()
    lista = filtra_pacotes(todos, a.so)
    pasta = a.pasta or pasta_do_dia()
    print("Backup de dados de apps (root): %d pacote(s) -> %s" % (len(lista), pasta))
    for p in lista:
        print("  %-50s %s" % (p, "RISCO: " + AVISO_RISCO if em_risco(p) else ""))
    if not a.aplicar:
        print("SIMULACAO: nada foi gravado. Para copiar: acrescente --aplicar.")
        return 0
    prepara_pasta(pasta)
    checa_antes_de_gravar(pasta)
    man, falhas = le_manifesto(pasta), []
    for p in lista:
        try:
            man["apps"][p] = backup_app(p, pasta)
            grava_manifesto(pasta, man)
            r = man["apps"][p]
            print("  ok   %s (%s)" % (p, r.get("pulado") or "%d itens, %.1f MB" % (r["itens"], r["bytes"] / 1e6)))
        except Exception as e:  # um app ruim nao para os outros
            falhas.append(p)
            print("  FALHA %s: %s" % (p, str(e)[:160]))
    print("Pronto: %d ok, %d falha(s). Conferir: backup-root.py conferir --pasta %s" % (len(lista) - len(falhas), len(falhas), pasta))
    return 1 if falhas else 0


def cmd_particoes(a):
    exige_root()
    _, out = su("ls /dev/block/by-name")
    entra, fora = particoes_a_copiar(out.split())
    faltam = [p for p in PARTICOES_ESSENCIAIS if p not in entra]
    pasta = a.pasta or pasta_do_dia()
    print("Particoes (dd de LEITURA): %d -> %s/particoes" % (len(entra), pasta))
    print("  entram: " + " ".join(entra))
    print("  ficam fora: " + " ".join(fora))
    if faltam:
        print("  aviso: essenciais que nao existem neste aparelho: " + " ".join(faltam))
    if not a.aplicar:
        print("SIMULACAO: nada foi lido nem gravado. Para copiar: acrescente --aplicar.")
        return 0
    prepara_pasta(pasta)
    checa_antes_de_gravar(pasta)
    man, falhas = le_manifesto(pasta), []
    for n in entra:
        try:
            _, s = su("sha256sum /dev/block/by-name/%s" % valida_particao(n), timeout=1800)
            sha_cel = (s.split() or [""])[0]
            rel = "particoes/%s.img" % n
            sha, tam = fluxo_root_para_arquivo(comando_leitura_particao(n), pasta / rel)
            sha_pc = sha256_arquivo(pasta / rel)
            if not (sha == sha_cel == sha_pc):
                raise RuntimeError("sha256 nao bate (celular %s, recebido %s, gravado %s)" % (sha_cel[:12], sha[:12], sha_pc[:12]))
            man["particoes"][n] = {"arquivo": rel, "sha256": sha, "bytes": tam}
            grava_manifesto(pasta, man)
            print("  ok   %-16s %10.1f MB  sha256 %s..." % (n, tam / 1e6, sha[:12]))
        except Exception as e:
            falhas.append(n)
            print("  FALHA %s: %s" % (n, str(e)[:160]))
    return 1 if falhas else 0


def cmd_conferir(a):
    pasta = a.pasta or ultima_pasta()
    if not pasta or not (pasta / "manifesto.json").exists():
        print("Nenhum backup com manifesto em %s." % (a.pasta or RAIZ_BACKUP))
        return 1
    ok, ruins, faltam = confere_pasta(pasta)
    print("Conferencia de %s: %d ok, %d divergente(s), %d faltando." % (pasta, len(ok), len(ruins), len(faltam)))
    for r in ruins:
        print("  DIVERGENTE " + r)
    for r in faltam:
        print("  FALTANDO   " + r)
    return 0 if not ruins and not faltam else 1


def apks_para(pacote, pasta, registro):
    proprios = [pasta / x["arquivo"] for x in registro.get("apks", []) if (pasta / x["arquivo"]).exists()]
    if proprios:
        return proprios
    return sorted((COPIA_A12 / "apks" / pacote).glob("*.apk"))


def uid_atual(pacote):
    _, out = su("stat -c %%u /data/data/%s" % valida_pacote(pacote))
    return int(out.strip()) if out.strip().isdigit() else None


def restaura_app(pacote, pasta, registro, desfazer):
    if not sh("pm path %s" % pacote).strip():
        apks = apks_para(pacote, pasta, registro)
        if not apks:
            raise RuntimeError("app nao instalado e sem APK no backup nem em " + str(COPIA_A12))
        cod, out, err = adb("install-multiple", "-r", *[str(x) for x in apks], timeout=900)
        if cod != 0:
            raise RuntimeError("instalacao falhou: " + (out + err).strip()[-160:])
    su("am force-stop %s" % pacote, timeout=30)
    prepara_pasta(desfazer)
    antes = le_manifesto(desfazer)
    antes["apps"][pacote] = backup_app(pacote, desfazer, parar=False)   # estado atual, para voltar
    grava_manifesto(desfazer, antes)
    uid = uid_atual(pacote)
    if uid is None:
        raise RuntimeError("nao achei o UID novo de " + pacote)
    remoto = "/data/local/tmp/restaura-%s.tar.gz" % pacote
    cod, _, err = adb("push", str(pasta / registro["arquivo"]), remoto, timeout=1800)
    if cod != 0:
        raise RuntimeError("envio do tar falhou: " + err.strip()[-160:])
    cod, out = su("pm clear %s" % pacote, timeout=120)
    if cod != 0 or "Success" not in out:
        su("rm -f %s" % shlex.quote(remoto), timeout=60)
        raise RuntimeError("pm clear falhou (nada extraido): " + out.strip()[-160:])
    for i, c in enumerate(comandos_restaurar_app(pacote, uid, remoto)):
        cod, out = su(c, timeout=900)
        if i == 0 and cod != 0:   # o tar -x: falhou = o app ficou limpo; o estado de antes esta em desfazer
            su("rm -f %s" % shlex.quote(remoto), timeout=60)
            raise RuntimeError("extracao falhou (app ficou LIMPO; desfazer em %s): %s" % (desfazer, out.strip()[-120:]))
    return uid


def cmd_restaurar(a):
    exige_root()
    pasta = a.pasta or ultima_pasta()
    if not pasta or not (pasta / "manifesto.json").exists():
        print("Nenhum backup com manifesto em %s." % (a.pasta or RAIZ_BACKUP))
        return 1
    man = le_manifesto(pasta)
    candidatos = {p: r for p, r in man["apps"].items() if r.get("arquivo")}
    lista = filtra_pacotes(candidatos, a.so)
    pulados = [p for p in lista if em_risco(p) and not a.incluir_risco]
    lista = [p for p in lista if p not in pulados]
    print("Restaurar dados de %d app(s) de %s" % (len(lista), pasta))
    for p in lista:
        print("  %-50s %s" % (p, "RISCO: " + AVISO_RISCO if em_risco(p) else ""))
    if pulados:
        print("  fora (banco/governo/WhatsApp; use --incluir-risco por sua conta): " + ", ".join(pulados))
    if not a.aplicar:
        print("SIMULACAO: nada mudou no celular. Para restaurar: acrescente --aplicar.")
        return 0
    checa_antes_de_gravar(pasta)
    desfazer = pasta / ("desfazer-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    falhas = []
    for p in lista:
        reg = candidatos[p]
        if sha256_arquivo(pasta / reg["arquivo"]) != reg["sha256"]:
            falhas.append(p)
            print("  FALHA %s: o tar no PC nao bate com o manifesto (nao restaurado)" % p)
            continue
        try:
            uid = restaura_app(p, pasta, reg, desfazer)
            print("  ok   %s (UID %d)" % (p, uid))
        except Exception as e:
            falhas.append(p)
            print("  FALHA %s: %s" % (p, str(e)[:160]))
    print("Desfazer: backup-root.py restaurar-apps --aplicar --incluir-risco --pasta %s" % desfazer)
    return 1 if falhas else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Backup e restauracao com root do A12 (veja o topo do arquivo).")
    ap.add_argument("comando", choices=("apps", "particoes", "conferir", "restaurar-apps"))
    ap.add_argument("--aplicar", action="store_true", help="executa de verdade (sem ele: simulacao)")
    ap.add_argument("--so", help="lista de pacotes separada por virgula")
    ap.add_argument("--pasta", type=pathlib.Path, help="pasta do backup (padrao: a de hoje; conferir/restaurar: a mais nova)")
    ap.add_argument("--incluir-risco", action="store_true", help="restaurar tambem banco/governo/WhatsApp")
    ap.add_argument("--serial", help="serial do adb (ex.: 10.0.10.50:5555)")
    a = ap.parse_args(argv)
    if a.serial:
        SERIAL["valor"] = a.serial
    try:
        return {"apps": cmd_apps, "particoes": cmd_particoes, "conferir": cmd_conferir, "restaurar-apps": cmd_restaurar}[a.comando](a)
    except SemRoot:
        print("precisa de root (etapa 2): o celular nao respondeu ao su. Nada foi feito.")
        return SEM_ROOT


if __name__ == "__main__":
    sys.exit(main())
