"""Testes da telemetria de aparelhos (scripts/celular-kit/bin/telemetria e a rota PUT /v1/telemetria/perfil da ponte).
Pedido do Rafael em 17/11/2026: perfis de hardware, software e rede de qualquer aparelho, SEM dado pessoal.
Nada toca o celular, o adb ou a rede: as coletas de verdade foram conferidas a mao no PC (Windows e o .ps1 avulso)."""
import importlib.machinery
import importlib.util
import json
import pathlib
import types

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent.parent
TELEMETRIA = RAIZ / "scripts" / "celular-kit" / "bin" / "telemetria"


@pytest.fixture
def tel(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIVO_TELEMETRIA_DIR", str(tmp_path / "base"))
    carregador = importlib.machinery.SourceFileLoader("telemetria_kit", str(TELEMETRIA))
    spec = importlib.util.spec_from_loader("telemetria_kit", carregador)
    m = importlib.util.module_from_spec(spec)
    carregador.exec_module(m)
    monkeypatch.setattr(m, "TERMUX", False)
    monkeypatch.setattr(m, "BASE", tmp_path / "base")
    return m


def perfil_ok(tel, **extra):
    dados = {"alvo": "android", "origem": "adb",
             "aparelho": {"fabricante": "samsung", "modelo": "SM-A125M", "abis": ["arm64-v8a", "armeabi-v7a"], "android": "12"},
             "cpu": {"nome": "MT6765V/CB", "nucleos": 8}, "memoria": {"total_mb": 3700},
             "gpu": {"opengles": "3.2", "vulkan": True}, "software": {"versao": "10.0.26200", "powershell": "5.1.26100.8328"},
             "testes": {"cpu_sha256_mb_s_1nucleo": 210.5}}
    dados.update(extra)
    return tel.monta(dados, "PC da sala 3")


@pytest.mark.parametrize("texto,achado", [
    ("aa:bb:cc:dd:ee:ff", "MAC"), ("AA-BB-CC-DD-EE-FF", "MAC"), ("imei " + "1" * 15, "IMEI"),   # montado aqui: o sync barra 15 digitos seguidos no arquivo
    ("gateway 192.168.1.1", "IP"), ("10.0.20.100", "IP"), ("aluno@escola.sp.gov.br", "e-mail"), ("123.456.789-09", "CPF"),
    ('{"ssid": "Casa"}', "identificador"), ('{"serial": "R58N"}', "identificador"), ("android_id", "identificador"),
])
def test_privado_acha_dado_proibido(tel, texto, achado):
    assert tel.privado(texto) == achado


@pytest.mark.parametrize("texto", ["10.0.26200", "5.1.26100.8328", "OpenGL ES 3.2", "SM-A125M", "1 Gbps", "3901 MHz",
                                   "1600 x 720 x 4294967296 cores", "Realtek Gaming 2.5GbE Family Controller", "31.0.15.5222"])
def test_privado_nao_confunde_versao_e_medida(tel, texto):
    assert tel.privado(texto) is None


def test_perfil_valido_grava_e_resume(tel):
    p = perfil_ok(tel)
    assert p["arena"] == {"nucleos": 8, "ram_gb": 3.6, "cpu_mb_s": 210.5, "arm64": True, "opengles": "3.2", "vulkan": True}
    arq = tel.grava(p)
    assert arq.name == f"{p['id']}.json" and json.loads(arq.read_text(encoding="utf-8"))["id"] == p["id"]
    texto = tel.resumo()
    assert p["id"] in texto and "SM-A125M" in texto and (tel.BASE / "PERFIS.md").exists()


def test_id_aleatorio_nao_identifica(tel):
    assert perfil_ok(tel)["id"] != perfil_ok(tel)["id"]


def test_perfil_com_mac_e_recusado_inteiro(tel):
    p = perfil_ok(tel, rede={"placa": "x", "endereco": "02:00:00:aa:bb:cc"})
    with pytest.raises(ValueError, match="MAC"):
        tel.grava(p)
    assert not list(tel.BASE.glob("*.json"))


def test_secao_desconhecida_e_recusada(tel):
    p = perfil_ok(tel)
    p["contatos"] = []
    with pytest.raises(ValueError, match="secao"):
        tel.confere(p)


def test_monta_descarta_secao_fora_da_lista(tel):
    p = perfil_ok(tel, apps=["com.whatsapp"])
    assert "apps" not in p and "whatsapp" not in json.dumps(p)


def test_inventario_de_programas_so_vale_para_pc(tel):
    # dados fictícios: celular nunca leva lista de apps; PC (notebook da escola) leva inventário e processos
    cel = tel.monta({"alvo": "android", "apps": {"total": 1, "lista": [{"n": "App Ficticio"}]}, "sistema": {}}, "cel")
    assert "apps" not in cel and "sistema" not in cel
    pc = tel.monta({"alvo": "pc", "apps": {"total": 1, "lista": [{"n": "Editor Ficticio", "v": "2.1"}]},
                    "processos": {"total": 3}, "sistema": {"firmware": "UEFI"}}, "notebook")
    assert pc["apps"]["total"] == 1 and pc["processos"]["total"] == 3
    assert tel.confere(pc)
    cel["apps"] = {"total": 1}
    with pytest.raises(ValueError, match="secao"):
        tel.confere(cel)


def test_coletor_pc_tira_versao_dos_nomes(tel):
    # 4 números com ponto num nome de programa parecem IP e recusariam a ficha inteira
    assert "function N(" in tel.PS_COLETA and "n = (N $_.DisplayName 60)" in tel.PS_COLETA


@pytest.mark.parametrize("rotulo", ["celular 11987654321", "ra 123456789", "fulano@gmail.com", "PC 192.168.0.10"])
def test_rotulo_com_dado_pessoal_e_recusado(tel, rotulo):
    with pytest.raises(SystemExit):
        tel.limpa_rotulo(rotulo)


def test_regua_do_pc_ignora_placa_virtual(tel):
    p = tel.monta({"alvo": "pc", "cpu": {"nucleos": 6, "avx": True, "avx2": True}, "memoria": {"total_mb": 12074},
                   "gpu": {"placas": [{"nome": "Virtual Display Driver"}, {"nome": "AMD Radeon(TM) Graphics"}]}}, None)
    assert p["arena"]["gpu"] == "AMD Radeon(TM) Graphics" and p["arena"]["avx"] is True


def test_script_pc_nao_le_identificador(tel):
    ps = tel.PS_COLETA.lower()
    for proibido in ("serialnumber", "macaddress", "csname", "username", "registereduser", "uuid", "processorid", "domain"):
        assert proibido not in ps, proibido


def test_adb_nunca_pede_propriedade_de_serie(tel):
    assert not any("serial" in chave or "imei" in chave for chave in tel.PROPS.values())


# ------------------------------------------------------------------ a ponte do PC recebe o perfil
@pytest.fixture
def ponte(tmp_path, importa_script):
    m = importa_script("ponte-pc.py")
    proj, base = tmp_path / "proj", tmp_path / "caixa"
    (proj / "scripts").mkdir(parents=True)
    p = m.Ponte(proj, base)
    p.perfis = tmp_path / "perfis"
    return types.SimpleNamespace(m=m, p=p)


def test_ponte_grava_perfil_valido_sem_sobrescrever(ponte, tel):
    perfil = perfil_ok(tel)
    corpo = tel.confere(perfil).encode("utf-8")
    assert ponte.p.telemetria_receber(perfil["id"], corpo) == {"gravado": f"{perfil['id']}.json"}
    assert "ja estava" in ponte.p.telemetria_receber(perfil["id"], corpo)["aviso"]
    assert len(list(ponte.p.perfis.glob("*.json"))) == 1


@pytest.mark.parametrize("estrago,status", [
    (lambda d: {**d, "rede": {"ip": "192.168.1.40"}}, 422),
    (lambda d: {**d, "rede": {"x": "02:00:00:aa:bb:cc"}}, 422),
    (lambda d: {**d, "contatos": []}, 422),
    (lambda d: {**d, "univo_telemetria": 9}, 400),
    (lambda d: {**d, "id": "000000000000"}, 400),
])
def test_ponte_recusa_perfil_ruim(ponte, tel, estrago, status):
    perfil = perfil_ok(tel)
    corpo = json.dumps(estrago(perfil)).encode("utf-8")
    with pytest.raises(ponte.m.ErroPonte) as e:
        ponte.p.telemetria_receber(perfil["id"], corpo)
    assert e.value.status == status and not ponte.p.perfis.exists()


def test_ponte_aceita_inventario_so_de_pc(ponte, tel):
    # 20/11/2026: a ponte recusava as seções do inventário de PC que o celular já mandava
    perfil = {**perfil_ok(tel), "apps": {"total": 2, "itens": [{"n": "Programa", "e": "Editora"}]}}
    with pytest.raises(ponte.m.ErroPonte) as e:
        ponte.p.telemetria_receber(perfil["id"], json.dumps({**perfil, "alvo": "android"}).encode("utf-8"))
    assert e.value.status == 422
    corpo = json.dumps({**perfil, "alvo": "pc", "sistema": {"edicao": "Pro"}, "processos": {"total": 9}}).encode("utf-8")
    assert ponte.p.telemetria_receber(perfil["id"], corpo) == {"gravado": f"{perfil['id']}.json"}


@pytest.mark.parametrize("nome", ["", "../x", "abc", "ABCDEF123456", None, "a" * 13])
def test_ponte_recusa_nome_ruim(ponte, nome):
    with pytest.raises(ponte.m.ErroPonte) as e:
        ponte.p.telemetria_receber(nome, b"{}")
    assert e.value.status == 400


def test_ponte_recusa_perfil_grande(ponte):
    with pytest.raises(ponte.m.ErroPonte) as e:
        ponte.p.telemetria_receber("a" * 12, b"x" * (ponte.m.MAX_PERFIL + 1))
    assert e.value.status == 413


def test_instalador_leva_o_comando_telemetria(ponte):
    assert ponte.m.ARQUIVOS_KIT_CELULAR["telemetria"] == "bin/telemetria"
    assert '"Bash(telemetria *)"' in ponte.m._MESCLA_PY


def test_pc_rede_termina_depois_de_gravar(tel, monkeypatch, tmp_path):
    # 20/11/2026: o "coletar pc-rede" gravava a ficha e caía no fim da função com "p" inexistente
    arq = tmp_path / "fila" / "x.json"
    enviados = []
    monkeypatch.setattr(tel, "coleta_pc_rede", lambda rotulo: arq)
    monkeypatch.setattr(tel, "enviar", lambda quieto=False: enviados.append(quieto))
    assert tel.principal(["coletar", "pc-rede", "notebook"]) == 0
    assert len(enviados) == 1


def test_coletor_pc_le_as_duas_visoes_do_registro(tel):
    # 20/11/2026: num PowerShell de 32 bits sumiam os programas de 64 bits (17 de 46)
    assert "'Registry64', 'Registry32'" in tel.PS_COLETA
    assert "HKLM:\SOFTWARE\WOW6432Node" not in tel.PS_COLETA


BT_FALSO = """Bluetooth Status
  enabled: true
  state: ON
  address: 11:22:33:44:55:66
  name: Celular do Fulano

AdapterProperties
  Name: Celular do Fulano
  MaxConnectedAudioDevices: 2
  A2dpOffloadEnabled: false
  Bonded devices:
    AA:BB:CC:DD:EE:01 [ DUAL ] JBL do Fulano
    AA:BB:CC:DD:EE:02 [ BR/EDR ] Controle GameSir

Profile: HeadsetService
  mActiveDevice: null
Profile: A2dpService
  mActiveDevice: AA:BB:CC:DD:EE:01
  mCodecConfig: {codecName:AAC,mCodecType:1}
Profile: HidHostService
"""

WIFI_FALSO = """mSoftApTetheredEvents:
event_type=0,time_stamp_millis=1,num_connected_clients=0,num_connected_clients_on_current_frequency=0,channel_frequency=2422,channel_bandwidth=2,generation=4,
event_type=2,time_stamp_millis=2,num_connected_clients=3,num_connected_clients_on_current_frequency=3,channel_frequency=5745,channel_bandwidth=4,generation=5,
event_type=1,time_stamp_millis=3,num_connected_clients=0,num_connected_clients_on_current_frequency=0,channel_frequency=0,channel_bandwidth=0,generation=0,
mCurrentSoftApConfiguration.SSID="Rede da Escola"
"""
TETHER_FALSO = """  Tether state:
    swlan0 - TetheredState - lastError = 0
    rndis0 - AvailableState - lastError = 0
  Current upstream interface(s): [rmnet_data1]
"""
NETDEV_FALSO = "  swlan0: 12000000 9000 0 0 0 0 0 0 34000000 8000 0 0 0 0 0 0\n"


def test_bluetooth_conta_e_classifica_sem_nome_nem_mac(tel):
    """05/12/2026: telemetria por Bluetooth para as IAs; nome do aparelho e MAC nunca entram."""
    b = tel.bluetooth_de_dumpsys(BT_FALSO)
    assert b == {"estado": "ligado", "pareados": 2, "tipos_pareados": {"DUAL": 1, "BR/EDR": 1},
                 "perfis": ["A2dp", "Headset", "HidHost"], "audio_simultaneo_max": 2, "a2dp_offload": False,
                 "audio_ativo": True, "codec_audio": "AAC"}
    texto = str(b)
    assert "Fulano" not in texto and "AA:BB" not in texto and "GameSir" not in texto


def test_hotspot_clientes_banda_trafego_sem_ssid_nem_ip(tel):
    h = tel.hotspot_de_dumpsys(WIFI_FALSO, TETHER_FALSO, NETDEV_FALSO)
    assert h["ligado"] is True and h["compartilha_por"] == ["wifi"]
    assert h["clientes_no_ultimo_evento"] == 3 and h["banda_ghz"] == 5 and h["largura_canal"] == "80 MHz" and h["geracao_wifi"] == 5
    assert h["internet_vem_de"] == ["dados"] and h["trafego_mb"] == {"recebido": 12.0, "enviado": 34.0}
    assert "Escola" not in str(h)


def test_perfil_de_bluetooth_passa_na_conferencia(tel):
    p = tel.monta({"alvo": "android", "origem": "bluetooth", "aparelho": {"modelo": "SM-A125M"},
                   "bluetooth": tel.bluetooth_de_dumpsys(BT_FALSO)}, "teste")
    assert "bluetooth" in p and tel.confere(p)


# --- 05/12/2026: PC com Linux no pc-cabo/pc-rede (curl ... | python3 -) ---
def test_lspci_so_placas_de_video_sem_barramento(tel):
    texto = ("00:00.0 Host bridge: Advanced Micro Devices, Inc. [AMD] Renoir Root Complex\n"
             "05:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Cezanne (rev c6)\n"
             "01:00.0 3D controller: NVIDIA Corporation GA107M [GeForce RTX 3050 Mobile] (rev a1)\n")
    assert tel.gpus_de_lspci(texto) == [{"nome": "Advanced Micro Devices, Inc. [AMD/ATI] Cezanne"},
                                        {"nome": "NVIDIA Corporation GA107M [GeForce RTX 3050 Mobile]"}]


def test_linhas_windows_e_linux_com_a_mesma_chave(tel):
    win, lin = tel.linhas_para_o_pc("10.0.10.50", "abc")
    assert win == 'powershell -NoProfile -Command "irm http://10.0.10.50:8765/abc/c | iex"'
    assert lin == "curl -fsS http://10.0.10.50:8765/abc/l | python3 -"


def test_coletor_linux_tira_a_parte_principal_e_devolve_pelo_post(tel):
    texto = tel.coletor_pc_linux("http://10.0.10.50:8765/abc/r")
    assert '\nif __name__ == "__main__":\n' not in texto    # nao roda o menu da telemetria no PC
    assert "coleta_pc(False)" in texto and "'http://10.0.10.50:8765/abc/r'" in texto
    compile(texto, "coletor", "exec")                         # e Python valido


def test_extras_linux_passa_na_conferencia(tel, monkeypatch):
    saidas = {"lspci": "05:00.0 VGA compatible controller: AMD Cezanne (rev c6)\n",
              "systemctl": "a.service loaded active running A\nb.service loaded active running B\n",
              "flatpak": "org.a.A\norg.b.B\n", "rpm": "x\ny\nz\n"}
    monkeypatch.setattr(tel.shutil, "which", lambda c: c if c in saidas else None)
    monkeypatch.setattr(tel, "roda", lambda cmd, prazo=20, entrada=None: saidas[cmd[0]])
    x = tel.extras_linux()
    assert x["gpu"] == {"placas": [{"nome": "AMD Cezanne"}]}
    assert x["processos"]["servicos_rodando"] == 2 and x["apps"] == {"flatpak_total": 2, "rpm_total": 3}
    p = tel.monta({"alvo": "pc", "origem": "linux", "cpu": {"nucleos": 4}, **x}, "pc-linux")
    tel.confere(p)                                            # lista fechada e nada proibido
    assert {"gpu", "sistema", "processos", "apps"} <= set(p)
