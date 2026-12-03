#!/usr/bin/env python3
"""Fonte pixel do tema retro (regra do Rafael, 01/12/2026): baixa, confere e monta o modulo Magisk a12-retro.

  python3 scripts/root/tema-retro/baixar-fonte.py              SIMULACAO: diz o que faria (sem rede, sem gravar)
  python3 scripts/root/tema-retro/baixar-fonte.py --aplicar    baixa o pacote int10h v2.2 (Linux, ~15 MB), confere o
                                                               MD5 publicado no site, guarda o sha256 e extrai SO a fonte
  python3 scripts/root/tema-retro/baixar-fonte.py montar       gera diagnostico/tema-retro/a12-retro-v*.zip (modulo/ +
                                                               fonte/retro.ttf + LICENCA.txt, se a fonte ja foi baixada)

Fonte: "The Ultimate Oldschool PC Font Pack" v2.2, de VileR (https://int10h.org/oldschool-pc-fonts/), licenca
CC BY-SA 4.0: pode embutir e adaptar com credito (nome + link) e a mesma licenca nas adaptacoes [Certo: pagina de
download e readme do int10h.org, lidas em 01/12/2026]. Escolha: PxPlus_IBM_VGA_8x16 (VGA 8x16 com Unicode ampliado:
tem a, o com til; o Px437 puro e so o CP437, sem ã/õ) e, se faltar, Px437_IBM_VGA_8x16.
Tudo vai para diagnostico/tema-retro/ (fora do git): binario de fonte NUNCA entra no repositorio.
DESFAZER: apagar diagnostico/tema-retro/ (nada fora dela e tocado).
"""
import argparse
import hashlib
import json
import pathlib
import sys
import urllib.request
import zipfile

RAIZ = pathlib.Path(__file__).resolve().parents[3]
AQUI = pathlib.Path(__file__).resolve().parent
URL = "https://int10h.org/oldschool-pc-fonts/download/oldschool_pc_font_pack_v2.2_linux.zip"
MD5_PUBLICADO = "e4e114151d7d9d4baf7b0f69b6645043"  # tabela da pagina de download (01/12/2026)
TAMANHO_MAX = 40 * 1024 * 1024
PREFERIDAS = ("PxPlus_IBM_VGA_8x16.ttf", "Px437_IBM_VGA_8x16.ttf")
MAGIAS = (b"\x00\x01\x00\x00", b"true", b"OTTO")
LICENCA = """Fonte: {membro}
Pacote: The Ultimate Oldschool PC Font Pack v2.2, por VileR - https://int10h.org/oldschool-pc-fonts/
Licenca: Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)
         https://creativecommons.org/licenses/by-sa/4.0/
Uso aqui: copia sem alteracao, embutida no modulo a12-retro (tema do Galaxy A12) e no tema do PC.
"""


def pasta():
    return RAIZ / "diagnostico" / "tema-retro"


def hash_de(caminho, algo):
    h = hashlib.new(algo)
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def baixar(url, destino):
    """Baixa para destino.parcial e so renomeia no fim (download cortado nao parece completo)."""
    parcial = destino.with_name(destino.name + ".parcial")
    req = urllib.request.Request(url, headers={"User-Agent": "tema-retro/0.1"})
    total = 0
    with urllib.request.urlopen(req, timeout=60) as r, open(parcial, "wb") as f:
        while True:
            bloco = r.read(1 << 16)
            if not bloco:
                break
            total += len(bloco)
            if total > TAMANHO_MAX:
                raise ValueError("download maior que %d bytes: recusado" % TAMANHO_MAX)
            f.write(bloco)
    parcial.replace(destino)
    return destino


def escolher_membro(nomes):
    """Nome do membro do zip a usar, pela ordem de PREFERIDAS, casando so o nome final (a pasta muda entre versoes)."""
    por_base = {}
    for n in nomes:
        if n.endswith("/"):
            continue
        por_base.setdefault(n.rsplit("/", 1)[-1], n)
    for p in PREFERIDAS:
        if p in por_base:
            return por_base[p]
    return None


