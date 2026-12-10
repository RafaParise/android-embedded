#!/usr/bin/env python3
"""adb do PC com o A12 por 5 vias (29/11/2026): cabo > DMZ > rede local > gateway (hotspot/Bluetooth) > Tailscale.

  python scripts/adb-remoto.py garantir   cabo ligado? usa o cabo. Sem cabo: a melhor via sem fio que responde na 5555
                                          (1a linha: cabo | dmz | rede-local | gateway | tailscale, com "-nova" quando
                                          esta chamada abriu a conexao; saida 1 = sem conexao). So aceita o aparelho
                                          cujo ro.serialno bate com o do cabo (29/11/2026).
  python scripts/adb-remoto.py garantir --manter-viva   igual, mas fica com a conexao sem fio viva mesmo havendo via
                                          melhor (a ponte e o teclado-pc usam: nao derruba espelho/webcam no meio)
  python scripts/adb-remoto.py soltar     desconecta SO a conexao de rede (o cabo nunca e tocado)
  python scripts/adb-remoto.py status     mostra o que ha

Para os outros scripts (12/11/2026): tem_cabo(), garantir_porta(usb) (com o cabo, deixa a 5555 aberta para tirar o cabo
sem parar), tipo_sem_fio(serial) ('wifi' ou 'dados') e Espelho, que mantem o scrcpy vivo trocando cabo <-> sem fio sozinho.

Autorizado pelo Rafael em 05/11 ("esse poder desbloqueado a qualquer lugar do mundo com dados moveis... nao deve depender
de cabo"), com o risco explicado: a porta 5555 do celular (adb tcpip) fica visivel em qualquer rede em que ele estiver;
so entra quem ja tem a chave autorizada (PC e Termux) ou quem ele aceitar no aviso da tela. Ela cai ao reiniciar o celular;
religa: com o cabo (`depuracao-sem-fio.py porta5555`) ou o `cel` do Termux, no Wi-Fi com a Depuracao sem fio.
A ponte do PC usa `garantir` antes de cada acao_pc e `soltar` depois, para nunca ficarem dois aparelhos no adb
(os scripts do projeto chamam `adb` sem -s).
"""
import json
import re
import socket
import subprocess
import sys
import threading
import time

PORTA = 5555
IP_RESERVA = "100.64.0.2"  # IP do A12 na tailnet desde o reflash do root (02/12; antes 100.64.0.2) (o script prefere o que a Tailscale diz agora)
NOME = "samsung-a12"
_executa = subprocess.run  # os testes trocam por um falso
# 29/11/2026: marca EXPLICITA de teste (antes era "_executa is not subprocess.run", mas o segunda-tela.py troca o _executa
# pelo dele, sem janela, e o garantir dele caia no "modo teste": nunca testava a DMZ/rede local/gateway nem aprendia).
# So os testes ligam: com ela, nada de rede de verdade nem arquivo de verdade.
_SO_TESTE = False


def roda(cmd, limite=20):
    try:
        p = _executa(cmd, capture_output=True, text=True, timeout=limite)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


# A DMZ do FortiGate (13/11/2026): com o A12 no hub da porta DMZ, o PC chega nele direto em 10.0.10.50 (<1 ms, a regra
# 2 do FortiGate libera a 5555 so do PC). Pela Tailscale o mesmo caminho dava a volta na ONT. Conferido de 30 em 30 s.
IP_DMZ = "10.0.10.50"


# 29/11/2026 (pedido do Rafael: "todos devem funcionar via dados moveis, Wi-Fi, cabo, hotspot, Bluetooth, Ethernet/DMZ,
# mesmo offline"): 5 vias, nesta ordem, as 4 primeiras SEM internet:
#   cabo USB > DMZ (10.0.10.50) > rede local (o Wi-Fi da mesma rede: o IP do celular aprendido quando ele estava ligado)
#   > gateway (o PC ligado no hotspot, no Bluetooth/PAN ou na ancoragem do celular: o celular e' o gateway do PC)
#   > Tailscale (vale nos dados moveis e em qualquer Wi-Fi, precisa de internet).
# A MESMA ordem fica no coletor univo-telemetria (src/android.rs); os dois usam o mesmo arquivo de enderecos aprendidos.
# Nunca ficam dois aparelhos no adb: escolhida uma via, as outras conexoes de rede do celular sao soltas.
import os
from pathlib import Path

