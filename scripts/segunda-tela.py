#!/usr/bin/env python3
"""Segunda tela entre o PC e o A12 (pedido do Rafael, 05/11/2026), com cabo, Wi-Fi ou dados moveis.

  python scripts/segunda-tela.py celular [--leve]             o PC mostra e comanda a tela do celular (scrcpy). AUTOMATICO: janela
                                                              levada para a TV sem fio (ou Alt+F em qualquer monitor) = tela cheia
                                                              SEM faixas: o celular passa a desenhar NA PROPORCAO DA TV (wm size
                                                              720x1280 para 16:9) e, enquanto isso, mostra faixas pretas em si; em
                                                              janela no monitor do PC, e ao fechar a janela, volta ao normal.
                                                              (12/11/2026: o A12 ficou em 720x960 sem voltar; agora o voltar e'
                                                              CONFERIDO pelo tamanho real, e toda abertura desfaz o que sobrou.)
  python scripts/segunda-tela.py celular --so-espelho         nunca mexe na tela do celular (na TV ficam faixas dos lados)
  python scripts/segunda-tela.py celular --preencher          ja abre em tela cheia na TV (ou no monitor principal), preenchida
  python scripts/segunda-tela.py normal                       confere a tela do celular e desfaz um tamanho forcado que sobrou
  python scripts/segunda-tela.py extra [--app PACOTE] [--leve] o celular ganha uma TELA EXTRA, que aparece numa janela
                                                              do PC (scrcpy --new-display; padrao: Notas; o Fennec fica PRETO na tela virtual, conferido 05/11)
  python scripts/segunda-tela.py pc                           o celular vira MONITOR EXTRA do Windows (Sunshine no PC +
                                                              Moonlight no celular; instalar uma vez: segunda-tela-instalar.cmd)
                                                              Ajusta sozinho o teto de video pela conexao (usb/wifi/dados/lento);
                                                              --usb liga a ancoragem USB do celular (rede pelo cabo)
  python scripts/segunda-tela.py tela-claude [ligar|desligar|trazer|foto ARQ|toque X Y] [--app PACOTE]
                                                              TELA INVISIVEL no celular para o Claude usar o app (padrao:
                                                              Ordoc) enquanto o celular e' tela e alto-falante do PC
                                                              (Moonlight): foto e toque so nela; a tela do PC no celular
                                                              nunca entra nas fotos. trazer = reabre o app nela
  python scripts/segunda-tela.py pc-caminho [cabo|wifi]       cabo = Sunshine NAO atende pelo Wi-Fi do PC (o Moonlight entra
                                                              pela Tailscale, que vai pelo cabo: 2 ms contra 17 ms, 27/11/2026)
  python scripts/segunda-tela.py tv                           poe a TV sem fio do Windows no melhor modo 16:9 dela (a Miracast
                                                              entra em 1024x768, 4:3, e a TV fica com barras pretas; o espelho
                                                              e o status tambem fazem isso sozinhos)
  python scripts/segunda-tela.py vigia-tv [instalar|remover|estado]  o VIGIA: a cada 4 s, TV sem fio em modo DUPLICAR vira
                                                              ESTENDER e TV fora de 16:9 vai ao melhor 16:9 dela (tarefa do
                                                              Windows no logon; `instalar` ja liga agora)
  python scripts/segunda-tela.py status                       mostra o que esta pronto
  LINUX (08/12/2026, "um so" para segunda tela e controle do celular): `pc` = o celular vira MONITOR EXTRA pelo aFreeRDP
  (parise-linux/scripts/tela-extra.sh: monitor virtual NOVO do KDE na porta 3390; `pc --som` manda o som junto); `pc --sunshine`
  = Sunshine + Moonlight (com.limelight no A12): ESPELHA a tela, mais fluido, bom para jogo; `pc-parar` fecha os dois; `tv [ligar|desligar|alternar|status]` = TV sem fio do
  Linux (tv-sem-fio.py, Miracast); `status` mostra tudo junto.
  (sem argumento: menu)

Conexao: cabo, se estiver ligado; senao a Tailscale pela porta 5555 do adb (adb-remoto.py), que vale no Wi-Fi e nos dados
moveis. TROCA SOZINHA no meio (12/11/2026): tirou o cabo = segue sem fio; ligou o cabo = passa a ele (adb-remoto.Espelho). --leve = 2 Mbit/s, 1024 px e 30 quadros (para dados moveis: cerca de 15 MB por minuto [Palpite: conta pelo limite]).
Nunca usa --turn-screen-off (tela preta sem saida ao tirar o cabo: regra do CLAUDE.md).
"""
import ctypes
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time

AQUI = pathlib.Path(__file__).resolve().parent
MARCA = AQUI.parent / "diagnostico" / "segunda-tela-preencher.marca"  # existe = a tela do celular esta em tamanho trocado
ADB_ESPERA = 20  # segundos: o adb pela Tailscale pode travar; a vigia nunca pode ficar presa num `wm size`
APP_PADRAO = "org.fossify.notes"
# Apps que desenham na tela virtual (conferido 05/11: as Notas sim; o Fennec/GeckoView fica com a janela preta).
APPS_EXTRA = [("Notas", "org.fossify.notes"), ("Arquivos", "org.fossify.filemanager"), ("Galeria", "org.fossify.gallery"),
              ("Termux", "com.termux"), ("VLC", "org.videolan.vlc"), ("Agenda", "org.fossify.calendar")]


def escolhe_app():
    for i, (nome, _) in enumerate(APPS_EXTRA, 1):
        print(" %d  %s" % (i, nome))
    try:
        op = input("Qual app abrir na tela extra? [1] ").strip() or "1"
    except EOFError:
        op = "1"
    return APPS_EXTRA[int(op) - 1][1] if op.isdigit() and 1 <= int(op) <= len(APPS_EXTRA) else APP_PADRAO
PC_IP = "100.64.0.1"
def _roda_escondido(*a, **k):
    """subprocess.run sem abrir janela: a tarefa Vigia-TV-Sem-Fio roda no pythonw (sem console) e cada adb abria
    uma janela do Terminal por cima de tudo (14/11/2026)."""
    if os.name == "nt":
        k.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    return subprocess.run(*a, **k)


_executa = _roda_escondido  # os testes trocam por um falso
_inicia = subprocess.Popen


def remoto():
    spec = importlib.util.spec_from_file_location("adb_remoto", AQUI / "adb-remoto.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m._executa = _executa
    # 29/11/2026: o adb-remoto agora so entra no modo teste pela marca _SO_TESTE (antes, trocar o _executa ja ligava o
    # modo teste e o garantir daqui nunca testava DMZ/rede local/gateway). Com o _executa de verdade (sem janela), segue
    # normal; com o falso dos testes deste script, liga a marca para nada tocar rede nem arquivo de verdade.
    m._SO_TESTE = _executa is not _roda_escondido
    return m


def scrcpy():
    s = shutil.which("scrcpy")
    if s:
        return s
    base = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    achados = sorted(base.glob("Genymobile.scrcpy_*/scrcpy-win64-*/scrcpy.exe"))
    return str(achados[-1]) if achados else None


def conecta():
    """(serial, solta_no_fim) ou (None, False)."""
    r = remoto()
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        codigo = r.garantir()
    modo = buf.getvalue().strip().splitlines()[0] if buf.getvalue().strip() else ""
    if codigo != 0:
        print(buf.getvalue().strip())
        return None, False
    if modo == "cabo":
        cabo = [s for s, e in r.aparelhos().items() if e == "device" and ":" not in s]
        return (cabo[0] if cabo else None), False
    return "%s:%d" % (r.ip_celular(), r.PORTA), modo.endswith("-nova")


def tamanho_monitor():
    try:
        u = ctypes.windll.user32
        u.SetProcessDPIAware()
        return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    except (AttributeError, OSError):
        return 1440, 900


_WIN = {}


def _win():
    """(user32, wintypes, INFO, DISP) no Windows; None fora dele (os testes rodam no Linux)."""
    if not _WIN:
        try:
            from ctypes import wintypes as wt
            u = ctypes.windll.user32
            u.SetProcessDPIAware()
        except (AttributeError, OSError, ImportError, ValueError):
            return None

        class INFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD),
                        ("szDevice", wt.WCHAR * 32)]

        class DISP(ctypes.Structure):
            _fields_ = [("cb", wt.DWORD), ("DeviceName", wt.WCHAR * 32), ("DeviceString", wt.WCHAR * 128),
                        ("StateFlags", wt.DWORD), ("DeviceID", wt.WCHAR * 128), ("DeviceKey", wt.WCHAR * 128)]

        u.FindWindowW.restype = wt.HWND
        u.MonitorFromWindow.restype = wt.HMONITOR
        u.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
        u.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.c_void_p]
        u.GetWindowRect.argtypes = [wt.HWND, ctypes.c_void_p]
        u.IsIconic.argtypes = [wt.HWND]
        u.SetForegroundWindow.argtypes = [wt.HWND]
        u.GetForegroundWindow.restype = wt.HWND
        _WIN.update(u=u, wt=wt, INFO=INFO, DISP=DISP)
    return _WIN["u"], _WIN["wt"], _WIN["INFO"], _WIN["DISP"]


