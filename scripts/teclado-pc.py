#!/usr/bin/env python3
"""Teclado e/ou mouse do PC no celular (scrcpy em modo HID, sem espelhar a tela). Mesmo efeito do atalho
"Teclado e mouse do PC no celular.cmd" da area de trabalho, mas sem menu: o botao do painel rapido do A12 chama pela
ponte (acoes teclado-pc-*). 29/11/2026, pedido do Rafael.

O celular ve o teclado/mouse do PC como USB de verdade. Via: cabo, DMZ ou Tailscale (adb-remoto.py garantir). Com o
teclado, o Samsung Keyboard volta a ser o padrao (com outro teclado a One UI nao aplica o layout Brasileiro). Com o
mouse: clique na janelinha do PC para prender; Alt esquerdo solta e devolve ao PC.

  python scripts/teclado-pc.py teclado|mouse|ambos   abre a janelinha (fecha a anterior)
  python scripts/teclado-pc.py parar                 fecha
  python scripts/teclado-pc.py status                diz se esta aberto
"""
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LINUX = os.name != "nt"  # 30/11/2026: o PC roda Linux (Bazzite); no Windows tudo segue como estava
SCRCPY = (Path(shutil.which("scrcpy") or "/home/linuxbrew/.linuxbrew/bin/scrcpy") if LINUX else
          Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
          / "Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe" / "scrcpy-win64-v5.0.1" / "scrcpy.exe")
SAMSUNG = "com.samsung.android.honeyboard/.service.HoneyBoardService"
MODOS = {  # teclado, mouse, titulo da janela
    "teclado": ("uhid", "disabled", "Teclado do PC no celular - clique aqui para digitar no celular"),
    "mouse": ("disabled", "uhid", "Mouse no celular - Alt esquerdo solta o mouse"),
    "ambos": ("uhid", "uhid", "Teclado e mouse no celular - Alt esquerdo solta o mouse"),
}
SEM_JANELA = 0x08000000


def _roda(cmd, timeout=40):
    try:
        extra = {} if LINUX else {"creationflags": SEM_JANELA}
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, stdin=subprocess.DEVNULL, **extra)
    except (OSError, subprocess.TimeoutExpired):
        return None


def alvo_adb(saida_devices):
    """Primeiro aparelho 'device' da saida do `adb devices` (o adb-remoto ja escolheu o melhor caminho)."""
    for linha in saida_devices.splitlines()[1:]:
        partes = linha.split()
        if len(partes) >= 2 and partes[1] == "device":
            return partes[0]
    return ""


# 29/11/2026: o parar() matava TODOS os scrcpy (taskkill /IM), derrubando a webcam, o espelho e a gravacao do microfone
# (microfone-bt.py tambem usa --no-video). Agora so o scrcpy DESTE script: o que tem --no-video E o titulo de uma das
# janelinhas de MODOS na linha de comando (lida pelo CIM do Windows). O PID nao serve: quem abre e' o wscript do .vbs.
TITULOS = tuple(t for _, _, t in MODOS.values())


def pids_do_teclado(linhas):
    """De linhas 'PID<tab>linha de comando' dos scrcpy.exe: os PIDs que sao a janelinha do teclado/mouse. Pura (testada)."""
    pids = []
    for linha in linhas.splitlines():
        pid, _, cmd = linha.partition("\t")
        if pid.strip().isdigit() and "--no-video" in cmd and any(t in cmd for t in TITULOS):
            pids.append(pid.strip())
    return pids


def _scrcpy_do_teclado():
    if LINUX:  # `ps` no formato 'PID<tab>linha de comando', so os scrcpy (o nome do programa e' o 1o campo)
        r = _roda(["ps", "-eo", "pid=,args="])
        linhas = []
        for l in (r.stdout if r else "").splitlines():
            pid, _, cmd = l.strip().partition(" ")
            if os.path.basename(cmd.split(" ", 1)[0]) == "scrcpy":
                linhas.append(pid + "\t" + cmd.strip())
        return pids_do_teclado("\n".join(linhas))
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='scrcpy.exe'\" | "
          "ForEach-Object { [string]$_.ProcessId + [char]9 + $_.CommandLine }")
    r = _roda(["powershell", "-NoProfile", "-Command", ps])
    return pids_do_teclado(r.stdout or "") if r else []


def rodando():
    return bool(_scrcpy_do_teclado())


def parar():
    for pid in _scrcpy_do_teclado():
        if LINUX:
            try:
                os.kill(int(pid), signal.SIGTERM)
            except (OSError, ValueError):
                pass
        else:
            _roda(["taskkill", "/PID", pid, "/F"])


def main(args):
    modo = args[0] if args else ""
    if modo == "status":
        print("Teclado/mouse do PC no celular: " + ("aberto" if rodando() else "fechado"))
        return 0
    if modo == "parar":
        parar()
        print("Teclado/mouse do PC no celular: fechado (tudo volta ao PC).")
        return 0
    if modo not in MODOS:
        print((__doc__ or "").strip())
        return 2
    if not SCRCPY.exists():
        print("Nao achei o scrcpy no PC. Peca ao Claude: reinstala o scrcpy.")
        return 1
    # 29/11/2026: --manter-viva = nao derruba a conexao sem fio que a webcam/espelho estao usando por haver via melhor
    _roda([sys.executable, "-B", str(AQUI / "adb-remoto.py"), "garantir", "--manter-viva"], timeout=60)
    r = _roda(["adb", "devices"])
    alvo = alvo_adb(r.stdout if r else "")
    if not alvo:
        print("Celular fora do adb: ligue o cabo, o hub da DMZ ou a Tailscale do celular e tente de novo.")
        return 1
    parar()
    tec, mou, titulo = MODOS[modo]
    if tec == "uhid":
        _roda(["adb", "-s", alvo, "shell", "ime", "set", SAMSUNG])
    pasta = SCRCPY.parent
    if LINUX:
        subprocess.Popen([str(SCRCPY), "-s", alvo, "--no-video", "--no-audio", "--keyboard=" + tec, "--mouse=" + mou,
                          "--window-title", titulo, "--window-width", "560", "--window-height", "110", "--always-on-top"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        print("Aberto no PC (%s, celular em %s): %s." % (modo, "cabo" if ":" not in alvo else "rede", titulo))
        return 0
    subprocess.Popen(["wscript.exe", str(pasta / "scrcpy-noconsole.vbs"), "-s", alvo, "--no-video", "--no-audio",
                      "--keyboard=" + tec, "--mouse=" + mou, "--window-title", titulo, "--window-width", "560",
                      "--window-height", "110", "--always-on-top"], cwd=str(pasta), stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x00000008 | 0x00000200)
    print("Aberto no PC (%s, celular em %s): %s." % (modo, "cabo" if ":" not in alvo else "rede", titulo))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
