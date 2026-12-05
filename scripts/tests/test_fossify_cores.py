"""Testes do fossify-cores.py (so a montagem do Prefs.xml; nada toca o celular)."""
import importlib.util
import pathlib
import xml.etree.ElementTree as ET

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "fossify-cores.py"
spec = importlib.util.spec_from_file_location("fossify_cores", SCRIPT)
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)


def _mapa(xml):
    return {e.get("name"): e.get("value") for e in ET.fromstring(xml.split("?>", 1)[1])}


def test_cores_entram_e_as_outras_chaves_ficam():
    antes = ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n"
             '    <boolean name="was_local_account_initialized" value="true" />\n'
             '    <int name="text_color" value="123" />\n</map>\n')
    m = _mapa(fc.com_cores(antes))
    assert m["was_local_account_initialized"] == "true"
    assert m["text_color"] == "-1" and m["background_color"] == "-16777216" and m["primary_color_2"] == "-16746284"
    assert m["is_using_system_theme"] == "false"
    assert "app_icon_color" not in m          # trocar a cor do icone troca o atalho do app (alias)


def test_sem_arquivo_ou_vazio_vira_xml_valido():
    for antes in ("", "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map />\n"):
        m = _mapa(fc.com_cores(antes))
        assert len(m) == len(fc.CORES) + len(fc.BOOLEANOS)


def test_azul_e_o_do_univo():
    assert fc.AZUL & 0xFFFFFFFF == 0xFF0078D4 and fc.PRETO & 0xFFFFFFFF == 0xFF000000
