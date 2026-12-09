#!/usr/bin/env python3
"""lawnchair-alfabetico.py - poe TODOS os apps da tela inicial do Lawnchair em ordem alfabetica (Univo-Core primeiro).

Uso (celular com root, adb no PATH, ANDROID_SERIAL opcional):
  python3 scripts/root/lawnchair-alfabetico.py               simulacao: mostra a ordem e as paginas
  python3 scripts/root/lawnchair-alfabetico.py --aplicar     grava (copia o banco antes para diagnostico/)
  ... --colunas 4 --linhas 5                                 grade (a mesma de Configuracoes > Tela inicial > Grade)
  ... --incluir-faltando                                     poe na tela todo app com icone que falte (nomes do indice.tsv
                                                             que o celular exporta: python3 scripts/icones-univo.py exportar)
  ... --incluir-de ANTIGO.db                                 repoe itens que sumiram (app ainda ativo) a partir de outra copia
O Univo-Core precisa ser o atalho FIXADO do Termux:Widget (o Lawnchair 15 ignora atalho comum); se o pin se perder,
o script avisa como fixar pela tela. Apagar a linha do atalho fixado do banco faz o Lawnchair soltar o pin.
A 1a linha da 1a tela fica livre: o Lawnchair poe ali o Resumo (data) e APAGA o que estiver nela (visto em 02/12).
Tira da tela os atalhos de apps que nao estao mais instalados/ativos (rode de novo depois de um lote de debloat).
Desfazer: python3 scripts/root/lawnchair-alfabetico.py --restaurar diagnostico/<data>/lawnchair-<hora>.db
"""
import argparse
import datetime
import re
import sqlite3
import subprocess
import sys
import unicodedata
from pathlib import Path

PKG = "app.lawnchair"
BANCO = f"/data/data/{PKG}/databases/launcher_5_4_4.db"  # trocado pelo mais novo em main() (o nome muda com a grade)
MODULO_ORDENAR = "/data/adb/modules/a12-alfabetico/ordenar.sh"  # ordena desviando dos widgets e da barra de baixo
TMP = "/data/local/tmp/lawnchair-alfa.db"
RAIZ = Path(__file__).resolve().parents[2]
PRIMEIRO = "Univo-Core"


def chave(titulo):
    """Ordem alfabetica do portugues: sem acento, sem caixa; numeros antes das letras."""
    t = unicodedata.normalize("NFKD", titulo or "").encode("ascii", "ignore").decode().casefold().strip()
    return (0 if titulo == PRIMEIRO else 1, t)


def pacote(intent):
    m = re.search(r"component=([^/;]+)/", intent or "") or re.search(r"package=([^;]+);", intent or "")
    return m.group(1) if m else None


# 08/12/2026: pacote em que CADA atalho e um app proprio (Botoes: "Outlook web" e "OneDrive web"): conta o componente
VARIOS = {"br.kit.botoes"}


def componente(intent):
    """Componente por extenso: o Lawnchair grava a forma curta (br.kit.botoes/.WebOutlook) e o indice a longa."""
    m = re.search(r"component=([^;]+);", intent or "")
    if not m:
        return None
    pkg, _, cls = m.group(1).partition("/")
    return f"{pkg}/{pkg}{cls}" if cls.startswith(".") else m.group(1)


def chave_app(intent):
    """O que conta como "o mesmo app" na tela: o pacote, ou o componente nos pacotes de VARIOS."""
    p = pacote(intent)
    return (componente(intent) or p) if p in VARIOS else p


