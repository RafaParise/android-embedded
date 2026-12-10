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
    (bin_ / "pidof").write_text(f"#!/bin/sh\n[ -f {tmp}/botoes_morto ] && exit 1\necho 1234\n")
    (bin_ / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (bin_ / "pm").write_text("#!/bin/sh\n[ -f %s/com_lawnchair ] || exit 1\necho package:/data/app/x/base.apk\n" % tmp)
    (bin_ / "getprop").write_text("#!/bin/sh\necho stopped\n")
    (bin_ / "magisk").write_text("#!/bin/sh\necho 'com.santander.app|com.santander.app'\necho 'br.gov.meugovbr|br.gov.meugovbr'\n")
    mod = tmp / "mod"
    mod.mkdir(exist_ok=True)
    (mod / "extras.txt").write_text("# comentario\ncom.mercadopago.wallet\n")
    for f in bin_.iterdir():
        f.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:/usr/bin:/bin", "MODO_BANCO_DIR": str(mod),
           "MODO_BANCO_SALVO": str(tmp / "salvo"), "MODO_BANCO_LOG": str(tmp / "log"), "MODO_BANCO_ADB": str(tmp / "adb"),
           "MODO_BANCO_SPOOL": str(tmp / "spool"), "MODO_BANCO_ATRASO": "0"}
    (tmp / "spool").mkdir(exist_ok=True)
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


def test_criacao_da_tela_ja_ativa_o_modo_banco(tmp_path):
    """06/12/2026: o Mercado Pago ja estava aberto e pediu a conferencia do Play antes de qualquer resume."""
    acess, cham = rodar(tmp_path, "[0,5,6,com.mercadopago.wallet/.Splash,android.intent.action.MAIN,NULL,NULL,270532608]\n",
                        f"{KDE}:{BOT}:{OUTRO}")
    assert acess == OUTRO and "force-stop" in cham


def test_telas_de_passagem_nao_devolvem_o_botoes(tmp_path):
    linhas = ("[0,1,2,com.mercadopago.wallet/.Main]\n"
              "[0,7,8,com.android.settings/com.android.settings.password.ConfirmDeviceCredentialActivity]\n"
              "[0,9,9,com.android.vending/com.google.android.finsky.X]\n"
              "[0,9,9,org.mozilla.fennec_fdroid/org.mozilla.fenix.customtabs.ExternalAppBrowserActivity]\n")
    acess, _ = rodar(tmp_path, linhas, f"{KDE}:{BOT}:{OUTRO}")
    assert acess == OUTRO and (tmp_path / "salvo").exists()      # continua no modo banco
    acess, _ = rodar(tmp_path, "[0,3,4,app.lawnchair/.Launcher]\n", acess)
    assert acess == f"{KDE}:{BOT}:{OUTRO}"


def test_botoes_morto_pelo_play_e_religado_ao_sair(tmp_path):
    (tmp_path / "botoes_morto").write_text("")
    acess, cham = rodar(tmp_path, "[0,3,4,app.lawnchair/.Launcher]\n", f"{BOT}:{OUTRO}")
    assert acess == f"{BOT}:{OUTRO}"
    assert f"settings put secure enabled_accessibility_services {OUTRO}" in cham      # tirou...
    assert f"settings put secure enabled_accessibility_services {BOT}:{OUTRO}" in cham  # ...e devolveu = religa



def test_entrada_e_saida_viram_um_evento_cada(tmp_path):
    import json
    linhas = "[0,1,2,com.mercadopago.wallet/.Main]\n" * 3 + "[0,3,4,app.lawnchair/.Launcher]\n"
    rodar(tmp_path, linhas, f"{KDE}:{BOT}:{OUTRO}")
    ev = [json.loads(l) for f in (tmp_path / "spool").glob("*.jsonl") for l in f.read_text().splitlines()]
    assert [e["detalhe"] for e in ev] == [{"acao": "entrou", "app": "com.mercadopago.wallet"}, {"acao": "saiu"}]


def test_app_antifraude_desliga_o_adb_e_devolve_ao_sair(tmp_path):
    # 07/12/2026: o Next se encerra com a depuracao ADB ligada; sem-adb.txt desliga o ADB so enquanto ele esta na frente
    (tmp_path / "mod").mkdir(exist_ok=True)
    (tmp_path / "mod" / "sem-adb.txt").write_text("# comentario\nbr.com.bradesco.next\n")
    linhas = ("[0,9123,10234,br.com.bradesco.next,top-activity,{br.com.bradesco.next/br.com.next.Splash}]\n"
              "[0,1,2,br.com.bradesco.next/.Home]\n")
    _, cham = rodar(tmp_path, linhas, f"{BOT}")
    assert "settings put global adb_enabled 0" in cham and (tmp_path / "salvo").exists()
    assert cham.count("adb_enabled 0") == 1  # a 2a tela do mesmo app nao desliga de novo
    _, cham = rodar(tmp_path, linhas + "[0,3,4,app.lawnchair/.Launcher]\n", f"{BOT}")
    assert "settings put global adb_enabled 1" in cham


