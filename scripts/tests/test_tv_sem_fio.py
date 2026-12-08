"""Testes do tv-sem-fio.py (Linux): leitura dos monitores, posicao da TV, som e devolucao do estado de antes."""
import importlib.util
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def carregar(tmp_path, monkeypatch):
    monkeypatch.setenv("TV_ESTADO", str(tmp_path / "estado"))
    spec = importlib.util.spec_from_file_location("tv_sem_fio", RAIZ / "tv-sem-fio.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KSCREEN = """Output: 1 Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays 49aa
\x1b[32menabled\x1b[0m
\tpriority 2
\tGeometry: 0,0 1920x1080
\tScale: 1.5
Output: 2 HDMI-A-1 483a
\tenabled
\tpriority 1
\tGeometry: 0,0 1440x900
\tScale: 1
"""


class Falso:
    def __init__(self, respostas=None):
        self.chamadas = []
        self.respostas = respostas or {}

    def __call__(self, cmd, timeout=15):
        self.chamadas.append(cmd)
        for chave, resp in self.respostas.items():
            if " ".join(cmd).startswith(chave):
                return resp
        return 0, ""


def test_le_monitores_e_acha_a_tv(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    s = m.ler_saidas(KSCREEN)
    assert s["HDMI-A-1"]["geo"] == (0, 0, 1440, 900)
    assert s["Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays"]["escala"] == 1.5
    assert m.saida_tv(s) == "Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays"
    assert m.saida_tv({"HDMI-A-1": s["HDMI-A-1"]}) is None


def test_tv_vai_para_a_direita_em_100_por_cento(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    f = Falso()
    s = m.ler_saidas(KSCREEN)
    feitos = m.acertar_tela(s, m.saida_tv(s), rodar=f)
    assert ["kscreen-doctor", "output.Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays.position.1440,0"] in feitos
    assert ["kscreen-doctor", "output.Virtual-virtual-xdp-kde-org.gnome.NetworkDisplays.scale.1"] in feitos
    assert f.chamadas == feitos


def test_tv_ja_no_lugar_nao_mexe(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    s = m.ler_saidas(KSCREEN.replace("Geometry: 0,0 1920x1080", "Geometry: 1440,0 1920x1080").replace("Scale: 1.5", "Scale: 1"))
    assert m.acertar_tela(s, m.saida_tv(s), rodar=Falso()) == []


def test_som_vai_para_a_tv_e_move_o_que_toca(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    sinks = "54\talsa_output.usb-fone\tPipeWire\n2769\tgnome_network_displays_gnome-ne\tPipeWire\n"
    assert m.sink_tv(sinks) == "gnome_network_displays_gnome-ne"
    f = Falso({"pactl list short sink-inputs": (0, "7\t54\t1\n9\t54\t1\n")})
    m.som_para("gnome_network_displays_gnome-ne", rodar=f)
    assert ["pactl", "move-sink-input", "7", "gnome_network_displays_gnome-ne"] in f.chamadas
    assert ["pactl", "move-sink-input", "9", "gnome_network_displays_gnome-ne"] in f.chamadas


def test_antena_so_sai_da_rede_com_internet_no_cabo(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    assert m.internet_pelo_cabo(rodar=Falso({"ip route": (0, "1.1.1.1 via 10.0.20.1 dev enp5s0 src x")}))
    assert not m.internet_pelo_cabo(rodar=Falso({"ip route": (0, "1.1.1.1 via 192.168.1.1 dev wlp4s0 src x")}))


def test_guarda_uma_vez_e_devolve_wifi_e_som(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    f = Falso({"nmcli -t": (0, "aaaa-uuid:802-11-wireless:wlp4s0\nbbbb:802-3-ethernet:enp5s0\n"),
               "pactl get-default-sink": (0, "alsa_output.usb-fone\n")})
    antes = m.guardar_antes(rodar=f)
    assert antes["wifi_uuid"] == "aaaa-uuid" and antes["sink"] == "alsa_output.usb-fone"
    # a segunda chamada nao sobrescreve (o Wi-Fi ja estaria desconectado)
    assert m.guardar_antes(rodar=Falso({"nmcli -t": (0, "")}))["wifi_uuid"] == "aaaa-uuid"
    m.gravar_antes(dict(antes, wifi_tirado=True))  # o ligar tirou o Wi-Fi da rede
    g = Falso()
    msg = m.restaurar(rodar=g)
    assert ["nmcli", "con", "up", "uuid", "aaaa-uuid"] in g.chamadas
    assert ["pactl", "set-default-sink", "alsa_output.usb-fone"] in g.chamadas
    assert "Wi-Fi de volta" in msg
    assert not m.ANTES.exists()
    assert json.dumps(antes)  # sem nome de rede: so o UUID


def test_usa_a_versao_corrigida_quando_existe(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    monkeypatch.delenv("TV_BITRATE_KBIT", raising=False)
    cmd = m.comando_app(rodar=Falso({"flatpak info": (0, "")}))
    assert cmd[-1] == "org.gnome.NetworkDisplays//tvsemfio" and "--env=ND_BITRATE_KBIT=8000" in cmd
    assert m.comando_app(rodar=Falso({"flatpak info": (1, "nao instalado")})) == ["flatpak", "run", "org.gnome.NetworkDisplays"]


def test_antes_corrompido_nao_trava(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    m.PASTA.mkdir(parents=True, exist_ok=True)
    m.ANTES.write_text("{meio", encoding="utf-8")
    assert m.restaurar(rodar=Falso()) == "nada a devolver"
    assert not m.ANTES.exists()


def test_wifi_que_nao_saiu_da_rede_nao_e_religado(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    m.gravar_antes({"wifi_uuid": "aaaa", "sink": None, "wifi_tirado": False})
    g = Falso()
    m.restaurar(rodar=g)
    assert not any(c[:3] == ["nmcli", "con", "up"] for c in g.chamadas)


def test_vigia_para_de_consultar_o_kwin_depois_de_ajustar(tmp_path, monkeypatch):
    """08/12/2026: kscreen-doctor a cada segundo travava a imagem da TV ~0,2 s por segundo (vigia pausado = 0 quedas)."""
    m = carregar(tmp_path, monkeypatch)
    f = Falso({"kscreen-doctor -o": (0, KSCREEN)})
    links = iter([True] * 10)
    m.vigia(rodar=f, app_vivo=lambda: True, link=lambda: next(links), dormir=lambda s: None, voltas=10)
    assert sum(1 for c in f.chamadas if c[:2] == ["kscreen-doctor", "-o"]) == 1


def test_vigia_volta_a_ajustar_quando_o_link_cai_e_volta(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    f = Falso({"kscreen-doctor -o": (0, KSCREEN)})
    seq = iter([True, True, False, True, True, True])        # voltas 1-2 ok, 3 caiu, 4+ voltou
    pausas = []
    m.vigia(rodar=f, app_vivo=lambda: True, link=lambda: next(seq), dormir=pausas.append, voltas=6)
    assert sum(1 for c in f.chamadas if c[:2] == ["kscreen-doctor", "-o"]) == 2
    assert pausas[0] == 2.0, "ajustado = olha so o app e o link, a cada 2 s"


def test_desligar_so_acha_o_vigia_de_verdade(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    proc = tmp_path / "proc"
    for pid, args in {"10": [b"python3", b"/x/scripts/tv-sem-fio.py", b"vigia"],
                      "11": [b"bash", b"-c", b"pgrep -f 'tv-sem-fio.py vigia'"],          # o texto num terminal
                      "12": [b"python3", b"/x/scripts/tv-sem-fio.py", b"status"],
                      "13": [b"python3", b"/x/scripts/tv-sem-fio.py", b"vigia"]}.items():
        (proc / pid).mkdir(parents=True)
        (proc / pid / "cmdline").write_bytes(b"\0".join(args) + b"\0")
    assert sorted(m.pids_do_vigia(proc, eu=13)) == [10]


def test_link_tv_so_conta_o_grupo(tmp_path, monkeypatch):
    m = carregar(tmp_path, monkeypatch)
    net = tmp_path / "net"
    (net / "p2p-dev-wlp4s0").mkdir(parents=True)
    assert not m.link_tv(net)
    (net / "p2p-wlp4s0-15").mkdir()
    assert m.link_tv(net)
