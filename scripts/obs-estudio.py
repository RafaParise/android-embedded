#!/usr/bin/env python3
"""Monta o estudio do OBS para esta maquina (Ryzen 5 5600G sem placa dedicada, monitor 1440x900 a 60 Hz). Regra do Rafael: fluido acima de bonito.

  python scripts/obs-estudio.py             simulacao: mostra o que faria
  python scripts/obs-estudio.py --aplicar   guarda copia do OBS atual, grava perfil e cenas e cria os atalhos
  python scripts/obs-estudio.py desfazer    volta o OBS ao perfil e as cenas de antes (os arquivos do estudio ficam)
  python scripts/obs-estudio.py relatorio   le o registro do OBS: quantos quadros a ultima gravacao perdeu
  python scripts/obs-estudio.py provar      grava 20 s (no Windows pelo Ctrl+F9; no Linux de um jogo de teste), mede, apaga
  python scripts/obs-estudio.py atalho gravar|pausar|microfone   o que as teclas globais do KDE chamam (Linux)

Perfil "Gravar Jogos": 1440x900 a 60 fps, sem reescala, H.264 no chip da AMD em modo velocidade, 4 faixas de audio.
Colecao "Estudio": 6 cenas com atalhos. Webcam em chamada e por webcam-celular.py, com perfil proprio.
Perfil "Gravar Aulas" + colecao "Aulas" (01/12/2026): tela e webcam a 30 fps, qualidade constante (texto nitido), 3 faixas.
Linux (01/12/2026): no Wayland o OBS so ouve atalho com a janela dele em foco; por isso Meta+Shift+R (gravar e parar),
Meta+Shift+P (pausar) e Meta+Shift+M (microfone) sao atalhos do KDE que falam com o OBS pelo websocket (obs-controle.py).
Nao apaga nada do OBS do Rafael. Decisoes e limites: memoria/OBS-ESTUDIO.md.
"""
import argparse
import ctypes
import importlib.util
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time
import zipfile

