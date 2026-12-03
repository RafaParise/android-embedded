#!/usr/bin/env python3
"""Suspende o PC (S3) a pedido do celular: o botao "Suspender PC" do painel rapido do A12 chama pela ponte (acao
pc-suspender). Mesmo comando do atalho "Suspender PC (Moonlight acorda).cmd" da area de trabalho: o Wi-Fi fica de
guarda e o Moonlight ou o ligar-pc do celular acordam o PC (a hibernacao esta desligada).

29/11/2026, pedido do Rafael. A suspensao comeca 8 s DEPOIS da resposta, para a ponte responder ao celular antes de
dormir. TRAVA: recusa enquanto houver copia, clonagem ou backup rodando (robocopy, dism, wbadmin, clone da Kodak,
copia do celular...), porque suspender no meio estraga a copia.

  python scripts/pc-suspender.py            suspende em 8 s (se nada importante estiver rodando)
  python scripts/pc-suspender.py --testar   so diz se suspenderia e por que (nao suspende)
"""
import subprocess
import sys

ESPERA_S = 8
# nome do processo (minusculo) ou trecho da linha de comando que barra a suspensao
PROCESSOS_QUE_BARRAM = {"robocopy.exe", "dism.exe", "wbadmin.exe", "xcopy.exe", "rclone.exe", "reflect.exe",
                        "macriumservice.exe", "veeam.endpoint.service.exe"}
TRECHOS_QUE_BARRAM = ("clone", "backup", "copia-a12", "restaurar", "sd-adotar", "atualizar")
# Linux (30/11/2026): os nomes vem do /proc com ".exe" acrescentado, para as mesmas regras valerem nos dois sistemas
PROCESSOS_QUE_BARRAM |= {"rsync.exe", "dd.exe", "rpm-ostree.exe", "freshclam.exe"}


def _processos_linux():
    """(nome, linha de comando) pelo /proc; o nome ganha ".exe" (python3 -> python3.exe) para casar com as listas."""
    import os
    saida = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open("/proc/%s/comm" % pid, encoding="utf-8", errors="replace") as f:
                nome = f.read().strip().lower()
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except OSError:
            continue
        saida.append((nome + ".exe", cmd))
    return saida


def _processos():
    """(nome, linha de comando) de cada processo, pelo CIM do Windows. Lista vazia se nao der para ler."""
    if sys.platform.startswith("linux"):
        return _processos_linux()
    ps = ("Get-CimInstance Win32_Process | ForEach-Object { $_.Name + [char]9 + $_.CommandLine }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=40, creationflags=0x08000000)
    except (OSError, subprocess.TimeoutExpired):
        return []
    if r.returncode != 0:  # 29/11/2026: saida de um PowerShell que falhou nao e' a lista inteira: trata como "nao li"
        return []
    saida = []
    for linha in (r.stdout or "").splitlines():
        nome, _, cmd = linha.partition("\t")
        saida.append((nome.strip().lower(), cmd.strip()))
    return saida


def motivo_para_nao_suspender(processos):
    """Texto curto do que impede (ou "" se pode suspender). Pura: recebe a lista de (nome, linha de comando)."""
    # 29/11/2026: a trava falhava ABERTA (lista vazia = "nada rodando" = suspendia no meio de uma copia). Sem conseguir ler
    # os processos, RECUSA: um Windows de verdade nunca tem a lista vazia.
    if not processos:
        return "nao consegui ler a lista de processos do PC"
    for nome, cmd in processos:
        if nome in PROCESSOS_QUE_BARRAM:
            return "%s esta rodando" % nome
        baixo = cmd.lower()
        # so scripts (powershell/python/cmd): um navegador com "backup" na URL nao barra
        # 29/11/2026: + pythonw/py/pyw (as tarefas agendadas do projeto rodam no pythonw, sem console)
        if nome in ("powershell.exe", "pwsh.exe", "python.exe", "python3.exe", "pythonw.exe", "py.exe", "pyw.exe", "cmd.exe",
                    "bash.exe", "sh.exe"):  # bash/sh: Linux
            if "pc-suspender" in baixo:
                continue
            for t in TRECHOS_QUE_BARRAM:
                if t in baixo:
                    return "script de %s rodando (%s)" % (t, nome)
    return ""


def main(args):
    motivo = motivo_para_nao_suspender(_processos())
    if motivo:
        print("NAO suspendi: %s. Suspender agora estragaria a copia; tente quando terminar." % motivo)
        return 1
    if "--testar" in args:
        print("Pode suspender (nada de copia ou backup rodando). Teste: nada foi feito.")
        return 0
    # 29/11/2026: o 'timeout /t' falha na hora sem console (stdin=DEVNULL, processo destacado: "Input redirection is not
    # supported") e o PC suspendia sem os 8 s, antes de a ponte responder. O ping no 127.0.0.1 espera ~1 s por pacote
    # (o 1o sai na hora: N+1 pacotes = N s) e nao precisa de console.
    if sys.platform.startswith("linux"):
        # 30/11/2026: pelo gerenciador de energia do KDE (sessao ativa: sem senha). A trava `sem-suspender` (trabalho
        # sozinho do Claude) sai antes, porque o pedido do Rafael pelo celular vale mais, e volta ao acordar.
        sh = ("sleep %d; systemctl --user stop sem-suspender.service; sleep 1; "
              "busctl --user call org.kde.Solid.PowerManagement /org/kde/Solid/PowerManagement/Actions/SuspendSession "
              "org.kde.Solid.PowerManagement.Actions.SuspendSession suspendToRam; sleep 60; "
              "systemctl --user start sem-suspender.service") % ESPERA_S
        subprocess.Popen(["sh", "-c", sh], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        print("O PC suspende em %d s. Para acordar: abra o Moonlight no celular (ou ligar-pc)." % ESPERA_S)
        return 0
    cmd = 'ping -n %d 127.0.0.1 >nul & rundll32.exe powrprof.dll,SetSuspendState 0,1,0' % (ESPERA_S + 1)
    subprocess.Popen(["cmd.exe", "/c", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=0x00000008 | 0x08000000 | 0x00000200)
    print("O PC suspende em %d s. Para acordar: abra o Moonlight no celular (ou ligar-pc)." % ESPERA_S)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
