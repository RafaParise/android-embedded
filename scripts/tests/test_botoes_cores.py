"""Regra do Rafael (05/12/2026) para os botoes do painel rapido: AZUL (STATE_ACTIVE) so em botao de liga/desliga que
esta LIGADO; botao de acao (sem chave: Captura, Volume, Bloquear, Univo, comandos do PC) fica cinza sempre."""
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "apps" / "botoes" / "src" / "br" / "kit" / "botoes"
ACOES = ["TileCaptura.java", "Volume.java", "TileBloquear.java", "TileUnivo.java"]


def test_botao_de_acao_nunca_fica_azul():
    for nome in ACOES:
        assert "STATE_ACTIVE" not in (SRC / nome).read_text(encoding="utf-8"), nome


def test_comando_do_pc_sem_chave_fica_cinza_mesmo_esperando():
    s = (SRC / "TileTermux.java").read_text(encoding="utf-8")
    ramo = s.split("if (alternavel()) {", 1)[1].split("t.updateTile();", 1)[0]
    alternavel, acao = ramo.split("} else {", 1)
    assert "ligado ? Tile.STATE_ACTIVE : Tile.STATE_INACTIVE" in alternavel
    assert "STATE_ACTIVE" not in acao and "STATE_INACTIVE" in acao


def test_azul_so_quando_ligado_nos_de_chave():
    for nome in ["TileLanterna.java", "TileBrilhoMinimo.java", "TilePisca.java", "TileGravar.java", "TileAjuste.java"]:
        s = (SRC / nome).read_text(encoding="utf-8")
        for linha in re.findall(r"setState\(([^;]*)\);", s):
            assert "STATE_ACTIVE" not in linha or "?" in linha, (nome, linha)


def test_vigia_automatico_nao_mostra_aviso():
    s = (SRC / "ResultadoTermux.java").read_text(encoding="utf-8")
    assert 'nome.endsWith("-vigia")' in s.split("boolean silencioso", 1)[1].split(";", 1)[0]


def test_icones_dos_botoes_sao_pixel_art_por_codigo():
    """05/12/2026 (Rafael): os icones dos botoes (inclusive os do desenvolvedor) desenhados por codigo, 13x13."""
    import sys as _s
    _s.path.insert(0, str(SRC.parents[3]))
    import icones_tiles as t
    pasta = SRC.parents[3] / "res" / "drawable"
    for xml in pasta.glob("ic_*.xml"):
        nome = xml.stem[3:]
        assert nome in t.todos(), f"{xml.name} sem desenho por codigo"
        assert xml.read_text(encoding="utf-8") == t.vetor(nome), f"{xml.name} desatualizado: rode icones_tiles.py"


# --- 05/12/2026: "a telemetria tem que saber a mensagem que apareceu e a falha" ---
def test_resultado_registra_a_frase_e_o_historico():
    s = (SRC / "ResultadoTermux.java").read_text(encoding="utf-8")
    assert '"resultado " + nome + ": codigo " + codigo + ": " + linha' in s        # a frase vai ao log, nao so o codigo
    assert '"historico.log"' in s and "getExternalFilesDir" in s
    assert "if (!silencioso || codigo != 0) historico(" in s                     # falha de vigia tambem fica


def test_avisos_de_falha_dos_outros_botoes_vao_ao_historico():
    for nome in ("BrilhoMinimo.java", "GravadorService.java", "TileTermux.java", "Termux.java", "TileAjuste.java",
                 "TileUnivo.java"):
        assert "ResultadoTermux.historico(" in (SRC / nome).read_text(encoding="utf-8"), nome


def test_cabo_sem_cabo_plugado_fica_cinza():
    s = (SRC / "TileCabo.java").read_text(encoding="utf-8")
    i = s.index("} else if (ip.isEmpty()) {")
    assert "STATE_INACTIVE" in s[i:i + 120] and '"sem cabo"' in s[i:i + 120]
    assert '!desligado && !ip.isEmpty()' in s