def extrair_fonte(zip_path, destino_dir):
    """Le SO a fonte escolhida e grava com nome fixo (nunca usa o caminho de dentro do zip: sem zip-slip)."""
    with zipfile.ZipFile(zip_path) as z:
        membro = escolher_membro(z.namelist())
        if not membro:
            raise LookupError("nenhuma de %s no pacote" % ", ".join(PREFERIDAS))
        dados = z.read(membro)
    if dados[:4] not in MAGIAS:
        raise ValueError("%s nao parece TrueType/OpenType" % membro)
    destino_dir.mkdir(parents=True, exist_ok=True)
    nome = membro.rsplit("/", 1)[-1]
    (destino_dir / nome).write_bytes(dados)
    (destino_dir / "retro.ttf").write_bytes(dados)
    (destino_dir / "LICENCA.txt").write_bytes(LICENCA.format(membro=nome).encode())
    return membro, hashlib.sha256(dados).hexdigest()


def aplicar():
    base = pasta()
    base.mkdir(parents=True, exist_ok=True)
    zipf = base / URL.rsplit("/", 1)[-1]
    if not zipf.exists():
        print("baixando " + URL)
        baixar(URL, zipf)
    md5 = hash_de(zipf, "md5")
    if md5 != MD5_PUBLICADO:
        zipf.rename(zipf.with_name(zipf.name + ".recusado"))
        print("MD5 diferente do publicado (%s != %s): pacote recusado e renomeado" % (md5, MD5_PUBLICADO))
        return 1
    membro, sha_ttf = extrair_fonte(zipf, base / "fonte")
    info = {"url": URL, "md5_publicado": MD5_PUBLICADO, "sha256_zip": hash_de(zipf, "sha256"),
            "membro": membro, "sha256_ttf": sha_ttf, "licenca": "CC BY-SA 4.0 (VileR, int10h.org)"}
    (base / "fonte" / "fonte.json").write_bytes((json.dumps(info, indent=2) + "\n").encode())
    print("ok: %s (sha256 %s) em %s" % (membro, sha_ttf, base / "fonte"))
    return 0


def versao():
    for linha in (AQUI / "modulo" / "module.prop").read_text().splitlines():
        if linha.startswith("version="):
            return linha.split("=", 1)[1].strip()
    return "v0"


def montar():
    """Zip do modulo. META-INF vem do modulo-a12 (o instalador padrao do Magisk, igual nos dois)."""
    meta = AQUI.parent / "modulo-a12" / "META-INF"
    fonte = pasta() / "fonte"
    saida = pasta() / ("a12-retro-%s.zip" % versao())
    saida.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted((AQUI / "modulo").iterdir()):
            if f.is_file():
                z.writestr(f.name, f.read_bytes().replace(b"\r\n", b"\n"))
        for f in sorted(meta.rglob("*")):
            if f.is_file():
                z.writestr(str(f.relative_to(meta.parent)), f.read_bytes())
        if (fonte / "retro.ttf").exists():
            z.write(fonte / "retro.ttf", "fonte/retro.ttf")
            z.write(fonte / "LICENCA.txt", "fonte/LICENCA.txt")
        else:
            print("aviso: sem fonte baixada; o modulo sai inerte (rode antes --aplicar)")
    print("modulo: " + str(saida))
    return 0


def main(args):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("comando", nargs="?", choices=["montar"])
    p.add_argument("--aplicar", action="store_true", help="baixa e extrai de verdade (sem isso: simulacao)")
    a = p.parse_args(args)
    if a.comando == "montar":
        return montar()
    if a.aplicar:
        return aplicar()
    print("SIMULACAO (nada baixado nem gravado):")
    print("  baixaria  " + URL)
    print("  conferiria MD5 " + MD5_PUBLICADO + " e guardaria o sha256")
    print("  extrairia " + " ou ".join(PREFERIDAS) + " para " + str(pasta() / "fonte"))
    print("  para fazer: --aplicar")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