ARQ_ENDERECOS = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "univo-telemetria" / "a12-enderecos.txt"
_PROVA = {}          # ip -> (quando, aberta): cada porta testada vale 30 s
_INTERFACES_LOCAIS = ("wlan", "swlan", "ap", "bt-pan", "rndis", "usb", "ncm", "eth")


def _porta_aberta(ip):
    """A 5555 do celular responde nesse IP? (nos testes, nunca: nada de rede de verdade)"""
    if _SO_TESTE:
        return False
    agora = time.monotonic()
    q = _PROVA.get(ip)
    if q and agora - q[0] < 30:
        return q[1]
    try:
        with socket.create_connection((ip, PORTA), timeout=0.4):
            aberta = True
    except OSError:
        aberta = False
    _PROVA[ip] = (agora, aberta)
    return aberta


def _dmz_aberta():
    return _porta_aberta(IP_DMZ)


def enderecos_aprendidos():
    """IPs do celular na rede local (Wi-Fi, hotspot, PAN) guardados da ultima vez que ele estava ligado. Fica so no PC."""
    try:
        return [l.strip() for l in ARQ_ENDERECOS.read_text(encoding="utf-8").splitlines() if l.strip()][:4]
    except OSError:
        return []


def ips_locais_do_celular(saida_ip_addr):
    """De `ip -4 -o addr show`: os IPs das interfaces locais (Wi-Fi, hotspot, PAN, ancoragem), sem a Tailscale, a DMZ,
    os dados moveis e o 127. Pura (testada)."""
    ips = []
    for l in saida_ip_addr.splitlines():
        m = re.match(r"\s*\d+:\s+(\S+)\s+inet\s+(\d+\.\d+\.\d+\.\d+)/", l)
        if not m:
            continue
        nome, ip = m.groups()
        if not nome.startswith(_INTERFACES_LOCAIS) or ip.startswith(("127.", "100.")) or ip == IP_DMZ:
            continue
        ips.append(ip)
    return ips


def aprender(serial):
    """Com o celular ligado, guarda os IPs locais dele (de 10 em 10 min no maximo) para a via 'rede local'."""
    if _SO_TESTE:  # testes: nunca toca o arquivo de verdade
        return
    try:
        if ARQ_ENDERECOS.exists() and time.time() - ARQ_ENDERECOS.stat().st_mtime < 600:
            return
    except OSError:
        pass
    rc, s = roda(["adb", "-s", serial, "shell", "ip -4 -o addr show"], 10)
    if rc != 0:
        return
    ips = ips_locais_do_celular(s)
    antigos = [i for i in enderecos_aprendidos() if i not in ips]
    try:
        ARQ_ENDERECOS.parent.mkdir(parents=True, exist_ok=True)
        ARQ_ENDERECOS.write_text("\n".join((ips + antigos)[:4]) + "\n", encoding="utf-8")
    except OSError:
        pass


# 29/11/2026: o garantir aceitava QUALQUER aparelho 'device' num IP candidato (um gateway de outra rede, um 100.x da
# tailnet...). Agora confere o ro.serialno contra o serial que o cabo viu (guardado ao lado dos enderecos aprendidos, num
# arquivo proprio para nao mudar o formato que o univo-telemetria le) e, sem ele, o do A12 do Rafael.
SERIAL_A12 = "SERIAL0001"
ARQ_SERIAL = ARQ_ENDERECOS.parent / "a12-serial.txt"


def serial_esperado():
    """O serial do A12: o ultimo visto pelo cabo; sem arquivo (ou nos testes), o conhecido."""
    if not _SO_TESTE:
        try:
            s = ARQ_SERIAL.read_text(encoding="utf-8").strip()
            if re.fullmatch(r"[A-Za-z0-9]{6,32}", s):
                return s
        except OSError:
            pass
    return SERIAL_A12


