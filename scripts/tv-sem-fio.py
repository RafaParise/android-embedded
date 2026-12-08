#!/usr/bin/env python3
"""TV sem fio no LINUX (Miracast pelo Wi-Fi Direct): a TV Philco vira o 2o monitor do PC, como o Win+K do Windows.

Pedido do Rafael (01/12/2026): "igual ao tecla windows+k", monitor virtual (estender), 100% da tela, melhor imagem e som,
menor atraso, usando a antena Wi-Fi do PC sem entrar na rede (a internet do PC vai pelo cabo) e, se o Wi-Fi estava
conectado, ele volta ao desligar. Versao do Windows: tv-sem-fio.ps1 (mesma ideia).

  python3 tv-sem-fio.py alternar    liga se estiver desligado, desliga se estiver ligado (atalho Meta+K)
  python3 tv-sem-fio.py ligar       libera a antena (Wi-Fi fora da rede SO se a internet estiver no cabo), abre a lista de
                                    TVs (GNOME Network Displays) e deixa o VIGIA cuidando do resto; voce clica na TV
  python3 tv-sem-fio.py desligar    fecha a transmissao e devolve o Wi-Fi e a saida de som de antes
  python3 tv-sem-fio.py status      antena, link com a TV (sinal, velocidade), monitor da TV, saida de som
  python3 tv-sem-fio.py vigia       (o ligar ja inicia) monitor da TV apareceu = 100%, 1920x1080, a direita, som na TV;
                                    app fechou ou a TV caiu = desfaz tudo sozinho

Como funciona: o GNOME Network Displays (Flatpak, livre) faz o Wi-Fi Direct, pede ao KDE uma TELA VIRTUAL de 1920x1080
(a TV vira monitor estendido) e codifica no chip da AMD (vah264enc) com som AAC. Medido em 01/12: canal 6 (2,4 GHz),
sinal -42 dBm, 65 Mbit/s, ~16 % de CPU. Limite do app: a tela virtual sai a 30 quadros por segundo.
Primeira vez: na janela do KDE escolha "tela virtual" e marque "permitir sem perguntar"; se pedir senha, e o firewall
abrindo a porta 7236 para a TV.
Desfazer tudo: `desligar` (o estado de antes fica em ~/.local/state/tv-sem-fio/antes.json ate ser devolvido).
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

APP = "org.gnome.NetworkDisplays"
WIFI = os.environ.get("TV_WIFI", "wlp4s0")
P2P = "p2p-dev-" + WIFI
SAIDA_TV = "Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays"  # nome que o KDE da ao monitor da TV (medido em 01/12)
PASTA = Path(os.environ.get("TV_ESTADO", Path.home() / ".local/state/tv-sem-fio"))
ANTES = PASTA / "antes.json"
LOG_APP = PASTA / "app.log"


def rodar(cmd, timeout=15):
    """(codigo, saida) de um comando; nunca levanta excecao (comando ausente = 127)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e)


def sem_cores(texto):
    import re
    return re.sub(r"\x1b\[[0-9;]*m", "", texto)


def ler_saidas(texto):
    """kscreen-doctor -o -> {nome: {'geo': (x, y, w, h), 'escala': float, 'ativo': bool}}."""
    import re
    saidas, atual = {}, None
    for linha in sem_cores(texto).splitlines():
        m = re.match(r"Output:\s+\d+\s+(\S+)", linha)
        if m:
            atual = m.group(1)
            saidas[atual] = {"geo": None, "escala": 1.0, "ativo": False}
            continue
        if not atual:
            continue
        s = linha.strip()
        if s == "enabled":
            saidas[atual]["ativo"] = True
        m = re.match(r"Geometry:\s+(-?\d+),(-?\d+)\s+(\d+)x(\d+)", s)
        if m:
            saidas[atual]["geo"] = tuple(int(v) for v in m.groups())
        m = re.match(r"Scale:\s+([\d.]+)", s)
        if m:
            saidas[atual]["escala"] = float(m.group(1))
    return saidas