OBS = pathlib.Path(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe")
# Linux (30/11/2026): OBS do Flatpak da Flathub, gravacao pelo VA-API (o mesmo chip da Vega 7), captura de jogo pelo
# obs-vkcapture e de tela/janela pelo PipeWire (o KDE pergunta uma vez qual tela).
NO_WINDOWS = os.name == "nt"
OBS_FLATPAK = "com.obsproject.Studio"
# Fonte do Windows -> fonte do Linux (ids conferidos nos plugins do Flatpak do OBS em 30/11/2026)
FONTES_LINUX = {"game_capture": "vkcapture-source", "monitor_capture": "pipewire-screen-capture-source",
                "window_capture": "pipewire-window-capture-source", "wasapi_output_capture": "pulse_output_capture",
                "wasapi_input_capture": "pulse_input_capture", "text_gdiplus_v3": "text_ft2_source_v2"}
SO_WINDOWS = {"window", "monitor_id", "method", "priority", "capture_mode", "device_id", "anti_cheat_hook",
              "capture_overlays", "limit_framerate", "allow_transparency", "client_area"}
PERFIL = "Gravar Jogos"
PERFIL_DIR = "Gravar_Jogos"
COLECAO = "Estudio"
COLECAO_ARQ = "Estudio.json"
LARGURA, ALTURA, FPS = 1440, 900, 60
BITRATE = 25000  # kbps: 11 GB por hora, sobra para acao a 1440x900; o chip nao trabalha mais por causa disso
# Linux: no VA-API, VBR com teto igual a taxa vira taxa fixa. Teto de 40 Mbit/s: media continua 25, mas folhagem, chuva e
# explosao ganham bits na hora em que precisam (onde o H.264 mais borra) [Provavel: nao medi a diferenca lado a lado].
PICO = 40000
PASTA_ESTUDIO = (pathlib.Path(os.environ.get("USERPROFILE", "")) / "Videos" / "Estudio" if os.name == "nt"
                 else pathlib.Path.home() / "Vídeos" / "Estudio")
PASTA_VIDEOS = PASTA_ESTUDIO / "Jogos"
PASTA_AULAS = PASTA_ESTUDIO / "Aulas"
# Perfil de aulas e videos de tela: 30 fps bastam para tela e webcam, e a qualidade constante (CQP) deixa o texto nitido
# gastando pouco quando a tela esta parada.
PERFIL_AULA = "Gravar Aulas"
PERFIL_AULA_DIR = "Gravar_Aulas"
COLECAO_AULA = "Aulas"
COLECAO_AULA_ARQ = "Aulas.json"
FPS_AULA = 30
QP_AULA = 20
# Atalhos globais do KDE (Linux). Ctrl+F9 e Ctrl+F10 do Windows sao do KWin aqui (janelas presentes).
ATALHOS_KDE = {"gravar": ("Meta+Shift+R", "OBS - Gravar e parar"), "pausar": ("Meta+Shift+P", "OBS - Pausar e continuar"),
               "microfone": ("Meta+Shift+M", "OBS - Microfone liga e desliga")}
# Teclas do OBS com a janela dele em foco: as que o Rafael escolheu no Windows (Home grava, End para, Pause pausa)
HOTKEYS_PADRAO = """OBSBasic.StartRecording={"bindings":[{"key":"OBS_KEY_HOME"}]}
OBSBasic.StopRecording={"bindings":[{"key":"OBS_KEY_END"}]}
OBSBasic.PauseRecording={"bindings":[{"key":"OBS_KEY_PAUSE"}]}
OBSBasic.UnpauseRecording={"bindings":[{"key":"OBS_KEY_PAUSE"}]}
"""
LIMITE_PERDA = 1.0  # % de quadros perdidos a partir do qual a gravacao nao esta fluida
BRILHO_PRETO = 20  # numa escala de 16 (preto) a 235: o video vazio de 04/11 mediu 16
JANELA_WEBCAM = "Webcam do celular:SDL_app:scrcpy.exe"


class Erro(Exception):
    pass


def pasta_obs():
    if NO_WINDOWS:
        return pathlib.Path(os.environ["APPDATA"]) / "obs-studio"
    return pathlib.Path.home() / ".var" / "app" / OBS_FLATPAK / "config" / "obs-studio"


def para_linux(fonte):
    """A mesma fonte, com o id e as chaves do OBS do Linux (no Windows fica como esta)."""
    novo = FONTES_LINUX.get(fonte.get("id"))
    if NO_WINDOWS or not novo:
        return fonte
    # o device_id do audio ja vem do pactl (dispositivos_ativos no Linux): so o da captura de tela/janela e do Windows
    fica = {"device_id"} if fonte["id"].startswith("wasapi_") else set()
    ajustes = {k: v for k, v in fonte.get("settings", {}).items() if k not in SO_WINDOWS - fica}
    if fonte["id"] == "text_gdiplus_v3" and "color" in ajustes:
        ajustes["color1"] = ajustes["color2"] = ajustes.pop("color")
    return dict(fonte, id=novo, versioned_id=novo, settings=ajustes)


FAIXAS_JOGO = ("Tudo", "Jogo", "Microfone", "Chamada")
FAIXAS_AULA = ("Tudo", "Som do PC", "Microfone")


def perfil_ini(videos=None, nome=PERFIL, fps=FPS, faixas=FAIXAS_JOGO, sufixo="Jogo", hotkeys=None):
    videos = (videos or PASTA_VIDEOS).as_posix()
    hotkeys = hotkeys or ('OBSBasic.StartRecording={"bindings":[{"control":true,"key":"OBS_KEY_F9"}]}\n'
                          'OBSBasic.StopRecording={"bindings":[{"control":true,"key":"OBS_KEY_F9"}]}\n')
    trilhas = (1 << len(faixas)) - 1  # 4 faixas = 15; 3 faixas = 7
    nomes = "".join(f"Track{i}Bitrate=192\n" for i in range(1, len(faixas) + 1)) + \
        "".join(f"Track{i}Name={n}\n" for i, n in enumerate(faixas, 1))
    return f"""[General]
Name={nome}

[Video]
BaseCX={LARGURA}
BaseCY={ALTURA}
OutputCX={LARGURA}
OutputCY={ALTURA}
FPSType=0
FPSCommon={fps}
ScaleType=bilinear
ColorFormat=NV12
ColorSpace=709
ColorRange=Partial
SdrWhiteLevel=300
HdrNominalPeakLevel=1000

[Audio]
SampleRate=48000
ChannelSetup=Stereo
MonitoringDeviceId=default

[Output]
Mode=Advanced
FilenameFormatting=%CCYY-%MM-%DD %hh-%mm-%ss {sufixo}
DelayEnable=false
Reconnect=true

[AdvOut]
RecType=Standard
RecFilePath={videos}
RecFormat2=hybrid_mp4
RecEncoder=h264_texture_amf
RecAudioEncoder=ffmpeg_aac
RecUseRescale=false
RecTracks={trilhas}
Encoder=h264_texture_amf
AudioEncoder=ffmpeg_aac
TrackIndex=1
{nomes}
[Hotkeys]
{hotkeys}"""


def perfil_aula_ini(videos=None, hotkeys=None):
    return perfil_ini(videos or PASTA_AULAS, PERFIL_AULA, FPS_AULA, FAIXAS_AULA, "Aula", hotkeys)


def codificador():
    """H.264 no chip da AMD. 'speed' = menor atraso; sem quadros B = menos trabalho e arquivo facil de editar."""
    if not NO_WINDOWS:  # VA-API: profile 100 = High (o 578 que o OBS pos no da live e o Baseline, o mais pobre)
        return {"vaapi_device": dispositivo_vaapi(), "rate_control": "VBR", "bitrate": BITRATE, "maxrate": PICO,
                "profile": 100, "keyint_sec": 2, "bf": 0}
    return {"rate_control": "VBR", "bitrate": BITRATE, "preset": "speed", "profile": "high", "keyint_sec": 2, "bf": 0}


def codificador_live():
    if not NO_WINDOWS:
        return dict(codificador(), rate_control="CBR", bitrate=6000, maxrate=6000)
    return dict(codificador(), rate_control="CBR", bitrate=6000)


def codificador_aula():
    """Qualidade constante: o chip gasta bits so quando a tela muda; texto de codigo e de slide fica nitido."""
    if not NO_WINDOWS:
        return {"vaapi_device": dispositivo_vaapi(), "rate_control": "CQP", "qp": QP_AULA, "profile": 100, "keyint_sec": 2, "bf": 0}
    return {"rate_control": "CQP", "cqp": QP_AULA, "preset": "quality", "profile": "high", "keyint_sec": 2, "bf": 0}


def dispositivo_vaapi():
    """O caminho pela porta PCI nao muda de numero se outro chip aparecer; e o que o proprio OBS grava aqui."""
    por_porta = sorted(pathlib.Path("/dev/dri/by-path").glob("pci-*-render")) if pathlib.Path("/dev/dri/by-path").is_dir() else []
    return str(por_porta[0]) if len(por_porta) == 1 else "/dev/dri/renderD128"


def filtro(tipo, nome, **ajustes):
    return {"id": tipo, "versioned_id": tipo, "name": nome, "enabled": True, "settings": ajustes}


def escolhe_jbl(ativos):
    """ativos = [(tipo, nome, id)]. Canal Game para o jogo, canal Chat para chamada e microfone; sem o JBL, o padrao do Windows."""
    def acha(tipo, palavra):
        return next((i for t, n, i in ativos if t == tipo and "jbl" in n.lower() and palavra in n.lower()), "default")
    return {"jogo": acha("Render", "game"), "chat": acha("Render", "chat"), "mic": acha("Capture", "chat")}


def dispositivos_pipewire(saida_sinks, saida_sources):
    """Linux: linhas do 'pactl list short sinks|sources'. A captura de uma saida e o '.monitor' dela."""
    achados = [("Render", c[1], c[1] + ".monitor") for c in (l.split("\t") for l in saida_sinks.splitlines()) if len(c) > 1]
    achados += [("Capture", c[1], c[1]) for c in (l.split("\t") for l in saida_sources.splitlines())
                if len(c) > 1 and not c[1].endswith(".monitor")]
    return achados


def dispositivos_ativos():
    """Le do registro do Windows as saidas e entradas de audio ligadas agora. No Linux, pelo pactl do PipeWire."""
    if not NO_WINDOWS:
        try:
            ler = lambda o: subprocess.run(["pactl", "list", "short", o], capture_output=True, text=True, timeout=10).stdout
            return dispositivos_pipewire(ler("sinks"), ler("sources"))
        except (OSError, subprocess.TimeoutExpired):
            return []
    import winreg

    base = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio"
    achados = []
    for tipo, prefixo in (("Render", "{0.0.0.00000000}."), ("Capture", "{0.0.1.00000000}.")):
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base}\\{tipo}") as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                guid = winreg.EnumKey(k, i)
                with winreg.OpenKey(k, guid) as d:
                    estado = winreg.QueryValueEx(d, "DeviceState")[0]
                    if estado & 0xF != 1:
                        continue
                    with winreg.OpenKey(d, "Properties") as p:
                        nome = winreg.QueryValueEx(p, "{b3f8fa53-0004-438e-9003-51a46e139bfc},6")[0]
                achados.append((tipo, nome, prefixo + guid))
    return achados


