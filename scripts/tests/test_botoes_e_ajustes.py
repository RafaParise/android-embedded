"""Testes do botoes-e-ajustes.py: botao sem app fica fora, listas somam sem repetir, menu do desenvolvedor nunca e mexido."""
import pathlib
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


def test_teto_do_aguarde_e_do_tamanho_da_acao():
    """08/12/2026: Termux morto no meio deixava o botao 5 min em "aguarde..."; agora local 1 min, servidor 2, PC 5."""
    t = (pathlib.Path(__file__).resolve().parents[2] / "apps" / "botoes" / "src" / "br" / "kit" / "botoes" / "TileTermux.java").read_text(encoding="utf-8")
    assert "protected long tetoMs()" in t and "return 60_000;" in t and "return 120_000;" in t and "return 300_000;" in t
    assert 'putLong("teto." + nome(), tetoMs())' in t, "o toque grava o teto do botao"
    assert 'p.getLong("teto." + nome, OCUPADO_MS)' in t, "o ocupado() le o teto gravado (5 min se faltar)"
