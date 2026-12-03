"""Testes do icones_desenho.py: todo desenho sai, tem tamanho certo, so as 4 cores e nao fica vazio."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("icones_desenho", Path(__file__).resolve().parents[1] / "icones_desenho.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.mark.parametrize("nome", list(m.ICONES) + list(m.NO_PC))
def test_desenho_valido(nome):
    g = m.desenhar(nome)
    assert len(g) == m.LADO and all(len(x) == m.LADO for x in g)
    cores = [c for linha in g for c in linha]
    assert set(cores) <= set(m.CORES)
    assert 25 < sum(c != "p" for c in cores) < m.MIOLO ** 2 + 1


def test_pixels_perfeitos():
    pytest.importorskip("PIL.Image")
    im = m.png("com.termux")
    assert im.size == (192, 192)
    for y in range(0, 192, 8):
        for x in range(0, 192, 8):
            assert len(set(im.crop((x, y, x + 8, y + 8)).getdata())) == 1


def test_app_sem_desenho_ganha_a_inicial():
    assert m.desenhar("app.desconhecido", "Banco") == m.desenhar("outro.app", "Bola")
    assert m.desenhar("app.desconhecido", "Banco") != m.desenhar("outro.app", "Casa")
