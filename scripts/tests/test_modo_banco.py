"""Testes do modulo a12-modo-banco (05/12/2026) com settings/am/magisk FALSOS num PATH temporario. Nada vai ao celular."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "root" / "modulo-modo-banco" / "modo-banco.sh"
KDE = "org.kde.kdeconnect_tp/org.kde.kdeconnect.KdeConnectAccessibilityService"
BOT = "br.kit.botoes/br.kit.botoes.Servico"
OUTRO = "com.exemplo/.Leitor"


def rodar(tmp, entrada, acess):
    bin_ = tmp / "bin"
    bin_.mkdir(exist_ok=True)
    (tmp / "acess").write_text(acess)
    (bin_ / "settings").write_text(f"""#!/bin/sh
f={tmp}/acess
case "$1 $3" in
  "get enabled_accessibility_services") [ -s $f ] && cat $f || echo null ;;
  "put enabled_accessibility_services") printf '%s' "$4" > $f ;;
  "delete enabled_accessibility_services") : > $f ;;
esac
echo "settings $*" >> {tmp}/chamadas
""")
    (bin_ / "am").write_text(f"#!/bin/sh\necho \"am $*\" >> {tmp}/chamadas\n")
    (bin_ / "magisk").write_text("#!/bin/sh\necho 'com.santander.app|com.santander.app'\necho 'br.gov.meugovbr|br.gov.meugovbr'\n")
    mod = tmp / "mod"
    mod.mkdir(exist_ok=True)
    (mod / "extras.txt").write_text("# comentario\ncom.mercadopago.wallet\n")
    for f in bin_.iterdir():
        f.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:/usr/bin:/bin", "MODO_BANCO_DIR": str(mod),
           "MODO_BANCO_SALVO": str(tmp / "salvo"), "MODO_BANCO_LOG": str(tmp / "log")}
    p = subprocess.Popen(["/bin/sh", str(SCRIPT), "vigiar-entrada"], stdin=subprocess.PIPE, env=env)
    p.communicate(entrada.encode(), timeout=30)
    return (tmp / "acess").read_text(), (tmp / "chamadas").read_text() if (tmp / "chamadas").exists() else ""


def test_banco_tira_botoes_e_kde_e_devolve_ao_sair(tmp_path):
    linhas = ("[0,1,2,com.mercadopago.wallet/.Main]\n", "[0,1,2,com.mercadopago.wallet/.Pix]\n", "[0,3,4,app.lawnchair/.Launcher]\n")
    acess, cham = rodar(tmp_path, linhas[0], f"{KDE}:{BOT}:{OUTRO}")
    assert acess == OUTRO and "am force-stop com.freerdp.afreerdp" in cham and "am force-stop com.iiordanov.freeaRDP" in cham
    acess, _ = rodar(tmp_path, "".join(linhas), f"{KDE}:{BOT}:{OUTRO}")
    assert acess == f"{KDE}:{BOT}:{OUTRO}" and not (tmp_path / "salvo").exists()


def test_lista_so_com_os_dois_fica_vazia_e_denylist_nao_conta(tmp_path):
    acess, cham = rodar(tmp_path, "[0,1,2,br.gov.meugovbr/.Login]\n", f"{KDE}:{BOT}")
    assert acess == f"{KDE}:{BOT}" and "force-stop" not in cham  # so esta na DenyList (magisk falso)
    acess, cham = rodar(tmp_path, "[0,1,2,com.mercadopago.wallet/.Login]\n", f"{KDE}:{BOT}")
    assert acess == "" and "settings delete secure enabled_accessibility_services" in cham
    assert (tmp_path / "salvo").read_text() == f"{KDE}:{BOT}"


def test_app_comum_nao_mexe_em_nada(tmp_path):
    acess, cham = rodar(tmp_path, "[0,1,2,org.mozilla.fennec_fdroid/.App]\nlixo sem formato\n", f"{KDE}:{BOT}")
    assert acess == f"{KDE}:{BOT}" and "put" not in cham and "force-stop" not in cham


def test_reinicio_no_meio_do_modo_banco_devolve(tmp_path):
    (tmp_path / "salvo").write_text(f"{KDE}:{BOT}")
    acess, _ = rodar(tmp_path, "", "")
    assert acess == f"{KDE}:{BOT}" and not (tmp_path / "salvo").exists()


def test_inicio_do_processo_do_app_ja_ativa_e_servico_nao(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    acess, cham = rodar(a, "[0,9123,10234,com.mercadopago.wallet,top-activity,{com.mercadopago.wallet/com.x.Main}]\n", f"{KDE}:{BOT}:{OUTRO}")
    assert acess == OUTRO and "force-stop" in cham
    acess, cham = rodar(b, "[0,9124,10234,com.mercadopago.wallet,service,{com.mercadopago.wallet/com.x.Sync}]\n", f"{KDE}:{BOT}:{OUTRO}")
    assert acess == f"{KDE}:{BOT}:{OUTRO}" and "force-stop" not in cham
