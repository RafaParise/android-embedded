"""Trava comum do irreversivel (06/12/2026): o Rafael digita `SIM ACAO DD/MM` num terminal; agente sem terminal para."""
import datetime
import os
import pathlib
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "confirmar-irreversivel.sh"


def _roda(tmp_path, resposta=None, acao="GRAVAR", tty=True):
    env = dict(os.environ, HOME=str(tmp_path), PATH="/usr/bin:/bin")  # o conftest esvazia o PATH
    if tty:
        arq = tmp_path / "tty"
        if resposta is not None:
            arq.write_text(resposta + "\n")
        env["CONFIRMAR_TTY"] = str(arq)
    else:
        env.pop("CONFIRMAR_TTY", None)
    # Popen (o conftest bloqueia subprocess.run para nenhum teste tocar no adb); este script nao chama adb
    with subprocess.Popen(["/bin/bash", str(SCRIPT), acao, "teste"], env=env, stdin=subprocess.DEVNULL, start_new_session=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as p:
        _, err = p.communicate(timeout=20)
    return p.returncode, err


def test_frase_certa_confirma_e_registra(tmp_path):
    rc, s = _roda(tmp_path, "SIM GRAVAR " + datetime.date.today().strftime("%d/%m"))
    assert rc == 0 and "Confirmado" in s
    assert "GRAVAR confirmado" in (tmp_path / ".local/state/irreversivel.log").read_text()


def test_frase_errada_ou_de_outro_dia_recusa(tmp_path):
    for resposta in ("sim gravar", "SIM GRAVAR 01/01" if datetime.date.today().strftime("%d/%m") != "01/01" else "SIM X", "SIM OUTRA"):
        rc, s = _roda(tmp_path, resposta)
        assert rc == 1 and "nada foi feito" in s, resposta


def test_sem_terminal_para_sem_ler_a_entrada_padrao(tmp_path):
    rc, s = _roda(tmp_path, tty=False)  # sessao nova: sem terminal de controle, como um agente
    assert rc == 3 and "terminal de verdade" in s


def test_gravar_a12_chama_a_trava_antes_de_gravar():
    texto = (SCRIPT.parent / "root" / "gravar-a12.sh").read_text()
    assert texto.index("confirmar-irreversivel.sh") < texto.index('"$SAM" flash')
