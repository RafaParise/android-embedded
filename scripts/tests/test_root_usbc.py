"""Testes do usbc (scripts/celular-kit/bin/usbc): telemetria do que se liga no USB-C do A12, preparada na etapa 1 do root.
Nada toca o celular nem o adb: o sysfs e uma arvore falsa (USBC_RAIZ) e o 'su' e falso (roda o script com o sh local
nessa arvore). As leituras de verdade so se conferem no A12 depois do root (etapa 2)."""
import importlib.machinery
import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parent.parent.parent
USBC = RAIZ / "scripts" / "celular-kit" / "bin" / "usbc"


def _sh(script, timeout=20):
    """Roda um script no sh local (Popen: o conftest bloqueia subprocess.run e qualquer comando com adb)."""
    proc = subprocess.Popen(["/bin/sh", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                            env={"PATH": "/usr/bin:/bin"})
    out, _ = proc.communicate(timeout=timeout)
    return proc.returncode, out


def arvore(base):
    """sysfs falso: porta Type-C em modo host com parceiro, carregador e um Arduino CDC + um CH340."""
    def w(rel, txt):
        f = base / rel.lstrip("/")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(txt + "\n")
    w("/sys/class/typec/port0/data_role", "[host] device")
    w("/sys/class/typec/port0/power_role", "[source] sink")
    w("/sys/class/typec/port0/power_operation_mode", "default")
    (base / "sys/class/typec/port0-partner").mkdir(parents=True)
    w("/sys/class/power_supply/usb/uevent", "POWER_SUPPLY_ONLINE=1\nPOWER_SUPPLY_USB_TYPE=SDP [DCP] PD\n"
      "POWER_SUPPLY_VOLTAGE_NOW=5012000\nPOWER_SUPPLY_CURRENT_MAX=1500000")
    w("/sys/class/power_supply/battery/uevent", "POWER_SUPPLY_CAPACITY=81\nPOWER_SUPPLY_TEMP=312\nPOWER_SUPPLY_STATUS=Charging")
    dev = "/sys/bus/usb/devices"
    w(f"{dev}/usb1/idVendor", "1d6b")
    w(f"{dev}/usb1/idProduct", "0002")
    for at, v in {"idVendor": "2341", "idProduct": "0043", "manufacturer": "Arduino (www.arduino.cc)",
                  "product": "Uno R3", "serial": "75830333238351F0D1A1", "bDeviceClass": "02", "speed": "12",
                  "bMaxPower": "100mA", "busnum": "1", "devnum": "3"}.items():
        w(f"{dev}/1-1/{at}", v)
    w(f"{dev}/1-1:1.0/bInterfaceClass", "02")
    (base / "drv/cdc_acm").mkdir(parents=True)
    (base / dev.lstrip("/") / "1-1:1.0/driver").symlink_to(base / "drv/cdc_acm")
    for at, v in {"idVendor": "1a86", "idProduct": "7523", "product": "USB Serial", "bDeviceClass": "ff"}.items():
        w(f"{dev}/1-2/{at}", v)
    w("/dev/ttyACM0", "")
    (base / "sys/class/tty/ttyACM0/device").mkdir(parents=True)
    (base / "sys/class/tty/ttyACM0/device/driver").symlink_to(base / "drv/cdc_acm")
    return base


@pytest.fixture
def usbc(tmp_path, monkeypatch):
    raiz = arvore(tmp_path / "raiz")
    monkeypatch.setenv("USBC_RAIZ", str(raiz))
    monkeypatch.setenv("USBC_DADOS", str(tmp_path / "dados"))
    carregador = importlib.machinery.SourceFileLoader("usbc_kit", str(USBC))
    spec = importlib.util.spec_from_loader("usbc_kit", carregador)
    m = importlib.util.module_from_spec(spec)
    carregador.exec_module(m)
    m.chamadas = []

    def rodar_falso(cmd, timeout=20, entrada=None):
        m.chamadas.append(cmd)
        if cmd[0] == m.SU and m._root_falso:
            return (0, "0\n") if cmd[2] == "id -u" else _sh(cmd[2], timeout)
        return 127, ""
    m._root_falso = False
    monkeypatch.setattr(m, "rodar", rodar_falso)
    monkeypatch.setattr(m.shutil, "which", lambda n: "/x/" + n if (n == m.SU and m._root_falso) else None)
    return m


def com_root(m, negar=True, monkeypatch=None):
    """Root falso; com negar=True o acesso direto e negado (como o SELinux do A12) e tudo passa pelo su."""
    m._root_falso = True
    m._root = None
    if negar:
        def negado(c):
            raise PermissionError(c)
        monkeypatch.setattr(m, "ler_direto", negado)


def test_mascara_serial(usbc):
    assert usbc.mascara("75830333238351F0D1A1") == "****D1A1"
    assert usbc.mascara("abc") == "****" and usbc.mascara("") == ""


@pytest.mark.parametrize("bruto,esperado", [("host [device]", "device"), ("[source] sink", "source"), ("device", "device")])
def test_papel_atual(usbc, bruto, esperado):
    assert usbc.atual(bruto) == esperado


def test_estado_sem_root_le_direto(usbc):
    e = usbc.estado()
    assert e["typec"]["port0"]["data_role"] == "host" and e["typec"]["port0"]["power_role"] == "source"
    assert e["parceiro_ligado"] and e["pd"] is False  # USB_TYPE atual e DCP, nao PD
    assert e["energia"]["usb"]["tensao_v"] == 5.01 and e["energia"]["usb"]["corrente_max_ma"] == 1500
    assert e["energia"]["battery"]["temp_c"] == 31.2
    assert any("HOST" in l and "FONTE" in l for l in usbc.texto_estado(e))


def test_estado_negado_sem_root_sai_3(usbc, monkeypatch, capsys):
    def negado(c):
        raise PermissionError(c)
    monkeypatch.setattr(usbc, "ler_direto", negado)
    monkeypatch.setattr(usbc, "listar_dir", lambda c: [])
    assert usbc.principal(["estado"]) == 3
    assert "precisa de root (etapa 2)" in capsys.readouterr().out


def test_listar_com_root_pelo_su_numa_chamada(usbc, monkeypatch):
    com_root(usbc, monkeypatch=monkeypatch)
    lista = {a["porta"]: a for a in usbc.aparelhos()}
    ard = lista["1-1"]
    assert ard["vid_pid"] == "2341:0043" and ard["produto"] == "Uno R3" and ard["driver"] == "cdc_acm"
    assert ard["serial"] == "****D1A1" and ard["dev"] == "/dev/bus/usb/001/003" and ard["classe"].startswith("comunicacao")
    assert "CH341" in lista["1-2"]["aviso"] and lista["usb1"]["raiz"]
    leituras = [c for c in usbc.chamadas if c[2] != "id -u"]
    assert len(leituras) == 1   # todos os atributos numa unica chamada de su
    texto = "\n".join(usbc.texto_aparelhos(list(lista.values())))
    assert "75830333238351F0D1A1" not in texto and "****D1A1" in texto


def test_listar_sem_root_diz_o_que_falta(usbc, monkeypatch, capsys):
    def negado(c):
        raise PermissionError(c)
    monkeypatch.setattr(usbc, "ler_direto", negado)
    assert usbc.principal(["listar"]) == 3
    out = capsys.readouterr().out
    assert "1-1" in out and "precisa de root (etapa 2)" in out


@pytest.mark.parametrize("cmd", [["capturar"], ["adb", "devices"], ["serial", "ler", "--aplicar"]])
def test_comandos_so_de_root_saem_3(usbc, capsys, cmd):
    assert usbc.principal(cmd) == 3
    assert "precisa de root (etapa 2)" in capsys.readouterr().out
    assert usbc.chamadas == []  # nem tentou su: nao existe


def test_vigiar_registra_conectar_e_desconectar(usbc, tmp_path, monkeypatch):
    base = pathlib.Path(usbc.RAIZ) / "sys/bus/usb/devices"
    passos = iter([lambda: (base / "1-3").mkdir(), lambda: (base / "1-1").rename(base.parent / "1-1-fora")])
    relogio = iter(range(100))
    monkeypatch.setattr(usbc.time, "monotonic", lambda: next(relogio))
    assert usbc.vigiar(segundos=2.5, intervalo=0, dormir=lambda s: next(passos, lambda: None)(),
                       agora=lambda: "2026-12-01T10:00:00") == 0
    regs = [json.loads(l) for f in (tmp_path / "dados").glob("vigia-*.jsonl") for l in f.read_text().splitlines()]
    assert {(r["porta"], r["evento"]) for r in regs} == {("1-3", "conectou"), ("1-1", "desconectou")}
    assert all(r["hora"] == "2026-12-01T10:00:00" for r in regs)


def test_capturar_sem_usbmon_faz_plano_b(usbc, monkeypatch, tmp_path, capsys):
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    monkeypatch.setattr(usbc, "config_kernel", lambda: {"USB_MON": "nao", "DEBUG_FS": "nao"})
    monkeypatch.setattr(usbc, "su_sh", lambda s, t=30: "[1.0] usb 1-1: new full-speed USB device\n[1.1] wlan0: x\n"
                        if "dmesg" in s else None)
    assert usbc.capturar(1) == 0
    out = capsys.readouterr().out
    assert "NAO tem usbmon" in out
    arq = next((tmp_path / "dados").glob("usb-kernel-*.txt")).read_text()
    assert "new full-speed" in arq and "wlan0" not in arq


def test_capturar_com_usbmon_sem_debugfs_simula(usbc, monkeypatch, capsys):
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    monkeypatch.setattr(usbc, "config_kernel", lambda: {"USB_MON": "y"})
    feitos = []
    monkeypatch.setattr(usbc, "su_sh", lambda s, t=30: feitos.append(s) or None)
    assert usbc.capturar(1) == 0
    assert "SIMULACAO" in capsys.readouterr().out and not any("mount" in s for s in feitos)


def test_serial_listar_e_simulacao(usbc, monkeypatch, capsys):
    com_root(usbc, monkeypatch=monkeypatch)
    assert usbc.principal(["serial"]) == 0
    out = capsys.readouterr().out
    assert "/dev/ttyACM0" in out and "cdc_acm" in out and "CH341" in out
    antes = len(usbc.chamadas)
    assert usbc.principal(["serial", "ler", "--baud", "9600"]) == 0
    assert "SIMULACAO" in capsys.readouterr().out
    assert not any("stty" in c[2] for c in usbc.chamadas[antes:])


def test_serial_ler_aplicar_grava_desfazer(usbc, monkeypatch, tmp_path, capsys):
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    scripts = []

    def su(s, t=30):
        scripts.append(s)
        return "500:5:bf:8a3b\n" if s.endswith("-g") else "temp=24.5\numid=60\n"
    monkeypatch.setattr(usbc, "su_sh", su)
    assert usbc.principal(["serial", "ler", "/dev/ttyACM0", "--linhas", "2", "--aplicar"]) == 0
    assert (tmp_path / "dados" / "serial-desfazer-dev_ttyACM0.txt").read_text().strip() == "500:5:bf:8a3b"
    assert "115200 raw" in scripts[1] and "head -n 2" in scripts[1] and scripts[1].endswith("500:5:bf:8a3b")
    assert "temp=24.5" in capsys.readouterr().out
    assert usbc.principal(["serial", "desfazer", "/dev/ttyACM0"]) == 0 and "500:5:bf:8a3b" in scripts[-1]


def test_serial_recusa_dev_fora_da_lista(usbc, monkeypatch):
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    assert usbc.principal(["serial", "ler", "/dev/block/mmcblk0", "--aplicar"]) == 2


def test_adb_so_leitura_e_derruba_servidor(usbc, monkeypatch, tmp_path, capsys):
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    monkeypatch.setattr(usbc.shutil, "which", lambda n: "/x/" + n)
    monkeypatch.setattr(usbc.pathlib.Path, "home", lambda: tmp_path)
    (tmp_path / ".android").mkdir()
    (tmp_path / ".android" / "adbkey").write_text("chave-falsa")
    enviados = []

    def adb_root(args, timeout=40):
        enviados.append(args)
        if args == ["devices"]:
            return 0, "List of devices attached\nRX8N30ABCD12\tdevice\n"
        if "dumpsys battery" in args:
            return 0, "  level: 77\n  temperature: 295\n  voltage: 4012\n  serial: nao-deve-sair\n"
        return 0, ""
    monkeypatch.setattr(usbc, "_adb_root", adb_root)
    assert usbc.principal(["adb", "devices"]) == 0
    assert usbc.principal(["adb", "bateria", "CD12"]) == 0
    out = capsys.readouterr().out
    assert "****CD12" in out and "RX8N30ABCD12" not in out and "29.5 C" in out and "nao-deve-sair" not in out
    assert enviados.count(["kill-server"]) == 2
    proibidos = ("install", "uninstall", "rm ", "reboot", "push", "pull", "settings put", "pm ")
    assert not any(p in " ".join(a) for a in enviados for p in proibidos)


def test_adb_subcomando_desconhecido(usbc):
    assert usbc.principal(["adb", "reboot"]) == 2


def test_relatorio_json_sem_serial_cheio(usbc, monkeypatch, capsys):
    com_root(usbc, monkeypatch=monkeypatch)
    monkeypatch.setattr(usbc, "config_kernel", lambda: {"USB_MON": "nao", "USB_ACM": "y"})
    assert usbc.principal(["relatorio", "--json"]) == 0
    rel = json.loads(capsys.readouterr().out)
    assert rel["root"] and len(rel["aparelhos"]) == 3
    assert "75830333238351F0D1A1" not in json.dumps(rel)
    assert usbc.principal(["relatorio"]) == 0
    assert "usbmon NAO" in capsys.readouterr().out


def test_processo_inteiro_com_su_falso_no_path(tmp_path):
    """O bin como processo, com um 'su' falso no PATH (id -u = 0; o resto roda no sh local)."""
    raiz = arvore(tmp_path / "raiz")
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    su = fakebin / "su"
    su.write_text('#!/bin/sh\n[ "$1" = -c ] && shift\n[ "$1" = "id -u" ] && { echo 0; exit 0; }\nexec sh -c "$1"\n')
    su.chmod(0o755)
    env = {"PATH": f"{fakebin}:/usr/bin:/bin", "HOME": str(tmp_path), "USBC_RAIZ": str(raiz),
           "USBC_DADOS": str(tmp_path / "dados")}
    proc = subprocess.Popen([sys.executable, str(USBC), "listar"], env=env, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    out, _ = proc.communicate(timeout=60)
    assert proc.returncode == 0 and "2341:0043" in out and "****D1A1" in out
    env["PATH"] = str(tmp_path / "vazio")  # sem su nenhum (o su do PC pediria senha)
    proc = subprocess.Popen([sys.executable, str(USBC), "capturar"], env=env, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, text=True)
    out, _ = proc.communicate(timeout=60)
    assert proc.returncode == 3 and "precisa de root (etapa 2)" in out


def test_adb_ignora_o_proprio_a12_como_emulador(usbc, monkeypatch):
    """Revisao 01/12: o servidor de root acha o adbd do proprio A12 (adb por Wi-Fi) como emulator-5554."""
    monkeypatch.setattr(usbc, "_adb_root", lambda args, timeout=40: (0, "List of devices attached\n"
                        "emulator-5554\tdevice\nlocalhost:5555\tdevice\nR58N12345\tdevice\n"))
    assert usbc._adb_aparelhos() == [("R58N12345", "device")]


def test_pcap_da_rede_usb_so_com_aplicar(usbc, monkeypatch, capsys):
    """Revisao 01/12: gravar trafego de uma placa de rede USB exige --aplicar."""
    com_root(usbc, negar=False, monkeypatch=monkeypatch)
    monkeypatch.setattr(usbc, "config_kernel", lambda: {"USB_MON": "nao"})
    monkeypatch.setattr(usbc, "su_sh", lambda s, t=30: "")
    monkeypatch.setattr(usbc, "interfaces_rede_usb", lambda: ["eth0"])
    monkeypatch.setattr(usbc.shutil, "which", lambda n: "/bin/" + n)
    monkeypatch.setattr(usbc, "tem_root", lambda: True)
    feitos = []
    monkeypatch.setattr(usbc, "rodar", lambda cmd, timeout=20, entrada=None: feitos.append(cmd) or (0, ""))
    assert usbc.capturar(1) == 0
    assert "SIMULACAO" in capsys.readouterr().out and not any("tcpdump" in " ".join(c) for c in feitos)
