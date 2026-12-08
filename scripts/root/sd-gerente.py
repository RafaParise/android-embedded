#!/usr/bin/env python3
"""sd-gerente.py - instala e comanda o Gerente do cartao (modulo Magisk a12-sd) no A12. Desenho: memoria/SD-GERENTE.md

  python3 scripts/root/sd-gerente.py estado      modo, cartao, uso e o ultimo ciclo (so le)
  python3 scripts/root/sd-gerente.py simular     o que seria levado agora (so le e anota a lista)
  python3 scripts/root/sd-gerente.py registro    fim do log e contagem do diario (so le)
  python3 scripts/root/sd-gerente.py instalar    poe/atualiza o modulo em modo SIMULAR (nada sai da interna) e liga o laco
  python3 scripts/root/sd-gerente.py ligar       sai da simulacao: so se CADA arquivo da lista estiver no backup do PC
                                                 (~/Backups/A12-copia, copia-a12.py) com o MESMO md5 (regra do projeto)
  python3 scripts/root/sd-gerente.py desligar    volta a simular (nada mais e levado)
  python3 scripts/root/sd-gerente.py desfazer [--desde AAAA-MM-DD]   traz de volta pelo diario, conferindo md5

instalar, ligar e desfazer: so com o celular carregando (trava de bateria do projeto). Desfazer o modulo inteiro:
Magisk > Modulos > a12-sd > remover; os arquivos que ja estao no cartao continuam la, comuns.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

AQUI = pathlib.Path(__file__).resolve().parent
MODULO_LOCAL = AQUI / "modulo-sd"
MOD = "/data/adb/modules/a12-sd"
DADOS = "/data/adb/a12-sd"
INTERNA = "/storage/emulated/0"
BACKUP = pathlib.Path(os.environ.get("A12_COPIA", str(pathlib.Path.home() / "Backups" / "A12-copia")))


def roda(*c, limite=300):
    r = subprocess.run([str(x) for x in c], capture_output=True, text=True, timeout=limite)
    return r.returncode, (r.stdout + r.stderr).strip()


def su(cmd, limite=600):
    assert "'" not in cmd, "comando para o su nao pode ter aspas simples"
    return roda("adb", "shell", f"su -c '{cmd}'", limite=limite)[1]


def bateria_ok(texto):
    """(pode, frase) pela saida do dumpsys battery: 3% ou mais E carregando ou cheia no cabo (trava do projeto)."""
    n = re.search(r"level:\s*(\d+)", texto)
    s = re.search(r"status:\s*(\d+)", texto)
    if not (n and s):
        return False, "nao li a bateria"
    nivel, status = int(n.group(1)), int(s.group(1))
    pode = nivel >= 3 and status in (2, 5)
    if not pode and sem_carga_autorizada(nivel):
        return True, f"bateria {nivel}% sem carga, AUTORIZADO pelo Rafael hoje (A12_SEM_CARGA)"
    return pode, f"bateria {nivel}% {'carregando' if pode else 'SEM carregar'}"


def sem_carga_autorizada(nivel, hoje=None):
    """Autorizacao do Rafael do dia (A12_SEM_CARGA=AAAA-MM-DD), so com 50% ou mais. So vale para os comandos do PC;
    o ciclo automatico no celular continua exigindo carga (sd-gerente.sh pode_rodar)."""
    import datetime
    dia = os.environ.get("A12_SEM_CARGA", "")
    return bool(dia) and dia == (hoje or datetime.date.today().isoformat()) and nivel >= 50


def lista_da_simulacao(texto):
    """caminhos de origem das linhas 'levaria: ORIGEM -> DESTINO (...)'."""
    return [m.group(1) for m in re.finditer(r"^levaria: (.+?) -> ", texto, re.M)]


def conferir_backup(origens, manifesto, md5_celular, pasta=None):
    """-> lista de (origem, motivo) SEM copia conferida no PC. Vazia = pode ligar.
    manifesto = arquivos.json do copia-a12.py: {relativo: {"pc": relativo_no_PC, "md5": ...}} (ou {relativo: md5});
    alem do md5 anotado, recalcula o md5 do arquivo que esta de fato no PC (o backup tem de existir e estar inteiro)."""
    import hashlib
    pasta = pathlib.Path(pasta or BACKUP)
    faltam = []
    for o in origens:
        rel = o[len(INTERNA) + 1:] if o.startswith(INTERNA + "/") else None
        if rel is None:
            faltam.append((o, "fora da memoria interna"))
            continue
        if rel not in manifesto:
            faltam.append((o, "nao esta no backup do PC"))
            continue
        v = manifesto[rel]
        anotado, no_pc = (v.get("md5"), v.get("pc") or rel) if isinstance(v, dict) else (v, rel)
        if md5_celular.get(o) != anotado:
            faltam.append((o, "md5 do backup diferente do celular"))
            continue
        arq = pasta / "arquivos" / no_pc
        if not arq.is_file():
            faltam.append((o, "arquivo do backup nao existe no PC"))
            continue
        h = hashlib.md5()
        with open(arq, "rb") as f:
            for bloco in iter(lambda: f.read(4 << 20), b""):
                h.update(bloco)
        if h.hexdigest() != anotado:
            faltam.append((o, "copia no PC diferente (ou corrompida)"))
    return faltam


def md5_no_celular(origens):
    """{caminho: md5} lido no celular (como root), em lotes."""
    r = {}
    for i in range(0, len(origens), 40):
        lote = origens[i:i + 40]
        args = " ".join('"' + o.replace('"', '\\"') + '"' for o in lote)
        for linha in su(f"md5sum {args}", limite=1800).splitlines():
            m = re.match(r"^\\?([0-9a-f]{32})\s+(.+)$", linha)
            if m:
                r[m.group(2)] = m.group(1)
    return r


def exige_bateria():
    pode, frase = bateria_ok(roda("adb", "shell", "dumpsys battery")[1])
    print(frase)
    if not pode:
        sys.exit("PARADO: o celular precisa estar carregando (trava de bateria do projeto). Nada foi mudado.")


def instalado():
    return "sim" in su(f"[ -f {MOD}/sd-gerente.sh ] && echo sim")


def motor(acao, limite=900):
    if not instalado():
        sys.exit("o modulo a12-sd nao esta instalado: python3 scripts/root/sd-gerente.py instalar")
    return su(f"sh {MOD}/sd-gerente.sh {acao}", limite=limite)


def instalar():
    exige_bateria()
    if "sim" in su(f"[ -d {DADOS}/trava ] && echo sim"):
        sys.exit("um ciclo esta levando arquivos agora (trava); reinstale depois que terminar (veja: estado). Nada foi mudado.")
    tmp = "/data/local/tmp/a12-sd"
    roda("adb", "shell", f"mkdir -p {tmp}")
    for f in ("module.prop", "service.sh", "sd-gerente.sh"):
        cod, s = roda("adb", "push", MODULO_LOCAL / f, f"{tmp}/{f}")
        if cod:
            sys.exit(f"nao enviei {f}: {s}")
    print(su(f"mkdir -p {MOD} {DADOS} && cp {tmp}/module.prop {tmp}/service.sh {tmp}/sd-gerente.sh {MOD}/ && "
             f"chmod 755 {MOD}/service.sh {MOD}/sd-gerente.sh && chmod 700 {DADOS} && "
             f"[ -f {DADOS}/modo ] || echo simular > {DADOS}/modo; rm -r {tmp}; "
             # laco velho: o mksh nao morre com TERM esperando o sleep; mata o sleep (filho) e depois o laco (KILL se preciso)
             f"p=$(cat {DADOS}/laco.pid 2>/dev/null); if [ -n \"$p\" ] && grep -q sd-gerente /proc/$p/cmdline 2>/dev/null; then "
             f"pkill -P $p; kill $p; sleep 1; [ -d /proc/$p ] && kill -9 $p; fi; "
             f"setsid sh {MOD}/service.sh </dev/null >/dev/null 2>&1 & echo instalado, modo: $(cat {DADOS}/modo)"))
    print("o laco espera 10 min depois do boot e roda de hora em hora; em modo simular so anota (veja: simular / estado)")


def ligar():
    exige_bateria()
    print(motor("simular"))
    origens = lista_da_simulacao(su(f"cat {DADOS}/simulacao"))
    if not origens:
        print("nada a levar agora; ligando assim mesmo (os proximos ciclos conferem a carga e a tela)")
    else:
        arq = BACKUP / "arquivos.json"
        if not arq.exists():
            sys.exit(f"sem backup do PC em {arq}: rode antes python3 scripts/copia-a12.py copiar --aplicar")
        manifesto = json.loads(arq.read_text(encoding="utf-8"))
        print(f"conferindo {len(origens)} arquivo(s) contra o backup do PC (md5 no celular)...")
        faltam = conferir_backup(origens, manifesto, md5_no_celular(origens))
        if faltam:
            for o, motivo in faltam[:15]:
                print(f"  {motivo}: {o}")
            sys.exit(f"NAO liguei: {len(faltam)} de {len(origens)} sem copia conferida no PC. "
                     "Rode python3 scripts/copia-a12.py copiar --aplicar (cabo) e tente de novo.")
    print(su(f"echo ligado > {DADOS}/modo && echo modo: $(cat {DADOS}/modo)"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("acao", choices=["estado", "simular", "registro", "instalar", "ligar", "desligar", "desfazer"])
    ap.add_argument("--desde", default="", help="desfazer so o levado desde AAAA-MM-DD")
    a = ap.parse_args()
    if a.acao == "estado":
        print(motor("estado") if instalado() else "modulo a12-sd NAO instalado (python3 scripts/root/sd-gerente.py instalar)")
    elif a.acao == "simular":
        print(motor("simular"))
        print(su(f"head -25 {DADOS}/simulacao"))
    elif a.acao == "registro":
        print(su(f"tail -20 {DADOS}/log 2>/dev/null; echo; grep -c movido {DADOS}/diario.tsv 2>/dev/null | sed s/^/levados:/"))
    elif a.acao == "instalar":
        instalar()
    elif a.acao == "ligar":
        ligar()
    elif a.acao == "desligar":
        print(su(f"echo simular > {DADOS}/modo && echo modo: $(cat {DADOS}/modo)"))
    elif a.acao == "desfazer":
        if a.desde and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.desde):
            sys.exit("--desde no formato AAAA-MM-DD")
        exige_bateria()
        print(motor(f"desfazer {a.desde}".strip(), limite=7200))


if __name__ == "__main__":
    main()
