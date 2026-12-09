#!/usr/bin/env python3
"""gps-analisar (08/12/2026): le o arquivo do gravador de GPS do A12 (app Botoes, botao "GPS rastro") e resume a saude
do GPS SEM imprimir coordenadas (a posicao do Rafael nao sai daqui: so distancias e numeros).

  python3 scripts/gps-analisar.py              puxa o .csv mais novo do celular (adb) e resume
  python3 scripts/gps-analisar.py ARQUIVO.csv  resume um arquivo ja copiado

Resumo: duracao, tempo ate a 1a posicao, % do tempo com posicao, satelites vistos/usados, sinal (dB-Hz dos 4 melhores),
precisao (mediana e p95) e SALTOS ("teletransporte": duas posicoes seguidas que exigiriam mais de 60 m/s).
O .csv copiado fica em diagnostico/gps/ (fora do git).
"""
import csv
import io
import math
import pathlib
import statistics
import subprocess
import sys

AQUI = pathlib.Path(__file__).resolve().parent
PASTA_PC = AQUI.parent / "diagnostico" / "gps"
PASTA_CEL = "/sdcard/Android/data/br.kit.botoes/files/gps"
SALTO_MS = 60.0


def distancia_m(a, b):
    """Haversine em metros entre (lat, lon) a e b."""
    r = 6371000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def resumir(texto):
    linhas = list(csv.DictReader(io.StringIO(texto)))
    if not linhas:
        return {"linhas": 0}
    t0 = _num(linhas[0]["epoch_ms"])
    duracao = (_num(linhas[-1]["epoch_ms"]) - t0) / 1000
    # 09/12/2026: coluna "fonte" (gps | rede); arquivos antigos não têm (= gps). A qualidade do GPS se mede só no GPS.
    rede = [l for l in linhas if (l.get("fonte") or "") == "rede" and _num(l["lat"]) is not None]
    com_pos = [l for l in linhas if _num(l["lat"]) is not None and (l.get("fonte") or "gps") == "gps"]
    primeira = (_num(com_pos[0]["epoch_ms"]) - t0) / 1000 if com_pos else None
    vistos = [int(l["vistos"]) for l in linhas]
    usados = [int(l["usados"]) for l in linhas]
    sinal = [_num(l["cn0_top4"]) or 0 for l in linhas]
    prec = sorted(p for p in (_num(l["precisao_m"]) for l in com_pos) if p is not None)
    saltos, maior = 0, 0.0
    for a, b in zip(com_pos, com_pos[1:]):
        dt = (_num(b["epoch_ms"]) - _num(a["epoch_ms"])) / 1000
        if dt <= 0:
            continue
        d = distancia_m((_num(a["lat"]), _num(a["lon"])), (_num(b["lat"]), _num(b["lon"])))
        if d / dt > SALTO_MS:
            saltos += 1
            maior = max(maior, d)
    return {
        "linhas": len(linhas),
        "duracao_s": round(duracao),
        "primeira_posicao_s": None if primeira is None else round(primeira),
        "pct_com_posicao": round(100 * len(com_pos) / len(linhas)),
        "pct_pela_rede": round(100 * len(rede) / len(linhas)),
        "vistos_max": max(vistos),
        "usados_mediana": statistics.median(usados),
        "usados_max": max(usados),
        "sinal_max_dbhz": round(max(sinal), 1),
        "sinal_mediana_dbhz": round(statistics.median(sinal), 1),
        "precisao_mediana_m": round(statistics.median(prec), 1) if prec else None,
        "precisao_p95_m": round(prec[min(len(prec) - 1, int(0.95 * len(prec)))], 1) if prec else None,
        "saltos": saltos,
        "maior_salto_m": round(maior),
    }


def puxar():
    r = subprocess.run(["adb", "shell", f"ls -t {PASTA_CEL}/*.csv 2>/dev/null | head -1"], capture_output=True, text=True,
                       timeout=20)
    nome = r.stdout.strip()
    if not nome:
        sys.exit("nenhum arquivo do gravador no celular (botao GPS rastro)")
    PASTA_PC.mkdir(parents=True, exist_ok=True)
    destino = PASTA_PC / pathlib.Path(nome).name
    subprocess.run(["adb", "pull", nome, str(destino)], capture_output=True, timeout=60, check=True)
    return destino


def main(args):
    arq = pathlib.Path(args[0]) if args else puxar()
    r = resumir(arq.read_text(encoding="utf-8"))
    print(f"arquivo: {arq.name}")
    for k, v in r.items():
        print(f"  {k}: {v}")
    if r.get("linhas") and r["usados_max"] == 0:
        print("  => nenhum satelite usado: sem posicao por GPS" + (" (sinal 0: nao ouviu satelite nenhum)"
                                                                 if r["sinal_max_dbhz"] == 0 else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
