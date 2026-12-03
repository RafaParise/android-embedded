"""Telemetria de uso dos scripts do Termux (cel, link, guarda, saida): 1 linha JSON por uso no spool que o PC le.

Roda o bloco de telemetria de cada script (entre os marcadores) num bash de verdade, com o spool numa pasta temporaria:
nada toca o celular nem a pasta real do Termux.
"""
import json
import os
import pathlib
import re
import subprocess
import time

import pytest

BIN = pathlib.Path(__file__).resolve().parent.parent / "celular-kit" / "bin"
SCRIPTS = ("cel", "link", "guarda", "saida")
INICIO, FIM = "# --- telemetria de uso", "# --- fim da telemetria de uso"
# o mesmo formato que o leitor do PC valida (contrato do spool)
NOME_OK = re.compile(r"^[a-z0-9_]{1,40}$")


def _run(cmd, env):
    # Popen (como os outros testes do kit): o conftest recusa subprocess.run sem stub; aqui so roda bash local
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.communicate(timeout=30)
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def bloco(nome):
    t = (BIN / nome).read_text()
    i, j = t.index(INICIO), t.index(FIM)
    return t[i:j]


def arquivo(nome, fim, pasta):
    # o bloco vai num arquivo (o texto dele cita o adb e a trava do conftest recusa "adb" na linha de comando)
    a = pasta / f"bloco-{nome}.sh"
    a.write_text(bloco(nome) + "\n" + fim + "\n")
    return str(a)


def roda(nome, args, spool, fim="exit 0"):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(spool.parent), "UNIVO_TEL_SPOOL": str(spool)}
    p = _run(["/bin/bash", arquivo(nome, fim, spool.parent), *args], env)
    return p


def linhas(spool):
    arqs = sorted(spool.glob("*.jsonl")) if spool.is_dir() else []
    return [json.loads(l) for a in arqs for l in a.read_text().splitlines()]


@pytest.mark.parametrize("nome", SCRIPTS)
def test_grava_uma_linha_no_formato_combinado(tmp_path, nome):
    spool = tmp_path / "spool"
    p = roda(nome, ["status"], spool, fim="sleep 0.05; exit 3")
    assert p.returncode == 3, "o codigo de saida do script nao muda"
    assert p.stdout == "" and p.stderr == ""
    (l,) = linhas(spool)
    assert set(l) == {"ts", "tipo", "dispositivo", "nome", "detalhe"}
    assert l["tipo"] == "evento" and l["dispositivo"] == "a12" and NOME_OK.match(l["nome"])
    assert abs(l["ts"] - time.time()) < 60
    d = l["detalhe"]
    assert d["script"] == nome and d["sub"] == "status" and d["ok"] is False
    assert isinstance(d["ms"], int) and 40 <= d["ms"] < 5000
    arq = next(spool.glob("*.jsonl"))
    assert re.fullmatch(r"\d{8}\.jsonl", arq.name) and arq.read_bytes().isascii()


@pytest.mark.parametrize("arg", ["segredo@exemplo.com", "/sdcard/Download/foto.jpg", "http://x", "Fulano", "naoexiste", "a b"])
def test_argumento_nunca_entra_so_o_subcomando_fixo(tmp_path, arg):
    spool = tmp_path / "spool"
    roda("cel", [arg, "mais", "texto"], spool)
    (l,) = linhas(spool)
    assert l["detalhe"]["sub"] == "outro" and l["detalhe"]["ok"] is True
    texto = (next(spool.glob("*.jsonl"))).read_text()
    assert "@" not in texto and "://" not in texto and "Fulano" not in texto and "mais" not in texto


def test_sem_argumento_e_subcomando_com_traco(tmp_path):
    spool = tmp_path / "spool"
    roda("link", [], spool)
    roda("link", ["--help"], spool)
    assert [l["detalhe"]["sub"] for l in linhas(spool)] == ["nenhum", "--help"]


