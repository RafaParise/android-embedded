"""Testes do fonte_univo.py (fonte desenhada por codigo): cobertura do portugues e a variante de largura fixa (Termux)."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("fonte_univo", Path(__file__).resolve().parents[1] / "root" / "fonte_univo.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

PORTUGUES = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZáàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ.,;:!?()[]{}/-_+=*%$#@&'\"<>|~^`ºª°"


def test_tem_todas_as_letras_do_portugues_e_os_numerais():
    letras = m.letras()
    faltam = [c for c in PORTUGUES if c not in letras]
    assert not faltam, faltam


def test_maiuscula_e_minuscula_sao_desenhos_diferentes():
    letras = m.letras()
    iguais = [c for c in "abcdefghijklmnopqrstuvwxyz" if letras[c] == letras[c.upper()]]
    assert not iguais, iguais


def test_mono_tem_a_mesma_largura_para_tudo():
    letras = m.letras()
    larguras = {m.largura(c, p, mono=True)[1] for c, p in letras.items()}
    assert larguras == {6}


def test_proporcional_continua_com_digitos_fixos_e_letras_variaveis():
    letras = m.letras()
    assert m.largura("1", letras["1"])[1] == m.largura("8", letras["8"])[1] == 6
    assert m.largura("i", letras["i"])[1] < m.largura("m", letras["m"])[1]


def test_no_mono_nada_passa_da_celula():
    letras = m.letras()
    for c, p in letras.items():
        dx, av = m.largura(c, p, mono=True)
        assert all(0 <= x + dx <= 4 for x, _ in p), c
