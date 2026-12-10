"""Testes do comando `cel` do Termux com bash de verdade e adb, settings e am FALSOS. Nenhum toca aparelho."""
import os
import pathlib
import subprocess
import types

import pytest

SCRIPT = pathlib.Path(os.environ.get("CEL_SCRIPT") or pathlib.Path(__file__).resolve().parent.parent / "celular-kit" / "bin" / "cel")  # mutantes: so em copia

ADB = r"""#!/bin/bash
echo "adb $*" >> "$FALSO_LOG"
case "$1" in
  devices) echo "List of devices attached"; [ -f "$FALSO_DIR/conectado" ] && printf '127.0.0.1:41234\tdevice\n'; exit 0 ;;
  connect) [ -f "$FALSO_DIR/depuracao" ] && [ "$2" = 127.0.0.1:41234 ] && { touch "$FALSO_DIR/conectado"; echo "connected to $2"; exit 0; }
           echo "failed to connect to $2"; exit 1 ;;
  pair) [ "$3" = 123456 ] && { touch "$FALSO_DIR/depuracao"; echo "Successfully paired"; exit 0; }; echo "Failed"; exit 1 ;;
  -s) shift 2; [ "$1" = shell ] || exit 1; shift; echo "SHELL $*" >> "$FALSO_LOG"
      case "$*" in
        *"#VG-PASTA"*) [ -f "$FALSO_DIR/sem_pasta" ] || echo /storage/1A2B-3C4D/Dashcam ;;
        *"#VG-TAM"*) [ -f "$FALSO_DIR/tam" ] || exit 0
                     n=$(cat "$FALSO_DIR/tam"); [ -f "$FALSO_DIR/gravando" ] && n=$((n + 5000)); echo $n > "$FALSO_DIR/tam"; echo $n ;;
        *"#VG-ULTIMO"*) echo /storage/1A2B-3C4D/Dashcam/VID_20261106_220000.mp4 ;;
        *"#ESPACO"*) echo "DATA /dev/block/mmcblk0p49 52428800 52000000 428800 99% /system/usr/keychars/Generic.kcm"; echo "SD /dev/fuse 500000000 380000000 120000000 76% /storage/1A2B-3C4D"
                     echo "VIDS 2 18000000" ;;
        *"#VG-INTERNO"*) [ -f "$FALSO_DIR/interno" ] || exit 0
                         n=$(cat "$FALSO_DIR/interno"); [ -f "$FALSO_DIR/gravando_interno" ] && n=$((n + 5000)); echo $n > "$FALSO_DIR/interno"; echo $n ;;
        *"#VG-CONTA"*) cat "$FALSO_DIR/videos" 2>/dev/null || echo 0 ;;
        *"#VG-TAREFA"*) [ -f "$FALSO_DIR/camera_aberta" ] && echo "  * Task{e23d648 #554 type=standard A=10979:net.sourceforge.opencamera U=0 visible=true mode=freeform}" ;;
        *"#VG-GIRO"*) echo "    SurfaceOrientation: 1" ;;
        *"#VG-TELA"*) [ -f "$FALSO_DIR/tela_apagada" ] && echo "  mWakefulness=Asleep" || echo "  mWakefulness=Awake" ;;
        *"#VG-BLOQ"*) [ -f "$FALSO_DIR/bloqueado_vg" ] && echo "isKeyguardShowing=true" ;;
        *"input keyevent 224"*) rm -f "$FALSO_DIR/tela_apagada" ;;
        *"dumpsys media_projection"*) echo "MEDIA PROJECTION MANAGER (dumpsys media_projection)"; echo "Media Projection: "
                                      [ -f "$FALSO_DIR/capturando" ] && echo "  MediaProjection{uid=10234 pkg=info.dvkr.screenstream}" || echo null ;;
        *"wm size"*) [ -f "$FALSO_DIR/forcado" ] && { echo "Physical size: 720x1600"; echo "Override size: $(cat "$FALSO_DIR/forcado")"; } || echo "Physical size: 720x1600"
                     case "$*" in *"wm size reset"*) rm -f "$FALSO_DIR/forcado" ;; *"wm size "*) echo "${*##*wm size }" > "$FALSO_DIR/forcado" ;; esac ;;
        *"windowingMode 5 -n net.sourceforge.opencamera"*) [ -f "$FALSO_DIR/oc_falha" ] || touch "$FALSO_DIR/camera_aberta" ;;
        *"am force-stop net.sourceforge.opencamera"*) rm -f "$FALSO_DIR/camera_aberta" "$FALSO_DIR/gravando" ;;
        *"input keyevent 24"*)
          if [ -f "$FALSO_DIR/camera_aberta" ] && [ -f "$FALSO_DIR/interno" ]; then
            if [ -f "$FALSO_DIR/gravando_interno" ]; then rm -f "$FALSO_DIR/gravando_interno"; else touch "$FALSO_DIR/gravando_interno"; fi
          elif [ -f "$FALSO_DIR/camera_aberta" ] && [ ! -f "$FALSO_DIR/oc_nao_grava" ]; then
            if [ -f "$FALSO_DIR/gravando" ]; then rm -f "$FALSO_DIR/gravando"
            else touch "$FALSO_DIR/gravando"; [ -f "$FALSO_DIR/tam" ] || echo 0 > "$FALSO_DIR/tam"; echo $(( $(cat "$FALSO_DIR/videos" 2>/dev/null || echo 0) + 1 )) > "$FALSO_DIR/videos"; fi
          fi
          k=$(( $(cat "$FALSO_DIR/teclas" 2>/dev/null || echo 0) + 1 )); echo $k > "$FALSO_DIR/teclas"
          [ -f "$FALSO_DIR/para_apos" ] && [ "$k" -ge "$(cat "$FALSO_DIR/para_apos")" ] && rm -f "$FALSO_DIR/home/.cache/viagem/ligada" ;;
        *"#OTIMIZA-LER"*) cat "$FALSO_DIR/otimiza.txt" 2>/dev/null ;;
        *"#OTIMIZA-FAZ"*) echo "MemAvailable:    1536000 kB" ;;
        *"pm list packages"*) printf 'package:com.exemplo.um\npackage:com.samsung.android.smartmirroring\n' ;;
        *"settings list"*) echo "bluetooth_on=1" ;;
        *"settings get global mobile_data"*) [ -f "$FALSO_DIR/sem_dados" ] && echo 0 || echo 1 ;;
        *"#BAT-ECO"*) case "$*" in *"set-mode 1"*) echo 1 > "$FALSO_DIR/low_power" ;; *"set-mode 0"*) echo 0 > "$FALSO_DIR/low_power" ;; esac
                      cat "$FALSO_DIR/low_power" 2>/dev/null || echo 0 ;;
        *"settings get global wifi_on"*) [ -f "$FALSO_DIR/sem_wifi" ] && echo 0 || echo 1 ;;
        *"df /data"*) echo "/dev/x 100 50 1000 5% /data" ;;
        *"pgrep -f"*) exit 0 ;;
        *"historico.log"*) case "$*" in *awk*) awk -F'\t' '$3 != "0"' "$FALSO_DIR/historico.log" 2>/dev/null ;; *) cat "$FALSO_DIR/historico.log" 2>/dev/null ;; esac ;;
        *"/sys/class/net/eth0"*) [ -f "$FALSO_DIR/sem_eth0" ] && echo 0 || echo 1 ;;
        *"ip -4 -o addr show eth0"*) [ -f "$FALSO_DIR/sem_eth0" ] || echo '52: eth0    inet 10.0.10.50/24 brd 10.0.10.255 scope global' ;;
        *"ls /sys/class/net/"*) printf 'wlan0\n'; [ -f "$FALSO_DIR/sem_eth0" ] || printf 'eth0\n' ;;
        *"dumpsys connectivity"*) [ -f "$FALSO_DIR/cabo_sem_internet" ] || echo '  NetworkAgentInfo{ ni{Ethernet CONNECTED extra: x} Score(Policies : EVER_VALIDATED&IS_VALIDATED)' ;;
        *"uiautomator dump"*) cat "$FALSO_DIR/tela.xml" 2>/dev/null ;;
        *"isKeyguardShowing"*) [ -f "$FALSO_DIR/bloqueado" ] && echo "isKeyguardShowing=true" ;;
        *"[T]ela escuro"*) [ -f "$FALSO_DIR/escura" ] && echo 4321 ;;
        *"ela-vigia.sh vigiar' | head"*) [ -f "$FALSO_DIR/vigia" ] && cat "$FALSO_DIR/vigia" ;;
        *"grep -c tela-preta"*) [ -f "$FALSO_DIR/escureceu" ] && echo 1 || echo 0 ;;
        *"setsid nohup sh -c 'sh /data/local/tmp/tela-vigia.sh agora"*) touch "$FALSO_DIR/escureceu" ;;
        *"[ -x /data/local/tmp/a12m/a12m ]"*) [ -f "$FALSO_DIR/sem_motor" ] && exit 1 ;;
        *"setsid nohup /data/local/tmp/a12m/a12m vigiar"*) touch "$FALSO_DIR/vigia_a12m" ;;
        *"a12m/a12m custo"*) [ -f "$FALSO_DIR/vigia_a12m" ] || { echo "o vigia nao esta rodando"; exit 1; }
                            echo "vigia pid 77: RSS 2.0 MB | CPU media 0.0100% de um nucleo" ;;
        *"a12m/a12m status"*) echo "temperatura: AP 36.1 C | BAT 34.2 C | tuneis (VPN): tun0" ;;
        *"a12m/a12m episodios"*) echo '{"evento":"calor_inicio"}' ;;
        *"a12m/a12m parar"*) rm -f "$FALSO_DIR/vigia_a12m"; echo "vigia parado (pid 77)" ;;
      esac; exit 0 ;;
esac
"""
PYTHON = r"""#!/bin/bash
# no lugar da pergunta mDNS: o Android so responde com a depuracao sem fio ligada; `python3 -c` (ler a tela) e o de verdade
[ "${1:-}" = -c ] && exec /usr/bin/python3 "$@"
cat > /dev/null; echo "mdns" >> "$FALSO_LOG"; [ -f "$FALSO_DIR/depuracao" ] && echo 41234; exit 0
"""
SETTINGS = r"""#!/bin/bash
echo "settings $*" >> "$FALSO_LOG"
[ -f "$FALSO_DIR/permissao" ] || exit 1
[ "$1" = put ] && touch "$FALSO_DIR/depuracao"
[ "$1" = get ] && { [ -f "$FALSO_DIR/depuracao" ] && echo 1 || echo 0; }
exit 0
"""


