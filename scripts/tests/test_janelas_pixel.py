"""Testes do janelas-pixel.py: SVG valido, estados e pecas que o Aurorae pede, so as cores do tema."""
import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

spec = importlib.util.spec_from_file_location("jp", Path(__file__).resolve().parents[1] / "janelas-pixel.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_botoes_7x7_com_todos_os_estados():
    for nome, d in m.BOTOES.items():
        assert len(d) == 7 and all(len(l) == 7 for l in d), nome
        ids = {e.get("id") for e in ET.fromstring(m.botao(d))}
        assert {"active-center", "inactive-center", "hover-center", "pressed-center"} <= ids


def test_moldura_tem_as_pecas_e_so_as_cores_do_tema():
    svg = m.moldura()
    ids = {e.get("id") for e in ET.fromstring(svg)}
    for p in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
        assert {f"decoration-{p}", f"decoration-inactive-{p}"} <= ids
    assert set(re.findall(r'fill="(#[0-9a-f]+)"', svg)) <= {m.AZUL, m.PRETO, m.CINZA}