def test_banco_sem_antifraude_nao_mexe_no_adb(tmp_path):
    _, cham = rodar(tmp_path, "[0,1,2,com.mercadopago.wallet/.Main]\n[0,3,4,app.lawnchair/.Launcher]\n", f"{BOT}")
    assert "adb_enabled" not in cham


def test_antifraude_que_morre_ao_abrir_e_reaberto_uma_vez_sem_adb(tmp_path):
    (tmp_path / "mod").mkdir(exist_ok=True)
    (tmp_path / "mod" / "sem-adb.txt").write_text("br.com.bradesco.next\n")
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    (bin_ / "monkey").write_text(f"#!/bin/sh\necho \"monkey $*\" >> {tmp_path}/chamadas\n")
    (bin_ / "monkey").chmod(0o755)
    abre = "[0,9123,10234,br.com.bradesco.next,top-activity,{br.com.bradesco.next/br.com.next.Splash}]\n"
    launcher = "[0,3,4,app.lawnchair/.Launcher]\n"
    _, cham = rodar(tmp_path, abre + launcher + launcher, f"{BOT}")
    assert cham.count("monkey -p br.com.bradesco.next") == 1          # reabriu uma vez so
    assert cham.count("adb_enabled 1") == 1                           # e no 2o launcher devolveu o ADB


def test_lawnchair_sai_no_banco_e_volta_ao_sair(tmp_path):
    """08/12/2026: o servico do Lawnchair (dois toques = desligar a tela) tambem sai no banco e volta na lista devolvida."""
    lawn = "app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
    acess, _ = rodar(tmp_path, "[0,1,2,com.mercadopago.wallet/.Main]\n", f"{BOT}:{lawn}")
    assert lawn not in acess and BOT not in acess
    acess, _ = rodar(tmp_path, "[0,3,4,app.lawnchair/.Launcher]\n", acess)
    assert acess == f"{BOT}:{lawn}"


def test_lawnchair_tirado_por_force_stop_volta_quando_a_tela_inicial_aparece(tmp_path):
    """08/12/2026: o Android tira da lista o servico de um app forcado a parar; fora do banco ele volta sozinho."""
    lawn = "app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
    (tmp_path / "com_lawnchair").write_text("")
    acess, _ = rodar(tmp_path, "[0,3,4,app.lawnchair/.Launcher]\n", BOT)
    assert acess == f"{BOT}:{lawn}"
    assert "app.lawnchair estava fora" in (tmp_path / "log").read_text()


def test_lawnchair_nao_volta_no_meio_do_banco(tmp_path):
    lawn = "app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
    (tmp_path / "com_lawnchair").write_text("")
    acess, _ = rodar(tmp_path, "[0,1,2,com.mercadopago.wallet/.Main]\n", BOT)
    assert lawn not in acess


def test_sem_lawnchair_instalado_nao_inventa_servico(tmp_path):
    acess, _ = rodar(tmp_path, "[0,3,4,com.outro.launcher/.L]\n", BOT)
    assert acess == BOT


def test_botoes_tirado_por_force_stop_volta(tmp_path):
    """08/12/2026: "forcar parada" no Botoes tira o servico da lista; fora do banco ele volta sozinho."""
    lawn = "app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
    (tmp_path / "com_lawnchair").write_text("")
    acess, _ = rodar(tmp_path, "[0,3,4,app.lawnchair/.Launcher]\n", lawn)
    assert acess == f"{lawn}:{BOT}"


def test_servico_ou_broadcast_sem_chaves_nao_ativa(tmp_path):
    """10/12/2026 (auditoria): o e-Titulo sobe um SERVICO sozinho a cada boot. O formato real do am_proc_start de servico
    nao tem chaves ("...,service,pacote/.InitService]") e caia no sed como se a tela tivesse aberto: o modo banco entrou
    as 23:56 de 09/12 e so saiu as 05:00 (Botoes e os dois toques desligados a noite toda)."""
    linhas = ("[0,6717,10276,com.mercadopago.wallet,broadcast,{com.mercadopago.wallet/com.x.RestoreReceiver}]\n"
              "[0,6717,10276,com.mercadopago.wallet,service,com.mercadopago.wallet/.InitService]\n"
              "[0,6718,10276,com.mercadopago.wallet,content provider,com.mercadopago.wallet/com.x.Provider]\n")
    acess, cham = rodar(tmp_path, linhas, f"{KDE}:{BOT}:{OUTRO}")
    assert acess == f"{KDE}:{BOT}:{OUTRO}" and "force-stop" not in cham and not (tmp_path / "salvo").exists()


def test_processo_de_tela_sem_chaves_ainda_ativa(tmp_path):
    acess, cham = rodar(tmp_path, "[0,9,10,com.mercadopago.wallet,top-activity,com.mercadopago.wallet/.Main]\n",
                        f"{KDE}:{BOT}:{OUTRO}")
    assert acess == OUTRO and "force-stop" in cham