# 29/11/2026 (revisao): o guardar_serial gravava o serial de QUALQUER aparelho no cabo (um celular de aluno ligado para
# carregar passava a ser "o A12" e o garantir abria as pontes nele pela rede). Agora so grava se o modelo for o do A12.
MODELO_A12 = "SM-A125M"


def e_modelo_a12(serial):
    """O aparelho do cabo e' um Galaxy A12 (ro.product.model)? Nao deu para ler = nao (falha fechada)."""
    rc, s = roda(["adb", "-s", serial, "shell", "getprop ro.product.model"], 10)
    return rc == 0 and s.strip() == MODELO_A12


def guardar_serial(serial_cabo):
    """Com o cabo ligado: guarda o serial visto por ele (so se mudou, so se o modelo e' o do A12; nunca nos testes)."""
    if _SO_TESTE or not re.fullmatch(r"[A-Za-z0-9]{6,32}", serial_cabo or ""):
        return
    if serial_cabo == serial_esperado():
        return
    if not e_modelo_a12(serial_cabo):
        return
    try:
        ARQ_SERIAL.parent.mkdir(parents=True, exist_ok=True)
        ARQ_SERIAL.write_text(serial_cabo + "\n", encoding="utf-8")
    except OSError:
        pass


def e_o_a12(alvo):
    """O aparelho 'alvo' (ip:5555) e' o A12? Nao deu para ler o serial = nao (falha fechada: nada de pontes nele)."""
    rc, s = roda(["adb", "-s", alvo, "shell", "getprop ro.serialno"], 10)
    return rc == 0 and s.strip() == serial_esperado()


def gateways_do_pc(saida_route):
    """Gateways padrao do PC (de `route print -4`): no hotspot, no Bluetooth/PAN ou na ancoragem do celular, o gateway
    e' o proprio celular. Pura (testada)."""
    gws = []
    for l in saida_route.splitlines():
        p = l.split()
        if len(p) >= 4 and p[0] == "0.0.0.0" and p[1] == "0.0.0.0" and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", p[2]):
            if p[2] not in gws:
                gws.append(p[2])
    return gws


def gateways_do_pc_linux(saida_ip_route):
    """Gateways padrao do PC no Linux (de `ip -4 route show default`: 'default via X dev Y ...'). Pura (testada)."""
    gws = []
    for l in saida_ip_route.splitlines():
        m = re.match(r"\s*default\s+via\s+(\d+\.\d+\.\d+\.\d+)\b", l)
        if m and m.group(1) not in gws:
            gws.append(m.group(1))
    return gws


def _gateways():
    if _SO_TESTE:
        return []
    if os.name != "nt":  # 30/11/2026: o PC agora roda Linux (o Windows segue igual)
        rc, s = roda(["ip", "-4", "route", "show", "default"], 10)
        return gateways_do_pc_linux(s) if rc == 0 else []
    rc, s = roda(["route", "print", "-4"], 10)
    return gateways_do_pc(s) if rc == 0 else []


# 30/11/2026 (Linux): enquanto a Tailscale roda SEM root (parise-linux/scripts/tailscale-usuario.sh), o PC nao tem a
# interface tailscale0 e nao alcanca 100.x direto. O servico repasse-tailnet escuta em 127.0.100.1:5555 (so o PC) e leva
# ao A12 pela tailnet; aqui ele vira o "IP da tailnet". Com a Tailscale do sistema (ou no Windows), nada muda.
IP_REPASSE = "127.0.100.1"


def _tailscale_sem_root():
    if _SO_TESTE or os.name == "nt" or os.path.exists("/run/tailscale/tailscaled.sock"):
        return False
    soquete = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()), "tailscale-usuario",
                           "tailscaled.sock")
    return os.path.exists(soquete)


