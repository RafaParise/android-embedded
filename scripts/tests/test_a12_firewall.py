"""Testes do firewall por app (scripts/root/modulo-firewall/firewall.sh): roda o motor com iptables, ip6tables e a
pasta /data/data falsos (o iptables falso so anota o que receberia e responde ao -S/-C). Nada toca o aparelho."""
import os
import subprocess
import types
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "root" / "modulo-firewall" / "firewall.sh"
CONCHAS = ["/bin/sh"] + [c for c in ("/home/linuxbrew/.linuxbrew/bin/mksh",) if os.path.exists(c)]

# iptables falso: guarda as regras em $FW_FALSO/<binario>.regras (uma por linha) e anota cada chamada.
FALSO = r"""#!/bin/sh
b=${0##*/}; R="$FW_FALSO/$b.regras"; touch "$R"; echo "$b $*" >> "$FW_FALSO/chamadas"
[ "$1" = "-w" ] && shift
op=$1; shift
case "$op" in
  -N) grep -qx "N $1" "$R" && exit 1; echo "N $1" >> "$R" ;;
  -F) grep -v "^A $1 " "$R" > "$R.t"; mv "$R.t" "$R" ;;
  -X) grep -v -x "N $1" "$R" > "$R.t"; mv "$R.t" "$R" ;;
  -S) [ -n "$FW_SEM_OEM" ] && [ "$1" = oem_out ] && exit 1
      [ "$1" = oem_out ] || [ "$1" = OUTPUT ] || grep -qx "N $1" "$R" || exit 1
      grep "^[AI] $1 " "$R" | sed 's/^[AI] /-A /' ;;
  -C) grep -qx "A $*" "$R" || grep -qx "I $*" "$R" ;;
  -I) echo "I $*" >> "$R" ;;
  -A) echo "A $*" >> "$R" ;;
  -D) grep -v -x "[AI] $*" "$R" > "$R.t"; mv "$R.t" "$R" ;;
esac
"""


@pytest.fixture(params=CONCHAS, ids=lambda c: c.rsplit("/", 1)[-1])
def fw(tmp_path, request):
    falso, dados, conf = tmp_path / "falso", tmp_path / "data", tmp_path / "conf"
    for d in (falso, dados, conf):
        d.mkdir()
    for b in ("iptables", "ip6tables"):
        (falso / b).write_text(FALSO)
        (falso / b).chmod(0o755)
    lista = conf / "apps.txt"
    uids = {}

    def app(pacote, uid):
        uids[pacote] = uid
        (dados / pacote).mkdir()

    def roda(*args, env_extra=None):
        env = {"PATH": f"{falso}:/usr/bin:/bin", "FW_FALSO": str(falso), "A12FW_LISTA": str(lista),
               "A12FW_DADOS": str(dados), "A12FW_LOG": str(conf / "log"),
               "A12FW_UIDS": " ".join(f"{p}={u}" for p, u in uids.items())}
        env.update(env_extra or {})
        p = subprocess.Popen([request.param, str(SCRIPT), *args], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)
        saida, _ = p.communicate(timeout=30)
        return p.returncode, saida

    def regras(b="iptables"):
        f = falso / f"{b}.regras"
        return f.read_text().splitlines() if f.exists() else []

    return types.SimpleNamespace(app=app, roda=roda, regras=regras, lista=lista, tmp=tmp_path)


def test_bloqueia_o_app_da_lista_em_ipv4_e_ipv6_pela_cadeia_propria(fw):
    fw.app("be.mygod.vpnhotspot", 10337)
    fw.lista.write_text("# telemetria do Firebase\nbe.mygod.vpnhotspot\n")
    cod, saida = fw.roda("aplicar")
    assert cod == 0, saida
    for b in ("iptables", "ip6tables"):
        r = fw.regras(b)
        assert "N a12emb" in r
        assert "I oem_out -j a12emb" in r
        assert "A a12emb ! -o lo -m owner --uid-owner 10337 -j REJECT" in r
    assert "bloqueado: be.mygod.vpnhotspot (uid 10337)" in saida


def test_aplicar_duas_vezes_nao_duplica(fw):
    fw.app("be.mygod.vpnhotspot", 10337)
    fw.lista.write_text("be.mygod.vpnhotspot\n")
    fw.roda("aplicar")
    fw.roda("aplicar")
    r = fw.regras()
    assert r.count("I oem_out -j a12emb") == 1
    assert r.count("A a12emb ! -o lo -m owner --uid-owner 10337 -j REJECT") == 1


@pytest.mark.parametrize("pacote,uid", [
    ("com.tailscale.ipn", 10200), ("com.termux", 10201), ("com.google.android.gms", 10100),
    ("com.android.vending", 10101), ("com.android.systemui", 10102), ("com.sec.android.app.launcher", 10103),
    ("app.de.sistema", 1000),
])
def test_nunca_bloqueia_protegidos_nem_uid_de_sistema(fw, pacote, uid):
    fw.app(pacote, uid)
    fw.lista.write_text(pacote + "\n")
    cod, saida = fw.roda("aplicar")
    assert "RECUSADO" in saida
    assert not any("--uid-owner" in x for x in fw.regras())


def test_app_que_nao_esta_instalado_e_pulado(fw):
    fw.lista.write_text("nao.instalado\n")
    cod, saida = fw.roda("aplicar")
    assert cod == 0
    assert "nao instalado: nao.instalado" in saida


def test_sem_oem_out_liga_no_topo_do_output(fw):
    fw.app("be.mygod.vpnhotspot", 10337)
    fw.lista.write_text("be.mygod.vpnhotspot\n")
    fw.roda("aplicar", env_extra={"FW_SEM_OEM": "1"})
    assert "I OUTPUT -j a12emb" in fw.regras()


def test_limpar_desfaz_tudo(fw):
    fw.app("be.mygod.vpnhotspot", 10337)
    fw.lista.write_text("be.mygod.vpnhotspot\n")
    fw.roda("aplicar")
    cod, saida = fw.roda("limpar")
    assert cod == 0, saida
    for b in ("iptables", "ip6tables"):
        assert fw.regras(b) == []


def test_lista_ausente_nao_cria_nada(fw):
    cod, saida = fw.roda("aplicar")
    assert cod == 0
    assert "lista vazia" in saida
    assert fw.regras() == []


def test_acao_desconhecida_mostra_o_uso(fw):
    cod, saida = fw.roda("qualquer")
    assert cod == 2
    assert "Uso:" in saida
