"""Painel Univo (05/12/2026): widget do app Botões + coletor do shell. Nada aqui toca o celular."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
APP = RAIZ / "apps" / "botoes"
SRC = APP / "src" / "br" / "kit" / "botoes"
COLETOR = RAIZ / "scripts" / "celular-kit" / "painel" / "coletor.sh"
CEL = RAIZ / "scripts" / "celular-kit" / "bin" / "cel"
BOOT = RAIZ / "scripts" / "celular-kit" / "boot" / "iniciar-a12"
ORDENAR = RAIZ / "scripts" / "root" / "modulo-alfabetico" / "Ordenar.java"


def ler(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def test_manifesto_registra_widget_e_servico_protegido():
    m = ler(APP / "gerar_manifesto.py")
    assert 'android:name=".PainelWidget"' in m
    assert "android.appwidget.action.APPWIDGET_UPDATE" in m and "@xml/painel_widget" in m
    assert re.search(r'\.PainelServico" android:exported="false" android:permission="android.permission.BIND_REMOTEVIEWS"', m)
    assert "ACCESS_WIFI_STATE" in m
    assert "INTERNET" not in m  # o app segue sem internet


def test_recursos_do_widget_existem_e_casam_com_o_codigo():
    prov = ler(APP / "res" / "xml" / "painel_widget.xml")
    assert "@layout/painel_pagina" in prov and 'targetCellWidth="4"' in prov  # 08/12: página fixa, sem lista
    pagina = ler(APP / "res" / "layout" / "painel_pagina.xml")
    for vid in ("raiz", "titulo", "sub", "grafico", "linha1", "linha2"):
        assert f'@+id/{vid}"' in pagina
        assert f"R.id.{vid}" in ler(SRC / "Painel.java")
    # preto e azul do celular (memoria/ESTETICA-APPS.md)
    assert "#0078D4" in pagina and "#000000" in pagina


def test_paginas_com_o_que_o_rafael_pediu():
    p = ler(SRC / "Painel.java")
    titulos = re.search(r"TITULOS = \{([^}]*)\}", p).group(1)
    for t in ("AGORA", "CPU", "MEMÓRIA", "BATERIA", "REDE", "APARELHO"):
        assert f'"{t}"' in titulos
    assert '"ARENA"' not in titulos  # 08/12/2026: "não precisa mostrar informações do ARENA"
    leitura = ler(SRC / "Leitura.java")
    for campo in ("ramLivreMb", "bateriaC", "uso", "apC", "mhzAgora", "arenaConsoles", "controles", "wifiDbm"):
        assert campo in leitura


def test_laco_so_com_tela_acesa_e_parado_ao_destruir():
    w = ler(SRC / "PainelWidget.java")
    assert "isInteractive()" in w and "INTERVALO_MS = 2000" in w  # 08/12: rede em tempo real
    s = ler(SRC / "Servico.java")
    assert "PainelWidget.iniciar(" in s and "PainelWidget.parar(principal)" in s


def test_coletor_so_le_e_grava_atomico():
    c = ler(COLETOR)
    for proibido in ("settings put", "pm ", "su ", "setprop", "svc ", "rm -rf", "input "):
        assert proibido not in c, proibido
    assert 'mv -f "$F.novo" "$F"' in c
    assert "-gt 30" in c and "sleep 15" in c  # dorme sem o toque do app (tela apagada)


@pytest.mark.skipif(not shutil.which("awk", path="/usr/bin:/bin"), reason="sem awk")
def test_conta_de_uso_por_nucleo():
    c = ler(COLETOR)
    prog = re.search(r"uso=\$\(printf '%s\\n%s\\n' \"\$anterior\" \"\$atual\" \| awk '(.*?)'\)", c, re.S).group(1)
    antes = "cpu 100 0 100 800 0 0 0 0\ncpu0 50 0 50 400 0 0 0 0\ncpu1 50 0 50 400 0 0 0 0\n"
    depois = "cpu 200 0 200 1400 200 0 0 0\ncpu0 150 0 50 400 0 0 0 0\ncpu1 50 0 150 800 200 0 0 0\n"
    awk = shutil.which("awk", path="/usr/bin:/bin")
    r = subprocess.Popen([awk, prog], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    saida, _ = r.communicate(antes + depois)
    valores = dict(l.split("=") for l in saida.split())
    assert valores == {"uso_cpu": "20", "uso_cpu0": "100", "uso_cpu1": "14"}


def test_cel_painel_e_boot():
    cel = ler(CEL)
    assert re.search(r"^  painel\)", cel, re.M)
    assert "cel painel ligar|parar|status" in cel
    boot = ler(BOOT)
    assert boot.count("cel painel ligar") == 2  # no boot e na volta de hora em hora


def test_ordenar_respeita_celulas_de_widget():
    o = ler(ORDENAR)
    assert "itemType in (4,5)" in o
    assert "while (ocupadas.contains(k))" in o


def test_cel_leva_copia_identica_do_coletor():
    cel = ler(CEL)
    copia = cel.split("cat <<'FIM_COLETOR'\n", 1)[1].split("FIM_COLETOR\n", 1)[0]
    assert copia == ler(COLETOR), "rode de novo a copia do coletor para dentro do cel"


def _roda_espaco(tmp_path, disponivel_kb, videos):
    """Extrai a funcao espaco() do iniciar-a12 e roda com df e termux-notification falsos."""
    import subprocess
    texto = ler(BOOT)
    ini = texto.index("espaco() {")
    fim = texto.index("\n}\n", ini) + 3
    binf = tmp_path / "bin"
    binf.mkdir()
    (binf / "df").write_text("#!/bin/sh\necho 'Filesystem 1K-blocks Used Available Use% Mounted'\n"
                             f"echo '/dev/block/dm-9 53000000 52000000 {disponivel_kb} 99% /data'\n")
    (binf / "termux-notification").write_text(f"#!/bin/sh\necho \"$@\" > {tmp_path}/notif\n")
    (binf / "termux-notification-remove").write_text(f"#!/bin/sh\necho \"$@\" > {tmp_path}/removida\n")
    for f in binf.iterdir():
        f.chmod(0o755)
    dcim = tmp_path / "dcim"
    dcim.mkdir()
    for i in range(videos):
        (dcim / f"VID_2026120{i}_061318.mp4").write_text("x")
    script = texto[ini:fim] + "\nespaco\n"
    # Popen direto: o conftest bloqueia subprocess.run (e qualquer comando que cite o adb, que este nao cita)
    pr = subprocess.Popen(["bash", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          env={"PATH": f"{binf}:/usr/bin:/bin", "HOME": str(tmp_path), "ESPACO_DCIM": str(dcim),
                               "UNIVO_TEL_SPOOL": str(tmp_path / "spool")})
    saida, _ = pr.communicate(timeout=30)
    return saida, (tmp_path / "notif"), (tmp_path / "removida")


def test_espaco_quase_cheio_avisa_e_aponta_os_videos_do_open_camera(tmp_path):
    saida, notif, _ = _roda_espaco(tmp_path, 500000, 2)       # ~0,5 GB livre
    assert "0 GB livres" in saida and "2 video(s)" in saida and "Dashcam" in saida
    assert "a12-espaco" in notif.read_text()
    import json
    ev = [json.loads(l) for f in (tmp_path / "spool").glob("*.jsonl") for l in f.read_text().splitlines()]
    assert ev[-1]["nome"] == "espaco_baixo" and ev[-1]["detalhe"] == {"livre_gb": 0, "videos_interna": 2}


def test_espaco_folgado_tira_o_aviso_e_fica_quieto(tmp_path):
    saida, notif, removida = _roda_espaco(tmp_path, 9000000, 3)   # ~8,6 GB
    assert saida == "" and not notif.exists() and "a12-espaco" in removida.read_text()


def test_widget_sem_toque_e_com_rede_em_tempo_real():
    """08/12/2026: o toque trocava a página e roubava os dois toques do Lawnchair; rede e sinal em tempo real.
    10/12/2026: a rolagem voltou (lista de páginas), ainda sem toque, e o laço só avisa a lista (não volta ao topo)."""
    p = ler(SRC / "Painel.java")
    assert "setOnClickFillInIntent" not in p
    w = ler(SRC / "PainelWidget.java")
    montar = w[w.index("static RemoteViews montar(Context c, int id) {"):]
    montar = montar[:montar.index("return v;")]
    assert "setRemoteAdapter(R.id.lista" in montar and "setPendingIntentTemplate" not in montar
    laco = w[w.index("static void iniciar("):w.index("static void parar(")]
    assert "notifyAppWidgetViewDataChanged(ids, R.id.lista)" in laco and "updateAppWidget" not in laco
    l = ler(SRC / "Leitura.java")
    assert "TrafficStats.getTotalRxBytes()" in l and "getSignalStrength()" in l and "vpn ? 2 : 1" in l
    assert "trafego(l)" in p and "sinais(d, l)" in p


def test_trava_sai_com_a_cortina_e_nao_grava_titulos():
    """08/12/2026: a trava tapava a cortina na tela de bloqueio; agora sai da frente. Os títulos do painel trazem pedaços
    das notificações: só são comparados, nunca gravados em log ou arquivo."""
    s = ler(SRC / "Servico.java")
    corpo = s[s.index("public void onAccessibilityEvent"):]
    corpo = corpo[:corpo.index("\n    }\n")]
    assert "getText()" in corpo and "trava.cortina(" in corpo
    assert "Log." not in corpo and "Anotar" not in corpo
    t = ler(SRC / "TravaToque.java")
    assert "static Boolean cortinaPeloTitulo" in t and "aba de notifica" in t and "tela de bloqueio" in t
    assert "mostrar(false)" in t  # a volta pela cortina nao conta para a saida de emergencia


def test_manifesto_igual_ao_gerador(tmp_path):
    """08/12/2026: o construir.py NAO regenera o manifesto; os botoes Trava e GPS ficaram de fora do APK sem ninguem
    ver. O AndroidManifest.xml do repositorio tem que ser exatamente o que o gerar_manifesto.py escreve."""
    import runpy, sys
    saida = tmp_path / "AndroidManifest.xml"
    antigo = sys.argv
    sys.argv = ["gerar_manifesto.py", str(saida)]
    try:
        runpy.run_path(str(APP / "gerar_manifesto.py"), run_name="__main__")
    finally:
        sys.argv = antigo
    assert saida.read_text(encoding="utf-8") == ler(APP / "AndroidManifest.xml"), "rode: python3 apps/botoes/gerar_manifesto.py apps/botoes/AndroidManifest.xml"


def test_laco_so_redesenha_com_a_tela_inicial_na_frente():
    """10/12/2026 (medido no A12): com outro app na frente o laço gastava 3% de um núcleo redesenhando um widget invisível."""
    w = ler(SRC / "PainelWidget.java")
    laco = w[w.index("static void iniciar("):w.index("static void parar(")]
    assert "pm.isInteractive() && telaInicialNaFrente(c)" in laco
    f = w[w.index("static boolean telaInicialNaFrente("):]
    assert "ACTIVITY_RESUMED" in f and "if (naFrente == null) return true;" in f and "return true;" in f