def audio(disp=None):
    """Faixa 1 Tudo; 2 Jogo; 3 Microfone; 4 Chamada: na edicao da para mexer em cada uma separada."""
    disp = disp or {"jogo": "default", "chat": "default", "mic": "default"}
    atalho = {"libobs.mute": [{"control": True, "key": "OBS_KEY_F10"}], "libobs.unmute": [{"control": True, "key": "OBS_KEY_F10"}]}
    jogo = {"id": "wasapi_output_capture", "versioned_id": "wasapi_output_capture", "name": "Som do Jogo e do PC", "enabled": True, "muted": False,
            "mixers": 3, "volume": 1.0, "settings": {"device_id": disp["jogo"]},
            "filters": [filtro("limiter_filter", "Limitador", threshold=-1.5, release_time=60)]}
    chamada = {"id": "wasapi_output_capture", "versioned_id": "wasapi_output_capture", "name": "Som da Chamada", "enabled": True, "muted": False,
               "mixers": 9, "volume": 1.0, "settings": {"device_id": disp["chat"]},
               "filters": [filtro("limiter_filter", "Limitador", threshold=-1.5, release_time=60)]}
    mic = {"id": "wasapi_input_capture", "versioned_id": "wasapi_input_capture", "name": "Microfone", "enabled": True, "muted": False,
           "mixers": 5, "volume": 1.0, "settings": {"device_id": disp["mic"]}, "hotkeys": atalho,
           "filters": [filtro("noise_suppress_filter_v2", "1 Tirar Ruido", method="rnnoise"),
                       filtro("compressor_filter", "2 Igualar Voz", ratio=3.0, threshold=-18.0, attack_time=6, release_time=60, output_gain=0.0),
                       filtro("limiter_filter", "3 Limitador", threshold=-3.0, release_time=60)]}
    return jogo, chamada, mic


def item(nome, n, x=0.0, y=0.0, largura=LARGURA, altura=ALTURA, visivel=True):
    return {"name": nome, "id": n, "visible": visivel, "locked": False, "rot": 0.0, "align": 5, "bounds_align": 0, "bounds_type": 2,
            "pos": {"x": float(x), "y": float(y)}, "scale": {"x": 1.0, "y": 1.0}, "bounds": {"x": float(largura), "y": float(altura)}, "scale_filter": "disable"}


def cena(nome, tecla, itens):
    return {"id": "scene", "versioned_id": "scene", "name": nome, "enabled": True, "hotkeys": {"OBSBasic.SelectScene": [{"control": True, "key": f"OBS_KEY_{tecla}"}]},
            "settings": {"id_counter": len(itens), "custom_size": False, "items": [dict(i, id=n + 1) for n, i in enumerate(itens)]}}


def fonte(tipo, nome, **ajustes):
    return {"id": tipo, "versioned_id": tipo, "name": nome, "enabled": True, "settings": ajustes}


