"""Testes do `rede-root` do Termux (scripts/celular-kit/bin/rede-root): firewall por UID, hosts de telemetria, medir a
propria conexao e diagnostico do compartilhamento (etapa 2 do ROOT-PLANO).
O mundo e falso: su, iptables/ip6tables (regras num arquivo), pm, ip, ping, curl, dumpsys, termux-wifi-connectioninfo e
mount sao de mentira; o hosts do "sistema" e do "modulo do Magisk" sao arquivos em pasta temporaria. Nada toca o celular,
a rede nem o adb."""
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = RAIZ / "scripts" / "celular-kit" / "bin" / "rede-root"
LISTA = RAIZ / "scripts" / "root" / "hosts-telemetria.txt"
pytestmark = pytest.mark.skipif(not pathlib.Path("/bin/sh").exists(), reason="precisa de /bin/sh")

FALSO_SU = r"""#!/bin/sh
echo "su $*" >> "$FAKE_LOG"
[ "$1" = "-mm" ] && shift
[ "$1" = "-c" ] || exit 1
shift
[ "$1" = "id" ] && { echo "uid=0(root) gid=0(root)"; exit 0; }
FAKE_ROOTCTX=1 exec sh -c "$1"
"""
FALSO_IPT = r"""#!/bin/sh
n=$(basename "$0"); R="$FAKE_ESTADO/$n.rules"; C="$FAKE_ESTADO/$n.chains"
touch "$R" "$C"; echo "$n $*" >> "$FAKE_LOG"
[ "$FAKE_ROOTCTX" = 1 ] || { echo "Permission denied (you must be root)" >&2; exit 4; }
[ "$1" = "-w" ] && shift
op="$1"; ch="$2"; shift 2; rest="$*"
existe() { [ "$1" = OUTPUT ] && return 0; [ "$1" = oem_out ] && [ ! -e "$FAKE_ESTADO/sem_oem" ] && return 0; grep -qxF "$1" "$C"; }
case "$op" in
  -N) existe "$ch" && exit 1; echo "$ch" >> "$C" ;;
  -X) grep -vxF "$ch" "$C" > "$C.n"; mv "$C.n" "$C" ;;
  -F) grep -v "^$ch|" "$R" > "$R.n"; mv "$R.n" "$R" ;;
  -A|-I) existe "$ch" || exit 1; echo "$ch|$rest" >> "$R" ;;
  -C) grep -qxF "$ch|$rest" "$R" ;;
  -D) grep -qxF "$ch|$rest" "$R" || exit 1; grep -vxF "$ch|$rest" "$R" > "$R.n"; mv "$R.n" "$R" ;;
  -S) existe "$ch" || exit 1; echo "-N $ch"; grep "^$ch|" "$R" | sed "s/^$ch|/-A $ch /" ;;
  -L) existe "$ch" ;;
  *) exit 2 ;;
esac
"""
FALSO_PM = '#!/bin/sh\necho "pm $*" >> "$FAKE_LOG"\ncat "$FAKE_ESTADO/pacotes"\n'
FALSO_IP = r"""#!/bin/sh
echo "ip $*" >> "$FAKE_LOG"
case "$*" in
  "route get 1.1.1.1") cat "$FAKE_ESTADO/rota_get" ;;
  "route show table all") cat "$FAKE_ESTADO/rota_all" 2>/dev/null ;;
  "-4 addr show dev"*) cat "$FAKE_ESTADO/addr" 2>/dev/null ;;
  *) exit 1 ;;
esac
"""
FALSO_PING = r"""#!/bin/sh
echo "ping $*" >> "$FAKE_LOG"
echo "3 packets transmitted, 3 received, 0% packet loss, time 2003ms"
echo "rtt min/avg/max/mdev = 1.000/2.500/4.000/0.500 ms"
"""
FALSO_CURL = '#!/bin/sh\necho "curl $*" >> "$FAKE_LOG"\nprintf "%s" "$(cat "$FAKE_ESTADO/http" 2>/dev/null || echo 204)"\n'
FALSO_DUMPSYS = r"""#!/bin/sh
echo "dumpsys $* root=$FAKE_ROOTCTX" >> "$FAKE_LOG"
if [ "$FAKE_ROOTCTX" != 1 ]; then echo "Permission Denial: can't dump WifiService"; exit 0; fi
case "$1" in
  wifi) echo "mWifiInfo SSID: \"RedeSecretaDaCasa\", BSSID: 12:34:56:78:9a:bc, MAC: de:ad:be:ef:00:01, Wi-Fi standard: 4, RSSI: -51, Link speed: 78Mbps, Frequency: 2417MHz" ;;
  tethering) echo "Tethering:"; echo "  upstream: wlan0 cliente aa:bb:cc:dd:ee:ff"; echo "  outra coisa" ;;
esac
"""
FALSO_WIFI_API = ('#!/bin/sh\necho "termux-wifi $*" >> "$FAKE_LOG"\n'
                  'echo \'{"ssid":"RedeSecretaDaCasa","bssid":"12:34:56:78:9a:bc","mac_address":"de:ad:be:ef:00:01",'
                  '"rssi":-60,"link_speed_mbps":72,"frequency_mhz":2437}\'\n')
