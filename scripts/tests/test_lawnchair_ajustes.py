"""Testes do lawnchair-ajustes.py: ida e volta do DataStore e tipos."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("la", Path(__file__).resolve().parents[1] / "root" / "lawnchair-ajustes.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_ida_e_volta():
    d = {"a": m.valor("true"), "hotseat_mode": m.valor("disabled"), "fator": m.valor("0.5"), "longo": b"\x2a\x7f" + b"x" * 200}
    assert m.de_bytes(m.para_bytes(d)) == d


def test_bytes_reais_do_aparelho():
    b = bytes.fromhex("0a230a1d6c65676163795f706f7075705f6f7074696f6e735f6d6967726174656412020801")
    assert m.de_bytes(b) == {"legacy_popup_options_migrated": b"\x08\x01"} and m.para_bytes(m.de_bytes(b)) == b
