"""Testes do comando `sentinela` do Termux (bash de verdade, python falso que so dorme). Nada toca rede nem aparelho."""
import os
import pathlib
import signal
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "celular-kit" / "bin" / "sentinela"


def roda(args, env):
    # o conftest bloqueia subprocess.run (adb); Popen sem adb e permitido
    p = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.communicate(timeout=20)[0]


def test_nao_sobe_segunda_copia_sem_o_pid(tmp_path):
    """03/12/2026: uma copia subida a mao (sem o arquivo de pid) e outra do Termux:Boot rodaram juntas a noite toda."""
    home, bin_ = tmp_path / "home", tmp_path / "bin"
    (home / "univo-sync").mkdir(parents=True)
    bin_.mkdir()
    (home / "univo-sync" / "sentinela_a12.py").write_text("")
    (bin_ / "python").write_text('#!/bin/bash\nexec -a "python $*" sleep 60\n')
    (bin_ / "python").chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{bin_}:/usr/bin:/bin"}
    vivos = []
    try:
        primeira = roda(["/bin/bash", str(SCRIPT), "ligar"], env)
        assert "ligado" in primeira
        pid = home / ".cache" / "sentinela" / "sentinela.pid"
        vivos.append(int(pid.read_text()))
        pid.unlink()  # como a copia subida a mao: sem o arquivo de pid
        segunda = roda(["/bin/bash", str(SCRIPT), "ligar"], env)
        assert "ja esta ligado" in segunda
        achados = roda(["pgrep", "-f", f"{home}/univo-sync/sentinela_a12.py --intervalo"], env).split()
        vivos += [int(p) for p in achados]
        assert len(set(achados)) == 1
    finally:
        for p in set(vivos):
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass
