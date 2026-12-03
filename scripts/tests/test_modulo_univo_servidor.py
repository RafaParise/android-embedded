"""Testes do modo servidor no service.sh do modulo univo-sistema: decisao pelo aval do PC e pelo app da frente."""
import re
import subprocess
import time
from pathlib import Path

import pytest

SH = Path(__file__).resolve().parents[1] / "root" / "modulo-univo" / "service.sh"


def quer(tmp_path, aval, app="org.fossify.notes", jogo=False):
    texto = SH.read_text()
    func = re.search(r"servidor_quer\(\) \{.*?\n\}\n", texto, re.S).group(0)
    pesados = re.search(r'^PESADOS=.*$', texto, re.M).group(0)
    f = tmp_path / "aval"
    if aval is not None:
        f.write_text(aval)
    mj = tmp_path / "modo-jogo"
    if jogo:
        mj.write_text("1")
    script = f'AVAL="{f}"\nJOGO="{mj}"\n{pesados}\n{func}servidor_quer "{app}"\n'
    # o conftest bloqueia subprocess.run (adb); Popen sem adb e permitido. PATH explicito porque o teste zera o PATH.
    p = subprocess.Popen(["/bin/sh", "-c", script], stdout=subprocess.PIPE, text=True, env={"PATH": "/usr/bin:/bin"})
    return p.communicate(timeout=10)[0].strip()


def test_aval_novo_e_ativo_liga(tmp_path):
    assert quer(tmp_path, f"ts={int(time.time())} ativo=1") == "1"


@pytest.mark.parametrize("aval", [None, "ts=100 ativo=1", f"ts={int(time.time())} ativo=0", "lixo"])
def test_sem_aval_velho_pausado_ou_quebrado_desliga(tmp_path, aval):
    assert quer(tmp_path, aval) == "0"


def test_app_pesado_na_frente_desliga(tmp_path):
    assert quer(tmp_path, f"ts={int(time.time())} ativo=1", "io.github.rafaparise.arena") == "0"


def test_lista_de_pesados_igual_a_do_pc():
    import json
    conf = Path.home() / "Projetos" / "univo-unificado" / "servidor.json"
    if not conf.exists():
        pytest.skip("univo-unificado ausente")
    pesados = re.search(r'^PESADOS="(.*)"$', SH.read_text(), re.M).group(1).split()
    assert sorted(pesados) == sorted(json.loads(conf.read_text())["cel_pesados"])


def test_modo_jogo_desliga_o_servidor(tmp_path):
    assert quer(tmp_path, f"ts={int(time.time())} ativo=1", jogo=True) == "0"


def test_minuto_de_uso_leva_bateria_e_temperatura():
    t = SH.read_text()
    assert '\\"bateria\\":$bat' in t and '\\"temp_dc\\":$tc' in t
    assert "/sys/class/power_supply/battery/capacity" in t
