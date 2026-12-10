"""Testes do remoto-prontidao.py (10/12/2026) com PC e celular FALSOS: nada de rede, adb ou ssh de verdade."""
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "remoto-prontidao.py"


def carregar():
    spec = importlib.util.spec_from_file_location("remoto_prontidao", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def preparar(m, monkeypatch, persist="5555", vpn="com.tailscale.ipn", porta_aberta=True, ssh_ok=True, adb_vivo=True):
    st = {"Self": {"Online": True}, "Peer": {"a": {"HostName": "Galaxy A12", "Online": True},
                                             "b": {"HostName": "a12-cofre", "Online": True}}}

    def roda(cmd, limite=20):
        if cmd[0] == "systemctl":
            return 0, "active"
        if cmd[0] == "tailscale":
            return 0, json.dumps(st)
        if cmd[0] == "ssh":
            return (0, "ssh-ok") if ssh_ok else (255, "")
        return 1, ""

    resp = {"echo ok": "ok" if adb_vivo else "", "getprop service.adb.tcp.port": persist,
            "settings get secure always_on_vpn_app": vpn, "settings get secure always_on_vpn_lockdown": "0",
            "settings get global mobile_data": "1", "settings get global adb_enabled": "1",
            "dumpsys deviceidle whitelist": "system-excidle,com.tailscale.ipn,1\nuser,com.termux,2"}
    monkeypatch.setattr(m, "roda", roda)
    monkeypatch.setattr(m, "porta", lambda ip, p, limite=5: porta_aberta)
    monkeypatch.setattr(m, "adb_sh", lambda c: resp.get(c, ""))
    monkeypatch.setattr(m.os.path, "exists", lambda p: True)


def niveis(r):
    return {x["item"]: x["nivel"] for x in r}


def test_tudo_pronto(monkeypatch):
    m = carregar()
    preparar(m, monkeypatch)
    r = m.conferir()
    assert all(x["nivel"] == "OK" for x in r), [x for x in r if x["nivel"] != "OK"]


def test_porta_que_nao_volta_no_boot_e_aviso_e_fechada_e_falha(monkeypatch):
    m = carregar()
    preparar(m, monkeypatch, persist="", porta_aberta=False)
    n = niveis(m.conferir())
    assert n["A12: 5555 volta sozinha depois de reiniciar"] == "AVISO"
    assert n["A12: adb 5555 pela Tailscale (100.64.0.2)"] == "FALHA"


def test_sem_vpn_sempre_ativa_e_falha_e_ssh_mudo_e_aviso(monkeypatch):
    m = carregar()
    preparar(m, monkeypatch, vpn="null", ssh_ok=False)
    n = niveis(m.conferir())
    assert n["A12: VPN sempre ativa"] == "FALHA" and n["A12: ssh do Termux pelo cofre (100.64.0.3:8022)"] == "AVISO"


def test_sem_adb_para_antes_do_aparelho(monkeypatch):
    m = carregar()
    preparar(m, monkeypatch, adb_vivo=False)
    r = m.conferir()
    assert r[-1]["item"] == "A12: adb" and r[-1]["nivel"] == "FALHA"
