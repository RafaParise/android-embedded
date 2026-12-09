"""Testes do modulo a12-maximo (08/12/2026) com o painel, a bateria e o amixer FALSOS. Nada vai ao celular."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "root" / "modulo-maximo" / "maximo.sh"


def rodar(tmp, brilho, temp, modo="uma-volta", cfg=None, amixer_valor=None):
    (tmp / "b").write_text(str(brilho))
    (tmp / "t").write_text(str(temp))
    (tmp / "cfg").mkdir(exist_ok=True)
    for k, v in (cfg or {}).items():
        (tmp / "cfg" / k).write_text(v)
    env = {**os.environ, "PATH": "/usr/bin:/bin", "MAX_BRILHO": str(tmp / "b"), "MAX_TEMP": str(tmp / "t"), "MAX_CFG": str(tmp / "cfg"),
           "MAX_LOG": str(tmp / "log")}
    if amixer_valor is not None:
        am = tmp / "amixer"
        (tmp / "vol").write_text(str(amixer_valor))
        am.write_text(f"""#!/bin/sh
case "$3 $4" in
  "cget numid=143") echo "  : values=$(cat {tmp}/vol)" ;;
  "cset numid=143") echo "$5" > {tmp}/vol; echo "143=$5" >> {tmp}/chamadas ;;
  "cset numid=162") echo "162=$5" >> {tmp}/chamadas ;;
esac
""")
        am.chmod(0o755)
        env["MAX_AMIXER"] = str(am)
    pr = subprocess.Popen(["/bin/sh", str(SCRIPT), modo], env=env)
    assert pr.wait(timeout=20) == 0
    return (tmp / "b").read_text().strip()


def test_barra_no_maximo_vira_modo_sol(tmp_path):
    assert rodar(tmp_path, 255, 390) == "306"


def test_barra_abaixo_do_maximo_nao_mexe(tmp_path):
    assert rodar(tmp_path, 254, 390) == "254"
    assert rodar(tmp_path, 120, 390) == "120"


def test_bateria_quente_nao_reforca_e_desfaz(tmp_path):
    assert rodar(tmp_path, 255, 445) == "255"
    assert rodar(tmp_path, 306, 445) == "255"
    assert "sem reforco" in (tmp_path / "log").read_text()


def test_brilho_off_nao_mexe(tmp_path):
    assert rodar(tmp_path, 255, 390, cfg={"brilho": "off"}) == "255"


def test_som_liga_o_limitador_antes_de_subir(tmp_path):
    rodar(tmp_path, 100, 390, modo="som", amixer_valor=118)
    ch = (tmp_path / "chamadas").read_text().split()
    assert ch == ["162=on", "143=130"]


def test_som_tem_teto_e_off(tmp_path):
    rodar(tmp_path, 100, 390, modo="som", cfg={"som": "167"}, amixer_valor=118)
    assert (tmp_path / "vol").read_text().strip() == "150"
    (tmp_path / "chamadas").unlink()
    rodar(tmp_path, 100, 390, modo="som", cfg={"som": "off"}, amixer_valor=118)
    assert not (tmp_path / "chamadas").exists()


def test_som_ja_no_alvo_nao_reescreve(tmp_path):
    rodar(tmp_path, 100, 390, modo="som", amixer_valor=130)
    assert not (tmp_path / "chamadas").exists()