def monitores():
    """Telas do Windows: [{nome, x, y, w, h, principal, tv, virtual}]. TV = monitor DEFAULT_MONITOR (a do Miracast);
    virtual = MTT1337 (o monitor do celular no Moonlight). Fora do Windows: []."""
    w = _win()
    if not w:
        return []
    u, wt, INFO, DISP = w
    lista = []

    def cada(hmon, _hdc, _ret, _p):
        i = INFO()
        i.cbSize = ctypes.sizeof(i)
        if u.GetMonitorInfoW(hmon, ctypes.byref(i)):
            ids = ""
            d = DISP()
            d.cb = ctypes.sizeof(d)
            j = 0
            while u.EnumDisplayDevicesW(i.szDevice, j, ctypes.byref(d), 0):
                ids += d.DeviceID.upper() + " "
                j += 1
            r = i.rcMonitor
            lista.append({"nome": i.szDevice, "x": r.left, "y": r.top, "w": r.right - r.left, "h": r.bottom - r.top,
                          "principal": bool(i.dwFlags & 1), "tv": "DEFAULT_MONITOR" in ids, "virtual": "MTT1337" in ids,
                          "monitores": j})   # 2 = modo DUPLICAR (o monitor do PC e a TV no mesmo DISPLAY)
        return True

    proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)(cada)
    u.EnumDisplayMonitors(None, None, proc, 0)
    return lista


class _DEVMODE(ctypes.Structure):
    _fields_ = [("dmDeviceName", ctypes.c_wchar * 32), ("dmSpecVersion", ctypes.c_ushort), ("dmDriverVersion", ctypes.c_ushort),
                ("dmSize", ctypes.c_ushort), ("dmDriverExtra", ctypes.c_ushort), ("dmFields", ctypes.c_uint),
                ("dmPositionX", ctypes.c_long), ("dmPositionY", ctypes.c_long), ("dmDisplayOrientation", ctypes.c_uint),
                ("dmDisplayFixedOutput", ctypes.c_uint), ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
                ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
                ("dmFormName", ctypes.c_wchar * 32), ("dmLogPixels", ctypes.c_ushort), ("dmBitsPerPel", ctypes.c_uint),
                ("dmPelsWidth", ctypes.c_uint), ("dmPelsHeight", ctypes.c_uint), ("dmDisplayFlags", ctypes.c_uint),
                ("dmDisplayFrequency", ctypes.c_uint), ("dmICMMethod", ctypes.c_uint), ("dmICMIntent", ctypes.c_uint),
                ("dmMediaType", ctypes.c_uint), ("dmDitherType", ctypes.c_uint), ("dmReserved1", ctypes.c_uint),
                ("dmReserved2", ctypes.c_uint), ("dmPanningWidth", ctypes.c_uint), ("dmPanningHeight", ctypes.c_uint)]


def modos_da_tela(nome):
    """[(largura, altura, Hz)] que a tela aceita, e o modo atual, pelo EnumDisplaySettingsW. ([], None) fora do Windows."""
    if os.name != "nt":
        return [], None
    u = ctypes.windll.user32
    d = _DEVMODE()
    d.dmSize = ctypes.sizeof(d)
    atual = None
    if u.EnumDisplaySettingsW(nome, -1, ctypes.byref(d)):
        atual = (d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayFrequency)
    modos, i = set(), 0
    while u.EnumDisplaySettingsW(nome, i, ctypes.byref(d)):
        modos.add((d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayFrequency))
        i += 1
    return sorted(modos, reverse=True), atual


def e_16x9(w, h):
    return bool(w and h) and abs(w / h - 16 / 9) < 0.02


def melhor_modo_16x9(modos):
    """O maior modo 16:9 com 50 Hz ou mais (a TV de verdade: 1920x1080@60); None se a tela nao tem nenhum."""
    bons = [(w, h, hz) for w, h, hz in modos if e_16x9(w, h) and hz >= 50]
    return max(bons, key=lambda m: (m[0] * m[1], m[2])) if bons else None


_CAPTURA_REFEITA = set()
MOONLIGHT_APP = "Desktop (estende"   # o app do Sunshine que liga o monitor do celular


