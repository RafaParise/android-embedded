#!/usr/bin/env python3
"""publicar-root.py - monta o repositorio android-root (guia + kit para fazer root com um agente de IA), 09/12/2026.

Pedido do Rafael (09/12): um repositorio PUBLICO com tudo o que se aprendeu antes, durante e depois do root do A12, para
qualquer pessoa repetir com um agente de IA. Fase 4 do memoria/ROTEIRO-UNIFICACAO-E-RELEASES.md.

  python3 scripts/publicar-root.py              mostra o que entraria (simulacao), com a varredura de dados pessoais
  python3 scripts/publicar-root.py --aplicar    grava em ~/Projetos/android-root e faz um commit LOCAL (nada vai ao GitHub)

Usa as MESMAS trocas e proibidos da vitrine (diagnostico/publicar-trocas.json, fora do git) e a mesma varredura do
publicar.py; se a varredura acha algo, nada e gravado. Ficam FORA de proposito: ocultar-root*.py/.sh (esconder root de
banco e governo e evasao de antifraude) e o modulo liberar-root (afrouxa o pedido de senha do su).
Tornar o repositorio publico e criar no GitHub: so com o "sim" do Rafael (portao da fase 4).
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
DESTINO = pathlib.Path.home() / "Projetos" / "android-root"

_spec = importlib.util.spec_from_file_location("publicar", RAIZ / "scripts" / "publicar.py")
publicar = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(publicar)

# (origem relativa a RAIZ, destino relativo ao repositorio)
ARQUIVOS = [
    ("scripts/confirmar-irreversivel.sh", "scripts/confirmar-irreversivel.sh"),
    ("scripts/copia-a12.py", "scripts/copia-a12.py"),
    ("scripts/root/gravar-a12.sh", "scripts/gravar-a12.sh"),
    ("scripts/root/backup-root.py", "scripts/backup-root.py"),
    ("scripts/root/pos-root.py", "scripts/pos-root.py"),
    ("scripts/root/montar-modulo.py", "scripts/montar-modulo.py"),
    ("scripts/root/lawnchair-alfabetico.py", "scripts/lawnchair-alfabetico.py"),
    ("scripts/root/sd-gerente.py", "scripts/sd-gerente.py"),
    ("scripts/root/economia-dados.py", "scripts/economia-dados.py"),
    ("scripts/root/hosts-telemetria.txt", "scripts/hosts-telemetria.txt"),
    ("scripts/icones_desenho.py", "scripts/icones_desenho.py"),
]
MODULOS = ["a12", "alfabetico", "firewall", "maximo", "modo-banco", "opencamera", "painel", "sd", "teclado", "univo"]
DOCS = RAIZ / "memoria" / "publico-root"   # textos ja escritos para o publico (README, AGENTS, docs/*)
# alem das trocas da vitrine: o IP da rede de casa vira um marcador (quem usa poe o do proprio celular)
EXTRA = [("10.0.10.50", "IP_DO_CELULAR")]
FORA = ("ocultar-root", "modulo-liberar-root", "__pycache__", ".pyc")


def lista():
    itens = [(RAIZ / o, d) for o, d in ARQUIVOS]
    for m in MODULOS:
        base = RAIZ / "scripts" / "root" / f"modulo-{m}"
        for arq in sorted(base.rglob("*")):
            if arq.is_file():
                itens.append((arq, f"scripts/modulos/modulo-{m}/{arq.relative_to(base)}"))
    for arq in sorted(DOCS.rglob("*")):
        if arq.is_file():
            itens.append((arq, str(arq.relative_to(DOCS))))
    return [(o, d) for o, d in itens if not any(f in str(o) for f in FORA)]


def preparar():
    trocas, proibidos = publicar.carrega_trocas()
    saida, problemas = [], []
    for origem, destino in lista():
        dados = origem.read_bytes()
        try:
            texto = dados.decode("utf-8")
        except UnicodeDecodeError:
            texto = None
        if texto is None:  # binario (ex.: ordenar.dex): so confere os proibidos nos bytes
            for p in proibidos:
                if p.encode() in dados:
                    problemas.append(f"{destino}: dado proibido num binario")
            saida.append((destino, dados))
            continue
        novo = publicar.transforma(texto, trocas + EXTRA)
        problemas += publicar.achados(destino, novo, proibidos)
        saida.append((destino, novo.encode("utf-8")))
    return saida, problemas


def main():
    aplicar = "--aplicar" in sys.argv
    saida, problemas = preparar()
    print(f"android-root: {len(saida)} arquivos (fora de proposito: ocultar-root*, modulo-liberar-root)")
    if problemas:
        print("RECUSADO: a varredura achou dado que nao pode sair:")
        for p in problemas[:40]:
            print("  ", p)
        return 1
    print("Varredura limpa.")
    if not aplicar:
        for d, _ in saida:
            print("  ", d)
        print("Simulacao. Para gravar em", DESTINO, "use --aplicar (commit local; o GitHub fica para o 'sim' do Rafael).")
        return 0
    DESTINO.mkdir(parents=True, exist_ok=True)
    if not (DESTINO / ".git").is_dir():
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=DESTINO, check=True)
    for velho in DESTINO.rglob("*"):  # o que saiu da lista sai do repositorio (menos o .git)
        if velho.is_file() and ".git" not in velho.relative_to(DESTINO).parts:
            if str(velho.relative_to(DESTINO)) not in {d for d, _ in saida}:
                velho.unlink()
    for d, dados in saida:
        alvo = DESTINO / d
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(dados)
        if d.endswith(".sh"):
            alvo.chmod(0o755)
    for vazio in sorted((p for p in DESTINO.rglob("*") if p.is_dir() and ".git" not in p.parts), reverse=True):
        if not any(vazio.iterdir()):
            shutil.rmtree(vazio)
    subprocess.run(["git", "add", "-A"], cwd=DESTINO, check=True)
    r = subprocess.run(["git", "commit", "-q", "-m", "android-root: guia e kit gerados pelo publicar-root.py"], cwd=DESTINO)
    print("Gravado em", DESTINO, "(commit local)" if r.returncode == 0 else "(nada mudou)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
