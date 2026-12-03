"""Testes do icones-linux.py: le os .desktop, escolhe o melhor arquivo e converte com as cores do Univo."""
import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def m():
    esp = importlib.util.spec_from_file_location("icones_linux", RAIZ / "icones-linux.py")
    mod = importlib.util.module_from_spec(esp)
    esp.loader.exec_module(mod)
    return mod


def test_le_o_icone_de_cada_programa_e_ignora_arquivo_ruim(m, tmp_path):
    (tmp_path / "a.desktop").write_text("[Desktop Entry]\nName=A\nIcon=alfa\n[Desktop Action x]\nIcon=outro\n", encoding="utf-8")
    (tmp_path / "b.desktop").write_bytes(b"\xff\xfe\x00quebrado")
    assert m.icones_do_menu([tmp_path]) == ["alfa"]


def test_escolhe_svg_e_depois_o_maior_png(m, tmp_path):
    for tam in ("48x48", "256x256"):
        d = tmp_path / "hicolor" / tam / "apps"
        d.mkdir(parents=True)
        Image.new("RGBA", (8, 8), (1, 2, 3, 255)).save(d / "alfa.png")
    assert "256x256" in str(m.indice([tmp_path])["alfa"])
    d = tmp_path / "hicolor" / "scalable" / "apps"
    d.mkdir(parents=True)
    (d / "alfa.svg").write_text("<svg/>", encoding="utf-8")
    assert m.indice([tmp_path])["alfa"].suffix == ".svg"


def test_usa_o_azul_do_univo(m, tmp_path):
    im = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
    im.paste((200, 30, 30, 255), (50, 50, 140, 140))
    im.save(tmp_path / "x.png")
    assert m._iu.univo(m.rasteriza(tmp_path / "x.png")).getpixel((96, 96)) == (0, 120, 212, 255)


def test_alto_falante_pixel_nas_cores_do_univo():
    import importlib.util
    spec = importlib.util.spec_from_file_location("il2", Path(__file__).resolve().parents[1] / "icones-linux.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    im = m.alto_falante(3)
    assert im.size == (192, 192)
    cores = {c for _, c in im.getcolors(1 << 16)}
    assert cores <= {(0, 0, 0, 0), (0, 120, 212, 255), (255, 255, 255, 255), (144, 144, 144, 255)}
    assert (0, 120, 212, 255) in cores and (255, 255, 255, 255) in cores
    assert (144, 144, 144, 255) in {c for _, c in m.alto_falante(0, mudo=True).getcolors(1 << 16)}


def test_simbolo_em_svg_de_pixels_segue_a_cor_do_tema():
    import importlib.util
    spec = importlib.util.spec_from_file_location("il3", Path(__file__).resolve().parents[1] / "icones-linux.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    svg = m.svg_de_pixels({(1, 0), (2, 0), (5, 3)})
    assert "M1 0h2v1h-2z" in svg and "M5 3h1v1h-1z" in svg
    assert 'class="ColorScheme-Text"' in svg and "currentColor" in svg and "crispEdges" in svg