FALSO_LOG = '#!/bin/sh\necho "$(basename "$0") $*" >> "$FAKE_LOG"\n'
UTILITARIOS = ("sh", "cat", "grep", "mv", "touch", "basename", "sed", "mkdir", "chmod", "test")

PACOTES = """package:com.termux uid:10150
package:org.videolan.vlc uid:10200
package:com.facebook.katana uid:10210
package:com.exemplo.dividido uid:10220
package:com.google.android.gsf.extra uid:10220
package:com.exemplo.sistema uid:1000
"""
HOSTS_ORIGINAL = "127.0.0.1       localhost\n::1             ip6-localhost\n"


class Mundo:
    def __init__(self, base, root=True):
        self.base = base
        self.fakebin = base / "fakebin"
        self.util = base / "util"
        self.estado = base / "estado"
        self.dados = base / "dados"
        for d in (self.fakebin, self.util, self.estado, self.dados):
            d.mkdir(parents=True)
        self.log = self.estado / "log.txt"
        self.log.write_text("")
        falsos = {"iptables": FALSO_IPT, "ip6tables": FALSO_IPT, "pm": FALSO_PM, "ip": FALSO_IP, "ping": FALSO_PING,
                  "curl": FALSO_CURL, "dumpsys": FALSO_DUMPSYS, "termux-wifi-connectioninfo": FALSO_WIFI_API,
                  "mount": FALSO_LOG, "umount": FALSO_LOG, "chcon": FALSO_LOG}
        if root:
            falsos["su"] = FALSO_SU
        for nome, texto in falsos.items():
            f = self.fakebin / nome
            f.write_text(texto)
            f.chmod(0o755)
        for u in UTILITARIOS:
            achado = shutil.which(u, path="/usr/bin:/bin")
            if achado:
                (self.util / u).symlink_to(achado)
        (self.estado / "pacotes").write_text(PACOTES)
        (self.estado / "rota_get").write_text("1.1.1.1 via 172.30.0.1 dev wlan0 src 172.30.12.34 uid 10150\n")
        self.sistema = base / "system-etc-hosts"
        self.sistema.write_text(HOSTS_ORIGINAL)
        self.modulo = base / "modules" / "hosts"
        self.env = {
            "PATH": f"{self.fakebin}:{self.util}",
            "HOME": str(base / "home"),
            "FAKE_LOG": str(self.log),
            "FAKE_ESTADO": str(self.estado),
            "REDE_ROOT_DIR": str(self.dados),
            "REDE_ROOT_SU": str(self.fakebin / "su") if root else "su-que-nao-existe",
            "REDE_ROOT_LISTA": str(LISTA),
            "REDE_ROOT_MODULO": str(self.modulo),
            "REDE_ROOT_HOSTS_SISTEMA": str(self.sistema),
            "REDE_ROOT_BIND_ARQ": str(base / "bind" / "hosts"),
            "REDE_ROOT_DNS_ALVO": "localhost",
            "REDE_ROOT_IFACES": "lo,wlan0",
        }

    def cria_modulo(self, texto=HOSTS_ORIGINAL):
        alvo = self.modulo / "system" / "etc" / "hosts"
        alvo.parent.mkdir(parents=True)
        alvo.write_text(texto)
        return alvo

    def roda(self, *args):
        p = subprocess.Popen([sys.executable, "-B", str(SCRIPT), *args], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)
        out, err = p.communicate(timeout=60)
        return p.returncode, out + err

    def regras(self, nome="iptables"):
        f = self.estado / f"{nome}.rules"
        return f.read_text().splitlines() if f.exists() else []

    def registro(self):
        return self.log.read_text()


