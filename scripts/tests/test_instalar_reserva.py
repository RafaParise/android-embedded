"""Testes do instalar-reserva.sh (reserva do OmniRoute no Termux): pacote falso numa pasta temporaria; nada toca o aparelho."""
import os
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "omniroute-celular" / "instalar-reserva.sh"


def roda(tmp, *args, extra_path=None):
    env = {"PATH": (f"{extra_path}:" if extra_path else "") + "/usr/bin:/bin", "HOME": str(tmp / "home"),
           "IA_GW_DIR": str(tmp / "gw"), "OMNI_QUARENTENA": str(tmp / "q"), "IA_GW_DADOS": str(tmp / "home" / ".omniroute")}
    (tmp / "home").mkdir(exist_ok=True)
    p = subprocess.Popen(["bash", str(SCRIPT), *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    s, _ = p.communicate(timeout=30)
    return p.returncode, s


def pacote_falso(tmp):
    gw = tmp / "gw"
    (gw / "bin").mkdir(parents=True)
    (gw / "bin" / "omniroute.mjs").write_text("")
    for p in ("sql.js", "node-machine-id", "@swc/helpers", "monaco-editor", "@lobehub", "recharts"):
        (gw / "node_modules" / p).mkdir(parents=True)
        (gw / "node_modules" / p / "index.js").write_text(p)
    return gw


def test_preparar_cria_env_privado_copia_pacotes_e_poe_painel_em_quarentena(tmp_path):
    gw = pacote_falso(tmp_path)
    cod, s = roda(tmp_path, "preparar")
    assert cod == 0, s
    env = tmp_path / "home" / ".omniroute" / ".env"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    assert stat.S_IMODE(env.parent.stat().st_mode) == 0o700
    linhas = dict(x.split("=", 1) for x in env.read_text().splitlines())
    assert linhas["OMNIROUTE_SERVER_HOST"] == "127.0.0.1" and linhas["REQUIRE_API_KEY"] == "true"
    assert len(linhas["JWT_SECRET"]) == 64 and linhas["JWT_SECRET"] != linhas["API_KEY_SECRET"]
    assert linhas["JWT_SECRET"] not in s and linhas["INITIAL_PASSWORD"] not in s
    for p in ("sql.js", "node-machine-id", "@swc/helpers"):
        assert (gw / "dist" / "node_modules" / p / "index.js").exists()
    assert (tmp_path / "q" / "monaco-editor").exists() and not (gw / "node_modules" / "monaco-editor").exists()
    assert (tmp_path / "q" / "@lobehub").exists()


def test_preparar_de_novo_mantem_os_segredos(tmp_path):
    pacote_falso(tmp_path)
    roda(tmp_path, "preparar")
    env = tmp_path / "home" / ".omniroute" / ".env"
    antes = env.read_text()
    cod, s = roda(tmp_path, "preparar")
    assert cod == 0 and env.read_text() == antes and "ja existe" in s


def test_preparar_sem_pacote_falha_sem_criar_nada(tmp_path):
    cod, s = roda(tmp_path, "preparar")
    assert cod == 1 and "falta baixar" in s
    assert not (tmp_path / "home" / ".omniroute").exists()


def test_recusa_root(tmp_path):
    falso = tmp_path / "falso"
    falso.mkdir()
    (falso / "id").write_text("#!/bin/sh\necho 0\n")
    (falso / "id").chmod(0o755)
    cod, s = roda(tmp_path, "estado", extra_path=falso)
    assert cod == 3 and "root" in s


def test_estado_sem_nada(tmp_path):
    cod, s = roda(tmp_path, "estado")
    assert cod == 0 and "NAO instalado" in s and "chave local: nao" in s