def organizar(linhas, colunas, linhas_grade, ativos=None, topo_livre=True):
    """linhas: [(id, titulo, intent)] da area de trabalho. Devolve [(id, tela, x, y)] e a lista de ids removidos."""
    fora = [i for i, _, it in linhas if ativos is not None and pacote(it) and pacote(it) not in ativos
            and "DEEP_SHORTCUT" not in (it or "") and "com.termux.file:" not in (it or "")]
    vistos, ficam = set(), []
    for i, t, it in sorted(linhas, key=lambda r: chave(r[1])):
        if i in fora:
            continue
        comum = "DEEP_SHORTCUT" not in (it or "") and "com.termux.file:" not in (it or "")
        p = chave_app(it) if comum else f"atalho:{t}"
        if p in vistos:  # o mesmo app duas vezes: fica so o primeiro
            fora.append(i)
            continue
        vistos.add(p)
        ficam.append(i)
    por_tela = colunas * linhas_grade
    salto = colunas if topo_livre else 0  # celulas da 1a linha da 1a tela, ocupada pelo Resumo
    pos = []
    for n, i in enumerate(ficam):
        n += salto
        pos.append((i, n // por_tela, n % por_tela % colunas, n % por_tela // colunas))
    return pos, fora


def incluir(db, antigo):
    """Copia do banco antigo os itens da area de trabalho cujo intent nao existe mais no atual."""
    velho = sqlite3.connect(antigo)
    velho.row_factory = sqlite3.Row
    atuais = {r[0] for r in db.execute("select intent from favorites")}
    cols = [r[1] for r in db.execute("pragma table_info(favorites)") if r[1] != "_id"]
    proximo = (db.execute("select max(_id) from favorites").fetchone()[0] or 0) + 1
    for r in velho.execute("select * from favorites where container=-100 and itemType in (0,1,6)"):
        if r["intent"] in atuais:
            continue
        vals = [r[c] if c in r.keys() else None for c in cols]
        db.execute(f"insert into favorites (_id,{','.join(cols)}) values ({','.join('?' * (len(cols) + 1))})",
                   [proximo, *vals])
        print("reposto:", r["title"])
        proximo += 1


INDICE = RAIZ / "diagnostico" / "icones-Univo" / "originais" / "indice.tsv"
FORA_DA_TELA = {"app.lawnchair"}  # a propria tela inicial


def faltando(indice_texto, intents_na_tela, ativos):
    """[(titulo, intent)] dos apps do indice (componente, arquivo, nome) cujo pacote nao tem atalho na tela."""
    na_tela = {chave_app(i) for i in intents_na_tela}
    novos, vistos = [], set()
    for linha in indice_texto.splitlines():
        partes = linha.split("\t")
        if len(partes) < 3 or "/" not in partes[0]:
            continue
        pkg, cls = partes[0].split("/", 1)
        k = f"{pkg}/{cls}" if pkg in VARIOS else pkg
        if k in na_tela or k in vistos or pkg in FORA_DA_TELA or (ativos is not None and pkg not in ativos):
            continue
        vistos.add(k)
        novos.append((partes[2], "#Intent;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;"
                                 f"launchFlags=0x10200000;component={pkg}/{cls};end"))
    return novos


def incluir_faltando(db, ativos):
    intents = [r[0] for r in db.execute("select intent from favorites")]
    if not INDICE.exists():
        print("sem indice.tsv: rode antes  python3 scripts/icones-univo.py exportar")
        return
    prox = (db.execute("select max(_id) from favorites").fetchone()[0] or 0) + 1
    for titulo, intent in faltando(INDICE.read_text(encoding="utf-8"), intents, ativos):
        db.execute("insert into favorites (_id,title,intent,container,screen,cellX,cellY,spanX,spanY,itemType,profileId,"
                   "rank,restored,modified) values (?,?,?,-100,0,0,0,1,1,0,0,0,0,0)", (prox, titulo, intent))
        print("incluido:", titulo)
        prox += 1


def limpar_univo(db):
    """O Lawnchair 15 NAO mostra atalho comum (itemType 1): so o fixado (itemType 6) vale. Tira os comuns."""
    db.execute("delete from favorites where itemType=1 and intent like 'com.termux.file:%'")
    if not db.execute("select 1 from favorites where title=? and itemType=6", (PRIMEIRO,)).fetchone():
        print("AVISO: Univo-Core nao esta fixado. Fixe pela tela: segurar a tela inicial > Widgets > Termux:Widget >"
              " Termux shortcut > ADICIONAR > Univo-Core > Adicionar a tela inicial; depois rode este script de novo.")


def adb(*a, entrada=None, timeout=60):
    r = subprocess.run(["adb", *a], capture_output=True, input=entrada, timeout=timeout)
    return r.stdout.decode(errors="replace")


def su(cmd):
    return adb("shell", f"su -c '{cmd}'")


def ativos_no_aparelho():
    texto = adb("shell", "pm list packages -e --user 0")
    return {l.split(":", 1)[1].strip() for l in texto.splitlines() if l.startswith("package:")}


def banco_atual():
    """06/12/2026: o banco vira launcher_5_4_6.db quando a grade/dock muda; pega o mais novo, como o ordenar.sh."""
    s = su(f"ls -t /data/data/{PKG}/databases/").split()
    nomes = [n for n in s if re.fullmatch(r"launcher_[\d_]+\.db", n)]
    return f"/data/data/{PKG}/databases/{nomes[0]}" if nomes else BANCO


def puxar(destino):
    su(f"am force-stop {PKG}; cp {BANCO} {TMP}; chmod 644 {TMP}")
    adb("pull", TMP, str(destino))


def devolver(arquivo):
    adb("push", str(arquivo), TMP)
    uid = su(f"stat -c %u /data/data/{PKG}").strip()
    if not uid.isdigit():
        sys.exit("nao li o dono da pasta do Lawnchair; nada gravado")
    su(f"am force-stop {PKG}; cp {TMP} {BANCO}; rm -f {BANCO}-journal {BANCO}-wal {BANCO}-shm; "
       f"chown {uid}:{uid} {BANCO}; chmod 660 {BANCO}; restorecon {BANCO}; rm -f {TMP}")
    adb("shell", "am start -a android.intent.action.MAIN -c android.intent.category.HOME")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--colunas", type=int, default=4)
    ap.add_argument("--linhas", type=int, default=5)
    ap.add_argument("--restaurar")
    ap.add_argument("--incluir-de")
    ap.add_argument("--incluir-faltando", action="store_true")
    ap.add_argument("--exceto", default="", help="pacotes (virgula) que o --incluir-faltando NAO poe na tela")
    ap.add_argument("--so-incluir", action="store_true",
                    help="com --incluir-faltando: so insere os que faltam e deixa a ordem para o modulo a12-alfabetico "
                         "(que desvia dos widgets e da barra de baixo)")
    a = ap.parse_args()
    global BANCO
    BANCO = banco_atual()
    if a.restaurar:
        devolver(Path(a.restaurar))
        print("banco devolvido:", a.restaurar)
        return
    agora = datetime.datetime.now()
    pasta = RAIZ / "diagnostico" / agora.strftime("%Y-%m-%d")
    pasta.mkdir(parents=True, exist_ok=True)
    copia = pasta / f"lawnchair-{agora:%H%M%S}.db"
    puxar(copia)
    if not copia.exists() or copia.stat().st_size == 0:
        sys.exit("nao consegui copiar o banco do Lawnchair")
    trabalho = pasta / f"lawnchair-{agora:%H%M%S}-novo.db"
    trabalho.write_bytes(copia.read_bytes())
    db = sqlite3.connect(trabalho)
    if a.incluir_de:
        incluir(db, Path(a.incluir_de))
    limpar_univo(db)
    ativos = ativos_no_aparelho()
    if a.incluir_faltando:
        exceto = {p.strip() for p in a.exceto.split(",") if p.strip()}
        incluir_faltando(db, ativos - exceto)
    if a.so_incluir:
        db.commit()
        db.close()
        if not a.aplicar:
            print("SIMULACAO: nada gravado (use --aplicar).")
            trabalho.unlink()
            return
        devolver(trabalho)
        print(su(f"sh {MODULO_ORDENAR}; tail -1 /data/adb/a12-alfabetico.log").strip()[-300:])
        # 06/12: o devolver() reabre a tela inicial e ela fica com a ordem velha na memoria enquanto o modulo grava;
        # reiniciar de novo faz o Lawnchair ler o banco ja ordenado (visto no A12: banco certo, tela velha)
        adb("shell", f"am force-stop {PKG}; am start -a android.intent.action.MAIN -c android.intent.category.HOME")
        print("copia de antes:", copia, "| desfazer: --restaurar", copia)
        return
    linhas = db.execute("select _id, title, intent from favorites where container=-100 and itemType in (0,1,6)").fetchall()
    pos, fora = organizar(linhas, a.colunas, a.linhas, ativos)
    nomes = {i: t for i, t, _ in linhas}
    telas = max((t for _, t, _, _ in pos), default=0) + 1
    print(f"{len(pos)} apps em {telas} tela(s) de {a.colunas}x{a.linhas}; sai(em) {len(fora)}: "
          + ", ".join(nomes[i] for i in fora))
    for t in range(telas):
        print(f" tela {t + 1}: " + " | ".join(nomes[i] for i, tt, _, _ in pos if tt == t))
    if not a.aplicar:
        print("SIMULACAO: nada gravado (use --aplicar).")
        trabalho.unlink()
        return
    for i in fora:
        db.execute("delete from favorites where _id=?", (i,))
    for i, t, x, y in pos:
        db.execute("update favorites set screen=?, cellX=?, cellY=?, spanX=1, spanY=1 where _id=?", (t, x, y, i))
    db.commit()
    db.close()
    devolver(trabalho)
    print("gravado; copia de antes:", copia)


if __name__ == "__main__":
    main()
