#!/usr/bin/env python3
"""botoes-e-ajustes.py - devolve ao A12 o que o apagamento de 02/12/2026 levou: teclas de volume (servico do app Botoes), botoes do
painel de cima organizados por paginas e os ajustes de uso do Rafael (fonte: ~/Backups/A12-copia/estado.json).

  python3 scripts/root/botoes-e-ajustes.py             SIMULACAO (mostra o que mudaria)
  python3 scripts/root/botoes-e-ajustes.py --aplicar   aplica e confere; guarda o antes em diagnostico/botoes-antes.json
  python3 scripts/root/botoes-e-ajustes.py --desfazer  volta os valores guardados
Os botoes "de desenvolvedor" (animacoes, toques, ponteiro, GPU...) sao do app br.kit.botoes, que muda cada chave com
WRITE_SECURE_SETTINGS: o menu fica escondido (development_settings_enabled=0, exigencia do gov.br) e ISTO E CONFERIDO no fim.
"""
import json
import pathlib
import re
import subprocess
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
ANTES = RAIZ / "diagnostico" / "botoes-antes.json"
B = "br.kit.botoes/."
KDE = "org.kde.kdeconnect_tp/org.kde.kdeconnect."
PAGINAS = {
    "dia a dia": ["Wifi", "MobileData", "Hotspot", "Bluetooth", "Location", "RotationLock", "SoundMode", B + "TileBrilhoMinimo", B + "TileLanterna",
                  B + "TileCaptura", B + "TileVolumeMenos", B + "TileVolumeMais", B + "TileBloquear", "AirplaneMode"],
    "PC": [B + "TileUnivo", B + "TileMonitorPc", B + "TileTecladoPc", B + "TileTecladoMousePc", B + "TileWebcam", B + "TileObsGravar", B + "TileObsTela",
           B + "TileCabo", B + "TileServidor", B + "TileSsh", B + "TileSuspenderPc", "com.tailscale.ipn/.QuickToggleService",
           KDE + "plugins.clipboard.ClipboardTileService", "org.localsend.localsend_app/.QuickTileService"],
    "ferramentas": [B + "TileGravar", B + "TilePisca", "de.markusfisch.android.binaryeye/.service.ScanTileService",
                    "info.dvkr.screenstream/.tile.TileActionService", "com.kgurgul.cpuinfo/.features.cputile.CpuTileService", "Dnd", "BlueLightFilter",
                    "UiModeNight", "com.akylas.enforcedoze/.ForceDozeTileService", "com.akylas.enforcedoze/.AirplaneTileService",
                    "com.sec.unifiedwfc/.ux.quicksettings.WFCQSTileService"],
    "desenvolvedor": [B + x for x in ("TileAnimacoes", "TileAcordado", "TileNaoManter", "TileDadosSempre", "TileToques", "TilePonteiro", "TileLimites",
                                      "TileGpu", "TileOverdraw")],
}
ACESSIBILIDADE = [KDE + "KdeConnectAccessibilityService", "br.kit.botoes/br.kit.botoes.Servico"]
OUVINTES = ["com.termux.api/com.termux.api.apis.NotificationListAPI$NotificationService", KDE + "plugins.notifications.NotificationReceiver"]
AJUSTES = [  # (espaco, chave, valor que o Rafael usava)
    ("global", "function_key_config_doublepress_type", "2"),  # mobile_data_always_on fica 0 (regra do projeto; botao TileDadosSempre liga)
    ("system", "double_tab_to_wake_up", "1"), ("system", "double_tap_to_sleep", "1"), ("system", "simple_status_bar", "0"),
    ("system", "display_battery_percentage", "1"), ("system", "motion_pick_up", "0"), ("system", "dtmf_tone", "0"),
    ("system", "sip_key_feedback_sound", "0"), ("system", "send_security_reports", "0"),
]


def sh(cmd):
    r = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def existe(comp, servicos):
    """O componente do botao esta instalado? (nome curto .X ou completo)"""
    pac, cls = comp.split("/")
    return f"{pac}/{cls}" in servicos or f"{pac}/{cls.replace(pac, '', 1)}" in servicos or f"{pac}/{pac + cls if cls.startswith('.') else cls}" in servicos


def lista_de_botoes(servicos):
    nomes, fora = [], []
    for pagina in PAGINAS.values():
        for t in pagina:
            if "/" not in t:
                nomes.append(t)
            elif existe(t, servicos):
                nomes.append(f"custom({t})")
            else:
                fora.append(t)
    return nomes, fora


def somar(atual, novos):
    itens = [x for x in ("" if atual in ("null", "None") else atual or "").split(":") if x]
    return ":".join(itens + [n for n in novos if n not in itens])


def le(ns, k):
    return sh(f"settings get {ns} {k}")


def poe(ns, k, v):
    sh(f"settings delete {ns} {k}" if v == "null" else f"settings put {ns} {k} '{v}'")


def plano():
    servicos = set(re.findall(r"[\w.]+/[\w.$]+", sh("cmd package query-services --brief -a android.service.quicksettings.action.QS_TILE")))
    botoes, fora = lista_de_botoes(servicos)
    alvo = [("secure", "sysui_qs_tiles", ",".join(botoes)),
            ("secure", "enabled_accessibility_services", somar(le("secure", "enabled_accessibility_services"), ACESSIBILIDADE)),
            ("secure", "accessibility_enabled", "1"), *AJUSTES]
    return [(ns, k, le(ns, k), v) for ns, k, v in alvo], fora


def main(a):
    if a == ["--desfazer"]:
        if not ANTES.exists():
            print("nada guardado")
            return 1
        for ns, k, v in json.loads(ANTES.read_text()):
            poe(ns, k, v)
        print("valores de antes devolvidos")
        return 0
    mudar, fora = plano()
    for ns, k, v, n in mudar:
        if v != n:
            print(f"  {ns} {k}: {v[:60]} -> {n[:90]}")
    for f in fora:
        print("  botao sem app instalado (fica fora):", f)
    if a != ["--aplicar"]:
        print("SIMULACAO. Para valer: --aplicar")
        return 0
    if not ANTES.exists():
        ANTES.write_text(json.dumps([(ns, k, v) for ns, k, v, _ in mudar], indent=1))
    for ns, k, v, n in mudar:
        if v != n:
            poe(ns, k, n)
    for o in OUVINTES:  # no Android 12 a lista vale pelo servico de notificacoes, nao pela chave de settings
        sh(f"cmd notification allow_listener '{o}'")
    time.sleep(4)
    ligados = sh("dumpsys notification | grep -A1 'Allowed notification listeners'")
    for o in OUVINTES:
        if o not in ligados:
            print("leitura de notificacoes NAO ligada:", o)
    ruins = [k for ns, k, _, n in mudar if le(ns, k) != n]
    print("conferido: " + ("tudo como pedido" if not ruins else "NAO pegou: " + ", ".join(ruins)))
    print("menu do desenvolvedor (tem de ser 0):", le("global", "development_settings_enabled"))
    return 1 if ruins else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
