"""Testes do economia-dados.py: leitura dos uids e do que falta liberar."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("economia", Path(__file__).resolve().parents[1] / "root" / "economia-dados.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_falta_so_o_que_esta_instalado_e_fora_da_lista():
    mapa = m.uids("package:com.termux uid:10299\npackage:io.github.rafaparise.arena uid:10307\npackage:x.y uid:10400\n")
    atual = m.liberados("Restrict background whitelisted UIDs: 1000 10299 \n")
    faltam, ausentes = m.plano(mapa, atual)
    assert faltam == {"io.github.rafaparise.arena": 10307}
    assert "com.ordoc.app" in ausentes and "com.termux" not in ausentes