def saida_tv(saidas):
    for nome in saidas:
        if nome == SAIDA_TV or "NetworkDisplays" in nome:
            return nome
    return None


def acertar_tela(saidas, nome_tv, rodar=rodar):
    """TV a direita do monitor principal, escala 1 (100 %). Devolve a lista de comandos aplicados."""
    outras = [s for n, s in saidas.items() if n != nome_tv and s["geo"]]
    direita = max((g["geo"][0] + g["geo"][2] for g in outras), default=0)
    tv = saidas[nome_tv]
    feitos = []
    if tv["geo"] and tv["geo"][0] != direita:
        feitos.append(["kscreen-doctor", f"output.{nome_tv}.position.{direita},0"])
    if abs(tv["escala"] - 1.0) > 0.01:
        feitos.append(["kscreen-doctor", f"output.{nome_tv}.scale.1"])
    for cmd in feitos:
        rodar(cmd)
    return feitos


def sink_tv(texto_sinks):
    for linha in texto_sinks.splitlines():
        partes = linha.split("\t")
        if len(partes) > 1 and partes[1].startswith("gnome_network_displays"):
            return partes[1]
    return None


def som_para(sink, rodar=rodar):
    rodar(["pactl", "set-default-sink", sink])
    _, entradas = rodar(["pactl", "list", "short", "sink-inputs"])
    for linha in entradas.splitlines():
        if linha.split("\t")[0].isdigit():
            rodar(["pactl", "move-sink-input", linha.split("\t")[0], sink])


def internet_pelo_cabo(rodar=rodar):
    """True se a rota da internet NAO usa o Wi-Fi (entao a antena pode sair da rede)."""
    cod, saida = rodar(["ip", "route", "get", "1.1.1.1"])
    return cod == 0 and f" dev {WIFI} " not in saida + " "


def app_rodando(rodar=rodar):
    cod, _ = rodar(["pgrep", "-f", "gnome-network-displays$"])
    return cod == 0


def link_tv(net=Path("/sys/class/net")):
    """O grupo Wi-Fi Direct com a TV existe (p2p-wlp4s0-N; o p2p-dev-* e so o dispositivo, nao o link)? So le o /sys."""
    try:
        return any(n.name.startswith(f"p2p-{WIFI}-") for n in net.iterdir())
    except OSError:
        return False


def pids_do_vigia(proc=Path("/proc"), eu=None):
    """PIDs do vigia DE VERDADE: argv[1] termina em tv-sem-fio.py e argv[2] == "vigia" (08/12/2026: o `pkill -f` por
    texto matava qualquer processo com "tv-sem-fio.py vigia" na linha de comando, ate um terminal ou editor)."""
    eu = os.getpid() if eu is None else eu
    achados = []
    for d in proc.glob("[0-9]*"):
        try:
            args = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if len(args) >= 3 and args[1].endswith(b"tv-sem-fio.py") and args[2] == b"vigia" and int(d.name) != eu:
            achados.append(int(d.name))
    return achados


def ler_antes():
    """O estado guardado, ou None se nao existir ou estiver corrompido (queda no meio da gravacao)."""
    try:
        dados = json.loads(ANTES.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) else None
    except (OSError, ValueError):
        return None


def gravar_antes(antes):
    PASTA.mkdir(parents=True, exist_ok=True)
    tmp = ANTES.with_suffix(".tmp")
    tmp.write_text(json.dumps(antes), encoding="utf-8")
    tmp.replace(ANTES)


def guardar_antes(rodar=rodar):
    """Grava UMA vez o Wi-Fi conectado (UUID, nunca o nome da rede) e a saida de som de antes."""
    ja = ler_antes()
    if ja is not None:
        return ja
    _, ativos = rodar(["nmcli", "-t", "-f", "UUID,TYPE,DEVICE", "con", "show", "--active"])
    uuid = next((l.split(":")[0] for l in ativos.splitlines() if l.endswith(":" + WIFI)), None)
    _, sink = rodar(["pactl", "get-default-sink"])
    antes = {"wifi_uuid": uuid, "sink": sink.strip() or None, "wifi_tirado": False, "quando": int(time.time())}
    gravar_antes(antes)
    return antes