def colecao(monitor_id="DUMMY", janela_jogo="NFS Underground 2:GameFrame:SPEED2.EXE", disp=None):
    jogo_tela = "Jogo em Tela Cheia"
    jogo_janela = "Jogo em Janela (NFS U2)"
    tela = "Tela do PC"
    cam = "Webcam do Celular"
    if NO_WINDOWS:
        jogos = [item(jogo_janela, 0), item(jogo_tela, 0)]
    else:
        # Linux: a captura do obs-vkcapture nao escolhe janela (pega o jogo aberto com OBS_VKCAPTURE=1); a segunda fonte
        # de jogo do Windows seria repetida. Por baixo do jogo fica a Tela do PC, que o OBS ja mantem ligada para as
        # cenas 4 e 5: se o jogo nao abriu pela captura direta, o video mostra a tela em vez de sair preto.
        jogos = [item(tela, 0), item(jogo_tela, 0)]
    pip = posicao_pip()
    fontes = [
        fonte("game_capture", jogo_tela, capture_mode="any_fullscreen", capture_cursor=False, capture_overlays=False, limit_framerate=False, anti_cheat_hook=True, allow_transparency=False),
        fonte("game_capture", jogo_janela, capture_mode="window", window=janela_jogo, priority=1, capture_cursor=False, capture_overlays=False, limit_framerate=False, anti_cheat_hook=True, allow_transparency=False),
        fonte("monitor_capture", tela, method=1, monitor_id=monitor_id, capture_cursor=True),
    ] if NO_WINDOWS else [
        # Linux: uma captura de jogo so (veja acima) e a Tela do PC como reserva
        fonte("game_capture", jogo_tela, capture_cursor=False, capture_overlays=False, limit_framerate=False, anti_cheat_hook=True, allow_transparency=False),
        fonte("monitor_capture", tela, capture_cursor=True),
    ]
    fontes += [
        fonte("window_capture", cam, window=JANELA_WEBCAM, method=2, priority=1, cursor=False, client_area=True),
        fonte("color_source_v3", "Fundo Escuro", color=4279901214, width=LARGURA, height=ALTURA),
        fonte("text_gdiplus_v3", "Texto Volto Ja", text="Volto já", color=4294967295, font={"face": letra(), "size": 96, "style": "Bold", "flags": 1}),
        cena("1 Jogo", 1, jogos),
        cena("2 Jogo com Webcam", 2, jogos + [item(cam, 0, **pip)]),
        cena("3 Só Webcam", 3, [item(cam, 0)]),
        cena("4 Tela do PC", 4, [item(tela, 0)]),
        cena("5 Tela com Webcam", 5, [item(tela, 0), item(cam, 0, **pip)]),
        cena("6 Volto Já", 6, [item("Fundo Escuro", 0), item("Texto Volto Ja", 0, x=500, y=380, largura=440, altura=140)]),
    ]
    jogo, chamada, mic = (para_linux(f) for f in audio(disp))
    fontes = [para_linux(f) for f in fontes]
    nomes = [s["name"] for s in fontes if s["id"] == "scene"]
    return {"name": COLECAO, "current_scene": nomes[0], "current_program_scene": nomes[0], "scene_order": [{"name": n} for n in nomes],
            "current_transition": "Cortar", "transition_duration": 0, "transitions": [], "quick_transitions": [], "groups": [],
            "DesktopAudioDevice1": jogo, "DesktopAudioDevice2": chamada, "AuxAudioDevice1": mic, "sources": fontes, "preview_locked": True, "scaling_enabled": False}


def posicao_pip():
    """Webcam em miniatura no canto de baixo, a direita (360x202 = 16:9)."""
    margem, pip_l, pip_a = 20, 360, 202
    return dict(x=LARGURA - pip_l - margem, y=ALTURA - pip_a - margem, largura=pip_l, altura=pip_a)


def letra():
    return "Segoe UI" if NO_WINDOWS else "Noto Sans"  # Segoe UI nao existe no Linux; Noto Sans vem no Bazzite


def colecao_aula(disp=None):
    """Aulas e videos de tela: a tela inteira com a webcam no canto, abertura com o titulo e intervalo.
    O titulo se troca no proprio OBS (duplo clique no texto 'Titulo da Aula')."""
    tela, cam = "Tela do PC", "Webcam do Celular"
    pip = posicao_pip()
    texto = lambda nome, t, tam: fonte("text_gdiplus_v3", nome, text=t, color=4294967295,
                                       font={"face": letra(), "size": tam, "style": "Bold", "flags": 1})
    fontes = [
        fonte("monitor_capture", tela, method=1, monitor_id="DUMMY", capture_cursor=True),
        fonte("window_capture", cam, window=JANELA_WEBCAM, method=2, priority=1, cursor=False, client_area=True),
        fonte("color_source_v3", "Fundo Escuro", color=4279901214, width=LARGURA, height=ALTURA),
        texto("Titulo da Aula", "Título da aula", 72),
        texto("Texto Intervalo", "Já volto", 96),
        cena("1 Tela com Webcam", 1, [item(tela, 0), item(cam, 0, **pip)]),
        cena("2 Só Tela", 2, [item(tela, 0)]),
        cena("3 Só Webcam", 3, [item(cam, 0)]),
        cena("4 Abertura", 4, [item("Fundo Escuro", 0), item("Titulo da Aula", 0, x=120, y=300, largura=1200, altura=160),
                               item(cam, 0, **pip)]),
        cena("5 Intervalo", 5, [item("Fundo Escuro", 0), item("Texto Intervalo", 0, x=500, y=380, largura=440, altura=140)]),
    ]
    som, _, mic = audio(disp)
    som = dict(som, name="Som do PC")  # faixa 1 Tudo + faixa 2 Som do PC (mixers 3)
    som, mic = para_linux(som), para_linux(mic)
    fontes = [para_linux(f) for f in fontes]
    nomes = [s["name"] for s in fontes if s["id"] == "scene"]
    return {"name": COLECAO_AULA, "current_scene": nomes[0], "current_program_scene": nomes[0],
            "scene_order": [{"name": n} for n in nomes], "current_transition": "Cortar", "transition_duration": 0,
            "transitions": [], "quick_transitions": [], "groups": [], "DesktopAudioDevice1": som, "AuxAudioDevice1": mic,
            "sources": fontes, "preview_locked": True, "scaling_enabled": False}


def herda_tokens(nova, arquivo_antigo):
    """Linux: o KDE so deixa o OBS capturar tela ou janela sem perguntar se o OBS devolver o 'RestoreToken' que ganhou.
    Regravar a colecao sem ele faria o KDE perguntar de novo; entao o token passa para a fonte de mesmo nome e tipo."""
    if not arquivo_antigo.exists():
        return nova
    try:
        antigas = {(s.get("name"), s.get("id")): s.get("settings", {})
                   for s in json.loads(arquivo_antigo.read_text(encoding="utf-8-sig")).get("sources", [])}
    except ValueError:
        return nova
    for s in nova["sources"]:
        token = antigas.get((s["name"], s["id"]), {}).get("RestoreToken")
        if token:
            s["settings"]["RestoreToken"] = token
    return nova


def secao_ini(texto, nome):
    """O corpo de uma secao [nome] de um .ini (sem o cabecalho), ou '' se nao houver."""
    m = re.search(rf"^\[{re.escape(nome)}\]\r?\n(.*?)(?=^\[|\Z)", texto, re.M | re.S)
    return m.group(1).strip() + "\n" if m and m.group(1).strip() else ""


