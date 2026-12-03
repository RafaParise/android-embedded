"""Testes das acoes do PC que os botoes do painel rapido do A12 chamam (29/11/2026): pc-suspender.py e teclado-pc.py."""
import importlib.util
import pathlib

import pytest

PASTA = pathlib.Path(__file__).resolve().parent.parent


def carrega(nome):
    spec = importlib.util.spec_from_file_location(nome.replace("-", "_"), str(PASTA / (nome + ".py")))
    assert spec and spec.loader
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def susp():
    return carrega("pc-suspender")


@pytest.fixture
def tec():
    return carrega("teclado-pc")


def test_suspende_sem_copia(susp):
    assert susp.motivo_para_nao_suspender([("explorer.exe", "C:\\Windows\\explorer.exe"),
                                           ("python.exe", "python ponte-pc.py --porta 20130")]) == ""


def test_recusa_com_robocopy(susp):
    assert "robocopy" in susp.motivo_para_nao_suspender([("robocopy.exe", "robocopy C:\\ D:\\")])


def test_recusa_com_script_de_clone_ou_backup(susp):
    assert "clone" in susp.motivo_para_nao_suspender([("powershell.exe", "powershell -File C:\\x\\27_Kodak_Clone.ps1")])
    assert "backup" in susp.motivo_para_nao_suspender([("python.exe", "python backup-drive.py --aplicar")])


def test_navegador_com_palavra_na_url_nao_barra(susp):
    assert susp.motivo_para_nao_suspender([("firefox.exe", "firefox https://exemplo.test/backup")]) == ""


def test_o_proprio_suspender_nao_se_barra(susp):
    assert susp.motivo_para_nao_suspender([("python.exe", "python -B pc-suspender.py --testar backup")]) == ""


def test_lista_vazia_de_processos_recusa(susp):
    """29/11/2026: nao leu os processos = recusa (a trava nao pode falhar aberta)."""
    assert "nao consegui" in susp.motivo_para_nao_suspender([])


def test_pythonw_e_py_tambem_barram(susp):
    assert "backup" in susp.motivo_para_nao_suspender([("pythonw.exe", "pythonw backup-drive.py")])
    assert "clone" in susp.motivo_para_nao_suspender([("py.exe", "py -3 clone-sd.py")])


def test_espera_nao_usa_timeout_que_precisa_de_console(susp, monkeypatch):
    abertos = []
    monkeypatch.setattr(susp, "_processos", lambda: [("explorer.exe", "explorer")])
    monkeypatch.setattr(susp.subprocess, "Popen", lambda cmd, **kw: abertos.append(cmd))
    monkeypatch.setattr(susp.sys, "platform", "win32")  # 30/11/2026: este cenario e' o do Windows (o Linux usa o KDE)
    assert susp.main([]) == 0
    linha = abertos[0][-1]
    assert "timeout" not in linha and linha.startswith("ping -n %d 127.0.0.1" % (susp.ESPERA_S + 1))


def test_parar_do_teclado_so_mata_a_janelinha_dele(tec):
    """29/11/2026: webcam, espelho e microfone (tambem --no-video) ficam vivos."""
    titulo = tec.MODOS["teclado"][2]
    linhas = ("101\tscrcpy.exe -s X --no-video --no-audio --keyboard=uhid --window-title \"%s\"\n"
              "202\tscrcpy.exe -s X --video-source=camera --window-title Webcam\n"
              "303\tscrcpy.exe --no-video --no-playback --audio-source=mic --record=a.wav\n"
              "404\tscrcpy.exe -s X --window-title Espelho\n" % titulo)
    assert tec.pids_do_teclado(linhas) == ["101"]
    assert tec.pids_do_teclado("") == []


def test_alvo_adb_pega_o_primeiro_pronto(tec):
    saida = "List of devices attached\n10.0.10.50:5555\toffline\n100.64.0.2:5555\tdevice\nR58N\tdevice\n"
    assert tec.alvo_adb(saida) == "100.64.0.2:5555"
    assert tec.alvo_adb("List of devices attached\n") == ""


def test_teclado_modo_errado_mostra_ajuda(tec, capsys):
    assert tec.main(["qualquer"]) == 2
    assert "teclado|mouse|ambos" in capsys.readouterr().out


def test_modos_cobrem_o_menu_do_atalho(tec):
    assert tec.MODOS["teclado"][:2] == ("uhid", "disabled")
    assert tec.MODOS["mouse"][:2] == ("disabled", "uhid")
    assert tec.MODOS["ambos"][:2] == ("uhid", "uhid")