def restaurar(rodar=rodar):
    antes = ler_antes()
    if antes is None:
        ANTES.unlink(missing_ok=True)
        return "nada a devolver"
    msgs = []
    rodar(["nmcli", "device", "disconnect", P2P])
    if antes.get("sink"):
        cod, _ = rodar(["pactl", "list", "short", "sinks"])
        som_para(antes["sink"], rodar)
        msgs.append("som de volta")
    if antes.get("wifi_uuid") and antes.get("wifi_tirado", True):
        cod, _ = rodar(["nmcli", "con", "up", "uuid", antes["wifi_uuid"]], timeout=40)
        msgs.append("Wi-Fi de volta na rede" if cod == 0 else "Wi-Fi NAO voltou (ligue pelo icone de rede)")
    ANTES.unlink(missing_ok=True)
    return "; ".join(msgs) or "ok"


RAMO_CORRIGIDO = "tvsemfio"  # build do usuario com scripts/tv-sem-fio/tv-sem-fio-qualidade.patch (video 8 Mbit/s por padrao, som com reserva)


def comando_app(rodar=rodar):
    """A versao corrigida (ramo tvsemfio do usuario) se existir, com as opcoes de qualidade; senao a oficial."""
    cod, _ = rodar(["flatpak", "info", "--user", f"{APP}//{RAMO_CORRIGIDO}"])
    if cod != 0:
        return ["flatpak", "run", APP]
    bitrate = os.environ.get("TV_BITRATE_KBIT", "8000")
    # 06/12/2026: 400 ms de reserva no som (01/12, contra cortes) atrasavam a imagem junto (o mux espera o som) e o Rafael
    # reclamou de "muito atraso". O link medido e forte (-39 dBm, 144 Mbit/s, 1,8 % de reenvio): 120 ms bastam.
    # Voltar cortes de som? TV_AUDIO_BUFFER_MS=250 no ambiente.
    audio = os.environ.get("TV_AUDIO_BUFFER_MS", "120")
    return ["flatpak", "run", "--user", f"--env=ND_BITRATE_KBIT={bitrate}", f"--env=ND_AUDIO_BUFFER_MS={audio}",
            f"{APP}//{RAMO_CORRIGIDO}"]