def _ip_tailnet():
    if _tailscale_sem_root():
        return IP_REPASSE
    rc, s = roda(["tailscale", "status", "--json"])
    if rc == 0:
        try:
            for par in (json.loads(s).get("Peer") or {}).values():
                if NOME in (par.get("HostName", "") + par.get("DNSName", "")).lower():
                    ips = [i for i in par.get("TailscaleIPs", []) if i.startswith("100.")]
                    if ips:
                        return ips[0]
        except ValueError:
            pass
    return IP_RESERVA


def candidatos():
    """[(via, ip)] na ordem de preferencia, sem o cabo (que nao tem IP). A Tailscale vem sempre por ultimo."""
    lista = [("dmz", IP_DMZ)] + [("rede-local", i) for i in enderecos_aprendidos()]
    lista += [("gateway", g) for g in _gateways() if g not in {i for _, i in lista}]
    return lista


def _do_celular(serial, cands):
    """Esse serial de rede e' o A12? (um dos candidatos ou qualquer 100.x:5555 da tailnet)"""
    ip = serial.rsplit(":", 1)[0]
    return serial.endswith(":%d" % PORTA) and (ip.startswith("100.") or ip == IP_REPASSE or any(ip == c for _, c in cands))


def escolha():
    """(via, ip) da melhor via sem fio que responde agora; ('', '') se nenhuma."""
    for via, ip in candidatos():
        if _porta_aberta(ip):
            return via, ip
    return "tailscale", _ip_tailnet()


def ip_celular():
    """O endereco de rede do A12: o da conexao de rede que ja esta aberta no adb; senao o da melhor via agora."""
    cands = candidatos()
    for s, e in aparelhos().items():
        if e == "device" and _do_celular(s, cands):
            return s.rsplit(":", 1)[0]
    return escolha()[1]


def aparelhos():
    """{serial: estado} do `adb devices`."""
    _, s = roda(["adb", "devices"])
    r = {}
    for linha in s.splitlines()[1:]:
        partes = linha.split("\t")
        if len(partes) == 2:
            r[partes[0].strip()] = partes[1].strip()
    return r


def _via_do_ip(ip, cands):
    return next((v for v, c in cands if c == ip), "tailscale")


PORTA_SSH = 8022        # sshd do Termux (so 127.0.0.1 no celular): no PC em 127.0.0.1:8022
PORTA_SERVIDOR = 20129  # servidor do celular (OmniRoute de reserva, so 127.0.0.1 no celular): no PC em 127.0.0.1:20129
# 29/11/2026 (revisao de seguranca): a volta usa a porta da PROVA da ponte (20140), nao mais a 20130. A 20130 o PC
# publica na tailnet (ia-do-pc.ps1, tailscale serve --tcp=20130): um app espiao no celular, ocupando 127.0.0.1:20130 sem o
# reverse, repassava o desafio ao PC pela Tailscale e ganhava o Bearer. A 20140 so existe em 127.0.0.1 do PC e so ela
# responde a prova (ponte-pc.py PORTA_PROVA_PADRAO); o `cel pc-url` so confia em 127.0.0.1:20140 com a prova certa.
PORTA_PONTE = 20140     # ponte do PC (porta da prova): no celular em 127.0.0.1:20140 (adb reverse), SO pelo cabo e pela DMZ
PORTA_PONTE_ANTIGA = 20130  # o reverse de antes de 29/11: sempre removido (sem erro se nao houver)


def pontes(serial, via):
    """29/11/2026: por QUALQUER via do adb (cabo USB, hub Ethernet/DMZ, Wi-Fi de casa, hotspot ou Tailscale), o PC alcanca o
    SSH e o servidor do celular em 127.0.0.1 do PC (adb forward: so o PC enxerga). A volta (celular -> ponte do PC, sem
    internet) usa adb reverse, que escuta em TODAS as interfaces do celular: so pelo cabo e pela DMZ (casa); nas outras
    vias ela e' removida (no Wi-Fi da escola a 20140 nao fica exposta, mesmo pedindo token)."""
    for p in (PORTA_SSH, PORTA_SERVIDOR):
        roda(["adb", "-s", serial, "forward", "tcp:%d" % p, "tcp:%d" % p], 10)
    # o reverse antigo da 20130 sai sempre (o roda ignora o erro do adb quando ele nao existe)
    roda(["adb", "-s", serial, "reverse", "--remove", "tcp:%d" % PORTA_PONTE_ANTIGA], 10)
    if via in ("cabo", "dmz"):
        roda(["adb", "-s", serial, "reverse", "tcp:%d" % PORTA_PONTE, "tcp:%d" % PORTA_PONTE], 10)
    else:
        roda(["adb", "-s", serial, "reverse", "--remove", "tcp:%d" % PORTA_PONTE], 10)


