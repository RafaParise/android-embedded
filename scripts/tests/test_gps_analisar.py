"""Testes do gps-analisar (08/12/2026): resumo sem coordenadas e deteccao de salto (teletransporte)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("gps_analisar", Path(__file__).resolve().parents[1] / "gps-analisar.py")
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)
CAB = "epoch_ms,vistos,usados,cn0_top4,lat,lon,precisao_m,velocidade_ms,altitude_m\n"


def test_sem_satelite_nenhum():
    r = g.resumir(CAB + "1000,28,0,0.0,,,,,\n2000,28,0,0.0,,,,,\n")
    assert r["usados_max"] == 0 and r["primeira_posicao_s"] is None and r["pct_com_posicao"] == 0


def test_salto_detectado_e_andar_normal_nao():
    linhas = ["0,20,9,38.0,-23.5,-46.6,4.0,1.0,0", "1000,20,9,38.0,-23.50001,-46.6,4.0,1.0,0",  # ~1 m: andando
              "2000,20,9,38.0,-23.51,-46.6,30.0,1.0,0"]  # ~1,1 km em 1 s: salto
    r = g.resumir(CAB + "\n".join(linhas) + "\n")
    assert r["saltos"] == 1 and 1000 < r["maior_salto_m"] < 1200
    assert r["primeira_posicao_s"] == 0 and r["pct_com_posicao"] == 100


def test_resumo_nao_tem_coordenada():
    r = g.resumir(CAB + "0,20,9,38.0,-23.5,-46.6,4.0,1.0,0\n")
    assert not any(k in r for k in ("lat", "lon")) and "-23.5" not in str(r)