def limpa_global(ini):
    """Linux: o global.ini veio do Windows com [Locations] apontando para '/home/RafaParise\\AppData\\Roaming' e o
    desenhista Direct3D 11. Sem a secao, o OBS usa a pasta padrao dele (a do Flatpak)."""
    if not ini.exists():
        return False
    t = ini.read_text(encoding="utf-8-sig")
    novo = re.sub(r"^\[Locations\]\r?\n(?:(?!\[).*\r?\n?)*", "", t, flags=re.M)
    novo = re.sub(r"^Renderer=Direct3D.*\r?\n?", "", novo, flags=re.M)
    if novo != t:
        ini.write_text(novo, encoding="utf-8")
    return novo != t


def do_obs_atual(base):
    """Aproveita o que o OBS do Rafael ja descobriu desta maquina: o monitor e a janela do NFS."""
    monitor, janela = "DUMMY", "NFS Underground 2:GameFrame:SPEED2.EXE"
    arq = base / "basic" / "scenes" / "Sem_nome.json"
    if arq.exists():
        try:
            d = json.loads(arq.read_text(encoding="utf-8-sig"))
        except ValueError:
            return monitor, janela
        for s in d.get("sources", []):
            if s.get("id") == "monitor_capture":
                monitor = s.get("settings", {}).get("monitor_id", monitor)
            if s.get("id") == "game_capture" and s.get("settings", {}).get("window"):
                janela = s["settings"]["window"]
    return monitor, janela


CHAVES = ("Profile", "ProfileDir", "SceneCollection", "SceneCollectionFile")


def le_escolha(ini):
    if not ini.exists():
        return {}
    t = ini.read_bytes().decode("utf-8-sig", "replace")
    return {k: m.group(1) for k in CHAVES if (m := re.search(rf"^{k}=(.*?)\r?$", t, re.M))}


def grava_escolha(ini, valores):
    t = ini.read_bytes().decode("utf-8", "surrogateescape")
    for k, v in valores.items():
        t, n = re.subn(rf"^{k}=.*?(\r?)$", lambda m, k=k, v=v: f"{k}={v}{m.group(1)}", t, flags=re.M)
        if n == 0:
            raise Erro(f"nao achei {k} em {ini}")
    ini.write_bytes(t.encode("utf-8", "surrogateescape"))


def copia_de_seguranca(base):
    """Uma so vez, antes da primeira mudanca. Fica no OBS; a primeira copia e a que vale."""
    zipado = base / "copia-antes-do-estudio.zip"
    if zipado.exists():
        return zipado
    with zipfile.ZipFile(zipado, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in ("user.ini", "global.ini"):
            if (base / nome).exists():
                z.write(base / nome, nome)
        for f in (base / "basic").rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(base).as_posix())
    return zipado


def aplica(base, videos=None, disp=None):
    base.mkdir(parents=True, exist_ok=True)
    (base / "basic" / "scenes").mkdir(parents=True, exist_ok=True)
    perfil = base / "basic" / "profiles" / PERFIL_DIR
    perfil.mkdir(parents=True, exist_ok=True)
    antes = le_escolha(base / "user.ini")
    if antes.get("Profile") not in (None, PERFIL):
        (base / "escolha-antes-do-estudio.json").write_text(json.dumps(antes, ensure_ascii=False), encoding="utf-8")
    copia_de_seguranca(base)
    monitor, janela = do_obs_atual(base)
    cenas = base / "basic" / "scenes"
    hotkeys = None
    if not NO_WINDOWS:
        limpa_global(base / "global.ini")
        # as teclas que ele escolheu (no Windows trocou o Ctrl+F9 por Home e End) ficam; na falta, as do Windows
        velho = perfil / "basic.ini"
        hotkeys = (secao_ini(velho.read_text(encoding="utf-8-sig"), "Hotkeys") if velho.exists() else "") or HOTKEYS_PADRAO
    nova = herda_tokens(colecao(monitor, janela, disp), cenas / COLECAO_ARQ)
    (cenas / COLECAO_ARQ).write_text(json.dumps(nova, ensure_ascii=False, indent=1), encoding="utf-8")
    grava_perfil(perfil, perfil_ini(videos, hotkeys=hotkeys), codificador(), codificador_live())
    (videos or PASTA_VIDEOS).mkdir(parents=True, exist_ok=True)
    # perfil e colecao de aulas: so criados se ainda nao existem (o titulo e o que ele mexer la ficam)
    aula = base / "basic" / "profiles" / PERFIL_AULA_DIR
    if not (aula / "basic.ini").exists():
        aula.mkdir(parents=True, exist_ok=True)
        grava_perfil(aula, perfil_aula_ini(None if videos is None else pathlib.Path(videos).parent / "Aulas", hotkeys),
                     codificador_aula(), codificador_live())
    if not (cenas / COLECAO_AULA_ARQ).exists():
        (cenas / COLECAO_AULA_ARQ).write_text(json.dumps(colecao_aula(disp), ensure_ascii=False, indent=1), encoding="utf-8")
    (PASTA_AULAS if videos is None else pathlib.Path(videos).parent / "Aulas").mkdir(parents=True, exist_ok=True)
    if (base / "user.ini").exists():
        grava_escolha(base / "user.ini", {"Profile": PERFIL, "ProfileDir": PERFIL_DIR, "SceneCollection": COLECAO, "SceneCollectionFile": COLECAO_ARQ})


def grava_perfil(pasta, ini, gravacao, live):
    if not NO_WINDOWS:
        ini = ini.replace("=h264_texture_amf", "=ffmpeg_vaapi_tex")
    (pasta / "basic.ini").write_text(ini, encoding="utf-8", newline="\n")
    (pasta / "recordEncoder.json").write_text(json.dumps(gravacao), encoding="utf-8")
    (pasta / "streamEncoder.json").write_text(json.dumps(live), encoding="utf-8")


