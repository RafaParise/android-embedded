#!/usr/bin/env python3
"""Porta única do Redmi 9i Sport da esposa do Rafael (09/12/2026).

Pedido do Rafael: "prepare minhas IAs para literalmente poderem fazer isso". Este script acha o Redmi sozinho no adb
(pelo modelo M2006C3LII, nunca pelo serial digitado) e chama os scripts certos com o ANDROID_SERIAL dele, para o Claude,
o univo-windows (Hermes, pelo `projetos.py rodar android-casa redmi-*`) e o Rafael usarem o mesmo caminho.

  python3 scripts/redmi.py status                       só lê: saúde, ajustes que voltam sozinhos, botões, estacionar
  python3 scripts/redmi.py reaplicar [--aplicar]        refaz os ajustes que o MIUI desfaz (simulação sem --aplicar)
  python3 scripts/redmi.py estacionar [--aplicar|--desfazer|--estado]   estacionar apps (perfil redmi9i)
  python3 scripts/redmi.py bateria-miui [--aplicar]     a escolha do MIUI que DURA (protegidos sem restrição, sem fundo restritos)
  python3 scripts/redmi.py botoes [--desfazer]          instala (ou tira) Volume +, Volume − e Energia no painel
  python3 scripts/redmi.py backup-leve                  lista de apps, ajustes e APKs de fora da Play (~200 MB)
  python3 scripts/redmi.py modo-dev-desligar --sim      ÚLTIMO passo: desliga o modo de desenvolvedor e o adb

Regras (RECEITAS-ANDROID.md, "Redmi 9i Sport: segunda manutenção completa"): nunca tirar app da Play nem APK que a pessoa
instalou; nunca remover finddevice, thememanager, xiaomi.account, powerkeeper, guardprovider, cloudservice, micloud*;
backup das partições só pelo modo BROM (`scripts/backup-redmi.py particoes`, passo físico do Rafael).
"""
import os
import pathlib
import subprocess
import sys

MODELO = "M2006C3LII"
RAIZ = pathlib.Path(__file__).resolve().parent.parent
PY = sys.executable or "python3"

# Ajuste -> (espaço, chave, valor bom). Voltam sozinhos com atualização do MIUI ou reinício (auditoria de 09/12).
AJUSTES = [
    ("global", "stay_on_while_plugged_in", "0"),       # 7 = tela nunca apaga no carregador (a causa da tela acesa e quente)
    ("global", "wifi_scan_always_enabled", "0"),
    ("global", "mobile_data_always_on", "0"),
    ("global", "com.android.thememanager.preferences.using_theme_show_ad", "false"),
    # send_action_app_error saiu da lista (09/12): o MIUI o volta a 1 em todo boot; só pergunta antes de enviar.
    ("global", "window_animation_scale", "0.5"),        # receita de 19/11; em 0 algumas rodinhas de "carregando" param,
    ("global", "transition_animation_scale", "0.5"),    # e sem o modo de desenvolvedor a pessoa não teria como mudar
    ("global", "animator_duration_scale", "0.5"),
    ("global", "ble_scan_always_enabled", "0"),
    ("global", "private_dns_specifier", "dns.adguard-dns.com"),
    ("system", "screen_brightness_mode", "1"),          # brilho automático (o manual estava no máximo)
]
BOTOES = ["custom(br.kit.volume/.TileVolumeMais)", "custom(br.kit.volume/.TileVolumeMenos)",
          "custom(br.kit.energia/.TileEnergia)"]


def achar_serial(saida_devices):
    """Serial do Redmi na saída de `adb devices -l` (o do cabo primeiro). None se não estiver ligado."""
    achados = []
    for linha in saida_devices.splitlines():
        partes = linha.split()
        if len(partes) >= 2 and partes[1] == "device" and ("model:" + MODELO) in linha:
            achados.append((0 if "usb:" in linha else 1, partes[0]))
    return sorted(achados)[0][1] if achados else None


def serial():
    r = subprocess.run(["adb", "devices", "-l"], capture_output=True, text=True, timeout=20)
    s = achar_serial(r.stdout)
    if not s:
        raise SystemExit("Redmi 9i (%s) não está no adb: ligue o cabo e confira a depuração USB." % MODELO)
    return s


def sh(s, comando):
    r = subprocess.run(["adb", "-s", s, "shell", comando], capture_output=True, text=True, timeout=60)
    return (r.stdout or "").strip()


