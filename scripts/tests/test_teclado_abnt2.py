"""Testes do teclado-abnt2.py: junta o Generic.kcm (FULL) com o layout brasileiro (OVERLAY) do proprio Android."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("teclado_abnt2", Path(__file__).resolve().parents[1] / "root" / "teclado-abnt2.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

GENERIC = """# comentario
type FULL

key A {
    label:                              'A'
    base:                               'a'
    shift, capslock:                    'A'
}

key SEMICOLON {
    label:                              ';'
    base:                               ';'
    shift:                              ':'
}

key SPACE {
    label:                              ' '
    base:                               ' '
}
"""
BR = """type OVERLAY

map key 86 PLUS
map key 89 RO

key SEMICOLON {
    label:                              '\\u00c7'
    base:                               '\\u00e7'
    shift, capslock:                    '\\u00c7'
}

key RO {
    label:                              '/'
    base:                               '/'
    shift:                              '?'
}
"""


def test_tecla_do_brasileiro_substitui_a_do_generic_e_o_resto_fica():
    s = m.juntar(GENERIC, BR)
    assert s.count("key SEMICOLON {") == 1
    bloco = s.split("key SEMICOLON {")[1].split("}")[0]
    assert "\\u00e7" in bloco and "':'" not in bloco
    assert "key A {" in s and "key SPACE {" in s


def test_tecla_nova_entra_e_os_remapeamentos_vem_antes_das_teclas():
    s = m.juntar(GENERIC, BR)
    assert "key RO {" in s
    assert s.index("map key 86 PLUS") < s.index("key A {")
    assert "map key 89 RO" in s


def test_resultado_e_FULL_e_sem_OVERLAY():
    s = m.juntar(GENERIC, BR)
    assert "type FULL" in s and "OVERLAY" not in s


def test_blocos(texto=GENERIC):
    assert [n for n, _ in m.blocos(texto)] == ["A", "SEMICOLON", "SPACE"]
