"""Testes do botoes-e-ajustes.py: botao sem app fica fora, listas somam sem repetir, menu do desenvolvedor nunca e mexido."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("ba", Path(__file__).resolve().parents[1] / "root" / "botoes-e-ajustes.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_botao_sem_app_fica_fora():
    nomes, fora = m.lista_de_botoes({"br.kit.botoes/.TileCaptura"})
    assert "custom(br.kit.botoes/.TileCaptura)" in nomes and "Wifi" in nomes
    assert "br.kit.botoes/.TileSsh" in fora and not any("TileSsh" in n for n in nomes)


def test_nome_completo_e_curto():
    assert m.existe("br.kit.botoes/.TileSsh", {"br.kit.botoes/br.kit.botoes.TileSsh"})
    assert m.existe(m.KDE + "plugins.clipboard.ClipboardTileService", {m.KDE + "plugins.clipboard.ClipboardTileService"})


def test_somar():
    assert m.somar("null", ["a/b"]) == "a/b"
    assert m.somar("x/y:a/b", ["a/b", "c/d"]) == "x/y:a/b:c/d"


def test_nunca_mexe_no_menu_do_desenvolvedor_nem_repete_botao():
    assert all(k != "development_settings_enabled" for _, k, _ in m.AJUSTES)
    todos = [t for p in m.PAGINAS.values() for t in p]
    assert len(todos) == len(set(todos))
