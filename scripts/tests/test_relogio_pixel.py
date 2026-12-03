"""Testes do relogio-pixel.py: arquivos do widget e letras que ele usa existem na fonte."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("relogio_pixel", Path(__file__).resolve().parents[1] / "relogio-pixel.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_arquivos(tmp_path):
    m.gravar(tmp_path)
    assert json.loads((tmp_path / "metadata.json").read_text())["KPlugin"]["Id"] == m.ID
    q = (tmp_path / "contents/ui/main.qml").read_text()
    assert q.count("{") == q.count("}") and "%%" not in q
    assert "Text {" not in q and "Image" not in q


def test_fonte_tem_tudo_que_o_relogio_escreve():
    assert set("0123456789:/-+DOMSEGTERQUAQUISEXSABJANFEVMARABRMAIJUNJULAGOSETOUTNOVDEZ") <= set(m.F35)
    assert all(len(v) == 5 for v in m.F35.values())
