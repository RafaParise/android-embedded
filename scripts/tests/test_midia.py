"""Testes do scripts/midia/midia.py (partes puras: trechos e lista de musicas; nada roda ffmpeg nem rede)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("midia", Path(__file__).resolve().parents[1] / "midia" / "midia.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_video_curto_tem_um_trecho_so():
    assert m.janelas(10) == [0.0]
    assert m.janelas(30) == [9.0]          # o meio do video


def test_video_longo_tem_varios_trechos_com_teto():
    j = m.janelas(600)
    assert j[0] == 3.0 and len(j) == 12 and all(b - a == 15 for a, b in zip(j, j[1:]))


def test_duracao_desconhecida_tenta_do_comeco():
    assert m.janelas(0) == [0.0]


def test_unicas_junta_sem_repetir_e_ignora_vazio():
    a = {"titulo": "Fifteen", "artista": "Blasterjaxx"}
    b = {"titulo": "fifteen ", "artista": "blasterjaxx"}
    c = {"titulo": "Outra", "artista": "X"}
    assert m.unicas([a, None, b, {"titulo": ""}, c]) == [a, c]