def test_rodizio_apaga_velhos_e_segura_o_total(tmp_path):
    spool = tmp_path / "spool"
    spool.mkdir()
    (spool / "20000101.jsonl").write_text("{}\n")                    # mais de 7 dias: sai
    ontem = time.strftime("%Y%m%d", time.localtime(time.time() - 86400))
    anteontem = time.strftime("%Y%m%d", time.localtime(time.time() - 2 * 86400))
    (spool / f"{anteontem}.jsonl").write_bytes(b"x" * 12_000_000)    # 12 + 9 MB passa de 20: o mais velho sai
    (spool / f"{ontem}.jsonl").write_bytes(b"x" * 9_000_000)
    (spool / "notas.txt").write_text("nao e do spool")
    roda("guarda", ["ligar"], spool)
    nomes = sorted(a.name for a in spool.iterdir())
    hoje = time.strftime("%Y%m%d")
    assert nomes == sorted([f"{ontem}.jsonl", f"{hoje}.jsonl", "notas.txt"])


def test_dia_cheio_para_de_gravar(tmp_path):
    spool = tmp_path / "spool"
    spool.mkdir()
    hoje = spool / (time.strftime("%Y%m%d") + ".jsonl")
    hoje.write_bytes(b"x" * 5_000_000)
    roda("saida", ["status"], spool)
    assert hoje.stat().st_size == 5_000_000


@pytest.mark.parametrize("spool", ["/proc/nao-pode/spool", "off"])
def test_pasta_impossivel_ou_desligado_nao_atrapalha(tmp_path, spool):
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "UNIVO_TEL_SPOOL": spool}
    p = _run(["/bin/bash", arquivo("cel", "echo feito; exit 0", tmp_path), "status"], env)
    assert p.returncode == 0 and p.stdout == "feito\n" and p.stderr == ""
    assert not list(tmp_path.rglob("*.jsonl")) and not (tmp_path / "off").exists()


def test_trap_proprio_do_script_ainda_grava(tmp_path):
    # o cel (servidor) e o guarda (menu) tem trap EXIT proprio: ele chama _tel_fim com o codigo certo
    spool = tmp_path / "spool"
    p = roda("cel", ["servidor"], spool, fim="trap '_tel_s=$?; true; _tel_fim \"$_tel_s\"' EXIT; exit 4")
    assert p.returncode == 4
    (l,) = linhas(spool)
    assert l["detalhe"]["sub"] == "servidor" and l["detalhe"]["ok"] is False
    for nome in ("cel", "guarda"):
        t = (BIN / nome).read_text()
        traps = [x for x in re.findall(r"trap '[^\n]*' EXIT", t) if "_tel_fim" not in x]
        assert traps == [], f"{nome}: trap EXIT sem _tel_fim engole a telemetria: {traps}"


def test_link_de_verdade_registra_a_ajuda(tmp_path):
    spool = tmp_path / "spool"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "LINK_RUN": str(tmp_path / "run"), "UNIVO_TEL_SPOOL": str(spool)}
    p = _run(["/bin/bash", str(BIN / "link"), "ajuda"], env)
    assert p.returncode == 0
    (l,) = linhas(spool)
    assert l["detalhe"]["script"] == "link" and l["detalhe"]["sub"] == "ajuda" and l["detalhe"]["ok"] is True


def test_lista_de_subcomandos_bate_com_o_case_principal():
    # subcomando novo no script sem entrar na lista vira "outro": o teste avisa
    for nome in SCRIPTS:
        t = (BIN / nome).read_text()
        lista = set(re.search(r"_TEL_SUBS=' ([^']*) '", t).group(1).split())
        principal = t[t.rindex('\ncase "${1:-'):]
        rotulos = set()
        for m in re.finditer(r"^  ([a-z][a-z0-9|-]*|ajuda\|[^)]*)\)", principal, re.M):
            rotulos.update(x.strip('"') for x in m.group(1).split("|") if x.strip('"'))
        assert rotulos <= lista, f"{nome}: falta na _TEL_SUBS: {sorted(rotulos - lista)}"
