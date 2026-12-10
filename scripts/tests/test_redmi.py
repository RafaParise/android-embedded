"""Testes da porta única do Redmi 9i (scripts/redmi.py): acha o Redmi pelo modelo, nunca o A12."""
import importlib.util
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "redmi.py"


@pytest.fixture(scope="module")
def redmi():
    spec = importlib.util.spec_from_file_location("redmi", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DEVICES = """List of devices attached
SERIALREDMI01          device usb:3-1 product:dandelion_in model:M2006C3LII device:dandelion transport_id:35
10.0.10.50:5555        device product:a12ub model:SM_A125M device:a12 transport_id:25
"""


def test_acha_o_redmi_e_ignora_o_a12(redmi):
    assert redmi.achar_serial(DEVICES) == "SERIALREDMI01"


def test_sem_redmi_devolve_none(redmi):
    so_a12 = "List of devices attached\n10.0.10.50:5555 device product:a12ub model:SM_A125M device:a12\n"
    assert redmi.achar_serial(so_a12) is None


def test_redmi_sem_autorizacao_nao_conta(redmi):
    assert redmi.achar_serial("SERIALREDMI01 unauthorized usb:3-1 model:M2006C3LII\n") is None


def test_cabo_vem_antes_do_wifi(redmi):
    dois = ("192.168.0.9:5555 device product:dandelion_in model:M2006C3LII\n"
            "SERIALREDMI01 device usb:3-1 product:dandelion_in model:M2006C3LII\n")
    assert redmi.achar_serial(dois) == "SERIALREDMI01"


def test_desligar_modo_dev_exige_sim(redmi, monkeypatch):
    monkeypatch.setattr(redmi, "serial", lambda: "SERIALREDMI01")
    with pytest.raises(SystemExit):
        redmi.main(["modo-dev-desligar"])


def test_opcao_marcada_le_so_os_titulos(redmi):
    nos = [{"texto": "TikTok", "marcado": True, "centro": (0, 0)},
           {"texto": "Nenhuma restrição", "marcado": False, "centro": (0, 0)},
           {"texto": "Restringir atividade em segundo plano", "marcado": True, "centro": (0, 0)}]
    assert redmi.opcao_marcada(nos) == "Restringir atividade em segundo plano"
    assert redmi.opcao_marcada([]) is None


def test_ajustes_nao_tem_o_que_o_miui_volta_no_boot(redmi):
    chaves = [c for _, c, _ in redmi.AJUSTES]
    assert "send_action_app_error" not in chaves and "stay_on_while_plugged_in" in chaves
