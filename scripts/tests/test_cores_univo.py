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


def test_barra_azul_pinta_o_tint_da_barra_e_mantem_o_alfa():
    """03/12/2026: o SystemUI pinta os icones da barra por cima (tint): a cor do desenho e ignorada; quem manda e esta cor."""
    b = m.barra_azul()
    assert b["light_mode_icon_color_single_tone"] == "#ff0078d4"
    assert b["light_mode_icon_color_dual_tone_fill"] == "#ff0078d4"
    assert b["light_mode_icon_color_dual_tone_background"] == "#4d0078d4"
    assert b["light_mode_battery_icon_color_dual_tone_background"] == "#660078d4"
    assert not any(k.startswith("dark_mode") for k in b), "fundo claro (icone escuro) fica como a Samsung fez"