def _toque_por_texto(serial, trecho, atributo="text"):
    """Toca no primeiro elemento do Moonlight cujo texto (ou resource-id) contem o trecho (so rotulos do Moonlight)."""
    _executa(["adb", "-s", serial, "shell", "uiautomator dump /sdcard/st.xml"], capture_output=True, text=True, timeout=ADB_ESPERA)
    r = _executa(["adb", "-s", serial, "shell", "cat /sdcard/st.xml"], capture_output=True, text=True, timeout=ADB_ESPERA)
    for n in re.findall(r"<node [^>]*>", r.stdout or ""):
        t = re.search(atributo + r'="([^"]*)"', n)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
        if t and b and trecho in t.group(1):
            x1, y1, x2, y2 = map(int, b.groups())
            _executa(["adb", "-s", serial, "shell", "input -d 0 tap %d %d" % ((x1 + x2) // 2, (y1 + y2) // 2)],
                     capture_output=True, text=True, timeout=ADB_ESPERA)
            return True
    return False


def reiniciar_sessao_moonlight():
    """Reinicia o Sunshine (o usuario pode: ACE do servico ajustada em 27/11) e reabre o app do monitor no Moonlight."""
    _executa(["sc", "stop", "SunshineService"], capture_output=True, text=True)
    time.sleep(4)
    _executa(["sc", "start", "SunshineService"], capture_output=True, text=True)
    time.sleep(6)
    serial = next((s for s, e in remoto().aparelhos().items() if e == "device"), None)
    if not serial:
        return False
    _executa(["adb", "-s", serial, "shell", "am start -n com.limelight/.PcView"], capture_output=True, text=True, timeout=ADB_ESPERA)
    time.sleep(3)
    _toque_por_texto(serial, "RafaParise")   # o PC na lista do Moonlight
    for _ in range(5):
        time.sleep(2)
        # os apps do Moonlight sao so imagem (sem texto): o 1o e' o "Desktop (estende para o celular)"
        if _toque_por_texto(serial, "com.limelight:id/grid_image", "resource-id"):
            return True
    return False


def sessao_do_sunshine():
    """Marca da sessao aberta (posicao do ultimo CLIENT CONNECTED no registro)."""
    try:
        return SUNSHINE_CONF.with_name("sunshine.log").read_text(encoding="utf-8", errors="replace").rfind("CLIENT CONNECTED")
    except OSError:
        return -1


def tela_capturada_pelo_sunshine():
    """(largura, altura) que o Sunshine esta capturando na sessao aberta (ultima "Desktop resolution" depois do ultimo
    CLIENT CONNECTED), ou None sem sessao. So le o registro dele."""
    try:
        txt = SUNSHINE_CONF.with_name("sunshine.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    inicio = txt.rfind("CLIENT CONNECTED")
    if inicio < 0 or txt.rfind("CLIENT DISCONNECTED") > inicio:
        return None
    achados = re.findall(r"(?:Desktop resolution \[|Capture size\s*:\s*)(\d+)x(\d+)", txt[inicio:])
    return (int(achados[-1][0]), int(achados[-1][1])) if achados else None


def mudar_resolucao(nome, w, h, hz, refazer=False):
    """Troca a resolucao da tela, gravando no registro (o Windows lembra para esta TV). True se trocou.
    refazer=True aplica o modo mesmo igual (CDS_RESET): o Sunshine percebe a troca e reabre a captura."""
    if os.name != "nt":
        return False
    u = ctypes.windll.user32
    d = _DEVMODE()
    d.dmSize = ctypes.sizeof(d)
    if not u.EnumDisplaySettingsW(nome, -1, ctypes.byref(d)):
        return False
    d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayFrequency = w, h, hz
    d.dmFields = 0x80000 | 0x100000 | 0x400000       # DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYFREQUENCY
    flags = 1 | (0x40000000 if refazer else 0)       # CDS_UPDATEREGISTRY (| CDS_RESET)
    return u.ChangeDisplaySettingsExW(nome, ctypes.byref(d), None, flags, None) == 0   # 0 = DISP_CHANGE_SUCCESSFUL


def ajustar_tvs(lista=None):
    """A TV sem fio (Miracast) entra em 1024x768 (4:3) e fica com barras pretas numa TV 16:9 (achado de 12/11/2026).
    Para cada TV do Windows que nao esteja em 16:9, poe o melhor modo 16:9 que ela aceita. Devolve [(nome, de, para, ok)]."""
    feitos = []
    for m in (monitores() if lista is None else lista):
        if not m["tv"] or e_16x9(m["w"], m["h"]):
            continue
        modos, atual = modos_da_tela(m["nome"])
        melhor = melhor_modo_16x9(modos)
        if not melhor:
            print("TV %s em %dx%d (nao e' 16:9) e nao oferece modo 16:9: fica como esta." % (m["nome"], m["w"], m["h"]))
            continue
        ok = mudar_resolucao(m["nome"], *melhor)
        print("TV %s: %dx%d -> %dx%d@%d Hz %s" % (m["nome"], m["w"], m["h"], melhor[0], melhor[1], melhor[2],
                                                 "(ajustada, sem barras pretas)" if ok else "NAO deu para ajustar (faca em Configuracoes > Tela)"))
        feitos.append((m["nome"], (m["w"], m["h"]), melhor, ok))
    return feitos


def tv_duplicada(lista):
    """A TV sem fio esta em modo DUPLICAR? No clone, o Windows mostra UM monitor que carrega o monitor do PC e a TV
    (DEFAULT_MONITOR) ao mesmo tempo, na resolucao comum (1024x768): barras pretas nos dois (visto em 12/11/2026)."""
    return any(m["tv"] and m["principal"] and m.get("monitores", 2) >= 2 for m in lista)


def estender_telas():
    """Troca o modo de projecao do Windows para ESTENDER (cada tela com a resolucao dela)."""
    if os.name != "nt":
        return False
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "DisplaySwitch.exe")
    try:
        _executa([exe, "/extend"], timeout=20)
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


VIGIA_TV_LOG = AQUI.parent / "diagnostico" / "vigia-tv.log"
TAREFA_VIGIA_TV = "Vigia-TV-Sem-Fio"


def _anota(texto):
    try:
        VIGIA_TV_LOG.parent.mkdir(exist_ok=True)
        if VIGIA_TV_LOG.exists() and VIGIA_TV_LOG.stat().st_size > 200_000:
            VIGIA_TV_LOG.write_text("", encoding="utf-8")
        with VIGIA_TV_LOG.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texto + "\n")
    except OSError:
        pass
    print(texto)


def vigia_tv_uma_volta(lista=None):
    """Uma olhada do vigia. Devolve o que fez: [] se nada."""
    lista = monitores() if lista is None else lista
    feitos = []
    if tv_duplicada(lista):
        ok = estender_telas()
        _anota("TV sem fio em modo DUPLICAR (barras pretas no monitor e na TV): " + ("passei para ESTENDER" if ok else "nao consegui estender (DisplaySwitch)"))
        feitos.append(("estender", ok))
        time.sleep(6)   # o Windows reorganiza as telas; a proxima volta ajusta a TV
        return feitos
    for nome, de, para, ok in ajustar_tvs(lista):
        _anota("TV %s: %dx%d -> %dx%d@%d %s" % (nome, de[0], de[1], para[0], para[1], para[2], "ok" if ok else "FALHOU"))
        feitos.append((nome, ok))
    feitos += vigia_celular_uma_volta(lista)
    return feitos


VIRTUAL_TAMANHO = (1600, 720)   # o monitor do celular (monitor-virtual.ps1 ligar)


def vigia_celular_uma_volta(lista):
    """O monitor virtual do celular (Moonlight) depois de DUPLICAR e voltar a ESTENDER (27/11/2026: ficou com faixas
    pretas e continuou mostrando o monitor 1). Duplicar e' escolha do Rafael: so mexe quando ele JA voltou a estender
    (nenhuma outra tela duplicada) e o virtual ficou para tras."""
    virtuais = [m for m in lista if m.get("virtual")]
    if not virtuais:
        return []
    v = virtuais[0]
    outros_duplicados = any(m.get("monitores", 1) >= 2 for m in lista if not m.get("virtual"))
    if v.get("monitores", 1) >= 2 and not outros_duplicados:
        ok = estender_telas()
        _anota("monitor do celular ficou DUPLICADO depois de estender: " + ("estendi de novo" if ok else "nao consegui estender"))
        return [("celular-estender", ok)]
    capturada = tela_capturada_pelo_sunshine()
    sessao = sessao_do_sunshine()
    if (v.get("monitores", 1) < 2 and (v["w"], v["h"]) == VIRTUAL_TAMANHO and capturada and capturada != VIRTUAL_TAMANHO
            and sessao not in _CAPTURA_REFEITA):
        _CAPTURA_REFEITA.add(sessao)   # UMA vez por sessao (27/11: em laco a cada 4 s so piorava)
        # 27/11/2026 (registro do Sunshine): ao DUPLICAR o monitor do celular some ("Previous active display is no
        # longer present") e o Sunshine passa ao monitor 1; ao voltar a ESTENDER ele NAO volta sozinho (refazer o modo
        # nao basta: testado). So uma sessao nova acha o monitor do celular: reinicia o Sunshine e o Moonlight reconecta
        # pelo adb.
        ok = reiniciar_sessao_moonlight()
        _anota("Sunshine preso em %dx%d depois de estender: sessao refeita %s" % (capturada[0], capturada[1], "ok" if ok else "FALHOU"))
        return [("celular-sessao", ok)]
    if v.get("monitores", 1) < 2 and (v["w"], v["h"]) != VIRTUAL_TAMANHO:
        modos, _ = modos_da_tela(v["nome"])
        hz = max([z for (w, h, z) in modos if (w, h) == VIRTUAL_TAMANHO] or [60])
        ok = mudar_resolucao(v["nome"], VIRTUAL_TAMANHO[0], VIRTUAL_TAMANHO[1], hz)
        _anota("monitor do celular em %dx%d (faixas pretas): -> %dx%d@%d %s" % (v["w"], v["h"], VIRTUAL_TAMANHO[0], VIRTUAL_TAMANHO[1], hz, "ok" if ok else "FALHOU"))
        return [("celular-tamanho", ok)]
    return []


def wifi_so_manual():
    """Pedido do Rafael (27/11/2026): o PC so entra num Wi-Fi quando ELE conecta; sem rede, o radio fica so para a TV sem
    fio (Win+K), sem dividir o tempo com o roteador. Desfazer: netsh wlan set profileparameter name=REDE connectionmode=auto."""
    r = _executa(["netsh", "wlan", "show", "profiles"], capture_output=True, text=True)
    redes = [l.split(":", 1)[1].strip() for l in (r.stdout or "").splitlines()
             if ":" in l and ("Perfis de Usu" in l or "All User Profile" in l)]
    for rede in redes:
        _executa(["netsh", "wlan", "set", "profileparameter", "name=" + rede, "connectionmode=manual"], capture_output=True, text=True)
    return len(redes)


def vigia_tv(intervalo=4, voltas=None):
    """O laco do vigia (tarefa do Windows no logon). Parado nao gasta: so o EnumDisplayMonitors a cada 4 s."""
    _anota("vigia da TV sem fio ligado (a cada %d s)" % intervalo)
    try:
        _anota("Wi-Fi do PC: %d rede(s) so com conexao manual (radio livre para a TV)" % wifi_so_manual())
        so_pelo_cabo(True)   # com o PC num Wi-Fi, o Moonlight segue pelo cabo/Tailscale
    except Exception as falha:  # noqa: BLE001
        _anota("ajuste do Wi-Fi falhou: %s" % falha)
    n = 0
    while voltas is None or n < voltas:
        try:
            vigia_tv_uma_volta()
        except Exception as falha:  # noqa: BLE001 - o vigia nunca morre por uma volta ruim
            _anota("volta falhou: %s" % falha)
        n += 1
        time.sleep(intervalo)
    return 0


def vigia_tv_instalar():
    """Tarefa do Windows no logon do usuario (sem administrador): pythonw, sem janela. Ja liga agora."""
    python = pathlib.Path(sys.executable).with_name("pythonw.exe")
    if not python.exists():
        python = pathlib.Path(sys.executable)
    comando = '"%s" "%s" vigia-tv' % (python, pathlib.Path(__file__).resolve())
    r = _executa(["schtasks", "/Create", "/F", "/SC", "ONLOGON", "/TN", TAREFA_VIGIA_TV, "/TR", comando],
                 capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        print("Nao consegui criar a tarefa: " + (r.stderr or r.stdout).strip())
        return 1
    _executa(["schtasks", "/Run", "/TN", TAREFA_VIGIA_TV], capture_output=True, text=True, errors="replace")
    print("Vigia da TV sem fio instalado (tarefa %s, no logon) e ligado agora. Registro: %s" % (TAREFA_VIGIA_TV, VIGIA_TV_LOG))
    return 0


def vigia_tv_remover():
    _executa(["schtasks", "/End", "/TN", TAREFA_VIGIA_TV], capture_output=True, text=True, errors="replace")
    r = _executa(["schtasks", "/Delete", "/F", "/TN", TAREFA_VIGIA_TV], capture_output=True, text=True, errors="replace")
    print("Vigia da TV sem fio removido." if r.returncode == 0 else "Tarefa nao existia.")
    return 0


def vigia_tv_estado():
    if os.name != "nt":  # 30/11/2026: no Linux o KDE cuida das telas (a tarefa do Windows nao existe)
        print("Vigia da TV sem fio: so no Windows (no Linux o KDE cuida da TV sem fio)")
        return
    r = _executa(["schtasks", "/Query", "/TN", TAREFA_VIGIA_TV, "/FO", "LIST"], capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        print("Vigia da TV sem fio: NAO instalado (python scripts/segunda-tela.py vigia-tv instalar)")
    else:
        estado = next((l.split(":", 1)[1].strip() for l in r.stdout.splitlines() if l.strip().startswith(("Status", "Estado"))), "?")
        print("Vigia da TV sem fio: tarefa %s, estado %s" % (TAREFA_VIGIA_TV, estado))
    if VIGIA_TV_LOG.exists():
        linhas = VIGIA_TV_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
        for l in linhas:
            print("  " + l)
    return 0


def monitor_alvo(lista):
    """A TV sem fio, se estiver conectada; senao o monitor principal (nunca o virtual do celular)."""
    reais = [m for m in lista if not m["virtual"]]
    for m in reais:
        if m["tv"]:
            return m
    for m in reais:
        if m["principal"]:
            return m
    return reais[0] if reais else None


def tamanho_fisico(serial):
    """(lado curto, lado longo) da tela do celular, pelo `wm size` (A12: 720x1600)."""
    r = _executa(["adb", "-s", serial, "shell", "wm", "size"], capture_output=True, text=True)
    for linha in (r.stdout or "").splitlines():
        if linha.startswith("Physical size:"):
            a, b = (int(v) for v in linha.split(":")[1].strip().split("x"))
            return min(a, b), max(a, b)
    return None


def forma_para(fisico, w, h):
    """Tamanho (em pe) que deixa a tela do celular na MESMA proporcao do monitor: o espelho deitado preenche a tela
    sem faixas. Mantem o lado curto (720) e encurta o longo: 1920x1080 (16:9) -> 720x1280. None = nada a mudar."""
    if not fisico or not w or not h:
        return None
    curto, longo = fisico
    novo = int(round(curto * max(w, h) / min(w, h) / 2.0)) * 2
    return None if novo >= longo else (curto, novo)


def tamanho_forcado(serial):
    """O 'Override size' que o celular esta usando agora (ex.: '720x960'), ou None se a tela esta no tamanho fisico."""
    try:
        r = _executa(["adb", "-s", serial, "shell", "wm", "size"], capture_output=True, text=True, timeout=ADB_ESPERA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    for linha in (r.stdout or "").splitlines():
        if linha.startswith("Override size:"):
            return linha.split(":")[1].strip()
    return None


def volta_tamanho(serial):
    """`wm size reset` CONFERIDO: a marca so sai se o celular voltou mesmo ao tamanho fisico. Devolve True se voltou.
    (12/11/2026: antes o resultado era ignorado e a marca sumia com a tela ainda encolhida.)"""
    try:
        _executa(["adb", "-s", serial, "shell", "wm", "size", "reset"], capture_output=True, text=True, timeout=ADB_ESPERA)
    except (OSError, subprocess.TimeoutExpired):
        pass
    sobrou = tamanho_forcado(serial)
    if sobrou:
        print("ATENCAO: a tela do celular continua forcada em %s. Confira o cabo ou a Tailscale e rode: "
              "python scripts/segunda-tela.py normal" % sobrou)
        return False
    try:
        MARCA.unlink()
    except FileNotFoundError:
        pass
    print("Tela do celular no tamanho normal (720x1600).")
    return True


TITULO = "Celular (A12)"
INTERVALO = 1.0  # segundos entre as olhadas na janela (os testes poem 0)


def onde_esta(titulo):
    """Onde a janela do scrcpy esta: {hwnd, tv, virtual, cheia, w, h} do monitor dela; None se nao existe ou minimizada."""
    w = _win()
    if not w:
        return None
    u, wt, INFO, _ = w
    hwnd = u.FindWindowW(None, titulo)
    if not hwnd or u.IsIconic(hwnd):
        return None
    r = wt.RECT()
    u.GetWindowRect(hwnd, ctypes.byref(r))
    i = INFO()
    i.cbSize = ctypes.sizeof(i)
    if not u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(i)):
        return None
    mr = i.rcMonitor
    mon = next((m for m in monitores() if m["nome"] == i.szDevice), {})
    return {"hwnd": hwnd, "tv": mon.get("tv", False), "virtual": mon.get("virtual", False),
            "cheia": (r.left, r.top, r.right, r.bottom) == (mr.left, mr.top, mr.right, mr.bottom),
            "w": mr.right - mr.left, "h": mr.bottom - mr.top}


def poe_tela_cheia(hwnd):
    """Alt+F na janela do scrcpy (o atalho de tela cheia dele). So aperta o F se a janela ficou mesmo em primeiro
    plano: senao o Alt+F iria para outro programa. Devolve True se mandou."""
    w = _win()
    if not w:
        return False
    u = w[0]
    u.keybd_event(0x12, 0, 0, 0)  # Alt apertado: o Windows deixa trazer a janela para frente
    try:
        u.SetForegroundWindow(hwnd)
        time.sleep(0.2)
        if u.GetForegroundWindow() != hwnd:
            return False
        u.keybd_event(0x46, 0, 0, 0)
        u.keybd_event(0x46, 0, 2, 0)
        return True
    finally:
        u.keybd_event(0x12, 0, 2, 0)


def quer_tamanho(fisico, local):
    """Na TV ou em tela cheia em qualquer monitor: o celular na proporcao daquela tela. Janela comum no monitor do PC
    (ou no monitor virtual do proprio celular): tamanho normal (None)."""
    if not local or local["virtual"] or not (local["tv"] or local["cheia"]):
        return None
    return forma_para(fisico, local["w"], local["h"])


class Ajuste:
    """Guarda o tamanho que a tela do celular tem agora e so chama o adb quando muda."""

    def __init__(self, serial):
        self.serial, self.atual, self._fisico = serial, None, None
        self.trava = threading.Lock()   # a vigia e o fim da sessao nunca mexem no celular ao mesmo tempo

    @property
    def fisico(self):
        if self._fisico is None:
            self._fisico = tamanho_fisico(self.serial)
        return self._fisico

    def aplica(self, alvo):
        with self.trava:   # a vigia e o fim da sessao nunca mexem no celular ao mesmo tempo
            if alvo == self.atual:
                return
            if alvo:
                MARCA.parent.mkdir(exist_ok=True)
                MARCA.write_text("%dx%d\n" % alvo)   # a marca ANTES do adb: se o PC cair no meio, a proxima abertura desfaz
                r = _executa(["adb", "-s", self.serial, "shell", "wm", "size", "%dx%d" % alvo], capture_output=True,
                             text=True, timeout=ADB_ESPERA)
                if r.returncode != 0:
                    print("Nao consegui mudar o tamanho da tela do celular (%s)." % (r.stderr or r.stdout or "").strip())
                    return
                print("Celular desenhando em %dx%d (a proporcao da tela): deitado, preenche sem faixas;" % alvo)
                print("no proprio celular aparecem faixas enquanto isso (volta ao fechar a janela).")
            elif not volta_tamanho(self.serial):
                return   # continua "trocado": o fim da sessao e a proxima abertura tentam de novo
            self.atual = alvo


def vigia(ajuste, parar, ja_cheia=False, redimensiona=True):
    """Enquanto a janela esta aberta: chegou na TV = tela cheia (uma vez por chegada) e, com redimensiona (o padrao;
    --so-espelho desliga), o celular passa ao formato da tela e volta ao normal em janela comum no monitor do PC."""
    while not parar.wait(INTERVALO):
        local = onde_esta(TITULO)
        if local is None:
            continue
        if local["tv"] and not local["cheia"] and not ja_cheia:
            ja_cheia = True
            if poe_tela_cheia(local["hwnd"]):
                continue  # na proxima olhada ela ja esta em tela cheia
            print("Para tela cheia: clique na janela do celular e aperte Alt+F.")
        if not local["tv"]:
            ja_cheia = False
        if not redimensiona:
            continue
        try:
            ajuste.aplica(quer_tamanho(ajuste.fisico, local))
        except (OSError, subprocess.TimeoutExpired):
            pass  # adb caiu um instante: tenta de novo na proxima olhada


def _escolhe_conexao():
    """(serial, tipo) da melhor conexao agora, sem imprimir as tentativas: cabo, senao a Tailscale (Wi-Fi ou dados)."""
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        serial, _ = conecta()
    if not serial:
        return None, None
    return serial, ("cabo" if ":" not in serial else "sem fio")


def roda_scrcpy(args, serial, soltar, ao_fim=None, durante=None, ao_trocar=None):
    """Abre o scrcpy e o mantem vivo trocando de conexao sozinho (12/11/2026, pedido do Rafael): comecou no cabo e
    o cabo saiu = segue pelo Wi-Fi ou pelos dados moveis (Tailscale); comecou sem fio e o cabo entrou = passa ao cabo."""
    exe = scrcpy()
    if not exe:
        print("Falta o scrcpy no PC (winget install Genymobile.scrcpy).")
        if ao_fim:
            ao_fim()
        return 2
    r = remoto()
    if ":" not in serial:
        r.garantir_porta(serial)   # com o cabo: a 5555 aberta antes, para tirar o cabo sem parar
    print("Abrindo (feche a janela para terminar)... conexao: " + ("cabo" if ":" not in serial else "Tailscale " + serial))
    print("Tirar ou ligar o cabo no meio troca a conexao sozinho (Wi-Fi ou dados moveis pela Tailscale).")
    base = [a for a in args if a != "--stay-awake"]

    def montar(s, tipo):
        return [exe, "-s", s, *(["--stay-awake"] if tipo == "cabo" else []), *base]

    parar = threading.Event()
    t = None
    esp = None
    try:
        if durante:
            t = threading.Thread(target=durante, args=(parar,), daemon=True)
            t.start()
        esp = r.Espelho(_escolhe_conexao, montar, serial, "cabo" if ":" not in serial else "sem fio", ao_trocar=ao_trocar,
                        iniciar=_inicia, cabo=r.tem_cabo, presentes=r.aparelhos)
        esp.start()
        rc = esp.wait()
        if esp.trocas and ":" in esp.serial:
            soltar = True   # terminou no sem fio que a troca abriu: solta no fim, como quando comeca sem fio
        return rc
    finally:
        if esp is not None:
            esp.terminate()
        parar.set()
        if t:
            t.join(10)
        if ao_fim:
            ao_fim()  # antes de soltar a Tailscale: depois nao ha mais como falar com o celular
        if soltar:
            remoto().soltar()


def celular(leve, preencher=False, so_espelho=False):
    serial, soltar = conecta()
    if not serial:
        return 1
    args = ["--window-title=" + TITULO] + (["--stay-awake"] if ":" not in serial else [])
    if leve:
        args += ["--video-bit-rate=2M", "--max-size=1024", "--max-fps=30", "--no-audio"]
    if MARCA.exists() or tamanho_forcado(serial):  # sessao anterior fechada sem desfazer (janela no X, PC caiu, adb caiu)
        volta_tamanho(serial)
    ajustar_tvs()   # a TV sem fio em 4:3 (1024x768) vira 16:9 antes de qualquer conta de proporcao
    ajuste = Ajuste(serial)
    if preencher:
        mon = monitor_alvo(monitores())
        if mon:
            print("Tela cheia em %s (%dx%d%s)." % (mon["nome"], mon["w"], mon["h"], ", a TV" if mon["tv"] else ""))
            args += ["--fullscreen", "--window-x=%d" % (mon["x"] + 40), "--window-y=%d" % (mon["y"] + 40)]
            ajuste.aplica(forma_para(ajuste.fisico, mon["w"], mon["h"]))
    if so_espelho:
        print("So espelho: leve a janela para a TV (ou Alt+F) para tela cheia. A tela do celular nao muda (faixas na TV).")
    else:
        print("Automatico: na TV (ou Alt+F) a imagem preenche a tela: o celular desenha na proporcao dela e fica com faixas")
        print("pretas enquanto isso; em janela no monitor do PC, e ao fechar a janela, ele volta ao normal (conferido).")

    def ao_fim():
        if ajuste.atual:
            ajuste.aplica(None)

    def ao_trocar(novo, _tipo):
        ajuste.serial = novo   # o tamanho forcado fica no celular; so o caminho para falar com ele mudou
    return roda_scrcpy(args, serial, soltar, ao_fim, lambda parar: vigia(ajuste, parar, preencher, not so_espelho), ao_trocar)


def normal():
    """Confere a tela do celular e desfaz um tamanho forcado que tenha sobrado (janela fechada no X, PC ou adb caido)."""
    serial, soltar = conecta()
    if not serial:
        return 1
    try:
        return 0 if volta_tamanho(serial) else 1
    finally:
        if soltar:
            remoto().soltar()


def extra(app, leve):
    serial, soltar = conecta()
    if not serial:
        return 1
    w, h = tamanho_monitor()
    w, h = min(w, 1920), min(h, 1080)
    args = ["--window-title=Tela extra do celular", "--new-display=%dx%d/160" % (w, h), "--start-app=" + (app or APP_PADRAO)]
    if leve:
        args += ["--video-bit-rate=2M", "--max-size=1024", "--max-fps=30", "--no-audio"]
    return roda_scrcpy(args, serial, soltar)


# --- Tela do Claude (27/11/2026): o celular segue como 2a/3a tela do PC (Moonlight na tela de verdade) e o Claude usa o
# app numa TELA INVISIVEL do proprio celular: toques com `input -d ID`, fotos com `screencap -d ID` (so dessa tela; a
# tela que o Rafael ve nunca entra na foto). Conferido no A12: Moonlight e Ordoc os dois "resumed", foto com conteudo.
TELA_CLAUDE = AQUI.parent / "diagnostico" / "tela-claude.txt"   # "PID ID_DA_TELA SERIAL"
TELA_CLAUDE_LOG = AQUI.parent / "diagnostico" / "tela-claude.log"


def tela_claude_ligar(app="com.ordoc.app", tamanho="1600x720/280"):
    serial, _ = conecta()
    exe = scrcpy()
    if not serial or not exe:
        print("Sem celular ou sem scrcpy.")
        return 1
    tela_claude_desligar(quieto=True)
    # sem janela no PC: a imagem vai para lugar nenhum (o scrcpy exige video para criar a tela)
    args = [exe, "-s", serial, "--new-display=" + tamanho, "--no-window", "--record=NUL", "--record-format=mkv", "--no-audio",
            "--video-bit-rate=300K", "--max-fps=5", "--start-app=" + app]
    log = open(TELA_CLAUDE_LOG, "w", encoding="utf-8")
    p = _inicia(args, stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    ident = None
    for _ in range(40):
        time.sleep(0.5)
        try:
            achado = re.search(r"New display: .*\(id=(\d+)\)", TELA_CLAUDE_LOG.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            achado = None
        if achado:
            ident = achado.group(1)
            break
    if not ident:
        print("A tela invisivel nao abriu (veja %s)." % TELA_CLAUDE_LOG)
        return 1
    TELA_CLAUDE.write_text("%d %s %s\n" % (p.pid, ident, serial), encoding="utf-8")
    print("Tela do Claude: id %s, app %s. Toque: adb -s %s shell input -d %s tap X Y | foto: adb -s %s exec-out screencap -d %s -p"
          % (ident, app, serial, ident, serial, ident))
    return 0


def _tela_claude():
    """(id da tela invisivel, serial) se ela esta ligada; senao (None, None)."""
    try:
        pid, ident, serial = TELA_CLAUDE.read_text(encoding="utf-8").split()[:3]
    except (OSError, ValueError):
        return None, None
    r = _executa(["adb", "-s", serial, "shell", "dumpsys display | grep -c 'displayId %s'" % ident],
                 capture_output=True, text=True, timeout=ADB_ESPERA)
    return (ident, serial) if (r.stdout or "").strip() not in ("", "0") else (None, None)


def tela_claude_foto(destino):
    """Foto SO da tela invisivel (27/11/2026: "a tela do PC fica invisivel para o Claude e outras IAs, mas visivel
    fisicamente"). A tela de verdade do celular (Moonlight com o PC) nunca e' fotografada por aqui."""
    ident, serial = _tela_claude()
    if not ident or ident == "0":
        print("Tela do Claude desligada: ligue com 'tela-claude ligar' (a tela do celular nao e' fotografada).")
        return 1
    with open(destino, "wb") as f:
        r = subprocess.run(["adb", "-s", serial, "exec-out", "screencap", "-d", ident, "-p"], stdout=f, timeout=30)
    print("Foto da tela invisivel em %s" % destino if r.returncode == 0 else "Nao consegui fotografar.")
    return r.returncode


def tela_claude_toque(x, y):
    ident, serial = _tela_claude()
    if not ident or ident == "0":
        print("Tela do Claude desligada.")
        return 1
    _executa(["adb", "-s", serial, "shell", "input -d %s tap %d %d" % (ident, x, y)], capture_output=True, text=True,
             timeout=ADB_ESPERA)
    return 0


def tela_claude_trazer(app="com.ordoc.app"):
    """O app voltou para a tela do celular (ex.: o Rafael tocou no icone)? Reabre ele na tela invisivel."""
    ident, serial = _tela_claude()
    if not ident:
        return tela_claude_ligar(app)
    r = _executa(["adb", "-s", serial, "shell", "cmd package resolve-activity --brief " + app], capture_output=True,
                 text=True, timeout=ADB_ESPERA)
    comp = ((r.stdout or "").strip().splitlines() or [""])[-1]
    if "/" not in comp:
        print("App %s nao encontrado." % app)
        return 1
    # NEW_TASK | CLEAR_TASK: a tarefa recomeca na tela invisivel (a da tela do celular e' fechada)
    _executa(["adb", "-s", serial, "shell", "am start --display %s -f 0x10008000 -n %s" % (ident, comp)],
             capture_output=True, text=True, timeout=ADB_ESPERA)
    print("%s aberto na tela do Claude (id %s)." % (app, ident))
    return 0


def tela_claude_desligar(quieto=False):
    try:
        pid = TELA_CLAUDE.read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        if not quieto:
            print("Tela do Claude ja estava desligada.")
        return 0
    _executa(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, text=True)
    TELA_CLAUDE.unlink(missing_ok=True)
    if not quieto:
        print("Tela do Claude desligada (o app volta para a tela do celular).")
    return 0


LINUX = os.name != "nt"  # 30/11/2026: o PC roda Linux (Bazzite); o Sunshine e' o servico de usuario `sunshine`


def _sunshine_servico(acao):
    """Liga/para/reinicia o Sunshine: servico do Windows (sc) ou de usuario no Linux (systemctl --user)."""
    if LINUX:
        return _executa(["systemctl", "--user", acao, "sunshine"], capture_output=True, text=True)
    return _executa(["sc", {"restart": "stop"}.get(acao, acao), "SunshineService"], capture_output=True, text=True)


def sunshine_instalado():
    if LINUX:
        r = _executa(["systemctl", "--user", "is-active", "sunshine"], capture_output=True, text=True)
        estado = (r.stdout or "").strip()
        return estado in ("active", "inactive", "activating", "failed"), estado == "active"
    r = _executa(["sc", "query", "SunshineService"], capture_output=True, text=True)
    return r.returncode == 0, ("RUNNING" in (r.stdout or ""))


def ip_do_pc():
    """O IP do PC na Tailscale agora (o de 100.64.0.1 era o do Windows; o Linux pode ter outro)."""
    try:
        r = _executa(["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=10)
        ip = (r.stdout or "").strip().splitlines()[0] if (r.stdout or "").strip() else ""
        return ip if ip.startswith("100.") else PC_IP
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return PC_IP


# --- Caminho e qualidade do monitor extra (27/11/2026: "esta travando e o som picotando") ---------------------------
# Medido: o video saia pelo Wi-Fi do PC (a placa divide o radio com a TV sem fio): ping ao celular 17 ms de media e 59
# de pico. Pelo cabo (Tailscale direto) o MESMO celular: 2 ms de media e 4 de pico. Por isso o Sunshine passa a aceitar
# o Moonlight so pelo cabo/Tailscale (regra de firewall abaixo) e o teto de video segue a conexao do celular.
SUNSHINE_CONF = (pathlib.Path.home() / ".config" / "sunshine" / "sunshine.conf" if os.name != "nt"
                 else pathlib.Path(r"C:\Program Files\Sunshine\config\sunshine.conf"))
SUNSHINE_EXE = r"C:\Program Files\Sunshine\sunshine.exe"
COPIA_CONF = AQUI.parent / "diagnostico" / "sunshine.conf.original"
REGRA_WIFI = "Segunda tela: Sunshine fora do Wi-Fi do PC"
# caminho -> (teto em kbit/s, FEC em %, quadros sugeridos no Moonlight, explicacao)
PERFIS = {
    "usb": (15000, 10, 60, "cabo USB (ancoragem USB)"),
    "wifi": (8000, 20, 60, "Wi-Fi (o A12 so tem 2,4 GHz)"),
    "dados": (2500, 30, 30, "dados moveis (cerca de 19 MB por minuto de video [Palpite: conta pelo teto])"),
    "lento": (1500, 35, 30, "Tailscale por retransmissao (DERP) ou sinal fraco"),
}


def caminho_do_celular(serial):
    """usb, wifi, dados ou lento, pelo que o proprio celular e a Tailscale dizem (sem dado pessoal)."""
    if serial and ":" not in serial:
        return "usb"
    r = _executa(["adb", "-s", serial, "shell", "dumpsys connectivity | grep -c 'ni{WIFI CONNECTED'"],
                 capture_output=True, text=True, timeout=ADB_ESPERA) if serial else None
    wifi = bool(r and (r.stdout or "").strip().isdigit() and int(r.stdout.strip()) > 0)
    t = _executa(["tailscale", "status"], capture_output=True, text=True)
    linha = next((l for l in (t.stdout or "").splitlines() if "android" in l), "")
    if "relay" in linha:
        return "lento"
    return "wifi" if wifi else "dados"


def _conf_com(texto, valores):
    """sunshine.conf com as chaves trocadas (as outras linhas ficam como estao)."""
    linhas = [l for l in texto.splitlines() if l.split("=")[0].strip() not in valores]
    return "\n".join(linhas + ["%s = %s" % (k, v) for k, v in valores.items()]) + "\n"


def sunshine_transmitindo():
    """Ha um Moonlight assistindo agora? (o registro diz CLIENT CONNECTED sem DISCONNECTED depois)."""
    try:
        txt = SUNSHINE_CONF.with_name("sunshine.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return txt.rfind("CLIENT CONNECTED") > txt.rfind("CLIENT DISCONNECTED")


def aplicar_perfil(nome):
    """Teto de video e correcao de erros do Sunshine para o caminho. Copia o original uma vez; reinicia o Sunshine so se
    mudou e ninguem esta assistindo. Volta (mudou, mensagem)."""
    teto, fec, _, _ = PERFIS[nome]
    valores = {"max_bitrate": teto, "fec_percentage": fec, "amd_enforce_hrd": "enabled"}  # HRD: sem picos de bitrate
    try:
        antes = SUNSHINE_CONF.read_text(encoding="utf-8")
    except OSError:
        return False, "sunshine.conf nao encontrado"
    novo = _conf_com(antes, valores)
    if novo.strip() == antes.strip():
        return False, "Sunshine ja no perfil %s" % nome
    try:
        if not COPIA_CONF.exists():
            COPIA_CONF.parent.mkdir(parents=True, exist_ok=True)
            COPIA_CONF.write_text(antes, encoding="utf-8")
        SUNSHINE_CONF.write_text(novo, encoding="utf-8")
    except PermissionError:
        return False, "sem permissao para ajustar o Sunshine (abra a Segunda tela como administrador)"
    if sunshine_transmitindo():
        return True, "perfil %s gravado; vale ao sair do Moonlight e entrar de novo" % nome
    if LINUX:
        _sunshine_servico("restart")
    else:
        _executa(["sc", "stop", "SunshineService"], capture_output=True, text=True)
        time.sleep(2)
        _executa(["sc", "start", "SunshineService"], capture_output=True, text=True)
    return True, "Sunshine no perfil %s (%d kbit/s no maximo)" % (nome, teto)


def _ps(comando):
    return _executa(["powershell", "-NoProfile", "-Command", comando], capture_output=True, text=True)


def so_pelo_cabo(ligar=True):
    """Regra do firewall: o Sunshine nao atende pelo Wi-Fi do PC; o Moonlight entra pelo endereco da Tailscale, que vai
    pelo cabo (ou pelo melhor caminho que houver: Wi-Fi de fora, dados moveis, ancoragem USB). Desfazer: ligar=False."""
    if LINUX:  # firewall do Linux exige root: fica para o configurar-como-root.sh (o Moonlight ja entra pela Tailscale)
        return not ligar
    _ps("Remove-NetFirewallRule -DisplayName '%s' -ErrorAction SilentlyContinue" % REGRA_WIFI)
    if not ligar:
        return True
    r = _ps("New-NetFirewallRule -DisplayName '%s' -Direction Inbound -Action Block -Program '%s' -InterfaceAlias 'Wi-Fi' "
            "| Out-Null; 'ok'" % (REGRA_WIFI, SUNSHINE_EXE))
    return "ok" in (r.stdout or "")


def ancorar_usb(serial):
    """Liga a ancoragem USB do celular (rede de verdade pelo cabo, UDP incluso) e poe a placa nova no fim da fila do
    Windows (metrica 9000), para o PC NUNCA usar os dados moveis do celular como internet. [Palpite: conferir no A12]"""
    _executa(["adb", "-s", serial, "shell", "svc usb setFunctions rndis"], capture_output=True, text=True, timeout=ADB_ESPERA)
    if LINUX:  # a placa do rndis_host; metrica 9000 pelo NetworkManager (sem root na sessao do Rafael), so ate desligar
        for _ in range(15):
            for placa in sorted(pathlib.Path("/sys/class/net").glob("*")):
                try:
                    driver = os.path.basename(os.readlink(placa / "device" / "driver"))
                except OSError:
                    continue
                if driver in ("rndis_host", "cdc_ncm", "cdc_ether"):
                    _executa(["nmcli", "device", "modify", placa.name, "ipv4.route-metric", "9000",
                              "ipv6.route-metric", "9000"], capture_output=True, text=True)
                    return placa.name
            time.sleep(1)
        return None
    for _ in range(15):
        r = _ps("Get-NetAdapter | Where-Object { $_.InterfaceDescription -match 'NDIS' -and $_.Status -eq 'Up' } | "
                "ForEach-Object { Set-NetIPInterface -InterfaceIndex $_.ifIndex -InterfaceMetric 9000; $_.Name }")
        if (r.stdout or "").strip():
            return (r.stdout or "").strip().splitlines()[0]
        time.sleep(1)
    return None


def pc_caminho(acao):
    if acao == "wifi":
        so_pelo_cabo(False)
        print("Sunshine atende tambem pelo Wi-Fi do PC (como antes).")
        return 0
    if acao == "cabo":
        ok = so_pelo_cabo(True)
        print("Sunshine so pelo cabo/Tailscale: " + ("ligado" if ok else "NAO consegui (precisa de administrador)"))
        return 0 if ok else 1
    if LINUX:
        print("Sunshine fora do Wi-Fi do PC: no Linux isso e' do firewall (root); o Moonlight entra pela Tailscale.")
        return 0
    r = _ps("(Get-NetFirewallRule -DisplayName '%s' -ErrorAction SilentlyContinue) -ne $null" % REGRA_WIFI)
    print("Sunshine fora do Wi-Fi do PC: " + ("sim" if "True" in (r.stdout or "") else "nao"))
    return 0


def pc(usb=False):
    instalado, rodando = sunshine_instalado()
    if not instalado and LINUX:
        print("Sunshine nao encontrado: no Linux ele e' o servico de usuario `sunshine` (parise-linux, linha 86).")
        return 2
    if not instalado:
        print("O celular como monitor do PC precisa de 2 programas no PC (uma vez so, como administrador):")
        print("  clique com o botao direito em scripts\\segunda-tela-instalar.cmd > Executar como administrador.")
        return 2
    if not rodando:
        _sunshine_servico("start")
    serial = next((s for s, e in remoto().aparelhos().items() if e == "device"), None)
    if usb and serial and ":" not in serial:
        placa = ancorar_usb(serial)
        print("Ancoragem USB: " + ("ligada (%s, nunca usada como internet do PC)" % placa if placa else "nao subiu; siga pelo Wi-Fi"))
    nome = caminho_do_celular(serial) if serial else "wifi"
    _, msg = aplicar_perfil(nome)
    teto, _, quadros, explica = PERFIS[nome]
    print("Conexao do celular: %s -> %s" % (explica, msg))
    print("No Moonlight (Configuracoes): 720p, %d quadros, taxa de bits %d Mbit/s; 'Tocar audio no PC' DESLIGADO."
          % (quadros, max(1, teto // 1000)))
    print("Sunshine ligado no PC. No celular: abra o Moonlight, toque no PC (ou + e digite " + ip_do_pc() + ")")
    if LINUX:
        print("e escolha 'Desktop (estende para o celular)': o celular mostra a tela do PC (no Linux o Sunshine espelha;")
        print("monitor virtual a parte exige root/EDID, fica para depois). PIN da primeira vez: https://localhost:47990/pin.")
        print("Ao terminar: python3 scripts/segunda-tela.py pc-parar (o Sunshine para e nao gasta nada).")
        return 0
    print("e escolha 'Monitor extra (celular)': o PC liga um monitor virtual de 1600x720 a DIREITA da tela e o celular o mostra;")
    print("arraste janelas para a direita. Ao sair do Moonlight o monitor virtual desliga sozinho (scripts\\monitor-virtual.ps1).")
    print("'Desktop' no Moonlight = espelhar a tela principal. Primeira vez: o Moonlight mostra um PIN; digite-o em https://localhost:47990/pin.")
    print("Ao terminar: python scripts\\segunda-tela.py pc-parar (o Sunshine fica parado e nao gasta nada).")
    return 0


def pc_parar():
    if LINUX and TELA_EXTRA.is_file():
        print(_sh(["bash", str(TELA_EXTRA), "desligar"], 30)[1])
    _sunshine_servico("stop")
    print("Sunshine parado.")
    return 0


# 08/12/2026: no Linux o monitor extra e a TV moram em outros scripts; aqui viram rotas do mesmo comando (nada duplicado)
TELA_EXTRA = pathlib.Path.home() / "Projetos" / "parise-linux" / "scripts" / "tela-extra.sh"
TV_LINUX = AQUI / "tv-sem-fio.py"


def _sh(cmd, espera=120):
    """Roda e devolve (codigo, saida); nunca trava a tela."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=espera)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def pc_linux(som=False):
    if not TELA_EXTRA.is_file():
        print("Falta %s (projeto parise-linux)." % TELA_EXTRA)
        return 1
    rc = subprocess.call(["bash", str(TELA_EXTRA), "ligar"] + (["--som"] if som else []))
    if rc == 0:
        print("No celular: abra o aFreeRDP e toque no perfil do PC (porta 3390). Arraste janelas para a DIREITA da tela.")
        print("Ao terminar: python3 scripts/segunda-tela.py pc-parar")
    return rc


def tv_linux(acao="status"):
    if acao not in ("ligar", "desligar", "alternar", "status"):
        print("tv no Linux: ligar | desligar | alternar | status")
        return 2
    return subprocess.call([sys.executable, "-B", str(TV_LINUX), acao])


def status():
    print("scrcpy: " + (scrcpy() or "FALTA"))
    if LINUX:
        print("Monitor extra pelo aFreeRDP (tela-extra.sh): " + (_sh(["bash", str(TELA_EXTRA), "estado"], 20)[1] or "?"))
        print("TV sem fio (tv-sem-fio.py): " + (_sh([sys.executable, "-B", str(TV_LINUX), "status"], 30)[1].splitlines() or ["?"])[0])
    instalado, rodando = sunshine_instalado()
    print("Sunshine (monitor extra do PC): " + ("instalado, " + ("ligado" if rodando else "parado") if instalado else "nao instalado (segunda-tela-instalar.cmd)"))
    r = remoto()
    lista = r.aparelhos()
    print("cabo: " + ("sim" if any(e == "device" and ":" not in s for s, e in lista.items()) else "nao") + " | celular na Tailscale: " + r.ip_celular())
    for mon in monitores():
        if mon["tv"]:
            print("TV sem fio %s: %dx%d%s%s" % (mon["nome"], mon["w"], mon["h"], " DUPLICADA com o monitor" if mon.get("monitores", 1) >= 2 and mon["principal"] else "",
                                                 "" if e_16x9(mon["w"], mon["h"]) else " (NAO e' 16:9: barras pretas; ajusta com: python scripts/segunda-tela.py tv)"))
    vigia_tv_estado()
    serial = next((s for s, e in lista.items() if e == "device"), None)
    if serial:
        forcado = tamanho_forcado(serial)
        print("tela do celular: " + ("FORCADA em %s (desfaz: python scripts/segunda-tela.py normal)" % forcado if forcado
                                     else "tamanho normal"))
    return 0


def menu():
    print("== Segunda tela ==")
    print(" 1  Ver e comandar o celular no PC (na TV sem fio: tela cheia e sem faixas)")
    print(" 2  Tela EXTRA do celular numa janela do PC")
    print(" 3  Celular como MONITOR EXTRA do PC" + (" (aFreeRDP)" if LINUX else ""))
    print(" 4  Igual ao 1, versao leve (dados moveis)")
    print(" 5  Parar o monitor extra" + ("" if LINUX else " (Sunshine)"))
    print(" 6  Igual ao 1, PREENCHENDO a TV (sem faixas na TV; o CELULAR fica com faixas pretas ate fechar)")
    print(" 7  Conferir a tela do celular e desfazer um tamanho forcado que tenha sobrado")
    print(" 8  Igual ao 1, mas SEM mexer na tela do celular (na TV ficam faixas dos lados)")
    if LINUX:
        print(" 9  TV sem fio: ligar ou desligar (Miracast do Linux)")
        print("11  Ver o estado de tudo")
    else:
        print(" 9  Ajustar a TV sem fio do Windows para 16:9 (sem barras pretas)")
        print("10  Instalar o VIGIA da TV sem fio (ajusta sozinho toda vez que conectar)")
    print(" 0  Sair")
    try:
        op = input("Escolha: ").strip()
    except EOFError:
        return 0
    opcoes = {"1": lambda: celular(False), "2": lambda: extra(escolhe_app(), False), "3": pc_linux if LINUX else pc,
              "4": lambda: celular(True), "5": pc_parar, "6": lambda: celular(False, True), "7": normal,
              "8": lambda: celular(False, False, True), "9": (lambda: tv_linux("alternar")) if LINUX else tv,
              "10": vigia_tv_instalar, "11": status}
    if LINUX:
        opcoes.pop("10")
    return opcoes.get(op, lambda: 0)()


def tv():
    """Ajusta a TV sem fio do Windows para 16:9 e mostra como ficou."""
    feitos = ajustar_tvs()
    tvs = [m for m in monitores() if m["tv"]]
    if not tvs:
        print("Nenhuma TV sem fio conectada ao Windows agora (Win+K para conectar).")
        return 1
    if not feitos:
        print("TV sem fio ja em 16:9: " + ", ".join("%s %dx%d" % (m["nome"], m["w"], m["h"]) for m in tvs))
    return 0 if all(ok for *_, ok in feitos) else 1


def main(args):
    if not args:
        return menu()
    leve = "--leve" in args
    app = None
    if "--app" in args:
        i = args.index("--app")
        app = args[i + 1] if i + 1 < len(args) else None
        if not app or not all(c.isalnum() or c in "._" for c in app):
            print("--app precisa de um nome de pacote (ex.: org.mozilla.fennec_fdroid)")
            return 2
    cmd = args[0]
    if cmd == "celular":
        return celular(leve, "--preencher" in args, "--so-espelho" in args)
    if cmd == "normal":
        return normal()
    if cmd == "tv":
        if LINUX:
            return tv_linux(args[1] if len(args) > 1 else "status")
        return tv()
    if cmd == "vigia-tv":
        acao = args[1] if len(args) > 1 else ""
        return {"instalar": vigia_tv_instalar, "remover": vigia_tv_remover, "estado": vigia_tv_estado}.get(acao, vigia_tv)()
    if cmd == "extra":
        return extra(app, leve)
    if cmd == "pc":
        if LINUX and "--sunshine" not in args:
            return pc_linux("--som" in args)
        return pc("--usb" in args)
    if cmd == "tela-claude":
        acao = args[1] if len(args) > 1 else "ligar"
        if acao == "desligar":
            return tela_claude_desligar()
        if acao == "foto":
            return tela_claude_foto(args[2] if len(args) > 2 and not args[2].startswith("--") else str(AQUI.parent / "diagnostico" / "tela-claude.png"))
        if acao == "toque" and len(args) > 3 and args[2].isdigit() and args[3].isdigit():
            return tela_claude_toque(int(args[2]), int(args[3]))
        if acao == "trazer":
            return tela_claude_trazer(app or "com.ordoc.app")
        return tela_claude_ligar(app or "com.ordoc.app")
    if cmd == "pc-caminho":
        return pc_caminho(args[1] if len(args) > 1 else "")
    if cmd == "pc-parar":
        return pc_parar()
    if cmd == "status":
        return status()
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