ORCAMENTO_GARANTIR_S = 45  # 29/11/2026: depois disso o garantir nao tenta via nova (ponte-pc.py MAX_GARANTIR_S = 120)


def garantir(manter_viva=False):
    """Liga o A12 pela melhor via e imprime qual: cabo | dmz | rede-local | gateway | tailscale (+ '-nova' quando esta
    chamada abriu a conexao; quem recebe '-nova' solta no fim com `soltar`).

    manter_viva (29/11/2026, `garantir --manter-viva`, usado pela ponte e pelo teclado-pc): se ja ha uma conexao sem fio
    viva com o A12, fica com ela mesmo que agora exista uma via melhor; trocar derrubava o espelho/webcam/teclado que
    estavam usando a atual. Sem a opcao, troca para a melhor (como antes). O cabo continua mandando nos dois casos."""
    inicio = time.monotonic()
    lista = aparelhos()
    cands = candidatos()
    rede = [s for s, e in lista.items() if _do_celular(s, cands)]
    cabo = tem_cabo(lista)
    if cabo and not e_modelo_a12(cabo):
        # 09/12/2026: OUTRO celular no cabo (o Redmi da esposa do Rafael, ligado para manutencao) era tratado como o A12:
        # o garantir derrubava a rede do A12 e abria a ponte (20140) e o SSH/servidor (8022/20129) nele, e o tela-gesto,
        # vendo um aparelho so, mandava o vigia do A12 para ele. Aparelho que nao e' o A12 no cabo nao conta.
        cabo = None
    if cabo:
        for s in rede:  # cabo e rede juntos: o adb sem -s falharia; fica so o cabo
            roda(["adb", "disconnect", s])
        guardar_serial(cabo)
        aprender(cabo)
        pontes(cabo, "cabo")
        print("cabo")
        return 0
    ordem = [v for v, _ in cands] + ["tailscale"]

    def via_de(s):
        return _via_do_ip(s.rsplit(":", 1)[0], cands)

    vivas = sorted((s for s in rede if lista.get(s) == "device"), key=lambda s: ordem.index(via_de(s)))
    # com --manter-viva nem procura a melhor via: a viva serve (so se for o A12, conferido abaixo)
    via = "" if (manter_viva and vivas) else escolha()[0]
    soltas = set()
    for s in vivas:
        if not manter_viva and ordem.index(via_de(s)) > ordem.index(via):
            continue  # ha via melhor agora: esta sera trocada
        if not e_o_a12(s):  # outro aparelho nesse IP: solta e nunca abre pontes nele (29/11/2026)
            roda(["adb", "disconnect", s])
            soltas.add(s)
            continue
        for o in rede:
            if o != s and o not in soltas:
                roda(["adb", "disconnect", o])
        aprender(s)
        pontes(s, via_de(s))
        print(via_de(s))
        return 0
    for s in rede:
        if s not in soltas:
            roda(["adb", "disconnect", s])
    # cada via que responde, na ordem; e por fim a Tailscale. Aparelho que nao e' o A12 = solta e tenta a proxima.
    tentativas = [(v, i) for v, i in cands if _porta_aberta(i)] + [("tailscale", _ip_tailnet())]
    for via, ip in tentativas:
        # 29/11/2026 (revisao): passado o orcamento, nao abre via nova (cada uma leva ate ~65 s no pior caso); assim quem
        # chama com tempo limite (a ponte: 120 s) nunca mata o garantir no meio de um `adb connect`
        if time.monotonic() - inicio > ORCAMENTO_GARANTIR_S:
            break
        alvo = "%s:%d" % (ip, PORTA)
        roda(["adb", "connect", alvo], limite=15)
        if aparelhos().get(alvo) == "device" and e_o_a12(alvo):
            aprender(alvo)
            pontes(alvo, via)
            print(via + "-nova")
            return 0
        roda(["adb", "disconnect", alvo])
    print("sem conexao: nem cabo nem a porta 5555 pela DMZ, rede local, hotspot/Bluetooth ou Tailscale (o celular reiniciou? "
          "religue com o cabo ou pelo cel no Wi-Fi)")
    return 1