def ligar():
    if app_rodando():
        print("A TV ja esta ligada (ou a lista de TVs esta aberta). Para desligar: tv-sem-fio.py desligar")
        return 0
    antes = guardar_antes()
    if internet_pelo_cabo():
        rodar(["nmcli", "device", "disconnect", WIFI])
        if antes.get("wifi_uuid"):
            antes["wifi_tirado"] = True
            gravar_antes(antes)
        print("Antena livre para a TV (internet pelo cabo).")
    else:
        print("A internet esta no Wi-Fi: a antena fica dividida (mais atraso). Ligue o cabo para o melhor resultado.")
    PASTA.mkdir(parents=True, exist_ok=True)
    if LOG_APP.exists() and LOG_APP.stat().st_size > 5 * 1024 * 1024:
        LOG_APP.replace(LOG_APP.with_suffix(".log.1"))
    with open(LOG_APP, "ab") as log:
        subprocess.Popen(comando_app(), stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    if shutil.which("systemd-run"):
        rodar(["systemd-run", "--user", "--quiet", "--collect", "--unit", "tv-sem-fio-vigia",
               sys.executable, os.path.abspath(__file__), "vigia"])
    else:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "vigia"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("Escolha a TV na janela (como no Win+K). O vigia ajusta tela e som e desfaz tudo ao fechar.")
    return 0


def desligar():
    rodar(["systemctl", "--user", "stop", "tv-sem-fio-vigia"])
    for pid in pids_do_vigia():                                      # o vigia de reserva (sem systemd-run)
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    _, pids = rodar(["pgrep", "-f", "gnome-network-displays$"])
    for pid in pids.split():
        if pid.isdigit():
            try:
                os.kill(int(pid), signal.SIGTERM)
            except OSError:
                pass
    time.sleep(1)
    print(restaurar())
    return 0


def vigia(intervalo=1.0, max_sem_app=8, folga_partida=60, rodar=rodar, app_vivo=None, link=link_tv, dormir=time.sleep,
          voltas=None, intervalo_ajustado=2.0):
    """Monitor da TV apareceu: acerta tela e som (uma vez por conexao). App fechou: desfaz e sai.
    So conta "app fechado" depois de ver o app aberto (ou passada a folga da partida: o Flatpak pode demorar).

    08/12/2026 (Rafael: "esta travando mesmo sem voce trabalhar"): o vigia rodava `kscreen-doctor -o` a CADA SEGUNDO para
    sempre; a sonda pegou a imagem parando ~0,2 s uma vez por segundo (1,02 s de periodo) e, com o vigia pausado, 0 quedas
    (19 com ele rodando). Agora o KWin so e consultado ate a TV ficar ajustada; depois o vigia olha so o que nao toca na
    tela: o app vivo e o link Wi-Fi Direct no /sys. Link caiu = volta a consultar ate a TV aparecer de novo."""
    app_vivo = app_vivo or (lambda: app_rodando(rodar))
    ajustado, sem_app, viu_app, inicio, n = False, 0, False, time.monotonic(), 0
    while voltas is None or n < voltas:
        n += 1
        if ajustado and not link():
            ajustado = False                      # a TV caiu: ajusta de novo quando voltar
        if not ajustado:
            _, texto = rodar(["kscreen-doctor", "-o"])
            saidas = ler_saidas(texto)
            nome = saida_tv(saidas)
            if nome:
                acertar_tela(saidas, nome, rodar=rodar)
                _, sinks = rodar(["pactl", "list", "short", "sinks"])
                s = sink_tv(sinks)
                if s:
                    som_para(s, rodar=rodar)
                ajustado = True
        if app_vivo():
            sem_app, viu_app = 0, True
        elif viu_app or time.monotonic() - inicio > folga_partida:
            sem_app += 1
            if sem_app >= max_sem_app:
                print(restaurar())
                return 0
        dormir(intervalo_ajustado if ajustado else intervalo)
    return 0


def status():
    _, dev = rodar(["nmcli", "-t", "-f", "DEVICE,STATE", "dev"])
    for l in dev.splitlines():
        if l.startswith((WIFI + ":", P2P + ":")):
            print("  " + l.replace(":", ": "))
    _, iwdev = rodar(["iw", "dev"])
    p2p = [l.split()[1] for l in iwdev.splitlines() if l.strip().startswith("Interface p2p-")]
    for i in p2p:
        _, link = rodar(["iw", "dev", i, "link"])
        for l in link.splitlines():
            if any(k in l for k in ("freq", "signal", "tx bitrate")):
                print("  TV " + l.strip())
    _, texto = rodar(["kscreen-doctor", "-o"])
    saidas = ler_saidas(texto)
    nome = saida_tv(saidas)
    print(f"  monitor da TV: {saidas[nome]['geo'] if nome else 'nao conectado'}")
    _, sink = rodar(["pactl", "get-default-sink"])
    print("  som: " + ("na TV" if sink.startswith("gnome_network_displays") else "fora da TV"))
    print("  lista de TVs aberta: " + ("sim" if app_rodando() else "nao"))
    return 0


def main(argv):
    acao = argv[1] if len(argv) > 1 else "status"
    if acao == "alternar":
        return desligar() if app_rodando() else ligar()
    acoes = {"ligar": ligar, "desligar": desligar, "status": status, "vigia": vigia}
    if acao not in acoes:
        print(__doc__)
        return 2
    return acoes[acao]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