def desfaz(base):
    arq = base / "escolha-antes-do-estudio.json"
    if not arq.exists():
        raise Erro("nao ha escolha anterior guardada")
    grava_escolha(base / "user.ini", json.loads(arq.read_text(encoding="utf-8")))


def le_perdas(texto):
    """Da ULTIMA gravacao do registro: quadros perdidos por codificacao e por desenho."""
    trecho = texto[texto.rfind("==== Recording Start"):] if "==== Recording Start" in texto else texto
    # o OBS 32 so escreve as linhas de perda quando houve perda; "Total frames output" contra "Total drawn" fecha a conta
    feitos = re.search(r"Total frames output:\s*(\d+)", trecho)
    desenhados = re.search(r"Total drawn frames:\s*(\d+)", trecho)
    cod = re.search(r"skipped frames due to encoding lag:\s*(\d+)/(\d+)", trecho, re.I)
    des = re.search(r"lagged frames due to rendering lag/stalls:\s*(\d+)", trecho, re.I)
    if not cod and not (feitos and desenhados):
        return None
    total = int(desenhados.group(1)) if desenhados else int(cod.group(2))
    perdidos_cod = int(cod.group(1)) if cod else max(total - int(feitos.group(1)), 0)
    perdidos_des = int(des.group(1)) if des else 0
    pct = lambda n: 100.0 * n / max(total, 1)
    return {"codificacao": pct(perdidos_cod), "desenho": pct(perdidos_des), "quadros": total}


def veredito(p):
    if p is None:
        return "sem gravacao terminada no ultimo registro"
    base = f"{p['quadros']} quadros; perdidos: {p['codificacao']:.1f}% ao codificar, {p['desenho']:.1f}% ao desenhar"
    if p["codificacao"] > LIMITE_PERDA:
        return base + " -> o chip nao deu conta de codificar: veja 'Se engasgar' em memoria/OBS-ESTUDIO.md"
    if p["desenho"] > LIMITE_PERDA:
        return base + " -> o jogo ocupou o chip gráfico: limite o FPS do jogo ou baixe o gráfico dele"
    return base + " -> FLUIDO"


def ultimo_log(base):
    logs = sorted((base / "logs").glob("*.txt"), key=lambda f: f.stat().st_mtime)
    return logs[-1] if logs else None


def sem_imagem(brilhos):
    """Preto do comeco ao fim. Video de jogo com 0% de perda ainda pode estar vazio: em 04/11 o jogo parou pedindo o disco e o relatorio disse FLUIDO."""
    return bool(brilhos) and max(brilhos) <= BRILHO_PRETO


