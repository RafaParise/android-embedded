"""Backup completo do Redmi 9i Sport (dandelion, MediaTek MT6762, sem root, bootloader travado), pedido do Rafael em
09/12/2026: "se perder pode restaurar mesmo que o celular não ligue mais ou inicie o sistema operacional pelo PC via cabo".

Camadas (cada uma independente; nada é escrito no celular, exceto o `restaurar` de emergência, que pede confirmação):
  leve        (adb, poucos MB) lista de apps com o instalador, ajustes global/secure/system, getprop, os APKs que NÃO
              vêm da Play Store (ex.: app da SED: a Play não os devolve) e a versão do sistema/ROM oficial.
  arquivos    (adb, ~16 GB em 09/12) DCIM, Pictures, Download, Documents, Movies, Music, Recordings e Android/media
              (mídia e backup local do WhatsApp) para --destino. O Claude nunca abre esses arquivos: só conta e soma.
  particoes   (mtkclient no modo BROM, sem Android e sem bootloader: funciona com o celular que não liga) lê TODAS as
              partições menos userdata (dados cifrados, enormes) e super (o sistema, que vem da ROM oficial); com
              --sistema lê o super também. sha256 de cada imagem. As críticas e insubstituíveis: nvram/nvdata/nvcfg/
              protect1/protect2/persist/proinfo (IMEI, rádio, calibração) + lk/boot/vbmeta/dtbo/md1img (inicialização).
  conferir    recalcula o sha256 de uma pasta de partições.
  restaurar   EMERGÊNCIA (celular que não liga): grava UMA partição pelo BROM. Pede --aplicar E --sei-o-que-faco; nunca
              grava userdata. Desfazer: ler a partição antes (o script lê e guarda) e gravar de volta.

Modo BROM (passo físico): celular DESLIGADO; segurar Volume + e Volume − juntos e ligar o cabo USB no PC; soltar quando o
`mtk` disser que conectou. O PC precisa da regra udev uma vez: sudo ~/Projetos/parise-linux/scripts/configurar-como-root-mtk.sh --aplicar

Uso:
  ANDROID_SERIAL=X python3 scripts/backup-redmi.py leve [--destino D]
  ANDROID_SERIAL=X python3 scripts/backup-redmi.py arquivos --destino D
  python3 scripts/backup-redmi.py particoes [--sistema] [--destino D]          (celular em BROM)
  python3 scripts/backup-redmi.py conferir --pasta P
  python3 scripts/backup-redmi.py restaurar NOME ARQUIVO.img [--aplicar --sei-o-que-faco]   (celular em BROM)
Destino padrão: ~/Backups/Redmi9i/AAAA-MM-DD/ (modo 700, fora do git; tem dados pessoais da dona do celular e o IMEI).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SERIAL = os.environ.get("ANDROID_SERIAL", "")
MTK = shutil.which("mtk") or str(Path.home() / ".local" / "bin" / "mtk")
PASTAS_ARQUIVOS = ["DCIM", "Pictures", "Download", "Documents", "Movies", "Music", "Recordings", "Android/media"]
CRITICAS = ["nvram", "nvdata", "nvcfg", "protect1", "protect2", "persist", "proinfo", "seccfg", "lk", "lk2", "boot",
            "vbmeta", "vbmeta_system", "vbmeta_vendor", "dtbo", "md1img", "spmfw", "scp1", "sspm_1", "tee1", "preloader"]
ROM = {  # a ROM oficial instalada (para reinstalar o sistema pelo PC se o super se perder)
    "aparelho": "Redmi 9i Sport (dandelion_in, M2006C3LII)",
    "versao": "MIUI V12.5.9.0.RCDINXM (Android 11, patch 2022-09-01, a última deste aparelho)",
    "onde": "ROM fastboot oficial da Xiaomi para dandelion_in com essa versão (conferir o arquivo e o md5 na página "
            "oficial antes de usar; NUNCA ROM de terceiros)",
}


def destino_padrao() -> Path:
    return Path.home() / "Backups" / "Redmi9i" / dt.date.today().isoformat()


def preparar(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    for p in [d, *d.parents]:
        if p == Path.home():
            break
        if p.name == "Backups":
            p.chmod(0o700)
    d.chmod(0o700)
    return d


def adb(*a: str, timeout: int = 120) -> subprocess.CompletedProcess:
    base = ["adb"] + (["-s", SERIAL] if SERIAL else [])
    return subprocess.run(base + list(a), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def sh(cmd: str, timeout: int = 120) -> str:
    return (adb("shell", cmd, timeout=timeout).stdout or "").strip()


def espaco_livre(d: Path) -> int:
    return shutil.disk_usage(d).free


def leve(d: Path) -> None:
    preparar(d)
    if sh("getprop ro.product.device") != "dandelion":
        raise SystemExit("o aparelho do adb não é o Redmi 9i (dandelion): confira ANDROID_SERIAL")
    (d / "pacotes-usuario.txt").write_text(sh("pm list packages -3 -i") + "\n", encoding="utf-8")
    (d / "pacotes-sistema.txt").write_text(sh("pm list packages -s") + "\n", encoding="utf-8")
    (d / "pacotes-removidos-e-ativos.txt").write_text(sh("pm list packages -u") + "\n", encoding="utf-8")
    for n in ("global", "secure", "system"):
        (d / f"settings-{n}.txt").write_text(sh(f"settings list {n}") + "\n", encoding="utf-8")
    (d / "getprop.txt").write_text(sh("getprop") + "\n", encoding="utf-8")
    apks = d / "apks-fora-da-play"
    n = 0
    for linha in sh("pm list packages -3 -i").splitlines():
        if "installer=com.android.vending" in linha or not linha.startswith("package:"):
            continue
        pkg = linha.split()[0].removeprefix("package:")
        caminhos = [c.removeprefix("package:") for c in sh(f"pm path {pkg}").splitlines() if c.startswith("package:")]
        (apks / pkg).mkdir(parents=True, exist_ok=True)
        for c in caminhos:
            adb("pull", c, str(apks / pkg / Path(c).name), timeout=600)
        n += 1
    (d / "ROM-OFICIAL.json").write_text(json.dumps(ROM, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"leve: pronto em {d} ({n} app(s) fora da Play com APK guardado)")


def arquivos(d: Path) -> None:
    preparar(d)
    alvo = d / "arquivos"
    total = sum(int(x.split()[0]) for x in sh("cd /sdcard && du -sk " + " ".join(PASTAS_ARQUIVOS) + " 2>/dev/null").splitlines()
                if x.split() and x.split()[0].isdigit()) * 1024
    if espaco_livre(d) < total * 1.1:
        raise SystemExit(f"sem espaço em {d}: precisa de {total / 1e9:.1f} GB, livre {espaco_livre(d) / 1e9:.1f} GB")
    for p in PASTAS_ARQUIVOS:
        (alvo / p).parent.mkdir(parents=True, exist_ok=True)
        r = adb("pull", "-a", f"/sdcard/{p}", str((alvo / p).parent), timeout=6 * 3600)
        print(f"{p}: {'ok' if r.returncode == 0 else 'FALHOU'}")
    qtd = sum(1 for _ in alvo.rglob("*") if _.is_file())
    print(f"arquivos: {qtd} arquivo(s), {sum(f.stat().st_size for f in alvo.rglob('*') if f.is_file()) / 1e9:.1f} GB em {alvo}")


def sha256(f: Path) -> str:
    h = hashlib.sha256()
    with f.open("rb") as x:
        for bloco in iter(lambda: x.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def particoes(d: Path, sistema: bool) -> None:
    preparar(d)
    alvo = d / "particoes"
    alvo.mkdir(exist_ok=True)
    pular = "userdata" if sistema else "userdata,super"
    print("Celular DESLIGADO; segure Volume + e Volume − e ligue o cabo. Esperando o modo BROM...")
    r = subprocess.run([MTK, "rl", str(alvo), "--skip", pular], timeout=4 * 3600)
    if r.returncode != 0:
        raise SystemExit(f"o mtk terminou com erro ({r.returncode}): veja as linhas acima")
    soma = {f.name: sha256(f) for f in sorted(alvo.glob("*.bin"))}
    (alvo / "SHA256.json").write_text(json.dumps(soma, indent=1), encoding="utf-8")
    faltam = [c for c in CRITICAS if not any(n.startswith(c + ".") for n in soma)]
    print(f"particoes: {len(soma)} imagem(ns) em {alvo}; críticas que este aparelho não tem ou não vieram: {faltam or 'nenhuma'}")


def conferir(p: Path) -> int:
    soma = json.loads((p / "SHA256.json").read_text(encoding="utf-8"))
    ruins = [n for n, h in soma.items() if not (p / n).exists() or sha256(p / n) != h]
    print(f"conferir: {len(soma) - len(ruins)} de {len(soma)} ok" + (f"; COM DEFEITO: {ruins}" if ruins else ""))
    return 1 if ruins else 0


def restaurar(nome: str, arq: Path, aplicar: bool, sei: bool) -> None:
    if nome == "userdata":
        raise SystemExit("userdata nunca é gravada por aqui")
    if not arq.is_file():
        raise SystemExit(f"sem o arquivo {arq}")
    print(f"EMERGÊNCIA: gravar a partição {nome} com {arq.name} ({arq.stat().st_size / 1e6:.1f} MB), pelo modo BROM.")
    if not (aplicar and sei):
        print("SIMULAÇÃO. Para gravar de verdade: --aplicar --sei-o-que-faco (antes, a partição atual é lida e guardada).")
        return
    antes = arq.parent / f"{nome}.antes-da-restauracao-{dt.datetime.now():%Y%m%d-%H%M%S}.bin"
    subprocess.run([MTK, "r", nome, str(antes)], check=True, timeout=3600)
    subprocess.run([MTK, "w", nome, str(arq)], check=True, timeout=3600)
    print(f"gravada. Desfazer: restaurar {nome} {antes} --aplicar --sei-o-que-faco")


def main() -> int:
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    d = Path(a[a.index("--destino") + 1]) if "--destino" in a else destino_padrao()
    if a[0] == "leve":
        leve(d)
    elif a[0] == "arquivos":
        if "--destino" not in a:
            raise SystemExit("arquivos pede --destino (um disco com espaço)")
        arquivos(d)
    elif a[0] == "particoes":
        particoes(d, "--sistema" in a)
    elif a[0] == "conferir":
        return conferir(Path(a[a.index("--pasta") + 1]))
    elif a[0] == "restaurar" and len(a) >= 3:
        restaurar(a[1], Path(a[2]), "--aplicar" in a, "--sei-o-que-faco" in a)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
