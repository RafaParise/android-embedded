"""Testes do adb-remoto.py com adb e tailscale FALSOS (nenhum aparelho e tocado)."""
import importlib.util
import json
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "adb-remoto.py"
IP = "100.64.0.2"


class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


@pytest.fixture
def m():
    spec = importlib.util.spec_from_file_location("adb_remoto", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod._SO_TESTE = True  # 29/11/2026: marca explicita (nada de rede nem arquivo de verdade)
    e = {"cabo": False, "tcp": False, "porta_aberta": True, "chamadas": [], "ip": "100.64.0.3", "serial_rede": "SERIAL0001"}
    mod.estado = e

    def falso(cmd, **kw):
        e["chamadas"].append(cmd)
        if cmd[:2] == ["adb", "-s"] and cmd[3:] == ["shell", "getprop ro.serialno"]:
            return R(0, e["serial_rede"] + "\n")
        if cmd[:2] == ["adb", "-s"] and cmd[3:] == ["shell", "getprop ro.product.model"]:  # 29/11/2026
            return R(0, e.get("modelo", "SM-A125M") + "\n")
        if cmd[:2] == ["tailscale", "status"]:
            return R(0, json.dumps({"Peer": {"x": {"HostName": "samsung-a12", "TailscaleIPs": [e["ip"], "fd7a::1"]},
                                             "y": {"HostName": "outro", "TailscaleIPs": ["100.1.1.1"]}}}))
        if cmd[:2] == ["adb", "devices"]:
            linhas = ["List of devices attached"]
            if e["cabo"]:
                linhas.append("SERIAL0001\tdevice")
            if e["tcp"]:
                linhas.append(e["ip"] + ":5555\tdevice")
            return R(0, "\n".join(linhas) + "\n")
        if cmd[:2] == ["adb", "connect"]:
            e["tcp"] = e["porta_aberta"]
            return R(0, "connected to " + cmd[2] if e["porta_aberta"] else "failed to connect")
        if cmd[:2] == ["adb", "disconnect"]:
            e["tcp"] = False
            return R(0, "disconnected")
        return R(1, "")
    mod._executa = falso
    return mod


def test_ip_vem_da_tailscale(m):
    assert m.ip_celular() == "100.64.0.3"


def test_ip_reserva_sem_tailscale(m):
    m._executa = lambda cmd, **kw: R(1, "")
    assert m.ip_celular() == m.IP_RESERVA == IP


def test_com_cabo_usa_o_cabo_e_nao_conecta(m, capsys):
    m.estado["cabo"] = True
    assert m.main(["garantir"]) == 0
    assert capsys.readouterr().out.startswith("cabo")
    assert not [c for c in m.estado["chamadas"] if c[:2] == ["adb", "connect"]]


def test_cabo_e_tailnet_juntos_solta_a_tailnet(m):
    m.estado["cabo"] = m.estado["tcp"] = True
    assert m.main(["garantir"]) == 0
    assert ["adb", "disconnect", "100.64.0.3:5555"] in m.estado["chamadas"]


def test_sem_cabo_conecta_pela_tailscale(m, capsys):
    assert m.main(["garantir"]) == 0
    assert capsys.readouterr().out.startswith("tailscale-nova")
    assert ["adb", "connect", "100.64.0.3:5555"] in m.estado["chamadas"]


def test_ja_conectado_nao_e_nova(m, capsys):
    m.estado["tcp"] = True
    assert m.main(["garantir"]) == 0
    assert capsys.readouterr().out.startswith("tailscale\n")


def test_porta_fechada_falha_e_limpa(m, capsys):
    m.estado["porta_aberta"] = False
    assert m.main(["garantir"]) == 1
    assert "sem conexao" in capsys.readouterr().out


def test_soltar_so_mexe_na_tailnet(m):
    m.estado["cabo"] = m.estado["tcp"] = True
    m.main(["soltar"])
    desc = [c for c in m.estado["chamadas"] if c[:2] == ["adb", "disconnect"]]
    assert desc == [["adb", "disconnect", "100.64.0.3:5555"]]



class Proc:
    """Processo falso: termina com `rc` depois de `voltas` olhadas (ou quando o teste mandar)."""
    def __init__(self, cmd, rc, voltas):
        self.cmd, self.rc, self.voltas, self.terminado = cmd, rc, voltas, False

    def poll(self):
        if self.terminado:
            return 15
        self.voltas -= 1
        return self.rc if self.voltas < 0 else None

    def terminate(self):
        self.terminado = True

    def wait(self, timeout=None):
        return 15


def _espelho(m, roteiro, presentes, cabo=lambda: ""):
    """roteiro: lista de (rc, voltas) para cada abertura do programa."""
    m.OLHADA = 0.001
    m.TEMPO_TROCA = 0.5
    m.ESPERA = 0.01
    abertos, avisos = [], []
    fila = list(roteiro)
    escolhas = iter(presentes["escolhas"])
    e = m.Espelho(lambda: next(escolhas, (None, None)), lambda serial, tipo: ["scrcpy", "-s", serial, tipo], "RQ8", "cabo",
                  iniciar=lambda cmd, **kw: abertos.append(cmd) or Proc(cmd, *fila.pop(0)), aviso=avisos.append,
                  cabo=cabo, presentes=lambda: presentes["agora"])
    return e, abertos, avisos


def test_espelho_fechado_pela_pessoa_acaba_sem_trocar(m):
    e, abertos, _ = _espelho(m, [(0, 2)], {"agora": {"RQ8": "device"}, "escolhas": []})
    assert e.start().wait(5) == 0 and len(abertos) == 1


def test_espelho_cabo_solto_troca_para_o_sem_fio_e_continua(m):
    """12/11/2026: comecou no cabo, o cabo saiu (o scrcpy sai com 2): reabre pela Tailscale sozinho."""
    trocas = []
    e, abertos, avisos = _espelho(m, [(2, 2), (0, 3)], {"agora": {}, "escolhas": [("100.1.2.3:5555", "dados")]})
    e.ao_trocar = lambda s, t: trocas.append((s, t))
    assert e.start().wait(5) == 0
    assert abertos == [["scrcpy", "-s", "RQ8", "cabo"], ["scrcpy", "-s", "100.1.2.3:5555", "dados"]]
    assert trocas == [("100.1.2.3:5555", "dados")] and any("DADOS MOVEIS" in a for a in avisos)


def test_espelho_no_sem_fio_passa_ao_cabo_quando_ele_aparece(m):
    cabo = {"ligado": False}
    e, abertos, _ = _espelho(m, [(None, 10**9), (0, 2)], {"agora": {}, "escolhas": [("RQ8", "cabo")]},
                             cabo=lambda: "RQ8" if cabo["ligado"] else "")
    e.serial, e.tipo = "100.1.2.3:5555", "wifi"
    e.start()
    cabo["ligado"] = True
    assert e.wait(5) == 0 and abertos[-1] == ["scrcpy", "-s", "RQ8", "cabo"]


def test_espelho_sem_nenhuma_conexao_desiste(m):
    e, abertos, avisos = _espelho(m, [(2, 1)], {"agora": {}, "escolhas": []})
    assert e.start().wait(5) == 2 and len(abertos) == 1 and any("Nenhuma conexao" in a for a in avisos)


def test_espelho_erro_com_o_celular_presente_nao_fica_reabrindo(m):
    e, abertos, _ = _espelho(m, [(1, 1)], {"agora": {"RQ8": "device"}, "escolhas": [("RQ8", "cabo")]})
    assert e.start().wait(5) == 1 and len(abertos) == 1


# ---- 29/11/2026: 5 vias (cabo > DMZ > rede local > gateway > Tailscale) --------------------------------------------
def test_ips_locais_so_das_interfaces_locais(m):
    saida = ("1: lo    inet 127.0.0.1/8 scope host lo\n"
             "30: wlan0    inet 192.168.1.4/24 brd 192.168.1.255 scope global wlan0\n"
             "31: rmnet1    inet 10.33.1.9/30 scope global rmnet1\n"
             "40: tun0    inet 100.64.0.2/32 scope global tun0\n"
             "41: eth0    inet 10.0.10.50/24 scope global eth0\n"
             "42: swlan0    inet 192.168.122.1/24 scope global swlan0\n"
             "43: bt-pan    inet 192.168.44.1/24 scope global bt-pan\n")
    assert m.ips_locais_do_celular(saida) == ["192.168.1.4", "192.168.122.1", "192.168.44.1"]


def test_gateways_do_pc_pela_tabela_de_rotas(m):
    saida = ("IPv4 Route Table\nActive Routes:\nNetwork Destination        Netmask          Gateway       Interface  Metric\n"
             "          0.0.0.0          0.0.0.0     10.0.20.1     10.0.20.100     25\n"
             "          0.0.0.0          0.0.0.0  192.168.122.1  192.168.122.70     35\n"
             "        127.0.0.0        255.0.0.0         On-link         127.0.0.1    331\n")
    assert m.gateways_do_pc(saida) == ["10.0.20.1", "192.168.122.1"]


def test_conexao_de_rede_viva_e_reaproveitada_sem_abrir_outra(m, capsys):
    m.estado["tcp"] = True   # a tailnet ja esta no adb (o garantir de antes abriu)
    assert m.main(["garantir"]) == 0
    assert capsys.readouterr().out.startswith("tailscale\n")
    assert not [c for c in m.estado["chamadas"] if c[:2] == ["adb", "connect"]]


def test_nova_conexao_diz_via_e_nova(m, capsys):
    assert m.main(["garantir"]) == 0
    assert capsys.readouterr().out.startswith("tailscale-nova\n")


def test_aprender_nao_toca_o_arquivo_nos_testes(m, tmp_path):
    m.ARQ_ENDERECOS = tmp_path / "a12-enderecos.txt"
    m.aprender("SERIAL0001")
    assert not m.ARQ_ENDERECOS.exists()


# ---- 29/11/2026: marca de teste explicita, conferencia do serial e --manter-viva --------------------------------------
def test_executa_trocado_sem_a_marca_nao_e_modo_teste(m):
    """O segunda-tela troca o _executa pelo dele (sem janela): isso sozinho nao pode desligar DMZ/gateways/aprender."""
    m._SO_TESTE = False
    m._executa = lambda cmd, **kw: R(0, "")
    m._PROVA[m.IP_DMZ] = (m.time.monotonic(), True)  # sem rede de verdade: a prova da DMZ ja esta no cache
    assert m._porta_aberta(m.IP_DMZ) is True


def test_outro_aparelho_no_ip_e_solto_sem_pontes(m, capsys):
    m.estado["serial_rede"] = "OUTRO123456"
    assert m.main(["garantir"]) == 1
    assert "sem conexao" in capsys.readouterr().out
    assert ["adb", "disconnect", "100.64.0.3:5555"] in m.estado["chamadas"]
    assert not [c for c in m.estado["chamadas"] if "forward" in c or "reverse" in c]


def test_conexao_viva_de_outro_aparelho_nao_e_reaproveitada(m, capsys):
    m.estado["tcp"] = True
    m.estado["serial_rede"] = "OUTRO123456"
    assert m.main(["garantir", "--manter-viva"]) == 1
    assert ["adb", "disconnect", "100.64.0.3:5555"] in m.estado["chamadas"]
    assert not [c for c in m.estado["chamadas"] if "forward" in c or "reverse" in c]


def test_serial_que_nao_le_e_falha_fechada(m):
    m._executa = lambda cmd, **kw: R(1, "")
    assert m.e_o_a12("100.64.0.3:5555") is False


def _dmz_melhor(m):
    m._porta_aberta = lambda ip: ip == m.IP_DMZ
    m.estado["tcp"] = True  # o A12 ja esta no adb pela Tailscale (pior que a DMZ)


def test_manter_viva_fica_com_a_conexao_atual_mesmo_havendo_via_melhor(m, capsys):
    _dmz_melhor(m)
    assert m.main(["garantir", "--manter-viva"]) == 0
    assert capsys.readouterr().out.startswith("tailscale\n")
    assert not [c for c in m.estado["chamadas"] if c[:2] in (["adb", "connect"], ["adb", "disconnect"])]


def test_sem_manter_viva_troca_para_a_via_melhor(m):
    _dmz_melhor(m)
    m.main(["garantir"])
    assert ["adb", "disconnect", "100.64.0.3:5555"] in m.estado["chamadas"]
    assert ["adb", "connect", "10.0.10.50:5555"] in m.estado["chamadas"]


# ---- 29/11/2026 (2a revisao): reverse so da porta da prova (20140), serial so do A12, orcamento do garantir ----------
def _reverses(m):
    return [c[3:] for c in m.estado["chamadas"] if c[:2] == ["adb", "-s"] and c[3:4] == ["reverse"]]


def test_cabo_abre_o_reverse_da_20140_e_tira_o_da_20130(m):
    m.estado["cabo"] = True
    assert m.main(["garantir"]) == 0
    r = _reverses(m)
    assert ["reverse", "tcp:20140", "tcp:20140"] in r
    assert ["reverse", "--remove", "tcp:20130"] in r
    assert ["reverse", "tcp:20130", "tcp:20130"] not in r, "a 20130 vai para a tailnet: nunca no reverse"


def test_dmz_tambem_abre_o_reverse_da_20140(m):
    m.pontes("10.0.10.50:5555", "dmz")
    assert ["reverse", "tcp:20140", "tcp:20140"] in _reverses(m)


@pytest.mark.parametrize("via", ["tailscale", "rede-local", "gateway"])
def test_outras_vias_tiram_os_dois_reverses(m, via):
    m.pontes("100.64.0.3:5555", via)
    r = _reverses(m)
    assert ["reverse", "--remove", "tcp:20140"] in r and ["reverse", "--remove", "tcp:20130"] in r
    assert not [x for x in r if x[1] != "--remove"]


def test_guardar_serial_so_grava_o_do_a12(m, tmp_path):
    m._SO_TESTE = False  # so aqui: o arquivo vai para o tmp e o adb continua falso
    m.ARQ_SERIAL = tmp_path / "a12-serial.txt"
    m.estado["modelo"] = "Pixel 7"
    m.guardar_serial("OUTRO123456")
    assert not m.ARQ_SERIAL.exists(), "outro aparelho no cabo nunca vira 'o A12'"
    m.estado["modelo"] = m.MODELO_A12
    m.guardar_serial("NOVOA12SERIAL")
    assert m.ARQ_SERIAL.read_text(encoding="utf-8").strip() == "NOVOA12SERIAL"
    assert m.MODELO_A12 == "SM-A125M"


def test_modelo_que_nao_le_e_falha_fechada(m):
    m._executa = lambda cmd, **kw: R(1, "")
    assert m.e_modelo_a12("SERIAL0001") is False


def test_garantir_para_de_abrir_vias_depois_do_orcamento(m, capsys):
    m.ORCAMENTO_GARANTIR_S = -1  # ja estourado: nenhuma via nova e' tentada
    assert m.main(["garantir"]) == 1
    assert not [c for c in m.estado["chamadas"] if c[:2] == ["adb", "connect"]]


def test_gateways_do_pc_linux_pela_rota_padrao(m):
    # 30/11/2026: o PC roda Linux (ip -4 route show default)
    saida = ("default via 10.0.20.1 dev enp5s0 proto dhcp src 10.0.20.100 metric 100\n"
             "default via 192.168.1.1 dev wlp4s0 proto dhcp metric 600\n"
             "default via 10.0.20.1 dev enp5s0 metric 700\n")
    assert m.gateways_do_pc_linux(saida) == ["10.0.20.1", "192.168.1.1"]


def test_repasse_da_tailnet_conta_como_celular(m):
    assert m._do_celular(m.IP_REPASSE + ":5555", [])
    assert not m._do_celular("127.0.0.1:5555", [])


def test_outro_celular_no_cabo_nao_derruba_o_a12_nem_abre_ponte(m, capsys):
    """09/12/2026: o Redmi da esposa no cabo era tratado como o A12 (derrubava a rede do A12 e abria 20140/8022/20129 nele)."""
    m.estado["cabo"] = m.estado["tcp"] = True
    m.estado["modelo"] = "M2006C3LII"
    m.main(["garantir"])
    chamadas = m.estado["chamadas"]
    assert not capsys.readouterr().out.startswith("cabo")
    assert ["adb", "disconnect", "100.64.0.3:5555"] not in chamadas
    assert not [c for c in chamadas if "reverse" in c and "tcp:%d" % m.PORTA_PONTE in c and "--remove" not in c]