@pytest.fixture
def mundo(tmp_path):
    return Mundo(tmp_path)


@pytest.fixture
def sem_root(tmp_path):
    return Mundo(tmp_path, root=False)


def carrega_modulo():
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("rede_root", str(SCRIPT))
    spec = importlib.util.spec_from_loader("rede_root", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- sem root
@pytest.mark.parametrize("args", [("firewall", "status"), ("firewall", "bloquear", "org.videolan.vlc", "--aplicar"),
                                  ("firewall", "restaurar", "--aplicar"), ("firewall", "limpar", "--aplicar"),
                                  ("hosts", "aplicar", "--aplicar"), ("hosts", "desfazer", "--aplicar"),
                                  ("compartilhar", "status")])
def test_sem_root_diz_etapa_2_e_sai_3(sem_root, args):
    cod, s = sem_root.roda(*args)
    assert cod == 3, s
    assert "precisa de root (etapa 2)" in s
    assert "iptables" not in sem_root.registro()


def test_sem_root_compartilhar_ainda_explica_vpn_hotspot(sem_root):
    cod, s = sem_root.roda("compartilhar", "status")
    assert cod == 3 and "VPN Hotspot" in s and "TTL" in s and "SEDUC" in s


def test_sem_root_medir_funciona_e_mascara(sem_root):
    cod, s = sem_root.roda("medir")
    assert cod == 0, s
    reg = json.loads((sem_root.dados / "medidas.jsonl").read_text().splitlines()[-1])
    assert reg["rede"] == "wifi" and reg["interface"] == "wlan0" and reg["gateway"] == "172.30.0.1"
    assert reg["escola"] is True and "SEDUC" in s
    assert reg["wifi"]["rssi"] == -60 and reg["wifi_fonte"] == "termux-api"
    assert reg["ping_gw_ms"] == 2.5 and reg["ping_1111_ms"] == 2.5 and reg["portal"] == "livre"
    texto = (sem_root.dados / "medidas.jsonl").read_text() + s
    for segredo in ("RedeSecretaDaCasa", "12:34:56", "de:ad:be:ef"):
        assert segredo not in texto
    # so mede o proprio celular: ping so no gateway e no 1.1.1.1, nada de varredura
    pings = [l for l in sem_root.registro().splitlines() if l.startswith("ping ")]
    assert len(pings) == 2 and all(l.endswith(("172.30.0.1", "1.1.1.1")) for l in pings)


def test_sem_root_protegido_e_recusado_antes(sem_root):
    cod, s = sem_root.roda("firewall", "bloquear", "com.termux", "--aplicar")
    assert cod == 2 and "RECUSADO" in s


# ---------------------------------------------------------------- medir com root
def test_medir_com_root_usa_dumpsys_e_detecta_portal(mundo):
    (mundo.estado / "http").write_text("200")
    cod, s = mundo.roda("medir", "--json", "--sem-gravar")
    assert cod == 0, s
    reg = json.loads(s.strip().splitlines()[-1])
    assert reg["portal"] == "portal" and reg["wifi_fonte"] == "dumpsys(root)" and reg["wifi"]["link_mbps"] == 78
    assert "RedeSecretaDaCasa" not in s and "de:ad:be:ef" not in s
    assert not (mundo.dados / "medidas.jsonl").exists()


def test_medir_com_vpn_acha_a_rede_de_baixo(mundo):
    (mundo.estado / "rota_get").write_text("1.1.1.1 dev tun0 table 1023 src 100.64.0.5 uid 10150\n")
    (mundo.estado / "rota_all").write_text("default dev tun0 table tun0\ndefault via 192.168.1.1 dev wlan0 table wlan0 proto static\n")
    (mundo.estado / "addr").write_text("    inet 192.168.1.4/24 brd 192.168.1.255 scope global wlan0\n")
    cod, s = mundo.roda("medir", "--json", "--sem-gravar")
    reg = json.loads(s.strip().splitlines()[-1])
    assert reg["vpn"] is True and reg["interface"] == "wlan0" and reg["gateway"] == "192.168.1.1"
    assert reg["ip_local"] == "192.168.1.4" and reg["escola"] is False


# ---------------------------------------------------------------- firewall
def test_bloquear_simulacao_nao_muda_nada(mundo):
    cod, s = mundo.roda("firewall", "bloquear", "org.videolan.vlc")
    assert cod == 0 and "SIMULACAO" in s and "--uid-owner 10200" in s
    assert mundo.regras() == [] and mundo.regras("ip6tables") == []
    assert not (mundo.dados / "firewall.json").exists()


def test_bloquear_aplicar_cadeia_propria_v4_e_v6_com_desfazer(mundo):
    cod, s = mundo.roda("firewall", "bloquear", "org.videolan.vlc", "--aplicar")
    assert cod == 0, s
    for b in ("iptables", "ip6tables"):
        r = mundo.regras(b)
        assert "oem_out|-j a12emb" in r
        assert "a12emb|-m owner --uid-owner 10200 -j REJECT" in r
        assert not any(l.startswith(("OUTPUT|", "ts-")) for l in r)  # nao mexe no OUTPUT nem na Tailscale
    est = json.loads((mundo.dados / "firewall.json").read_text())
    assert est["pacotes"] == {"org.videolan.vlc": 10200}
    assert list((mundo.dados / "backup").glob("firewall-*.rules"))
    assert "liberar org.videolan.vlc --aplicar" in s
    # de novo: nada a mudar (idempotente)
    cod, s = mundo.roda("firewall", "bloquear", "org.videolan.vlc", "--aplicar")
    assert cod == 0 and mundo.regras().count("a12emb|-m owner --uid-owner 10200 -j REJECT") == 1


def test_sem_oem_out_usa_o_topo_do_output(mundo):
    (mundo.estado / "sem_oem").write_text("")
    cod, s = mundo.roda("firewall", "bloquear", "org.videolan.vlc", "--aplicar")
    assert cod == 0 and "OUTPUT|-j a12emb" in mundo.regras()


def test_liberar_desfaz(mundo):
    mundo.roda("firewall", "bloquear", "org.videolan.vlc", "--aplicar")
    cod, s = mundo.roda("firewall", "liberar", "org.videolan.vlc", "--aplicar")
    assert cod == 0, s
    assert not any("uid-owner" in l for l in mundo.regras() + mundo.regras("ip6tables"))
    assert json.loads((mundo.dados / "firewall.json").read_text())["pacotes"] == {}


@pytest.mark.parametrize("pacote", ["com.termux", "com.tailscale.ipn", "com.google.android.gms", "com.android.vending",
                                    "com.samsung.android.messaging", "com.samsung.android.dialer", "br.gov.meugovbr"])
def test_protegidos_recusados(mundo, pacote):
    cod, s = mundo.roda("firewall", "bloquear", pacote, "--aplicar")
    assert cod == 2 and "RECUSADO" in s
    assert mundo.regras() == []


def test_uid_dividido_com_protegido_e_sistema_recusados(mundo):
    cod, s = mundo.roda("firewall", "bloquear", "com.exemplo.dividido", "--aplicar")
    assert cod == 2 and "dividido" in s
    cod, s = mundo.roda("firewall", "bloquear", "com.exemplo.sistema", "--aplicar")
    assert cod == 2 and "sistema" in s
    assert mundo.regras() == []


def test_nome_invalido_e_nao_instalado(mundo):
    cod, s = mundo.roda("firewall", "bloquear", "a;rm -x", "--aplicar")
    assert cod == 2 and "invalido" in s
    cod, s = mundo.roda("firewall", "bloquear", "org.nao.instalado", "--aplicar")
    assert cod == 1 and "nao esta instalado" in s


def test_salvar_limpar_restaurar(mundo):
    mundo.roda("firewall", "bloquear", "org.videolan.vlc", "--aplicar")
    mundo.roda("firewall", "bloquear", "com.facebook.katana", "--aplicar")
    cod, s = mundo.roda("firewall", "salvar")
    assert cod == 0 and (mundo.dados / "firewall-salvo.json").exists()
    cod, s = mundo.roda("firewall", "limpar", "--aplicar")
    assert cod == 0, s
    assert mundo.regras() == [] and mundo.regras("ip6tables") == []
    assert "a12emb" not in (mundo.estado / "iptables.chains").read_text()
    cod, s = mundo.roda("firewall", "restaurar")
    assert cod == 0 and "SIMULACAO" in s and mundo.regras() == []
    cod, s = mundo.roda("firewall", "restaurar", "--aplicar")
    assert cod == 0, s
    r = mundo.regras()
    assert "a12emb|-m owner --uid-owner 10200 -j REJECT" in r and "a12emb|-m owner --uid-owner 10210 -j REJECT" in r
    cod, s = mundo.roda("firewall", "status")
    assert cod == 0 and "2 regra(s)" in s and "ligado" in s


# ---------------------------------------------------------------- hosts
def test_lista_real_valida_com_fonte_e_sem_essenciais():
    mod = carrega_modulo()
    dominios, erros = mod.validar_lista(LISTA.read_text(encoding="utf-8"))
    assert erros == [] and len(dominios) >= 20
    for d in dominios:
        assert mod.essencial(d) is None
    for nunca in ("play.googleapis.com", "connectivitycheck.gstatic.com", "graph.facebook.com", "gov.br"):
        assert nunca not in dominios


@pytest.mark.parametrize("ruim", ["sed.educacao.sp.gov.br", "www.santander.com.br", "play.google.com",
                                  "controlplane.tailscale.com", "login.microsoftonline.com", "172.30.0.1",
                                  "salafuturo.exemplo.com", "pix.exemplo.com", "connectivitycheck.gstatic.com"])
def test_lista_com_essencial_e_recusada_inteira(mundo, tmp_path, ruim):
    lista = tmp_path / "ruim.txt"
    lista.write_text(f"# FONTE: teste\nad.doubleclick.net\n{ruim}\n")
    mundo.env["REDE_ROOT_LISTA"] = str(lista)
    alvo = mundo.cria_modulo()
    cod, s = mundo.roda("hosts", "aplicar", "--aplicar")
    assert cod == 2 and "RECUSADO" in s
    assert alvo.read_text() == HOSTS_ORIGINAL


def test_lista_sem_fonte_recusada(mundo, tmp_path):
    lista = tmp_path / "sem-fonte.txt"
    lista.write_text("ad.doubleclick.net\n")
    mundo.env["REDE_ROOT_LISTA"] = str(lista)
    cod, s = mundo.roda("hosts", "aplicar")
    assert cod == 2 and "FONTE" in s


def test_hosts_modulo_simular_aplicar_desfazer(mundo):
    alvo = mundo.cria_modulo()
    cod, s = mundo.roda("hosts", "aplicar")
    assert cod == 0 and "SIMULACAO" in s and alvo.read_text() == HOSTS_ORIGINAL
    cod, s = mundo.roda("hosts", "aplicar", "--aplicar")
    assert cod == 0, s
    novo = alvo.read_text()
    assert novo.startswith(HOSTS_ORIGINAL) and "0.0.0.0 ad.doubleclick.net" in novo and "# a12emb-fim" in novo
    assert list((mundo.dados / "backup").glob("hosts-antes-*.txt"))
    # aplicar de novo nao duplica o bloco
    mundo.roda("hosts", "aplicar", "--aplicar")
    assert alvo.read_text().count("# a12emb-inicio") == 1
    cod, s = mundo.roda("hosts", "desfazer", "--aplicar")
    assert cod == 0, s
    assert alvo.read_text() == HOSTS_ORIGINAL


def test_hosts_sem_modulo_explica_e_bind_monta(mundo):
    cod, s = mundo.roda("hosts", "aplicar", "--aplicar")
    assert cod == 1 and "Hosts sem sistema" in s
    cod, s = mundo.roda("hosts", "aplicar", "--bind", "--aplicar")
    assert cod == 0, s
    bind = pathlib.Path(mundo.env["REDE_ROOT_BIND_ARQ"])
    assert bind.read_text().startswith(HOSTS_ORIGINAL) and "0.0.0.0 app-measurement.com" in bind.read_text()
    assert f"mount -o bind {bind} {mundo.sistema}" in mundo.registro()
    assert "su -mm -c mount" in mundo.registro()
    assert mundo.sistema.read_text() == HOSTS_ORIGINAL   # o hosts do sistema em si nunca e gravado
    cod, s = mundo.roda("hosts", "desfazer", "--aplicar")
    assert cod == 0 and f"umount {mundo.sistema}" in mundo.registro()


def test_hosts_status_conta_o_bloco(mundo):
    mundo.sistema.write_text(HOSTS_ORIGINAL + "# a12emb-inicio x\n0.0.0.0 a.exemplo.com\n0.0.0.0 b.exemplo.com\n# a12emb-fim\n")
    mundo.cria_modulo()
    cod, s = mundo.roda("hosts", "status")
    assert cod == 0 and "2 dominio(s)" in s and "presente" in s


# ---------------------------------------------------------------- compartilhar e uso
def test_compartilhar_com_root_mascara_mac(mundo):
    mundo.env["REDE_ROOT_IFACES"] = "lo,wlan0,swlan0,tun0"
    cod, s = mundo.roda("compartilhar", "status")
    assert cod == 0 and "Hotspot Wi-Fi: LIGADO" in s and "VPN Hotspot" in s
    assert "aa:bb:cc:dd:ee:ff" not in s and "xx:xx:xx:xx:xx:xx" in s


def test_uso(mundo):
    cod, s = mundo.roda()
    assert cod == 2 and "rede-root firewall" in s
    cod, s = mundo.roda("firewall", "voar")
    assert cod == 2 and "desconhecido" in s


def test_funcoes_de_leitura():
    mod = carrega_modulo()
    assert mod.media_ping("rtt min/avg/max/mdev = 10.1/20.25/30.0/1.0 ms") == 20.25
    assert mod.perda_ping("3 packets transmitted, 2 received, 33.3333% packet loss") == 33.3333
    w = mod.ler_wifi_dumpsys('mWifiInfo SSID: "x", BSSID: aa, MAC: bb, Wi-Fi standard: 5, RSSI: -70, Link speed: 433Mbps, Frequency: 5180MHz')
    assert w == {"rssi": -70, "link_mbps": 433, "freq_mhz": 5180, "padrao": 5}
    assert mod.tipo_rede("ccmni1") == "dados" and mod.tipo_rede("eth0") == "cabo"
    assert mod.tirar_bloco(mod.montar_hosts(HOSTS_ORIGINAL, ["x.com"])) == HOSTS_ORIGINAL