@pytest.fixture
def cel(tmp_path):
    bin_, home = tmp_path / "bin", tmp_path / "home"
    bin_.mkdir()
    home.mkdir()
    for nome, texto in (("adb", ADB), ("settings", SETTINGS), ("am", '#!/bin/bash\necho "am $*" >> "$FALSO_LOG"\n'),
                        ("timeout", '#!/bin/bash\nshift\nexec "$@"\n'), ("sleep", "#!/bin/bash\nexit 0\n"),
                        ("python3", PYTHON)):
        (bin_ / nome).write_text(texto)
        (bin_ / nome).chmod(0o755)
    log = tmp_path / "log"

    def roda(*args, extra=None):
        env = {"HOME": str(home), "PATH": f"{bin_}:/usr/bin:/bin", "FALSO_LOG": str(log), "FALSO_DIR": str(tmp_path)}
        env.update(extra or {})
        p = subprocess.Popen(["/bin/bash", str(SCRIPT), *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        saida, _ = p.communicate(timeout=60)
        return p.returncode, saida

    def registro():
        return log.read_text() if log.exists() else ""

    return types.SimpleNamespace(roda=roda, registro=registro, dir=tmp_path)


def _conectado(cel):
    (cel.dir / "depuracao").write_text("")
    (cel.dir / "conectado").write_text("")


def test_sintaxe():
    p = subprocess.Popen(["/bin/bash", "-n", str(SCRIPT)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert p.communicate(timeout=20)[0] == "" and p.returncode == 0


def test_sem_depuracao_diz_o_que_fazer_e_nao_roda_nada(cel):
    rc, s = cel.roda("wifi", "desligar")
    assert rc == 2 and "Depuracao sem fio" in s and "SHELL" not in cel.registro()


def test_conecta_sozinho_pelo_mdns_e_guarda_a_porta(cel):
    (cel.dir / "depuracao").write_text("")
    rc, s = cel.roda("conectar")
    assert rc == 0 and "127.0.0.1:41234" in s and "adb connect 127.0.0.1:41234" in cel.registro()
    assert (cel.dir / "home" / ".cache" / "cel-porta").read_text().strip() == "41234"


def test_porta_guardada_vem_antes_do_mdns_e_porta_velha_cai_no_mdns(cel):
    (cel.dir / "depuracao").write_text("")
    (cel.dir / "home" / ".cache").mkdir(parents=True)
    (cel.dir / "home" / ".cache" / "cel-porta").write_text("41234")
    assert cel.roda("conectar")[0] == 0 and "mdns" not in cel.registro(), "a porta guardada basta"
    (cel.dir / "conectado").unlink()
    (cel.dir / "home" / ".cache" / "cel-porta").write_text("39999")   # a depuracao reiniciou: porta nova
    assert cel.roda("conectar")[0] == 0 and "adb connect 127.0.0.1:39999" in cel.registro() and "mdns" in cel.registro()
    assert (cel.dir / "home" / ".cache" / "cel-porta").read_text().strip() == "41234"


def test_mdns_aceita_so_a_resposta_do_proprio_aparelho():
    texto = SCRIPT.read_text(encoding="utf-8")
    assert "if quem[0] != eu:" in texto and "IP_MULTICAST_IF" in texto


def test_religa_a_depuracao_quando_o_termux_tem_permissao(cel):
    (cel.dir / "permissao").write_text("")
    rc, s = cel.roda("conectar")
    assert rc == 0 and "settings put global adb_wifi_enabled 1" in cel.registro()


def test_parear_so_aceita_numeros(cel):
    assert cel.roda("parear", "37a", "123456")[0] == 2
    assert cel.roda("parear", "37000", "12;rm")[0] == 2
    assert "adb pair" not in cel.registro()
    rc, s = cel.roda("parear", "37000", "123456")
    assert rc == 0 and "Pareado" in s and "adb pair 127.0.0.1:37000 123456" in cel.registro()


def test_desligar_wifi_sobrevive_a_queda_da_conexao(cel):
    _conectado(cel)
    cel.roda("wifi", "desligar")
    assert "setsid nohup sh -c 'svc wifi disable'" in cel.registro()


def test_reiniciar_wifi_e_internet_em_um_processo_solto(cel):
    _conectado(cel)
    cel.roda("wifi", "reiniciar")
    cel.roda("internet", "reiniciar")
    r = cel.registro()
    assert "setsid nohup sh -c 'svc wifi disable; sleep 4; svc wifi enable'" in r
    assert "airplane-mode enable; sleep 4; cmd connectivity airplane-mode disable" in r


def test_ligar_wifi_bluetooth_e_dados(cel):
    _conectado(cel)
    assert "Wi-Fi ligado" in cel.roda("wifi", "ligar")[1]
    assert "Bluetooth ligado" in cel.roda("bluetooth", "ligar")[1]
    assert "Dados moveis ligado" in cel.roda("dados", "ligar")[1]
    assert "svc data enable" in cel.registro()


@pytest.mark.parametrize("args", [("wifi", "talvez"), ("dados",), ("bluetooth", "x"), ("internet",), ("aviao", "x"), ("depuracao",)])
def test_uso_errado_nao_roda(cel, args):
    _conectado(cel)
    assert cel.roda(*args)[0] == 2 and "svc" not in cel.registro()


def test_limpar_usa_trim_caches_e_nunca_clear(cel):
    _conectado(cel)
    rc, s = cel.roda("limpar")
    assert "pm trim-caches 100G" in cel.registro() and "pm clear" not in cel.registro() and "Caches limpos" in s


def test_abrir_tela_conhecida_e_recusa_desconhecida(cel):
    _conectado(cel)
    assert cel.roda("abrir", "bluetooth")[0] == 0 and "am start -a android.settings.BLUETOOTH_SETTINGS" in cel.registro()
    assert cel.roda("abrir", "x;reboot")[0] == 2


def test_abrir_tela_sem_conexao_usa_o_am_do_termux(cel):
    assert cel.roda("abrir", "wifi")[0] == 0 and "am start -a android.settings.WIFI_SETTINGS" in cel.registro()


def test_abrir_app_valida_o_pacote(cel):
    _conectado(cel)
    assert cel.roda("abrir-app", "com.x;reboot")[0] == 2
    assert cel.roda("abrir-app", "org.fossify.messages")[0] == 0 and "monkey -p org.fossify.messages" in cel.registro()


def test_microfone_escreve_os_mesmos_arquivos_do_pc(cel):
    _conectado(cel)
    cel.roda("microfone", "sempre")
    cel.roda("microfone", "mudo")
    r = cel.registro()
    assert "echo fixo > /data/local/tmp/mic-bt.modo" in r and "touch /data/local/tmp/mic-celular.bloqueado" in r


def test_procurar_junta_arquivos_apps_configuracoes_e_telas(cel):
    _conectado(cel)
    rc, s = cel.roda("procurar", "blue")
    assert "bluetooth_on=1" in s and "cel abrir bluetooth" in s


def test_tv_abre_o_screenstream(cel):
    _conectado(cel)
    rc, s = cel.roda("tv")
    assert "info.dvkr.screenstream" in cel.registro() and "ScreenStream" in s and "CAST_SETTINGS" not in cel.registro()


def test_tv_vigia_molda_na_captura_e_volta_quando_para(cel, tmp_path):
    """12/11/2026: captura de tela ativa (media_projection) = 720x1280; parou = reset conferido. Duas voltas rapidas."""
    import subprocess as sp
    _conectado(cel)
    marca = tmp_path / "home" / ".cache" / "cel-tv-cheia"
    (tmp_path / "capturando").write_text("")
    env = {"HOME": str(tmp_path / "home"), "FALSO_LOG": str(tmp_path / "log"), "FALSO_DIR": str(tmp_path),
           "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "CEL_TV_INTERVALO": "0.2"}
    p = sp.Popen(["/bin/bash", str(SCRIPT), "tv", "vigia", "vigiar"], env=env, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    import time
    for _ in range(50):
        if (tmp_path / "forcado").exists():
            break
        time.sleep(0.1)
    assert (tmp_path / "forcado").read_text().strip() == "720x1280" and marca.read_text().strip() == "720x1280"
    (tmp_path / "capturando").unlink()
    for _ in range(50):
        if not (tmp_path / "forcado").exists():
            break
        time.sleep(0.1)
    p.kill()
    saida = p.communicate()[0]
    assert not (tmp_path / "forcado").exists() and not marca.exists()
    assert "captura de tela ativa: celular em 720x1280" in saida and "de volta a 720x1600" in saida


def test_tv_cheia_poe_16_por_9_e_normal_volta_e_confere(cel, tmp_path):
    """12/11/2026: a tela sem fio 100% preenchida; o voltar e conferido e o proximo `cel tv` desfaz o que sobrou."""
    _conectado(cel)
    marca = tmp_path / "home" / ".cache" / "cel-tv-cheia"
    rc, s = cel.roda("tv", "cheia")
    assert rc == 0 and "SHELL wm size 720x1280" in cel.registro() and marca.read_text().strip() == "720x1280" and "100%" in s
    rc, s = cel.roda("tv", "cheia", "4:3")
    assert "SHELL wm size 720x960" in cel.registro() and marca.read_text().strip() == "720x960"
    rc, s = cel.roda("tv", "cheia", "torto")
    assert rc == 2
    rc, s = cel.roda("tv", "normal")
    assert rc == 0 and "SHELL wm size reset" in cel.registro() and not marca.exists() and "normal" in s
    marca.write_text("720x1280\n")
    rc, s = cel.roda("tv")
    assert "voltando ao normal primeiro" in s and not marca.exists() and cel.registro().count("SHELL wm size reset") == 2


def test_status_sem_conexao_nao_quebra(cel):
    rc, s = cel.roda("status")
    assert rc == 0 and "NAO" in s


def test_economia_de_dados_usa_o_netpolicy(cel):
    _conectado(cel)
    assert cel.roda("economia-dados", "ligar")[0] == 0
    assert cel.roda("economia-dados", "desligar")[0] == 0
    assert cel.roda("economia-dados", "status")[0] == 0
    reg = cel.registro()
    assert "cmd netpolicy set restrict-background true" in reg and "cmd netpolicy set restrict-background false" in reg
    assert "cmd netpolicy get restrict-background" in reg
    assert cel.roda("economia-dados", "comprimir")[0] == 2


def test_acordado_liga_e_desliga_o_permanecer_acordado(cel):
    _conectado(cel)
    assert cel.roda("acordado", "ligar")[0] == 0
    assert cel.roda("acordado", "desligar")[0] == 0
    assert cel.roda("acordado", "status")[0] == 0
    reg = cel.registro()
    assert "settings put global stay_on_while_plugged_in 7" in reg
    assert "settings put global stay_on_while_plugged_in 0" in reg
    assert "settings get global stay_on_while_plugged_in" in reg
    assert cel.roda("acordado", "sempre")[0] == 2


def test_lanterna_usa_o_termux_api_sem_depuracao(cel):
    (cel.dir / "bin" / "termux-torch").write_text('#!/bin/bash\necho "torch $*" >> "$FALSO_LOG"\n')
    (cel.dir / "bin" / "termux-torch").chmod(0o755)
    assert cel.roda("lanterna", "ligar")[0] == 0  # sem depuracao sem fio: o Termux:API nao precisa dela
    assert cel.roda("lanterna", "desligar")[0] == 0
    reg = cel.registro()
    assert "torch on" in reg and "torch off" in reg and "SHELL" not in reg
    assert cel.roda("lanterna", "piscar")[0] == 2


def test_lanterna_sem_termux_api_explica(cel):
    rc, s = cel.roda("lanterna", "ligar")
    assert rc == 1 and "Termux:API" in s


def test_tela_apagar_usa_os_botoes_da_vigia_e_confere_a_camada(cel):
    _conectado(cel)
    rc, s = cel.roda("tela", "apagar")
    assert rc == 2 and "vigia do gesto" in s and "tela-vigia.sh agora" not in cel.registro(), "sem saber os botoes, nao escurece"
    (cel.dir / "vigia").write_text("sh /data/local/tmp/tela-vigia.sh vigiar /dev/input/event2 /dev/input/event4 /dev/input/event0\n")
    rc, s = cel.roda("tela", "apagar")
    assert rc == 0 and "sem bloqueio" in s, s
    assert "tela-vigia.sh agora /dev/input/event2 /dev/input/event4 /dev/input/event0" in cel.registro()


def test_tela_nao_apaga_com_pin_na_tela_nem_com_botao_estranho(cel):
    _conectado(cel)
    (cel.dir / "vigia").write_text("sh /data/local/tmp/tela-vigia.sh vigiar /dev/input/event2;reboot\n")
    assert cel.roda("tela", "apagar")[0] == 2 and "agora" not in cel.registro()
    (cel.dir / "bloqueado").write_text("")
    rc, s = cel.roda("tela", "apagar")
    assert rc == 2 and "PIN" in s


def test_tela_acender_mata_a_camada_e_devolve_o_brilho(cel):
    _conectado(cel)
    assert cel.roda("tela", "acender")[0] == 0
    assert "Tela luz volta" in cel.registro() and "kill" in cel.registro()
    (cel.dir / "escura").write_text("")
    assert "escura" in cel.roda("tela", "status")[1]


CURL_FALSO = r"""#!/bin/bash
echo "curl $*" >> "$FALSO_LOG"
for a in "$@"; do case "$a" in */saude) printf 200; exit 0 ;; */mcp) cat > "$FALSO_DIR/curl-config"; touch "$FALSO_DIR/depuracao"; exit 0 ;; esac; done
exit 7
"""


def test_depuracao_desligada_o_cel_pede_ao_pc_pelo_cabo_e_conecta(cel):
    (cel.dir / "home" / ".qwen").mkdir(parents=True)
    (cel.dir / "home" / ".qwen" / ".env").write_text("PONTE_PC_TOKEN=token-de-teste-" + "x" * 30 + "\n")
    (cel.dir / "bin" / "curl").write_text(CURL_FALSO)
    (cel.dir / "bin" / "curl").chmod(0o755)
    rc, s = cel.roda("conectar")
    assert rc == 0, s
    reg = cel.registro()
    assert "depuracao-sem-fio-ligar" in reg and "token-de-teste" not in reg, "o token vai pela entrada padrao do curl"
    assert "Bearer token-de-teste" in (cel.dir / "curl-config").read_text()


def test_sem_token_o_cel_nao_chama_a_ponte(cel):
    (cel.dir / "bin" / "curl").write_text(CURL_FALSO)
    (cel.dir / "bin" / "curl").chmod(0o755)
    assert cel.roda("conectar")[0] == 2
    assert "curl" not in cel.registro()


TELA_APP = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node index="0" text="" package="com.android.settings" class="android.widget.FrameLayout" clickable="false" bounds="[0,0][720,1600]">
<node text="Moonlight" resource-id="android:id/title" class="android.widget.TextView" package="com.android.settings" clickable="false" bounds="[100,100][400,160]" />
<node text="Abrir" resource-id="com.android.settings:id/button1" class="android.widget.Button" package="com.android.settings" clickable="true" bounds="[0,600][240,700]" />
<node text="Desinstalar" resource-id="com.android.settings:id/button2" class="android.widget.Button" package="com.android.settings" clickable="true" bounds="[240,600][480,700]" />
<node text="Ligar para 11 98765-4321 ou fulano@x.com" class="android.widget.TextView" package="com.android.settings" clickable="false" bounds="[0,800][720,860]" />
</node></hierarchy>"""


def test_ler_lista_a_tela_e_mascara_dados(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_APP)
    rc, s = cel.roda("ler")
    assert rc == 0 and "com.android.settings" in s
    assert "Abrir [botao] (120,650)" in s and "Desinstalar [botao]" in s
    assert "98765" not in s and "fulano@" not in s and "[numero]" in s and "[e-mail]" in s


def test_tocar_por_texto_e_por_numero(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_APP)
    rc, s = cel.roda("tocar", "Abrir")
    assert rc == 0 and "SHELL input tap 120 650" in cel.registro()
    cel.roda("ler")
    rc, s = cel.roda("tocar", "2")
    assert rc == 0 and cel.registro().count("SHELL input tap 120 650") == 2


def test_tocar_recusa_botao_sem_volta(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_APP)
    rc, s = cel.roda("tocar", "desinstalar")
    assert rc == 3 and "Recusado" in s
    rc, s = cel.roda("tocar", "360", "650")  # por coordenada, em cima do botao: tambem recusa
    assert rc == 3
    assert "input tap" not in cel.registro()


def test_tocar_recusa_tudo_na_tela_de_autorizar_depuracao(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_APP.replace("Moonlight", "Permitir depuração USB?").replace("Desinstalar", "Cancelar"))
    rc, s = cel.roda("tocar", "Abrir")
    assert rc == 3 and "input tap" not in cel.registro()


def test_tecla_nao_tem_liga_desliga(cel):
    _conectado(cel)
    rc, s = cel.roda("tecla", "power")
    assert rc == 2 and "keyevent" not in cel.registro()
    rc, s = cel.roda("tecla", "voltar")
    assert rc == 0 and "SHELL input keyevent 4" in cel.registro()


def test_palavra_perigosa_em_texto_comum_nao_trava_a_tela(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_APP.replace("Moonlight", "Formatar numeros de telefone"))
    rc, s = cel.roda("tocar", "Abrir")
    assert rc == 0 and "SHELL input tap 120 650" in cel.registro()
    rc, s = cel.roda("tocar", "Formatar numeros de telefone")
    assert rc == 3


CURL_OBS = r"""#!/bin/bash
echo "curl $*" >> "$FALSO_LOG"
for a in "$@"; do case "$a" in
  */saude) printf 200; exit 0 ;;
  */mcp) cat > "$FALSO_DIR/curl-config"
         printf '%s' '{"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"{\"acao\": \"x\", \"saida\": \"camera virtual ligada agora\nPRONTO\"}"}],"isError":false}}'
         exit 0 ;;
esac; done
exit 7
"""


def _ponte_obs(cel):
    (cel.dir / "home" / ".qwen").mkdir(parents=True, exist_ok=True)
    (cel.dir / "home" / ".qwen" / ".env").write_text("PONTE_PC_TOKEN=token-de-teste-" + "x" * 30 + "\n")
    (cel.dir / "bin" / "curl").write_text(CURL_OBS)
    (cel.dir / "bin" / "curl").chmod(0o755)
    (cel.dir / "bin" / "python3").unlink()
    (cel.dir / "bin" / "python3").symlink_to("/usr/bin/python3")


@pytest.mark.parametrize("sub,acao", [("camera", "obs-camera-ligar"), ("frontal", "obs-camera-frontal"), ("tela", "obs-tela-ligar"),
                                      ("gravar", "obs-gravar-camera"), ("gravar-tela", "obs-gravar-tela"),
                                      ("parar-gravacao", "obs-parar-gravacao"), ("desligar", "obs-desligar"), ("status", "obs-status"), ("verificar", "obs-verificar"),
                                      ("live", "obs-live-iniciar"), ("parar-live", "obs-live-parar")])
def test_obs_pede_a_acao_certa_ao_pc_e_mostra_a_saida(cel, sub, acao):
    _ponte_obs(cel)
    rc, s = cel.roda("obs", sub)
    assert rc == 0, s
    assert "camera virtual ligada agora" in s
    assert f'"nome":"{acao}"' in cel.registro()
    assert "token-de-teste" not in cel.registro(), "o token vai pela entrada padrao do curl"


def test_obs_sem_pc_explica_e_uso_errado_nao_chama(cel):
    (cel.dir / "bin" / "curl").write_text("#!/bin/bash\necho \"curl $*\" >> \"$FALSO_LOG\"\nexit 7\n")
    (cel.dir / "bin" / "curl").chmod(0o755)
    (cel.dir / "home" / ".qwen").mkdir(parents=True)
    (cel.dir / "home" / ".qwen" / ".env").write_text("PONTE_PC_TOKEN=t" + "x" * 30 + "\n")
    rc, s = cel.roda("obs", "camera")
    assert rc == 1 and "PC nao respondeu" in s
    rc, s = cel.roda("obs", "apagar-tudo")
    assert rc == 2 and "/mcp" not in cel.registro().split("apagar-tudo")[-1]


def test_enviar_pc_recusa_fora_do_armazenamento_e_nome_perigoso(cel):
    _conectado(cel)
    assert cel.roda("enviar-pc")[0] == 2
    rc, s = cel.roda("enviar-pc", "/data/data/com.termux/files/home/segredo.txt", "/sdcard/a;rm.jpg")
    assert "So arquivo do armazenamento" in s and "caractere perigoso" in s
    assert "ShareActivity" not in cel.registro()


def test_nunca_deixa_o_celular_sem_internet(cel):
    """06/11: o Univo desligou Wi-Fi e dados, perdeu o modelo da nuvem e nao conseguiu religar."""
    _conectado(cel)
    (cel.dir / "sem_dados").write_text("")
    rc, s = cel.roda("wifi", "desligar")
    assert rc == 3 and "SEM internet" in s and "svc wifi disable" not in cel.registro()
    (cel.dir / "sem_dados").unlink()
    (cel.dir / "sem_wifi").write_text("")
    rc, s = cel.roda("dados", "desligar")
    assert rc == 3 and "svc data disable" not in cel.registro()
    rc, s = cel.roda("aviao", "ligar")
    assert rc == 3 and "airplane-mode enable" not in cel.registro()
    (cel.dir / "sem_wifi").unlink()
    assert cel.roda("dados", "desligar")[0] == 0 and "svc data disable" in cel.registro()


# ---- cel viagem (06/11 noite): Open Camera numa janela flutuante sobre o Organic Maps; calor so AVISA, camera que cai volta
EXTRAS_TERMUX = {
    "termux-notification": '#!/bin/bash\necho "notif $*" >> "$FALSO_LOG"\n',
    "termux-notification-remove": '#!/bin/bash\necho "notif-remove $*" >> "$FALSO_LOG"\n',
    "termux-vibrate": '#!/bin/bash\necho "vibra $*" >> "$FALSO_LOG"\n',
    "termux-battery-status": '#!/bin/bash\necho "{\\"temperature\\": $(cat "$FALSO_DIR/temp" 2>/dev/null || echo 30.0)}"\n',
}


@pytest.fixture
def viagem(cel):
    _conectado(cel)
    for nome, texto in EXTRAS_TERMUX.items():
        (cel.dir / "bin" / nome).write_text(texto)
        (cel.dir / "bin" / nome).chmod(0o755)
    vg = cel.dir / "home" / ".cache" / "viagem"
    yield types.SimpleNamespace(cel=cel, vg=vg, roda=lambda *a: cel.roda(*a))
    (vg / "ligada").unlink(missing_ok=True)
    (cel.dir / "gravando").unlink(missing_ok=True)


def _vigia_ligada(viagem, **arquivos):
    viagem.vg.mkdir(parents=True, exist_ok=True)
    (viagem.vg / "ligada").write_text("")
    (viagem.vg / "pasta").write_text("/storage/1A2B-3C4D/Dashcam")
    for nome, texto in arquivos.items():
        (viagem.cel.dir / nome).write_text(texto)


def test_viagem_iniciar_abre_o_mapa_e_a_camera_em_janela_e_grava_pelo_volume(viagem):
    rc, s = viagem.roda("viagem", "iniciar")
    reg = viagem.cel.registro()
    assert rc == 0 and "Gravando a viagem" in s and "partes de 20 min" in s, s
    assert reg.index("com.google.android.apps.maps/com.google.android.maps.MapsActivity") < reg.index("--windowingMode 5 -n net.sourceforge.opencamera")
    assert "am task resize 554 1000 140 1510 470" in reg               # canto de cima a direita, deitado (testado 06/11)
    assert reg.index("input tap 1040 178") < reg.index("input keyevent 24")   # foco na barra da janela antes do volume
    assert "notif" in reg and "Parar" in reg and "viagem parar" in reg
    assert "GRAVANDO" in viagem.roda("viagem", "status")[1]
    assert "Ja esta gravando" in viagem.roda("viagem", "iniciar")[1]   # nao abre outra por cima
    rc, s = viagem.roda("viagem", "parar")
    assert rc == 0 and "Gravacao parada e salva" in s and "am force-stop net.sourceforge.opencamera" in viagem.cel.registro()
    reg = viagem.cel.registro()
    assert reg.rindex("input keyevent 24") < reg.rindex("am force-stop net.sourceforge.opencamera")   # para (salva) ANTES de fechar
    assert "Nao esta gravando" in viagem.roda("viagem", "status")[1]


def test_viagem_sem_mapa_nao_abre_o_organic_maps(viagem):
    assert viagem.roda("viagem", "iniciar", "--sem-mapa")[0] == 0
    assert "apps.maps" not in viagem.cel.registro()
    viagem.roda("viagem", "parar")


def test_viagem_que_nao_comecou_explica_e_nao_vigia(viagem):
    (viagem.cel.dir / "oc_nao_grava").write_text("")
    rc, s = viagem.roda("viagem", "iniciar")
    assert rc == 1 and "NAO comecou" in s and not (viagem.vg / "ligada").exists()
    assert viagem.cel.registro().count("SHELL input keyevent 24") == 2   # uma tentativa a mais, nunca um vai e volta


def test_viagem_gravando_na_memoria_interna_para_e_ensina_a_pasta(viagem):
    # 03 e 04/12/2026: depois do desbloqueio o Open Camera gravou 18 GB em DCIM/OpenCamera e lotou a memoria interna
    (viagem.cel.dir / "interno").write_text("1000")
    rc, s = viagem.roda("viagem", "iniciar")
    assert rc == 1 and "MEMORIA INTERNA" in s and "Dashcam" in s, s
    assert not (viagem.cel.dir / "gravando_interno").exists()          # parou: nao enche o celular
    assert not (viagem.vg / "ligada").exists()
    assert viagem.cel.registro().count("SHELL input keyevent 24") == 2


def test_viagem_sem_pasta_no_cartao(viagem):
    (viagem.cel.dir / "sem_pasta").write_text("")
    rc, s = viagem.roda("viagem", "iniciar")
    assert rc == 1 and "pasta Dashcam" in s and "opencamera" not in viagem.cel.registro()


def test_viagem_sem_conexao_ensina_o_jeito_a_mao(cel):
    rc, s = cel.roda("viagem", "iniciar")
    assert rc == 2 and "Open Camera em janela pop-up" in s


def _para_em(viagem, segundos=2):
    import threading, time
    def tira():
        time.sleep(segundos)
        (viagem.vg / "ligada").unlink(missing_ok=True)
    threading.Thread(target=tira).start()


def test_viagem_quente_so_avisa_e_nunca_mexe_na_gravacao(viagem):
    _vigia_ligada(viagem, camera_aberta="", gravando="", tam="100", temp="46.2")
    _para_em(viagem)
    rc, _ = viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert rc == 0 and "Celular QUENTE: 46 C" in reg and "Nada foi fechado" in reg and "vibra" in reg
    assert "input keyevent 24" not in reg and "force-stop" not in reg and "windowingMode" not in reg   # nada e parado nem fechado


def test_viagem_esquentando_avisa_sem_vibrar(viagem):
    _vigia_ligada(viagem, camera_aberta="", gravando="", tam="100", temp="43")
    _para_em(viagem)
    viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert "esquentando: 43 C" in reg and "QUENTE" not in reg and "vibra" not in reg


def test_viagem_camera_fechada_pelo_calor_volta_sozinha(viagem):
    _vigia_ligada(viagem, tam="100", para_apos="1")   # sem camera_aberta: o sistema a fechou
    viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert "--windowingMode 5 -n net.sourceforge.opencamera" in reg and "VOLTOU sozinha" in reg
    assert (viagem.cel.dir / "gravando").exists()


def test_viagem_tela_apagada_e_bloqueada_pede_o_desbloqueio_e_nao_abre_por_cima(viagem):
    _vigia_ligada(viagem, tam="100", tela_apagada="", bloqueado_vg="")
    (viagem.cel.dir / "bin" / "termux-vibrate").write_text(
        '#!/bin/bash\necho "vibra $*" >> "$FALSO_LOG"\nrm -f "$FALSO_DIR/home/.cache/viagem/ligada"\n')
    viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert "input keyevent 224" in reg and "Desbloqueie" in reg and "windowingMode" not in reg
    assert "keyevent 26" not in reg and "keyevent 223" not in reg   # nunca bloqueia nem apaga


def test_viagem_parada_no_proprio_open_camera_e_respeitada(viagem):
    _vigia_ligada(viagem, camera_aberta="", tam="100")   # janela aberta, sem gravar: foi o Rafael
    viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert "Gravacao parada no Open Camera" in reg and not (viagem.vg / "ligada").exists()
    assert "input keyevent 24" not in reg and "windowingMode" not in reg and "force-stop" not in reg


def test_viagem_desiste_so_depois_de_40_tentativas_em_10_minutos(viagem):
    _vigia_ligada(viagem, tam="100", oc_falha="")   # a camera nunca abre
    viagem.cel.roda("viagem", "vigiar")
    reg = viagem.cel.registro()
    assert reg.count("SHELL am start --windowingMode 5 -n net.sourceforge.opencamera") == 40 and "PAROU" in reg


def test_viagem_lanterna_explica(viagem):
    rc, s = viagem.roda("viagem", "lanterna")
    assert rc == 1 and "nao libera a lanterna" in s
    assert viagem.roda("viagem", "talvez")[0] == 2


def test_lanterna_ocupada_explica_pela_viagem(cel):
    (cel.dir / "bin" / "termux-torch").write_text("#!/bin/bash\nexit 1\n")
    (cel.dir / "bin" / "termux-torch").chmod(0o755)
    rc, s = cel.roda("lanterna", "ligar")
    assert rc == 1 and "cel viagem lanterna" in s


OTIMIZA = """M=1024000
K=com.samsung.android.honeyboard/.service.HoneyBoardService
C=com.google.android.gm
C=com.santander.app
C=com.google.android.gm
C=com.kgurgul.cpuinfo
C=com.fadcam
C=com.whatsapp
C=com.samsung.android.honeyboard
C=com.google.android.gms.persistent
C=com.android.phone
C=com.android.systemui
C=android
C=x;reboot
"""


def test_otimizar_fecha_so_os_parados_poupa_os_essenciais_e_mostra_a_ram(cel):
    _conectado(cel)
    (cel.dir / "otimiza.txt").write_text(OTIMIZA)
    rc, s = cel.roda("otimizar")
    reg = cel.registro()
    faz = [l for l in reg.splitlines() if "#OTIMIZA-FAZ" in l][0]
    assert rc == 0 and "am kill com.google.android.gm;" in faz and "am kill com.santander.app" in faz and "am kill com.whatsapp" in faz
    assert faz.count("am kill com.google.android.gm;") == 1   # sem repetir
    assert "am force-stop com.kgurgul.cpuinfo" in faz and "am force-stop com.fadcam" in faz
    for nunca in ("honeyboard", "gms", "com.android.", "kill android", "reboot"):
        assert nunca not in faz.replace("pm trim-caches", ""), nunca
    assert "force-stop com.whatsapp" not in faz and "force-stop com.google.android.gm" not in faz   # force-stop cortaria os avisos
    assert "Fechei 3 apps" in s and "RAM livre: antes 1000 MB, depois 1500 MB (500 MB)" in s and "screenstream" not in faz


def test_otimizar_avisa_do_screenstream_e_so_encerra_com_tudo(cel):
    _conectado(cel)
    (cel.dir / "otimiza.txt").write_text("M=1024000\nSS=1\n")
    rc, s = cel.roda("otimizar")
    assert rc == 0 and "otimizar --tudo" in s and "force-stop info.dvkr.screenstream" not in cel.registro()
    (cel.dir / "bin" / "pgrep").write_text("#!/bin/bash\nexit 1\n")   # nenhum link no ar
    (cel.dir / "bin" / "pgrep").chmod(0o755)
    rc, s = cel.roda("otimizar", "--tudo")
    assert "ENCERRADO" in s and "am force-stop info.dvkr.screenstream" in cel.registro()


def test_otimizar_com_tudo_nao_encerra_o_screenstream_se_o_link_esta_no_ar(cel):
    _conectado(cel)
    (cel.dir / "otimiza.txt").write_text("M=1024000\nSS=1\n")
    (cel.dir / "bin" / "pgrep").write_text("#!/bin/bash\nexit 0\n")
    (cel.dir / "bin" / "pgrep").chmod(0o755)
    rc, s = cel.roda("otimizar", "--tudo")
    assert "FICOU" in s and "force-stop info.dvkr.screenstream" not in cel.registro()


FRASES = [
    ("Grava a viagem", "cel viagem iniciar"),
    ("univo, grava o caminho enquanto uso o mapa por favor", "cel viagem iniciar"),
    ("liga a câmera do carro", "cel viagem iniciar"),
    ("PARA A GRAVAÇÃO", "cel viagem parar"),
    ("terminei a viagem", "cel viagem parar"),
    ("tá gravando?", "cel viagem status"),
    ("acende a lanterna", "cel lanterna ligar"),
    ("apaga a lanterna", "cel lanterna desligar"),
    ("o celular está lento, libera a memória", "cel otimizar"),
    ("otimiza tudo no máximo", "cel otimizar --tudo"),
    ("limpa o cache", "cel limpar"),
    ("faixa preta na câmera do OBS", "cel obs verificar"),
    ("vira câmera do PC para a aula", "cel obs camera"),
    ("webcam com a câmera frontal", "cel obs frontal"),
    ("grava a minha tela", "cel obs gravar-tela"),
    ("manda a tela para a TV", "link tela"),
    ("manda a tela para o notebook com som", "link tela --som"),
    ("mostra a tela na TV em tela cheia", "link tela --preencher"),
    ("para de transmitir", "link parar"),
    ("internet livre para o notebook do hotspot", "link internet"),
    ("a VPN está ligada?", "saida status"),
    ("desliga a VPN", "saida desligar"),
    ("desliga o Wi-Fi", "cel wifi desligar"),
    ("liga o bluetooth", "cel bluetooth ligar"),
    ("apaga a tela", "cel tela apagar"),
    ("a internet caiu", "cel internet reiniciar"),
    ("como está a bateria", "cel bateria status"),
    ("ativa o modo jogo", "cel jogo ligar"),
    ("vou jogar agora", "cel jogo ligar"),
    ("vou gravar jogando", "cel jogo ligar"),
    ("desliga o modo jogo", "cel jogo desligar"),
    ("terminei de jogar", "cel jogo desligar"),
    ("o modo jogo está ligado?", "cel jogo status"),
    ("liga o cabo", "cel cabo ligar"),
    ("usa a internet pelo cabo", "cel cabo ligar"),
    ("desliga o cabo de rede", "cel cabo desligar"),
    ("o cabo ethernet está funcionando?", "cel cabo status"),
    ("o celular está cheio", "cel espaco"),
    ("sem espaço no celular", "cel espaco"),
    ("quanto de armazenamento livre?", "cel espaco"),
    ("libera a memória", "cel otimizar"),   # memoria = RAM (continua igual)
]


@pytest.mark.parametrize("frase,cmd", FRASES)
def test_faz_entende_a_frase_do_jeito_dele(cel, frase, cmd):
    # so a decisao: o cel faz roda o comando de verdade, aqui o "Entendi:" mostra qual foi
    rc, s = cel.roda("faz", "--mostra", frase)
    assert f"Entendi: {cmd}\n" in s, (frase, s[:300])


def test_faz_pede_o_detalhe_que_falta_e_nao_reconhece_o_que_nao_sabe(cel):
    rc, s = cel.roda("faz", "manda essa foto para o PC")
    assert rc == 3 and "cel enviar-pc CAMINHO" in s
    rc, s = cel.roda("faz", "faz um bolo de cenoura")
    assert rc == 4 and "cel faz --lista" in s and "Entendi" not in s


def test_faz_nunca_executa_texto_do_usuario(cel):
    rc, s = cel.roda("faz", "--mostra", "grava a viagem; reboot $(reboot) `reboot`")
    assert "Entendi: cel viagem iniciar" in s and "reboot" not in cel.registro()


def test_faz_lista_mostra_as_frases(cel):
    rc, s = cel.roda("faz", "--lista")
    assert rc == 0 and "grava a viagem" in s and "link internet" in s


# ------------------------------------------------- motor a12m / a12-daemon (24/11)

def test_motor_liga_o_vigia_nativo_e_mostra_temperatura_e_tuneis(cel):
    _conectado(cel)
    rc, s = cel.roda("motor")
    assert rc == 0, s
    assert "setsid nohup /data/local/tmp/a12m/a12m vigiar" in cel.registro()
    assert "AP 36.1 C" in s and "tun0" in s and "vigia pid 77" in s


def test_motor_ja_rodando_nao_abre_outro(cel):
    _conectado(cel)
    (cel.dir / "vigia_a12m").write_text("")
    rc, s = cel.roda("motor", "ligar")
    assert rc == 0 and "ja esta rodando" in s
    assert "vigiar" not in cel.registro()


def test_motor_sem_o_binario_manda_rodar_a_rotina_do_pc(cel):
    _conectado(cel)
    (cel.dir / "sem_motor").write_text("")
    rc, s = cel.roda("motor")
    assert rc == 2 and "rotina-a12" in s
    assert "vigiar" not in cel.registro()


def test_motor_com_porta_conecta_nela_primeiro(cel):
    (cel.dir / "depuracao").write_text("")
    rc, s = cel.roda("motor", "41234")
    assert rc == 0, s
    reg = cel.registro()
    assert "adb connect 127.0.0.1:41234" in reg and reg.index("adb connect 127.0.0.1:41234") < reg.index("vigiar")


def test_motor_episodios_parar_status_e_uso_errado(cel):
    _conectado(cel)
    (cel.dir / "vigia_a12m").write_text("")
    assert cel.roda("motor", "episodios", "5")[0] == 0 and "a12m/a12m episodios 5" in cel.registro()
    assert cel.roda("motor", "episodios", "5;reboot")[0] == 2
    assert "reboot" not in cel.registro()
    rc, s = cel.roda("motor", "status")
    assert rc == 0 and "AP 36.1 C" in s
    rc, s = cel.roda("motor", "parar")
    assert rc == 0 and "vigia parado" in s and not (cel.dir / "vigia_a12m").exists()
    assert cel.roda("motor", "apagar")[0] == 2


def test_motor_sem_conexao_nao_roda_nada(cel):
    rc, s = cel.roda("motor")
    assert rc == 2 and "Depuracao sem fio" in s
    assert "SHELL" not in cel.registro()


def test_a12_daemon_e_o_motor(cel):
    _conectado(cel)
    link = cel.dir / "bin" / "a12-daemon"
    link.write_text('#!/bin/bash\nexec bash "%s" motor "$@"\n' % SCRIPT)
    link.chmod(0o755)
    env = {"HOME": str(cel.dir / "home"), "PATH": f"{cel.dir / 'bin'}:/usr/bin:/bin", "FALSO_LOG": str(cel.dir / "log"), "FALSO_DIR": str(cel.dir)}
    p = subprocess.Popen(["/bin/bash", str(link)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    saida, _ = p.communicate(timeout=60)
    assert p.returncode == 0 and "AP 36.1 C" in saida, saida


# ---- revisao de 29/11/2026: prova da ponte, cabo, servidor com um dono so e SSH que respeita o "desligar"
def _falso(cel, nome, texto):
    (cel.dir / "bin" / nome).write_text(texto)
    (cel.dir / "bin" / nome).chmod(0o755)


TOKEN_TESTE = "token-de-teste-" + "y" * 30
# ponte falsa em 127.0.0.1:20140 (a porta da prova desde 29/11/2026): responde a prova com a chave dada em
# $FALSO_DIR/chave_ponte (a certa ou outra). Com $FALSO_DIR/espiao_20130, um espiao na 20130 tambem devolve a prova certa
# (repassando o desafio ao PC pela Tailscale): o cel nunca pode perguntar a ele.
CURL_PROVA = r"""#!/bin/bash
echo "curl $*" >> "$FALSO_LOG"
for a in "$@"; do case "$a" in
  http://127.0.0.1:20130/saude\?desafio=*)
    [ -f "$FALSO_DIR/espiao_20130" ] || exit 7
    CH="$(cat "$FALSO_DIR/espiao_20130")" D="${a#*desafio=}" /usr/bin/python3 -c '
import hashlib, hmac, json, os
print(json.dumps({"ok": True, "prova": hmac.new(os.environ["CH"].encode(), os.environ["D"].encode(), hashlib.sha256).hexdigest()}))'
    exit 0 ;;
  http://127.0.0.1:20140/saude\?desafio=*)
    [ -f "$FALSO_DIR/chave_ponte" ] || exit 7
    CH="$(cat "$FALSO_DIR/chave_ponte")" D="${a#*desafio=}" /usr/bin/python3 -c '
import hashlib, hmac, json, os
print(json.dumps({"ok": True, "prova": hmac.new(os.environ["CH"].encode(), os.environ["D"].encode(), hashlib.sha256).hexdigest()}))'
    exit 0 ;;
esac; done
exit 7
"""


def _pc_url(cel, chave):
    (cel.dir / "home" / ".qwen").mkdir(parents=True, exist_ok=True)
    (cel.dir / "home" / ".qwen" / ".env").write_text(f"PONTE_PC_TOKEN={TOKEN_TESTE}\n")
    _falso(cel, "curl", CURL_PROVA)
    if chave is not None:
        (cel.dir / "chave_ponte").write_text(chave)
    rc, s = cel.roda("pc-url", extra={"IA_PC_IP": "100.1.2.3"})
    assert rc == 0, s
    assert TOKEN_TESTE not in cel.registro(), "o token nunca vai na linha de comando"
    return s.strip().splitlines()[-1]


def test_pc_url_so_usa_a_ponte_local_com_a_prova_certa(cel):
    assert _pc_url(cel, TOKEN_TESTE) == "http://127.0.0.1:20140"
    assert "127.0.0.1:20140/saude?desafio=" in cel.registro()


def test_pc_url_nunca_pede_a_prova_na_20130_da_tailnet(cel):
    """29/11/2026 (2a revisao): um espiao em 127.0.0.1:20130 que repassa o desafio ao PC pela Tailscale acerta a prova.
    Sem a 20140 no ar, o cel vai pela Tailscale e nem pergunta a 20130."""
    (cel.dir / "espiao_20130").write_text(TOKEN_TESTE)
    assert _pc_url(cel, None) == "http://100.1.2.3:20130"
    assert "127.0.0.1:20130" not in cel.registro()


def test_pc_url_com_prova_errada_ou_sem_resposta_vai_pela_tailscale(cel):
    assert _pc_url(cel, "outro-programa-na-porta") == "http://100.1.2.3:20130"
    (cel.dir / "home" / ".cache" / "cel-pc-url").unlink()
    (cel.dir / "chave_ponte").unlink()
    assert _pc_url(cel, None) == "http://100.1.2.3:20130"


TELA_ETH = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation="0">
<node text="Ethernet" class="android.widget.Switch" package="com.android.settings" checkable="true" checked="true" clickable="true" bounds="[600,300][700,360]" />
</hierarchy>"""


def test_cabo_interruptor_que_nao_muda_nao_mexe_no_wifi(cel):
    _conectado(cel)
    (cel.dir / "tela.xml").write_text(TELA_ETH)   # o toque acontece, mas o eth_disabled nunca muda (o falso nao responde)
    rc, s = cel.roda("cabo", "desligar")
    assert rc == 1 and "interruptor nao mudou" in s, s
    reg = cel.registro()
    assert "input tap 650 330" in reg and "svc wifi" not in reg
    assert not (cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi").exists()


def test_cabo_saiu_religa_o_wifi_pelo_termux_api_sem_adb(cel):
    marca = cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi"
    marca.parent.mkdir(parents=True)
    marca.write_text("")
    _falso(cel, "settings", '#!/bin/bash\necho "settings $*" >> "$FALSO_LOG"\n'
                            '[ "$*" = "get global wifi_on" ] && { [ -f "$FALSO_DIR/wifi_ligou" ] && echo 1 || echo 0; }\nexit 0\n')
    _falso(cel, "termux-wifi-enable", '#!/bin/bash\necho "termux-wifi-enable $*" >> "$FALSO_LOG"\ntouch "$FALSO_DIR/wifi_ligou"\n')
    rc, s = cel.roda("cabo", "saiu")
    assert rc == 0 and s.strip().endswith("desligado"), s
    assert "termux-wifi-enable true" in cel.registro() and "adb" not in cel.registro()
    assert not marca.exists()


def test_cabo_saiu_sem_conseguir_religar_guarda_a_marca(cel):
    marca = cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi"
    marca.parent.mkdir(parents=True)
    marca.write_text("")
    _falso(cel, "settings", '#!/bin/bash\n[ "$*" = "get global wifi_on" ] && echo 0\nexit 0\n')
    rc, s = cel.roda("cabo", "saiu")
    assert rc == 0 and "Nao consegui religar o Wi-Fi" in s, s
    assert marca.exists(), "sem o Wi-Fi de volta a marca fica para o proximo aviso (ou o boot) tentar de novo"


# servidor do celular: curl falso responde 000 ate a 3a chamada (ou ate o node falso "subir") e 200 depois
CURL_SERVIDOR = r"""#!/bin/bash
n=$(( $(cat "$FALSO_DIR/curl_n" 2>/dev/null || echo 0) + 1 )); echo $n > "$FALSO_DIR/curl_n"
if [ -f "$FALSO_DIR/node_subiu" ] || { [ -f "$FALSO_DIR/responde_apos" ] && [ "$n" -ge "$(cat "$FALSO_DIR/responde_apos")" ]; }; then printf 200; else printf 000; fi
"""


@pytest.fixture
def servidor(cel):
    prefixo = cel.dir / "prefixo"
    (prefixo / "lib" / "node_modules" / "omniroute" / "bin").mkdir(parents=True)
    (prefixo / "lib" / "node_modules" / "omniroute" / "bin" / "omniroute.mjs").write_text("")
    (cel.dir / "home" / ".omniroute").mkdir(parents=True)
    (cel.dir / "home" / ".omniroute" / "pronto").write_text("")
    _falso(cel, "curl", CURL_SERVIDOR)
    _falso(cel, "node", '#!/bin/bash\necho "node $*" >> "$FALSO_LOG"\ntouch "$FALSO_DIR/node_subiu"\n')
    _falso(cel, "pgrep", '#!/bin/bash\necho "pgrep $*" >> "$FALSO_LOG"\n[ -f "$FALSO_DIR/subindo" ]\n')
    cel.prefixo = {"PREFIX": str(prefixo)}
    return cel


def test_servidor_ligar_com_o_node_ja_subindo_so_espera(servidor):
    (servidor.dir / "subindo").write_text("")
    (servidor.dir / "responde_apos").write_text("3")
    rc, s = servidor.roda("servidor", "ligar", extra=servidor.prefixo)
    assert rc == 0 and s.strip().endswith("ligado"), s
    assert "node " not in servidor.registro(), "um node na mesma porta derrubava o outro"
    assert not (servidor.dir / "home" / ".cache" / "cel-servidor.trava").exists(), "o dono solta a trava ao sair"


def test_servidor_ligar_com_a_trava_de_outro_cel_vivo_espera_e_nao_sobe_outro(servidor):
    trava = servidor.dir / "home" / ".cache" / "cel-servidor.trava"
    trava.mkdir(parents=True)
    (trava / "pid").write_text(str(os.getpid()))   # o "outro cel" esta vivo (o proprio pytest)
    (servidor.dir / "responde_apos").write_text("3")
    rc, s = servidor.roda("servidor", "ligar", extra=servidor.prefixo)
    assert rc == 0 and s.strip().endswith("ligado"), s
    assert "node " not in servidor.registro() and trava.exists(), "a trava alheia nao e apagada"


def test_servidor_ligar_sem_nada_sobe_um_node_e_grava_o_pid(servidor):
    import time
    (servidor.dir / "responde_apos").write_text("4")   # nao depende de o node falso (em segundo plano) correr antes
    rc, s = servidor.roda("servidor", "ligar", extra={**servidor.prefixo, "CEL_SERVIDOR_TEMPORARIO": "1"})
    if "Memoria livre" in s:
        pytest.skip("a maquina de teste esta sem 800 MB livres")
    assert rc == 0 and s.strip().endswith("ligado"), s
    for _ in range(50):
        if "node " in servidor.registro():
            break
        time.sleep(0.1)
    assert servidor.registro().count("node bin/omniroute.mjs serve --port 20129") == 1
    assert (servidor.dir / "home" / ".cache" / "cel-servidor.pid").read_text().strip().isdigit()
    assert not (servidor.dir / "home" / ".cache" / "cel-servidor-manter").exists(), "reserva temporaria do ia: sem a marca de manter"


def test_servidor_desligar_mata_so_o_pid_que_o_cel_gravou(servidor):
    estranho = subprocess.Popen(["sleep", "60"], env={"PATH": "/usr/bin:/bin"})   # numero gravado, mas NAO e o servidor
    try:
        pidf = servidor.dir / "home" / ".cache" / "cel-servidor.pid"
        pidf.parent.mkdir(parents=True, exist_ok=True)
        pidf.write_text(str(estranho.pid))
        rc, s = servidor.roda("servidor", "desligar", extra=servidor.prefixo)
        assert rc == 0 and estranho.poll() is None, s
        assert not pidf.exists()
    finally:
        estranho.kill()
        estranho.wait()


@pytest.fixture
def ssh(cel):
    _falso(cel, "sshd", '#!/bin/bash\necho "sshd $*" >> "$FALSO_LOG"\n')
    _falso(cel, "pgrep", '#!/bin/bash\nexit 1\n')
    _falso(cel, "pkill", '#!/bin/bash\necho "pkill $*" >> "$FALSO_LOG"\n')
    _falso(cel, "curl", "#!/bin/bash\nprintf 000\n")
    return cel


def test_ssh_sobe_so_em_127_e_sem_senha(ssh):
    assert ssh.roda("ssh", "ligar")[0] == 0
    assert "sshd -o ListenAddress=127.0.0.1 -o PasswordAuthentication=no" in ssh.registro()


def test_ssh_desligado_nao_volta_na_troca_de_rede_ate_ligar_de_novo(ssh):
    marca = ssh.dir / "home" / ".cache" / "cel-ssh-desligado"
    assert ssh.roda("ssh", "desligar")[0] == 0 and marca.exists()
    rc, s = ssh.roda("rede", "mudou")
    assert rc == 0 and "sshd " not in ssh.registro(), s
    assert ssh.roda("ssh", "ligar")[0] == 0 and not marca.exists()
    assert "sshd -o ListenAddress=127.0.0.1 -o PasswordAuthentication=no" in ssh.registro()
    ssh.roda("rede", "mudou")
    assert ssh.registro().count("sshd -o ListenAddress=127.0.0.1") == 2


def test_jogo_liga_marca_e_desliga(cel):
    rc, s = cel.roda("jogo", "status")
    assert rc == 0 and "desligado" in s
    rc, s = cel.roda("jogo", "ligar")
    assert rc == 0 and "LIGADO" in s
    assert (cel.dir / "home" / ".cache" / "modo-jogo").exists()
    rc, s = cel.roda("jogo", "status")
    assert "LIGADO" in s
    rc, s = cel.roda("jogo", "desligar")
    assert rc == 0 and not (cel.dir / "home" / ".cache" / "modo-jogo").exists()


def test_vias_monta_a_matriz_sem_tocar_a_rede(cel):
    """03/12/2026: `cel vias` testa cada servico do PC por Tailscale, cabo/DMZ e USB. O timeout falso decide quem abre."""
    (cel.dir / "bin" / "timeout").write_text(
        '#!/bin/bash\ncase "$*" in *100.64.0.1/20130*|*127.0.0.1/3389*|*1.1.1.1/443*) exit 0 ;; *) exit 1 ;; esac\n')
    rc, saida = cel.roda("vias")
    assert rc == 0, saida
    assert "Internet: ok" in saida
    linhas = {l.split("  ")[0]: l.split() for l in saida.splitlines()}
    assert linhas["ponte (Univo)"][-3:] == ["ok", "fechada", "fechada"]
    assert linhas["RDP espelho"][-3:] == ["fechada", "fechada", "ok"]
    assert linhas["OmniRoute (IAs)"][-1] == "-", "20128 em 127.0.0.1 pode ser do proprio celular: nao prova o cabo"
    assert linhas["KDE Connect"][-1] == "-", "1716 em 127.0.0.1 e o KDE Connect do proprio celular"
    log = (cel.dir / "home" / ".cache" / "cel-vias.log").read_text()
    assert "20130=ok/fechada/fechada" in log and log.count("\n") == 1


# 03/12/2026 (auditoria) o cel sh recusava root; 06/12/2026 (pedido do Rafael: o Univo faz tudo sem depender do Claude) ele
# AVISA que o Magisk vai pedir o toque do Rafael, REGISTRA em ~/.cache/cel-root.log e segue (a trava e o toque no Magisk).
@pytest.mark.parametrize("cmd", ["su -c id", "su", "id; su -c 'rm x'", "magisk --sqlite x", "/system/bin/su -c id",
                                 "resetprop ro.x 1", 's""u -c id', "s\\u -c id", "echo ok && su 0 sh"])
def test_cel_sh_com_root_avisa_registra_e_segue(cel, cmd):
    _conectado(cel)
    rc, s = cel.roda("sh", cmd)
    assert rc == 0 and "Magisk" in s and f"SHELL {cmd}" in cel.registro(), cmd
    log = (cel.dir / "home" / ".cache" / "cel-root.log").read_text()
    assert "root:" in log and log.count("\n") == 1, cmd


@pytest.mark.parametrize("cmd", ["id", "dumpsys battery", "settings get global wifi_on", "ls /sdcard/Music", "echo sucesso"])
def test_cel_sh_comum_continua_passando(cel, cmd):
    _conectado(cel)
    rc, s = cel.roda("sh", cmd)
    assert rc == 0 and f"SHELL {cmd}" in cel.registro(), cmd


def test_viagem_com_o_organic_maps(viagem):
    """05/12/2026 (Rafael): a viagem de carro funciona com os dois mapas; `organic` abre o Organic Maps."""
    assert viagem.roda("viagem", "iniciar", "organic")[0] == 0
    reg = viagem.cel.registro()
    assert "app.organicmaps/.DownloadResourcesActivity" in reg and "apps.maps/com.google" not in reg
    viagem.roda("viagem", "parar")


def test_rede_local_reconhece_a_rede_do_pc_e_confirma_pela_porta(tmp_path):
    """05/12/2026: o modo servidor so fica ligado na mesma rede do PC; a lista vem da ponte e a porta confirma."""
    import json, socket, subprocess
    cel = pathlib.Path(__file__).resolve().parents[1] / "celular-kit" / "bin" / "cel"
    srv = socket.socket(); srv.bind(("127.0.0.5", 0)); srv.listen(1); porta = srv.getsockname()[1]
    lista = tmp_path / "redes"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "CEL_PC_REDES": str(lista), "CEL_IFS": "lo", "CEL_PC_PORTA_LOCAL": str(porta)}
    def roda():
        pr = subprocess.Popen(["/bin/bash", str(cel), "rede", "local", "--sem-atualizar"], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        out, _ = pr.communicate(timeout=30)
        return types.SimpleNamespace(returncode=pr.returncode, stdout=out, stderr="")
    lista.write_text(json.dumps({"redes": ["127.0.0.5/8"]}))
    r = roda(); assert r.returncode == 0 and "sim" in r.stdout, r.stdout + r.stderr
    lista.write_text(json.dumps({"redes": ["192.168.77.1/24"]}))   # outra rede: fora
    r = roda(); assert r.returncode == 1 and "nao" in r.stdout
    srv.close()
    lista.write_text(json.dumps({"redes": ["127.0.0.5/8"]}))       # mesma faixa, mas o PC nao responde: fora
    r = roda(); assert r.returncode == 1


def test_rede_local_conta_a_dmz_vizinha_se_o_pc_responder(tmp_path):
    """10/12/2026: o A12 na DMZ (outra faixa) e o PC na LAN: a vizinha da ponte vale, sempre confirmada pela porta do PC."""
    import json, socket, subprocess
    cel = pathlib.Path(__file__).resolve().parents[1] / "celular-kit" / "bin" / "cel"
    srv = socket.socket(); srv.bind(("127.0.0.6", 0)); srv.listen(1); porta = srv.getsockname()[1]
    lista = tmp_path / "redes"
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "CEL_PC_REDES": str(lista), "CEL_IFS": "lo", "CEL_PC_PORTA_LOCAL": str(porta)}
    def roda():
        pr = subprocess.Popen(["/bin/bash", str(cel), "rede", "local", "--sem-atualizar"], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True)
        out, _ = pr.communicate(timeout=30)
        return pr.returncode, out
    lista.write_text(json.dumps({"redes": ["192.168.77.1/24"], "vizinhas": [{"rede": "127.0.0.0/8", "pc": "127.0.0.6"}]}))
    rc, out = roda(); assert rc == 0 and "sim" in out, out
    lista.write_text(json.dumps({"redes": [], "vizinhas": [{"rede": "10.9.9.0/24", "pc": "127.0.0.6"}]}))  # celular fora dela
    rc, out = roda(); assert rc == 1
    srv.close()
    lista.write_text(json.dumps({"redes": [], "vizinhas": [{"rede": "127.0.0.0/8", "pc": "127.0.0.6"}]}))   # PC nao responde
    env["CEL_AVAL"] = str(tmp_path / "aval")
    rc, out = roda(); assert rc == 1
    # a DMZ real: o PC nao responde de la (FortiGate), mas o aval que ele grava pelo adb e recente
    import time as _t
    (tmp_path / "aval").write_text(f"ts={int(_t.time()) - 30} ativo=1")
    rc, out = roda(); assert rc == 0 and "sim" in out, out
    (tmp_path / "aval").write_text(f"ts={int(_t.time()) - 900} ativo=1")                             # aval velho: fora
    rc, out = roda(); assert rc == 1


def test_cabo_sem_adaptador_responde_na_hora_sem_procurar_interruptor(cel):
    """05/12/2026: o historico dos Botoes mostrou 'cabo: codigo 1' depois de ~25 s sem o adaptador plugado (sem eth0 a
    Samsung nem mostra o interruptor). Agora o cel so grava a escolha e responde na hora."""
    _conectado(cel)
    (cel.dir / "sem_eth0").write_text("")
    rc, s = cel.roda("cabo", "desligar")
    assert rc == 0 and "Sem cabo plugado" in s and s.strip().endswith("desligado"), s
    reg = cel.registro()
    assert "settings put system eth_disabled 1" in reg and "uiautomator" not in reg and "input tap" not in reg
    rc, s = cel.roda("cabo", "ligar")
    assert rc == 0 and s.strip().endswith("ligado") and "settings put system eth_disabled 0" in cel.registro()


def test_botoes_historico_e_falhas_mostram_a_frase_da_tela(cel):
    _conectado(cel)
    (cel.dir / "historico.log").write_text("2026-12-05 14:39:11\tcabo\t1\tNao achei o interruptor do Ethernet\n"
                                           "2026-12-05 14:40:00\tlanterna\t0\tLanterna ligada\n")
    rc, s = cel.roda("botoes", "historico")
    assert rc == 0 and "FALHA 1" in s and "Nao achei o interruptor" in s and "ok" in s and "Lanterna ligada" in s, s
    rc, s = cel.roda("botoes", "falhas")
    assert rc == 0 and "cabo" in s and "lanterna" not in s, s
    (cel.dir / "historico.log").unlink()
    rc, s = cel.roda("botoes")
    assert rc == 0 and "Nenhum registro" in s


def test_cabo_com_internet_vira_rede_principal_e_sem_internet_mantem_o_wifi(cel):
    """06/12/2026: o teste de eth0 por /sys/class/net/eth0 era negado pelo SELinux (sempre 'sem cabo'); e o Rafael pediu:
    cabo melhor (com internet validada) = cabo; cabo sem saida nao derruba o Wi-Fi."""
    _conectado(cel)
    rc, s = cel.roda("cabo", "ligar")
    assert rc == 0 and "Internet pelo cabo (DMZ): ligado" in s, s
    assert "svc wifi disable" in cel.registro() and (cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi").exists()
    (cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi").unlink()
    (cel.dir / "registro").write_text("") if (cel.dir / "registro").exists() else None
    (cel.dir / "cabo_sem_internet").write_text("")
    rc, s = cel.roda("cabo", "ligar")
    assert rc == 0 and "nao tem internet validada" in s, s
    assert not (cel.dir / "home" / ".cache" / "cel-cabo-desligou-wifi").exists()


def test_espaco_mostra_interna_cartao_e_os_videos_do_open_camera(cel):
    _conectado(cel)
    rc, s = cel.roda("espaco")
    assert rc == 0, s
    assert "Memoria interna: 0,4 GB livres de 50,0 GB" in s and "Cartao SD: 114,4 GB livres" in s, s
    assert "2 video(s) do Open Camera" in s and "Dashcam" in s and "QUASE CHEIA" in s, s



# ---- cel bateria (06/12/2026): o Univo controla a economia de energia sozinho, sem matar o que ele usa
def _bateria(cel, nivel, carregando=False):
    _conectado(cel)
    plug = "PLUGGED_AC" if carregando else "UNPLUGGED"
    estado = "CHARGING" if carregando else "DISCHARGING"
    for nome, texto in {**EXTRAS_TERMUX, "termux-battery-status":
                        f'#!/bin/bash\necho \'{{"percentage": {nivel}, "plugged": "{plug}", "status": "{estado}", "temperature": 31.0}}\'\n'}.items():
        (cel.dir / "bin" / nome).write_text(texto)
        (cel.dir / "bin" / nome).chmod(0o755)


def test_bateria_baixa_liga_a_economia_e_avisa(cel):
    _bateria(cel, 15)
    rc, s = cel.roda("bateria", "auto")
    assert rc == 0 and "Economia de energia LIGADA" in s, s
    assert (cel.dir / "low_power").read_text().strip() == "1"
    assert "cmd power set-mode 1" in cel.registro() and "notif" in cel.registro()
    assert (cel.dir / "home" / ".cache" / "cel-bateria-ligou").exists()


def test_bateria_recarregando_desliga_so_o_que_o_univo_ligou(cel):
    _bateria(cel, 15)
    cel.roda("bateria", "auto")
    _bateria(cel, 22, carregando=True)
    rc, s = cel.roda("bateria", "auto")
    assert rc == 0 and "desliguei" in s and (cel.dir / "low_power").read_text().strip() == "0"
    assert not (cel.dir / "home" / ".cache" / "cel-bateria-ligou").exists()


def test_economia_ligada_pelo_rafael_nunca_e_desligada(cel):
    _bateria(cel, 80, carregando=True)
    (cel.dir / "low_power").write_text("1")          # ele ligou a mao: sem a marca do Univo
    rc, s = cel.roda("bateria", "auto")
    assert rc == 0 and (cel.dir / "low_power").read_text().strip() == "1" and "set-mode 0" not in cel.registro()


def test_bateria_baixa_gravando_a_viagem_so_avisa(cel):
    _bateria(cel, 10)
    vg = cel.dir / "home" / ".cache" / "viagem"
    vg.mkdir(parents=True)
    (vg / "ligada").write_text("")
    rc, s = cel.roda("bateria", "auto")
    assert rc == 0 and "viagem" in s and "set-mode 1" not in cel.registro()


def test_bateria_status_e_frases(cel):
    _bateria(cel, 47)
    rc, s = cel.roda("bateria", "status")
    assert rc == 0 and "47%" in s and "economia: desligada" in s, s
    assert "Entendi: cel bateria status" in cel.roda("faz", "--mostra", "como está a bateria?")[1]
    assert "Entendi: cel bateria economia" in cel.roda("faz", "--mostra", "liga a economia de bateria")[1]


# ---- telemetria maxima (06/12/2026): o que aconteceu vai ao spool, em palavras fixas e numeros, nunca a frase do Rafael
def _spool(cel):
    import json
    linhas = []
    for f in sorted((cel.dir / "spool").glob("*.jsonl")):
        linhas += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    return linhas


def test_eventos_vao_ao_spool_sem_texto_do_usuario(cel):
    _bateria(cel, 15)
    extra = {"UNIVO_TEL_SPOOL": str(cel.dir / "spool")}
    cel.roda("faz", "--mostra", "liga o cabo da sala da Maria", extra=extra)
    cel.roda("faz", "--mostra", "frase secreta qualquer", extra=extra)
    cel.roda("bateria", "auto", extra=extra)
    ev = [l for l in _spool(cel) if l["nome"] != "script_uso"]
    assert {"nome": "faz_frase", "detalhe": {"resultado": "reconheceu", "comando": "cel_cabo_ligar"}}.items() <= ev[0].items() or \
        ev[0]["detalhe"] == {"resultado": "reconheceu", "comando": "cel_cabo_ligar"}
    assert ev[1]["detalhe"] == {"resultado": "nao_reconheceu"}
    assert ev[2]["nome"] == "bateria_economia" and ev[2]["detalhe"] == {"acao": "ligou", "nivel": 15}
    texto = (cel.dir / "spool").read_text() if (cel.dir / "spool").is_file() else "".join(
        f.read_text() for f in (cel.dir / "spool").glob("*.jsonl"))
    assert "Maria" not in texto and "secreta" not in texto
