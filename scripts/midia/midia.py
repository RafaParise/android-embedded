#!/usr/bin/env python3
"""midia.py - a IA "ve" videos e audios: musica, texto na tela e fala (07/12/2026, PEDIDOS-07-12 P6).

Pedido do Rafael: identificar o nome das musicas dos videos que o Seal baixou e a IA poder extrair informacoes de videos.
O pacote que o Univo deixou (Download/Seal/claude_code_package) foi LIDO e serviu de roteiro; o codigo dele nao roda
(regra das outras IAs): esta e a versao do projeto.

  midia.py analisar PASTA_OU_ARQUIVO [--saida DIR] [--fala] [--sem-ocr] [--sem-musica]
      por video/audio: dados do arquivo (titulo, autor, link do reel), MUSICA pelo SongRec (impressao digital do audio,
      como o Shazam; varios trechos se o video for longo), TEXTO NA TELA (Tesseract por+eng em 3 quadros) e, com --fala,
      a FALA transcrita (faster-whisper local, sem internet). Grava em DIR (padrao: PASTA/relatorio-midia):
        relatorio.txt (legivel), relatorio.json (completo), musicas.txt (lista unica "Artista - Titulo" para baixar)
  midia.py musica ARQUIVO      so a musica de um arquivo
  midia.py seal [--fala] [--fundo]   traz do A12 (adb) os videos da pasta do Seal, analisa e manda musicas.txt ao app
      Univo (conversa "Do Termux") e a pasta Download; --fundo = em segundo plano (acao pc-midia-seal da ponte)

Privacidade: so a impressao digital de trechos do audio vai ao servico de reconhecimento (SongRec); o video, o texto da
tela e a fala ficam no PC. Video com aluno: NAO usar (regra do projeto). Desfazer: nada (so le e grava o relatorio).
Precisa: ffmpeg/ffprobe, Flatpak re.fossplant.songrec, tesseract (+ ~/.local/share/tessdata com por), uv (para --fala).
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

VIDEO = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".3gp"}
AUDIO = {".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".flac"}
TESS = os.environ.get("TESSDATA_PREFIX", str(pathlib.Path.home() / ".local/share/tessdata"))
SONGREC = ["flatpak", "run", "--filesystem=/tmp", "--filesystem=home", "re.fossplant.songrec"]


def rodar(cmd, limite=180, entrada=None):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limite, input=entrada)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)


def janelas(duracao, trecho=12.0, passo=15.0, maximo=12):
    """Inicio (s) de cada trecho a reconhecer: 1 no meio se o video e curto; varios espalhados se e longo (mix, live)."""
    if duracao <= 0:
        return [0.0]
    if duracao <= trecho + 4:
        return [0.0]
    if duracao <= 45:
        return [max(0.0, round(duracao / 2 - trecho / 2, 1))]
    inicios, t = [], 3.0
    while t + trecho <= duracao and len(inicios) < maximo:
        inicios.append(round(t, 1))
        t += passo
    return inicios or [0.0]


def unicas(achados):
    """Junta as musicas reconhecidas (lista de dicts com titulo/artista) sem repetir, na ordem em que apareceram."""
    vistas, saida = set(), []
    for a in achados:
        if not a or not a.get("titulo"):
            continue
        chave = (a["titulo"].strip().lower(), (a.get("artista") or "").strip().lower())
        if chave not in vistas:
            vistas.add(chave)
            saida.append(a)
    return saida


def dados(arq):
    cod, out, _ = rodar(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(arq)], 60)
    if cod != 0:
        return {"duracao": 0}
    f = json.loads(out or "{}").get("format", {})
    tags = {k.lower(): v for k, v in (f.get("tags") or {}).items()}
    return {"duracao": float(f.get("duration") or 0), "titulo": tags.get("title", ""), "autor": tags.get("artist", ""),
            "data": tags.get("date", ""), "link": tags.get("comment", "") if tags.get("comment", "").startswith("http") else "",
            "descricao": tags.get("description", "") or tags.get("synopsis", "")}


def musica_de(arq, inicio=0.0, trecho=12.0):
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        wav = pathlib.Path(d) / "t.wav"
        cod, _, _ = rodar(["ffmpeg", "-v", "quiet", "-y", "-ss", str(inicio), "-t", str(trecho), "-i", str(arq),
                           "-vn", "-ac", "1", "-ar", "16000", str(wav)], 120)
        if cod != 0 or not wav.exists() or wav.stat().st_size < 2000:
            return None
        cod, out, _ = rodar(SONGREC + ["audio-file-to-recognized-song", str(wav)], 90)
    try:
        t = (json.loads(out or "{}").get("track") or {})
    except json.JSONDecodeError:
        return None
    if not t.get("title"):
        return None
    return {"titulo": t.get("title", ""), "artista": t.get("subtitle", ""), "aos_s": inicio,
            "shazam": (t.get("url") or "")}


def texto_na_tela(arq, duracao):
    linhas = []
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        for i, frac in enumerate((0.2, 0.5, 0.8)):
            png = pathlib.Path(d) / f"q{i}.png"
            rodar(["ffmpeg", "-v", "quiet", "-y", "-ss", str(max(0.0, duracao * frac)), "-i", str(arq), "-frames:v", "1", str(png)], 60)
            if not png.exists():
                continue
            cod, out, _ = rodar(["tesseract", str(png), "-", "-l", "por+eng", "--psm", "11"], 90) if pathlib.Path(TESS).is_dir() else (1, "", "")
            for l in (out or "").splitlines():
                l = re.sub(r"\s+", " ", l).strip()
                if len(l) >= 4 and sum(ch.isalpha() for ch in l) >= 3 and l not in linhas:
                    linhas.append(l)
    return linhas[:40]


# 07/12/2026: o audio vai como numeros (wav 16 kHz lido aqui), sem o PyAV decodificar o arquivo (o av 15 mudou a API
# que o faster-whisper usa e o av<15 nao tem pacote pronto)
FALA_PY = r'''
import json, sys, wave
import numpy as np
from faster_whisper import WhisperModel
m = WhisperModel(sys.argv[1], device="cpu", compute_type="int8")
for par in sys.argv[2:]:
    arq, wav = par.split("::", 1)
    with wave.open(wav, "rb") as w:
        dados = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    segs, info = m.transcribe(dados, vad_filter=True)
    print(json.dumps({"arq": arq, "idioma": info.language, "texto": " ".join(s.text.strip() for s in segs)}, ensure_ascii=False), flush=True)
'''


def falas(arquivos, modelo="small"):
    """Transcreve todos de uma vez (o modelo carrega uma vez so). Local, sem internet depois de baixar o modelo."""
    if not arquivos:
        return {}
    tmp = tempfile.TemporaryDirectory(dir="/tmp")
    pares = []
    for i, a in enumerate(arquivos):
        wav = pathlib.Path(tmp.name) / f"{i}.wav"
        if rodar(["ffmpeg", "-v", "quiet", "-y", "-i", str(a), "-vn", "-ac", "1", "-ar", "16000", "-sample_fmt", "s16", str(wav)], 300)[0] == 0:
            pares.append(f"{a}::{wav}")
    cod, out, err = rodar(["uv", "run", "--no-project", "--python", "3.13", "--with", "faster-whisper", "--with", "numpy", "python", "-c",
                           FALA_PY, modelo] + pares, 3600)
    tmp.cleanup()
    res = {}
    for l in (out or "").splitlines():
        try:
            d = json.loads(l)
            res[d["arq"]] = d
        except (json.JSONDecodeError, KeyError):
            pass
    if cod != 0 and not res:
        print(f"fala: falhou ({err.strip()[-200:]})", file=sys.stderr)
    return res


def analisar(alvo, saida=None, fala=False, ocr=True, musica=True):
    alvo = pathlib.Path(alvo).expanduser()
    arquivos = sorted(p for p in ([alvo] if alvo.is_file() else alvo.iterdir()) if p.suffix.lower() in VIDEO | AUDIO)
    if not arquivos:
        sys.exit(f"nenhum video ou audio em {alvo}")
    saida = pathlib.Path(saida) if saida else (alvo.parent if alvo.is_file() else alvo) / "relatorio-midia"
    saida.mkdir(parents=True, exist_ok=True)
    falados = falas(arquivos, ) if fala else {}
    relat, todas = [], []
    for n, arq in enumerate(arquivos, 1):
        d = dados(arq)
        r = {"arquivo": arq.name, **d, "musicas": [], "texto_tela": [], "fala": ""}
        if musica:
            r["musicas"] = unicas([musica_de(arq, t) for t in janelas(d["duracao"])])
            todas += r["musicas"]
        if ocr and arq.suffix.lower() in VIDEO:
            r["texto_tela"] = texto_na_tela(arq, d["duracao"])
        if fala:
            r["fala"] = (falados.get(str(arq)) or {}).get("texto", "")
        relat.append(r)
        m = "; ".join(f"{x['artista']} - {x['titulo']}" for x in r["musicas"]) or "nao reconhecida"
        print(f"[{n}/{len(arquivos)}] {arq.name[:60]}: {m}", flush=True)
    (saida / "relatorio.json").write_text(json.dumps(relat, ensure_ascii=False, indent=1), encoding="utf-8")
    linhas = []
    for r in relat:
        linhas += [f"== {r['arquivo']}", f"autor: {r.get('autor', '')} | {r['duracao']:.0f} s | {r.get('link', '')}"]
        linhas.append("musica: " + ("; ".join(f"{x['artista']} - {x['titulo']} (aos {x['aos_s']:.0f} s)" for x in r["musicas"]) or "nao reconhecida"))
        if r["texto_tela"]:
            linhas.append("texto na tela: " + " | ".join(r["texto_tela"][:12]))
        if r["fala"]:
            linhas.append("fala: " + r["fala"][:1500])
        linhas.append("")
    (saida / "relatorio.txt").write_text("\n".join(linhas), encoding="utf-8")
    lista = unicas(todas)
    (saida / "musicas.txt").write_text("".join(f"{x['artista']} - {x['titulo']}\n" for x in lista), encoding="utf-8")
    sem = sum(1 for r in relat if not r["musicas"])
    print(f"\n{len(lista)} musica(s) diferente(s) em {len(arquivos)} arquivo(s); {sem} sem musica reconhecida. Em {saida}/")
    return saida


SEAL_CEL = "/storage/1A2B-3C4D/Download/Seal"
SEAL_PC = pathlib.Path(__file__).resolve().parents[2] / "diagnostico" / "midia" / "seal"
SSH = ["ssh", "-p", "8022", "-i", str(pathlib.Path.home() / ".ssh/a12_termux"), "-o", "StrictHostKeyChecking=no",
       "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", "-o", "ConnectTimeout=10", "localhost"]


def seal(fala=False):
    serial = os.environ.get("ANDROID_SERIAL", "10.0.10.50:5555")
    SEAL_PC.mkdir(parents=True, exist_ok=True)
    cod, out, err = rodar(["adb", "-s", serial, "shell", f"ls {SEAL_CEL}"], 60)
    if cod != 0:
        sys.exit(f"o celular nao respondeu pelo adb ({err.strip()[:120]})")
    novos = 0
    for nome in (l.strip() for l in out.splitlines()):
        if pathlib.Path(nome).suffix.lower() in VIDEO | AUDIO and not (SEAL_PC / nome).exists():
            if rodar(["adb", "-s", serial, "pull", f"{SEAL_CEL}/{nome}", str(SEAL_PC / nome)], 600)[0] == 0:
                novos += 1
    print(f"{novos} video(s) novo(s) do Seal")
    saida = analisar(SEAL_PC, fala=fala)
    lista = saida / "musicas.txt"
    # ao celular: pasta Download e a conversa "Do Termux" do app Univo (univo-chat entregar)
    if rodar(["scp", "-P", "8022"] + SSH[3:-1] + [str(lista), "localhost:.cache/musicas-seal.txt"], 60)[0] == 0:
        n = len(lista.read_text(encoding="utf-8").splitlines())
        rodar(SSH + [f"cp ~/.cache/musicas-seal.txt /storage/emulated/0/Download/musicas-seal.txt; bash ~/bin/univo-chat entregar "
                     f"~/.cache/musicas-seal.txt 'Musicas dos videos do Seal: {n} reconhecidas (lista completa no anexo).'"], 60)
        print("lista enviada ao celular (Download e app Univo)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analisar")
    a.add_argument("alvo")
    a.add_argument("--saida")
    a.add_argument("--fala", action="store_true")
    a.add_argument("--sem-ocr", action="store_true")
    a.add_argument("--sem-musica", action="store_true")
    m = sub.add_parser("musica")
    m.add_argument("arquivo")
    sl = sub.add_parser("seal")
    sl.add_argument("--fala", action="store_true")
    sl.add_argument("--fundo", action="store_true")
    x = ap.parse_args()
    if x.cmd == "seal" and x.fundo:
        log = SEAL_PC.parent / "seal-fundo.log"
        SEAL_PC.mkdir(parents=True, exist_ok=True)
        with open(log, "wb") as f:
            subprocess.Popen([sys.executable, "-B", __file__, "seal"] + (["--fala"] if x.fala else []), stdout=f, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, start_new_session=True)
        print("comecei a analisar os videos do Seal no PC (alguns minutos); a lista de musicas chega ao app Univo e a pasta Download")
    elif x.cmd == "seal":
        seal(x.fala)
    elif x.cmd == "analisar":
        analisar(x.alvo, x.saida, x.fala, not x.sem_ocr, not x.sem_musica)
    else:
        d = dados(x.arquivo)
        print(json.dumps(unicas([musica_de(x.arquivo, t) for t in janelas(d["duracao"])]), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