def brilhos_do_video(video):
    """Um quadro a cada 5 s. So o brilho medio: a imagem nao e guardada nem vista."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", "fps=1/5,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    return [float(v) for v in re.findall(r"YAVG=([\d.]+)", r.stdout + r.stderr)]


def ultimo_video(pasta=None):
    pasta = pasta or PASTA_VIDEOS
    videos = sorted((f for f in pasta.glob("*") if f.is_file()), key=lambda f: f.stat().st_mtime) if pasta.exists() else []
    return videos[-1] if videos else None


def relatorio(base):
    log = ultimo_log(base)
    if not log:
        raise Erro("o OBS ainda nao tem registro")
    p = le_perdas(log.read_text(encoding="utf-8", errors="replace"))
    print(veredito(p))
    ok = bool(p) and max(p["codificacao"], p["desenho"]) <= LIMITE_PERDA
    video = ultimo_video()
    if video:
        try:
            vals = brilhos_do_video(video)
        except (OSError, subprocess.TimeoutExpired):
            vals = []
        if sem_imagem(vals):
            print(f"ATENCAO: o video {video.name} esta PRETO do comeco ao fim. O jogo esta aparecendo na tela? Se estiver, use a cena 4 Tela do PC.")
            ok = False
    return 0 if ok else 1


def atalhos_area_de_trabalho(scripts):
    """Atalhos em nome claro: quem nao decora comando nao precisa de nenhum."""
    if not NO_WINDOWS:
        return atalhos_linux(scripts)
    alvos = [
        ("Estudio - Gravar Jogos", str(OBS), f'--profile "{PERFIL}" --collection "{COLECAO}" --scene "1 Jogo" --minimize-to-tray --disable-updater', str(OBS.parent), str(OBS)),
        ("Estudio - Webcam do Celular", str(scripts / "webcam-celular.cmd"), "", str(scripts), str(OBS)),
        ("Recuperar Arquivos", str(scripts / "recuperar-arquivos.cmd"), "", str(scripts), r"C:\Windows\System32\imageres.dll,109"),
    ]
    js = json.dumps(alvos).replace("'", "''")
    ps = ("$w=New-Object -ComObject WScript.Shell;$d=[Environment]::GetFolderPath('Desktop');"
          f"foreach($a in (ConvertFrom-Json '{js}')){{$s=$w.CreateShortcut((Join-Path $d ($a[0]+'.lnk')));$s.TargetPath=$a[1];$s.Arguments=$a[2];$s.WorkingDirectory=$a[3];$s.IconLocation=$a[4];$s.Save()}}")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, errors="replace", timeout=60)
    if r.returncode != 0:
        raise Erro("nao criei os atalhos: " + r.stderr[:200])


def comando_obs(perfil=PERFIL, colecao_=COLECAO, cena_="1 Jogo", *extra):
    return ["flatpak", "run", OBS_FLATPAK, "--profile", perfil, "--collection", colecao_, "--scene", cena_,
            "--minimize-to-tray", "--disable-updater", *extra]


def linha_exec(args):
    """Linha Exec= de um .desktop: argumento com espaco entre aspas duplas (regra da especificacao)."""
    return " ".join(f'"{a}"' if re.search(r'[\s"\\$`]', a) else a for a in args)


def entrada_desktop(nome, args, comentario="", tecla=None, icone=OBS_FLATPAK):
    linhas = ["[Desktop Entry]", "Type=Application", f"Name={nome}", f"Exec={linha_exec(args)}", f"Icon={icone}",
              "Terminal=false", "Categories=AudioVideo;Recorder;"]
    if comentario:
        linhas.append(f"Comment={comentario}")
    if tecla:
        linhas.append(f"X-KDE-Shortcuts={tecla}")  # o KDE registra a tecla global (mesmo jeito do tv-sem-fio.desktop)
    return "\n".join(linhas) + "\n"


def atalhos_linux(scripts, mesa=None, menu=None):
    """Linux: atalhos na area de trabalho e no menu, nos nomes que o parise-linux ja usa ('PC - ...'), e as teclas
    globais do KDE para gravar, pausar e o microfone (funcionam com o jogo em tela cheia)."""
    if mesa is None:
        try:
            mesa = pathlib.Path(subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip())
        except OSError:
            mesa = pathlib.Path.home() / "Desktop"
    menu = menu or pathlib.Path.home() / ".local" / "share" / "applications"
    menu.mkdir(parents=True, exist_ok=True)
    este = str(pathlib.Path(scripts) / "obs-estudio.py")
    abrir = {"jogos": ("PC - Gravar jogos", comando_obs(), "parise-pc-gravar-jogos",
                       "OBS pronto para jogo. Meta+Shift+R grava e para; Meta+Shift+P pausa; Meta+Shift+M microfone"),
             "aulas": ("PC - Gravar aulas", comando_obs(PERFIL_AULA, COLECAO_AULA, "1 Tela com Webcam"), "parise-pc-gravar-aulas",
                       "OBS pronto para aula ou video de tela. Meta+Shift+R grava e para")}
    feitos = []
    for nome, args, arq, coment in abrir.values():
        texto = entrada_desktop(nome, args, coment)
        for d in ((mesa / f"{nome}.desktop") if mesa.is_dir() else None, menu / f"{arq}.desktop"):
            if d is not None:
                d.write_text(texto, encoding="utf-8")
                d.chmod(0o755)
                feitos.append(d)
    for acao, (tecla, nome) in ATALHOS_KDE.items():
        d = menu / f"parise-obs-{acao}.desktop"
        d.write_text(entrada_desktop(f"{nome} ({tecla})", ["python3", este, "atalho", acao], f"Tecla global: {tecla}", tecla),
                     encoding="utf-8")
        d.chmod(0o755)
        feitos.append(d)
    subprocess.run(["kbuildsycoca6"], capture_output=True, timeout=120) if shutil.which("kbuildsycoca6") else None
    return feitos


def _controle():
    """O obs-controle.py (websocket do OBS) da mesma pasta."""
    arq = pathlib.Path(__file__).resolve().parent / "obs-controle.py"
    spec = importlib.util.spec_from_file_location("obs_controle", arq)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def avisa(titulo, corpo=""):
    """Aviso do KDE no canto da tela: com o OBS na bandeja e o jogo em tela cheia, e o unico jeito de saber."""
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-a", "OBS", "-i", OBS_FLATPAK, "-t", "2500", titulo, corpo],
                       capture_output=True, timeout=10)
    print(titulo, corpo)


def atalho(acao, ctl=None, abrir=None):
    """O que as teclas globais do KDE fazem. Com o OBS fechado, Meta+Shift+R abre o estudio de jogos JA gravando."""
    ctl = ctl or _controle()
    try:
        with ctl.Obs(tempo=4) as obs:
            st = obs.pede("GetRecordStatus")
            if acao == "gravar":
                if st.get("outputActive"):
                    caminho = obs.pede("StopRecord").get("outputPath", "")
                    avisa("Gravação salva", pathlib.Path(caminho).name if caminho else "")
                else:
                    obs.pede("StartRecord")
                    avisa("● Gravando", f"{ATALHOS_KDE['gravar'][0]} para parar")
            elif acao == "pausar":
                if not st.get("outputActive"):
                    avisa("Não está gravando", f"{ATALHOS_KDE['gravar'][0]} começa a gravar")
                else:
                    obs.pede("ToggleRecordPause")
                    avisa("Gravação continuando" if st.get("outputPaused") else "Gravação pausada")
            elif acao == "microfone":
                mudo = obs.pede("ToggleInputMute", {"inputName": "Microfone"}).get("inputMuted")
                avisa("Microfone DESLIGADO na gravação" if mudo else "Microfone ligado")
        return 0
    except ctl.ErroObs as e:
        if acao != "gravar" or "fechado" not in str(e) and "desligado" not in str(e):
            avisa("OBS não respondeu", str(e)[:120])
            return 2
    (abrir or subprocess.Popen)(comando_obs(PERFIL, COLECAO, "1 Jogo", "--startrecording"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    avisa("Abrindo o OBS e gravando", f"{ATALHOS_KDE['gravar'][0]} para parar")
    return 0


def aperta_ctrl_f9():
    k = ctypes.windll.user32.keybd_event  # type: ignore[attr-defined]
    for v, f in ((0x11, 0), (0x78, 0), (0x78, 2), (0x11, 2)):
        k(v, 0, f, 0)
        time.sleep(0.08)


def aberto():
    if not NO_WINDOWS:
        return subprocess.run(["pgrep", "-x", "obs"], capture_output=True).returncode == 0
    return "obs64.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/NH"], capture_output=True, text=True, errors="replace").stdout


def espera_websocket(ctl, segundos=40):
    fim = time.time() + segundos
    while time.time() < fim:
        try:
            with ctl.Obs(tempo=3) as obs:
                obs.pede("GetVersion")
                return True
        except ctl.ErroObs:
            time.sleep(1)
    return False


def prova_linux(base, segundos=20):
    """Linux: abre o estudio na cena 1 Jogo com um jogo de teste (vkcube, Vulkan, com OBS_VKCAPTURE=1, como o
    jogo-rodar faz), grava pelo websocket, mede o video, apaga e fecha. Prova a captura direta, o VA-API e o audio."""
    if aberto():
        raise Erro("feche o OBS antes da prova")
    ctl = _controle()
    cubo = None
    if shutil.which("vkcube"):
        cubo = subprocess.Popen(["vkcube"], env=dict(os.environ, OBS_VKCAPTURE="1"),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
    obs = subprocess.Popen(comando_obs(PERFIL, COLECAO, "1 Jogo", "--disable-shutdown-check"),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    caminho = ""
    try:
        if not espera_websocket(ctl):
            raise Erro("o OBS abriu mas o websocket nao respondeu em 40 s")
        time.sleep(3)
        with ctl.Obs() as o:
            o.pede("StartRecord")
        time.sleep(segundos)
        with ctl.Obs() as o:
            caminho = o.pede("StopRecord").get("outputPath", "")
        time.sleep(3)
    finally:
        subprocess.run(["pkill", "-TERM", "-x", "obs"], capture_output=True)
        try:
            obs.wait(20)
        except subprocess.TimeoutExpired:
            subprocess.run(["pkill", "-KILL", "-x", "obs"], capture_output=True)
        if cubo:
            cubo.send_signal(signal.SIGTERM)
    log = ultimo_log(base)
    texto = log.read_text(encoding="utf-8", errors="replace") if log else ""
    textura = re.findall(r"\[linux-vkcapture\] Creating texture[^\n]*?(\d+x\d+)", texto)
    print("captura direta do jogo:", f"OK, quadro do jogo de {textura[-1]}" if textura
          else "NENHUM jogo conectou (o video mostrou a Tela do PC)")
    video = pathlib.Path(caminho) if caminho else None
    if not video or not video.exists():
        print("SEM VIDEO: o OBS nao gravou.")
        return 1
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate",
                        "-of", "csv=p=0", str(video)], capture_output=True, text=True, errors="replace")
    print(f"{video.stat().st_size / 1024 / 1024:.0f} MB em {segundos} s:", " | ".join(r.stdout.split()))
    vals = brilhos_do_video(video)
    print("brilho medio por quadro (16 = preto):", ", ".join(f"{v:.0f}" for v in vals) or "?")
    video.unlink()
    print("video da prova apagado; a imagem nao foi olhada")
    p = le_perdas(texto)
    print(veredito(p))
    return 0 if p and max(p["codificacao"], p["desenho"]) <= LIMITE_PERDA and not sem_imagem(vals) else 1


def prova(base):
    if not NO_WINDOWS:
        return prova_linux(base)
    if aberto():
        raise Erro("feche o OBS antes da prova")
    antes = set(PASTA_VIDEOS.glob("*"))
    obs = subprocess.Popen([str(OBS), "--profile", PERFIL, "--collection", COLECAO, "--scene", "4 Tela do PC", "--minimize-to-tray", "--disable-updater", "--disable-shutdown-check"], cwd=str(OBS.parent))
    time.sleep(10)
    aperta_ctrl_f9()
    time.sleep(20)
    aperta_ctrl_f9()
    time.sleep(6)
    novos = [f for f in PASTA_VIDEOS.glob("*") if f not in antes]
    subprocess.run(["taskkill", "/IM", "obs64.exe"], capture_output=True)
    try:
        obs.wait(15)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/IM", "obs64.exe"], capture_output=True)
    if not novos:
        print("SEM VIDEO: o atalho Ctrl+F9 nao comecou a gravacao.")
        return 1
    for f in novos:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate", "-of", "csv=p=0", str(f)], capture_output=True, text=True, errors="replace")
        print(f"{f.stat().st_size / 1024 / 1024:.0f} MB em 20 s:", " | ".join(r.stdout.split()))
        f.unlink()
    print("video da prova apagado; a imagem nao foi olhada")
    return relatorio(base)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Estudio do OBS")
    ap.add_argument("modo", nargs="?", default="montar", choices=["montar", "desfazer", "relatorio", "provar", "atalho"])
    ap.add_argument("acao", nargs="?", choices=list(ATALHOS_KDE))
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args(argv)
    base = pasta_obs()
    try:
        if a.modo == "atalho":
            if not a.acao:
                raise Erro("diga a acao: " + ", ".join(ATALHOS_KDE))
            return atalho(a.acao)
        if a.modo == "relatorio":
            return relatorio(base)
        if a.modo == "provar":
            return prova(base)
        if a.modo == "desfazer":
            desfaz(base)
            print("OBS de volta ao perfil e as cenas de antes.")
            return 0
        print(f"Perfil {PERFIL}: {LARGURA}x{ALTURA} a {FPS} fps; colecao {COLECAO}: " + ", ".join(s["name"] for s in colecao()["scene_order"]))
        print(f"Perfil {PERFIL_AULA}: {LARGURA}x{ALTURA} a {FPS_AULA} fps; colecao {COLECAO_AULA}: " + ", ".join(s["name"] for s in colecao_aula()["scene_order"]))
        if not NO_WINDOWS:
            print("Teclas globais do KDE: " + "; ".join(f"{t} = {n}" for t, n in ATALHOS_KDE.values()))
        if not a.aplicar:
            print("Simulacao: nada foi gravado. Para montar: --aplicar")
            return 0
        if aberto():
            raise Erro("feche o OBS antes: ele regrava os arquivos ao sair")
        disp = escolhe_jbl(dispositivos_ativos())
        print("Audio:", "JBL (Game e Chat)" if "default" not in disp.values() else "padrao do Windows em parte: " + json.dumps(disp))
        aplica(base, disp=disp)
        atalhos_area_de_trabalho(pathlib.Path(__file__).resolve().parent)
        print("Pronto. Atalhos na area de trabalho. Copia do OBS anterior:", base / "copia-antes-do-estudio.zip")
        return 0
    except Erro as e:
        print("NAO FEITO:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
