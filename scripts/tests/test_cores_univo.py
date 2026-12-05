"""Testes do cores_univo.py: so azul da Samsung e fundo escuro mudam; tema claro e transparencia ficam."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("cu", Path(__file__).resolve().parents[1] / "root" / "cores_univo.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

T = """    resource 0x7f01 color/primaria
      () #ff0381fe
    resource 0x7f02 color/lista_background_color
      () #fffcfcfc
      (night) #ff171717
    resource 0x7f03 color/claro_background
      () #ff252525
    resource 0x7f04 color/vermelho
      () #ffff0000
    resource 0x7f05 color/azul_fraco
      () #663e91ff
    resource 0x7f06 color/system_accent1_500 PUBLIC
      () #ff007fac
    resource 0x7f07 dimen/x
      () #ff0381fe
"""


def test_trocas():
    assert m.trocas(T) == {"primaria": "#ff0078d4", "lista_background_color": "#ff000000", "azul_fraco": "#660078d4"}


def test_paleta():
    assert m.paleta(T) == {"system_accent1_500": "#ff0078d4"}