def soltar():
    alvo = "%s:%d" % (ip_celular(), PORTA)
    roda(["adb", "disconnect", alvo])
    print("solto: " + alvo)
    return 0


def status():
    lista = aparelhos()
    cands = candidatos()
    cabo = [s for s, e in lista.items() if e == "device" and ":" not in s]
    print("cabo: " + (", ".join(cabo) if cabo else "nao"))
    rede = [s for s, e in lista.items() if e == "device" and _do_celular(s, cands)]
    print("rede: " + (", ".join("%s (%s)" % (s, _via_do_ip(s.rsplit(":", 1)[0], cands)) for s in rede) if rede else "nao conectado"))
    print("vias sem fio na ordem: " + " > ".join(v for v, _ in cands) + " > tailscale")
    return 0


# ---------------------------------------------------------------------------
# Troca automatica cabo <-> sem fio (12/11/2026)
# ---------------------------------------------------------------------------
TEMPO_TROCA = 60      # segundos esperando outra conexao (Wi-Fi -> dados moveis muda o caminho da Tailscale)
OLHADA = 1.0          # de quanto em quanto tempo o Espelho olha o adb (o `adb devices` e' barato)
ESPERA = 2.0          # entre tentativas de achar outra conexao


def tem_cabo(lista=None):
    """O serial do aparelho no cabo, ou ''."""
    lista = aparelhos() if lista is None else lista
    return next((s for s, e in lista.items() if e == "device" and ":" not in s), "")


def garantir_porta(usb):
    """Com o cabo: deixa a porta 5555 aberta (vale ate reiniciar o celular), para que tirar o cabo nao derrube nada.
    O `adb tcpip` reinicia o adb do celular: o cabo some por 1 ou 2 s e volta. True se a porta ja estava aberta."""
    _, s = roda(["adb", "-s", usb, "shell", "getprop service.adb.tcp.port"], 15)
    if s.strip() == str(PORTA):
        return True
    roda(["adb", "-s", usb, "tcpip", str(PORTA)], 20)
    time.sleep(1.5)
    for _ in range(16):
        if aparelhos().get(usb) == "device":
            break
        time.sleep(0.5)
    print("Sem fio pronto: tirar o cabo agora troca para o Wi-Fi ou os dados moveis sem parar (vale ate reiniciar o celular).")
    return False


def tipo_sem_fio(serial):
    """'wifi' se o celular esta num Wi-Fi; 'dados' se esta so nos dados moveis (gasta franquia)."""
    # 13/11/2026: o cabo de rede da DMZ (eth0) tambem e' rede de casa, sem franquia
    _, s = roda(["adb", "-s", serial, "shell", "ip -4 addr show wlan0; ip -4 addr show eth0"], 15)
    return "wifi" if re.search(r"inet \d+\.\d+\.\d+\.\d+", s) else "dados"


