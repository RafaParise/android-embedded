"""Testes do ordenar.sh do modulo a12-alfabetico (08/12/2026): a devolucao do servico do Lawnchair respeita o modo banco.
settings FALSO num PATH temporario; nada vai ao celular."""
import os
import pathlib
import subprocess

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "root" / "modulo-alfabetico" / "ordenar.sh"
SERVICO = pathlib.Path(__file__).resolve().parents[1] / "root" / "modulo-alfabetico" / "service.sh"
LAWN = "app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
BOTOES = "br.kit.botoes/br.kit.botoes.Servico"


def garantir(tmp, viva, salvo=None):
    bin_ = tmp / "bin"
    bin_.mkdir(exist_ok=True)
    (tmp / "acess").write_text(viva)
    if salvo is not None:
        (tmp / "salvo").write_text(salvo)
    (bin_ / "settings").write_text(f"""#!/bin/sh
f={tmp}/acess
case "$1 $3" in
  "get enabled_accessibility_services") [ -s $f ] && cat $f || echo null ;;
  "put enabled_accessibility_services") printf '%s' "$4" > $f ;;
esac
echo "settings $*" >> {tmp}/chamadas
""")
    (bin_ / "settings").chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:/usr/bin:/bin", "MODO_BANCO_SALVO": str(tmp / "salvo"),
           "ALFA_LOG": str(tmp / "log")}
    p = subprocess.Popen(["/bin/sh", str(SCRIPT), "garantir"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.communicate(timeout=20)
    salvo_depois = (tmp / "salvo").read_text() if (tmp / "salvo").exists() else None
    return (tmp / "acess").read_text(), salvo_depois


def test_sem_modo_banco_devolve_na_lista_viva(tmp_path):
    viva, salvo = garantir(tmp_path, BOTOES)
    assert viva == f"{BOTOES}:{LAWN}" and salvo is None


def test_ja_na_lista_nao_duplica(tmp_path):
    viva, _ = garantir(tmp_path, f"{BOTOES}:{LAWN}")
    assert viva == f"{BOTOES}:{LAWN}"


def test_lista_vazia_vira_so_o_lawnchair(tmp_path):
    viva, _ = garantir(tmp_path, "")
    assert viva == LAWN


def test_com_modo_banco_ativo_nao_toca_a_lista_viva(tmp_path):
    # Mercado Pago na frente: a lista viva esta SEM Botoes e Lawnchair; a guardada e a que volta ao sair
    viva, salvo = garantir(tmp_path, "", salvo=BOTOES)
    assert viva == "", "a lista viva nao pode ganhar servico com app de banco na frente"
    assert salvo == f"{BOTOES}:{LAWN}", "o Lawnchair entra na lista que o modo banco devolve"
    viva, salvo = garantir(tmp_path, "", salvo=f"{BOTOES}:{LAWN}")
    assert salvo == f"{BOTOES}:{LAWN}"


def test_vigia_do_modulo_espera_o_modo_banco_e_so_volta_para_home_se_ela_estava_na_frente():
    s = SERVICO.read_text(encoding="utf-8")
    assert '[ ! -s /data/adb/a12-modo-banco.acess ]' in s
    o = SCRIPT.read_text(encoding="utf-8")
    assert o.count('[ "$frente" = "$P" ] && am start') == 2, "nenhum caminho manda para a tela inicial sem conferir"
    assert "am start -a android.intent.action.MAIN -c android.intent.category.HOME" not in o.replace(
        '[ "$frente" = "$P" ] && am start -a android.intent.action.MAIN -c android.intent.category.HOME', "")