def chamar(s, args):
    env = dict(os.environ, ANDROID_SERIAL=s)
    return subprocess.run([PY] + args, cwd=str(RAIZ), env=env).returncode


def status(s):
    print("Redmi 9i Sport no adb: %s" % s)
    bat = sh(s, "dumpsys battery")
    nivel = [l.split(":")[1].strip() for l in bat.splitlines() if l.strip().startswith("level:")]
    temp = [l.split(":")[1].strip() for l in bat.splitlines() if l.strip().startswith("temperature:")]
    print("bateria: %s%%, %.1f C" % (nivel[0] if nivel else "?", int(temp[0]) / 10 if temp else 0))
    df = sh(s, "df /data | tail -1").split()
    print("armazenamento /data: %s usado" % (df[4] if len(df) > 4 else "?"))
    ruins = 0
    for espaco, chave, bom in AJUSTES:
        atual = sh(s, "settings get %s %s" % (espaco, chave))
        ok = atual == bom
        ruins += 0 if ok else 1
        print("%s %s/%s = %s (bom: %s)" % ("OK  " if ok else "VOLTOU", espaco, chave, atual, bom))
    print("tela no carregador: %s" % sh(s, "dumpsys power | grep -m1 mStayOn"))
    tiles = sh(s, "settings get secure sysui_qs_tiles")
    print("botões no painel: %d de %d" % (sum(1 for b in BOTOES if b in tiles), len(BOTOES)))
    print("modo de desenvolvedor: %s" % sh(s, "settings get global development_settings_enabled"))
    if ruins:
        print("-> %d ajuste(s) voltaram: `python3 scripts/redmi.py reaplicar --aplicar`" % ruins)
    return 0


def reaplicar(s, aplicar):
    for espaco, chave, bom in AJUSTES:
        atual = sh(s, "settings get %s %s" % (espaco, chave))
        if atual == bom:
            continue
        print("%s %s/%s: %s -> %s" % ("aplicando" if aplicar else "faria", espaco, chave, atual, bom))
        if aplicar:
            sh(s, "settings put %s %s %s" % (espaco, chave, bom))
    if aplicar:
        sh(s, "device_config put activity_manager use_compaction true")
    print("pronto" if aplicar else "simulação: rode com --aplicar (desfazer: diagnostico/redmi9i-20261209/DESFAZER-*.sh)")
    return 0


# Economia de bateria do MIUI por app (09/12/2026). O powerkeeper do MIUI DESFAZ no boot a isenção do Doze e o appops
# RUN_ANY_IN_BACKGROUND (provado: 3 reinícios), e a configuração dele não abre para o shell (HIDDEN_MODE_PROVIDER).
# O que dura é a escolha na própria tela do MIUI, então o script toca nela como uma pessoa, um app por vez.
OPCAO = {"protegidos": "Nenhuma restrição", "sem_fundo": "Restringir atividade em segundo plano"}
TELA_BATERIA = "com.miui.powerkeeper/.ui.HiddenAppsConfigActivity"