class Espelho:
    """Mantem um programa que fala com o celular (o scrcpy) vivo trocando de conexao sozinho.

    escolher() -> (serial, tipo) ou (None, None): a melhor conexao agora (cabo primeiro).
    montar(serial, tipo) -> a linha de comando para essa conexao.
    ao_trocar(serial, tipo): chamado depois de cada troca (refazer o que dependia do serial).
    Regras: o programa saiu com 0 = a pessoa fechou a janela: acabou. Saiu de outro jeito e o celular sumiu dessa
    conexao (ou saiu com 2, "desconectado" no scrcpy) = troca: espera ate TEMPO_TROCA por outra conexao e reabre.
    No sem fio e o cabo apareceu = passa ao cabo (fecha e reabre, ~2 s). poll()/wait()/terminate() como um Popen."""

    def __init__(self, escolher, montar, serial, tipo, ao_trocar=None, iniciar=subprocess.Popen, aviso=print,
                 cabo=tem_cabo, presentes=aparelhos, **kw_popen):
        self.escolher, self.montar, self.ao_trocar = escolher, montar, ao_trocar
        self.serial, self.tipo = serial, tipo
        self.iniciar, self.aviso, self.cabo, self.presentes, self.kw = iniciar, aviso, cabo, presentes, kw_popen
        self.proc, self.fim, self.trocas = None, None, 0
        self._parar = threading.Event()
        self._t = None

    def _abre(self):
        self.proc = self.iniciar(self.montar(self.serial, self.tipo), **self.kw)

    def start(self):
        self._abre()
        self._t = threading.Thread(target=self._vigia, daemon=True)
        self._t.start()
        return self

    def _troca(self, motivo):
        self.aviso("Conexao com o celular: %s; procurando outra..." % motivo)
        fim = time.monotonic() + TEMPO_TROCA
        while not self._parar.is_set():
            serial, tipo = self._seguro(self.escolher, (None, None))
            if serial:
                self.serial, self.tipo = serial, tipo
                self.trocas += 1
                self.aviso("Conexao com o celular: agora %s (%s)." % ({"cabo": "pelo cabo", "dados": "pelos DADOS MOVEIS (gasta a franquia)", "tailscale": "pela Tailscale"}
                                                                      .get(tipo, "pelo Wi-Fi"), serial))
                if self.ao_trocar:
                    try:
                        self.ao_trocar(serial, tipo)
                    except Exception as falha:  # noqa: BLE001 - refazer o extra nao pode derrubar o espelho
                        self.aviso("(depois da troca: %s)" % falha)
                self._abre()
                return True
            if time.monotonic() > fim:
                self.aviso("Nenhuma conexao em %d s (cabo, Wi-Fi e Tailscale): encerrando." % TEMPO_TROCA)
                return False
            self._parar.wait(ESPERA)
        return False

    def _seguro(self, f, padrao):
        """O adb pode travar ou falhar no meio da troca de rede: a vigia nunca morre por isso."""
        try:
            return f()
        except Exception:  # noqa: BLE001
            return padrao

    def _vigia(self):
        try:
            self._vigia_laco()
        finally:
            if self.fim is None:
                self.fim = 1   # a vigia nunca termina sem dizer como acabou (quem espera pelo poll() nao fica preso)

    def _vigia_laco(self):
        while not self._parar.is_set():
            rc = self.proc.poll()
            if rc is not None:
                if rc == 0 or self._parar.is_set():
                    self.fim = rc
                    return
                sumiu = rc == 2 or self._seguro(self.presentes, {}).get(self.serial) != "device"
                if not sumiu or not self._troca("caiu (%s)" % ("cabo solto" if self.tipo == "cabo" else "rede")):
                    self.fim = rc
                    return
                continue
            if self.tipo != "cabo" and self._seguro(self.cabo, ""):
                self.proc.terminate()
                try:
                    self.proc.wait(10)
                except Exception:  # noqa: BLE001
                    pass
                if not self._troca("cabo ligado, passando para ele"):
                    self.fim = 1
                    return
                continue
            self._parar.wait(OLHADA)

    def poll(self):
        return self.fim if self._t is not None and not self._t.is_alive() else None

    def wait(self, timeout=None):
        if self._t is not None:
            self._t.join(timeout)
        return self.poll()

    @property
    def returncode(self):
        return self.poll()

    def terminate(self):
        self._parar.set()
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()


def main(args):
    cmd = args[0] if args else "status"
    if cmd == "garantir":
        return garantir(manter_viva="--manter-viva" in args[1:])
    if cmd == "soltar":
        return soltar()
    if cmd == "status":
        return status()
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