def ler_tela(s):
    """Nós da tela atual (texto, marcado, centro). Só os textos das opções do MIUI interessam aqui."""
    import re
    import xml.etree.ElementTree as ET
    sh(s, "uiautomator dump /sdcard/u.xml >/dev/null 2>&1")
    xml = sh(s, "cat /sdcard/u.xml")
    sh(s, "rm -f /sdcard/u.xml")  # não deixar vestígio na memória da pessoa
    nos = []
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return nos
    for n in raiz.iter("node"):
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", n.get("bounds", ""))
        if m:
            x1, y1, x2, y2 = map(int, m.groups())
            nos.append({"texto": n.get("text", ""), "marcado": n.get("checked") == "true",
                        "centro": ((x1 + x2) // 2, (y1 + y2) // 2)})
    return nos


def opcao_marcada(nos):
    """Qual opção de segundo plano está marcada (o título marcado vem junto com o RadioButton do item)."""
    titulos = ["Nenhuma restrição", "Economia de bateria (recomendado)", "Restringir apps em segundo plano",
               "Restringir atividade em segundo plano"]
    for n in nos:
        if n["texto"] in titulos and n["marcado"]:
            return n["texto"]
    return None


def fechar_bateria(s):
    """Fecha a tela de bateria do MIUI. Ela é uma janela única: aberta para outro app, o MIUI ignora o app novo."""
    for _ in range(3):
        if "HiddenAppsConfigActivity" not in sh(s, "dumpsys activity activities | grep -m1 HiddenAppsConfigActivity"):
            return
        sh(s, "input keyevent KEYCODE_BACK")


def abrir_bateria(s, pkg):
    """Abre a tela do app (o título mostra o rótulo passado: usamos o pacote para provar que é a tela certa)."""
    fechar_bateria(s)
    sh(s, "am start -W -n %s --es package_name %s --es package_label %s" % (TELA_BATERIA, pkg, pkg))
    nos = ler_tela(s)
    return nos if any(n["texto"] == pkg for n in nos) else None

def bateria_miui(s, aplicar):
    import importlib.util
    spec = importlib.util.spec_from_file_location("estacionar", str(RAIZ / "scripts" / "estacionar-apps.py"))
    est = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(est)
    perfil = est.PERFIS["redmi9i"]
    if sh(s, "dumpsys window | grep -o 'isKeyguardShowing=[a-z]*'") != "isKeyguardShowing=false":
        raise SystemExit("Desbloqueie o Redmi: a escolha é feita na tela do MIUI.")
    instalados = set(l.replace("package:", "") for l in sh(s, "pm list packages").splitlines())
    erros = 0
    for grupo, alvo in OPCAO.items():
        for pkg in perfil[grupo]:
            if pkg not in instalados:
                continue
            nos = abrir_bateria(s, pkg)
            if nos is None:
                print("TELA ERRADA %s (título não confere)" % pkg)
                erros += 1
                continue
            atual = opcao_marcada(nos)
            if atual == alvo:
                print("OK      %-10s %-48s %s" % (grupo, pkg, alvo))
                continue
            if not aplicar:
                print("faria   %-10s %-48s %s -> %s" % (grupo, pkg, atual, alvo))
                continue
            item = [n for n in nos if n["texto"] == alvo]
            if not item:
                print("SEM OPÇÃO %s %s" % (pkg, alvo))
                erros += 1
                continue
            sh(s, "input tap %d %d" % item[0]["centro"])
            # O MIUI pode pedir confirmação ("OK"/"Restringir") ao restringir.
            botao = [n for n in ler_tela(s) if n["texto"] in ("OK", "Ok", "Restringir", "Confirmar")]
            if botao:
                sh(s, "input tap %d %d" % botao[0]["centro"])
            # A tela aberta não atualiza o "marcado": fechar e reabrir é a prova de que gravou.
            nos = abrir_bateria(s, pkg)
            depois = opcao_marcada(nos) if nos is not None else None
            ok = depois == alvo
            erros += 0 if ok else 1
            print("%s %-10s %-48s %s" % ("feito  " if ok else "FALHOU ", grupo, pkg, depois))
    fechar_bateria(s)
    sh(s, "input keyevent KEYCODE_HOME")
    if not aplicar:
        print("simulação: rode com --aplicar (desfazer: a mesma tela, opção 'Economia de bateria (recomendado)')")
    return 1 if erros else 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "ajuda"):
        print(__doc__)
        return 0
    cmd, resto = argv[0], argv[1:]
    s = serial()
    if cmd == "status":
        return status(s)
    if cmd == "reaplicar":
        return reaplicar(s, "--aplicar" in resto)
    if cmd == "bateria-miui":
        return bateria_miui(s, "--aplicar" in resto)
    if cmd == "estacionar":
        return chamar(s, ["scripts/estacionar-apps.py", "--perfil", "redmi9i"] + resto)
    if cmd == "botoes":
        flag = "--desfazer" if "--desfazer" in resto else "--instalar"
        print("No MIUI o celular pede um toque em Instalar na tela (a primeira vez de cada app).")
        return chamar(s, ["apps/volume/construir.py", flag]) or chamar(s, ["apps/energia/construir.py", flag])
    if cmd == "backup-leve":
        return chamar(s, ["scripts/backup-redmi.py", "leve"] + resto)
    if cmd == "modo-dev-desligar":
        if "--sim" not in resto:
            raise SystemExit("Isto corta o adb (o PC deixa de alcançar o Redmi até alguém religar na tela). "
                             "Só com --sim, e só depois de tudo instalado e conferido.")
        sh(s, "settings put global development_settings_enabled 0")
        sh(s, "settings put global adb_wifi_enabled 0")
        print("modo de desenvolvedor desligado; agora o adb cai (pode aparecer 'device offline').")
        subprocess.run(["adb", "-s", s, "shell", "settings put global adb_enabled 0"], timeout=20)
        return 0
    raise SystemExit("comando desconhecido: %s (veja `python3 scripts/redmi.py ajuda`)" % cmd)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
