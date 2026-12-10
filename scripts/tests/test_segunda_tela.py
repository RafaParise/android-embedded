"""Testes do segunda-tela.py com adb, tailscale, scrcpy e sc FALSOS (nada abre e nenhum aparelho e tocado)."""
import importlib.util
import json
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "segunda-tela.py"


class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


@pytest.fixture
def m(tmp_path):
    spec = importlib.util.spec_from_file_location("segunda_tela", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.LINUX = False  # 30/11/2026: estes cenarios sao os do Sunshine do Windows (o PC agora roda Linux)
    e = {"cabo": True, "tcp": False, "sunshine": None, "chamadas": []}
    mod.estado = e

    def falso(cmd, **kw):
        e["chamadas"].append(cmd)
        if cmd[:2] == ["tailscale", "status"]:
            return R(0, json.dumps({"Peer": {"x": {"HostName": "samsung-a12", "TailscaleIPs": ["100.99.1.2"]}}}))
        if cmd[:2] == ["adb", "devices"]:
            ls = ["List of devices attached"] + (["RQ8\tdevice"] if e["cabo"] else []) + (["100.99.1.2:5555\tdevice"] if e["tcp"] else [])
            return R(0, "\n".join(ls) + "\n")
        if cmd[:2] == ["adb", "connect"]:
            e["tcp"] = True
            return R(0, "connected")
        if cmd[:2] == ["adb", "disconnect"]:
            e["tcp"] = False
            return R(0, "")
        if cmd[3:] == ["shell", "getprop service.adb.tcp.port"]:
            return R(0, "5555")   # a porta sem fio ja aberta: o teste nao reinicia o adb do celular
        if cmd[3:] == ["shell", "getprop ro.serialno"]:
            return R(0, "SERIAL0001\n")  # 29/11/2026: o adb-remoto confere que o aparelho de rede e' o A12
        if cmd[3:] == ["shell", "getprop ro.product.model"]:
            return R(0, "SM-A125M\n")  # 09/12/2026: o cabo so conta se o modelo for o do A12 (Redmi no cabo nao)
        if cmd[3:5] == ["shell", "wm"] and cmd[5] == "size":   # o celular falso guarda o tamanho forcado
            if len(cmd) == 6:
                return R(0, "Physical size: 720x1600" + ("\nOverride size: %s" % e["forcado"] if e.get("forcado") else ""))
            e["forcado"] = None if cmd[6] == "reset" else cmd[6]
            return R(0, "")
        if cmd[:2] == ["sc", "query"]:
            if e["sunshine"] is None:
                return R(1060, "nao existe")
            return R(0, "STATE: 4 RUNNING" if e["sunshine"] else "STATE: 1 STOPPED")
        return R(0, "")
    mod._executa = falso

    class Feito:  # o scrcpy falso ja terminou quando volta (o Espelho so olha o codigo de saida)
        def __init__(self, r):
            self.returncode = r.returncode

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            return self.returncode

        def terminate(self):
            pass
    mod._inicia = lambda cmd, **kw: Feito(mod._executa(cmd, **kw))
    mod.scrcpy = lambda: "scrcpy.exe"
    mod.tamanho_monitor = lambda: (1440, 900)
    mod.MARCA = tmp_path / "preencher.marca"
    mod.SUNSHINE_CONF = tmp_path / "sunshine.conf"   # o Sunshine de verdade fica em paz
    mod.SUNSHINE_CONF.write_text("output_name = {x}\n", encoding="utf-8")
    mod.COPIA_CONF = tmp_path / "sunshine.conf.original"
    mod.VIGIA_TV_LOG = tmp_path / "vigia-tv.log"   # o registro de verdade fica em paz
    mod.INTERVALO = 0.01
    mod.onde_esta = lambda titulo: None  # sem janela real: a vigia nao faz nada nos testes antigos
    mod.monitores = lambda: [
        {"nome": "DISPLAY1", "x": 0, "y": 0, "w": 1440, "h": 900, "principal": True, "tv": False, "virtual": False},
        {"nome": "DISPLAY8", "x": 1440, "y": 0, "w": 1920, "h": 1080, "principal": False, "tv": True, "virtual": False}]
    return mod


def scrcpys(m):
    return [c for c in m.estado["chamadas"] if c[0] == "scrcpy.exe"]


def test_celular_pelo_cabo(m):
    assert m.main(["celular"]) == 0
    (c,) = scrcpys(m)
    assert c[1:3] == ["-s", "RQ8"] and "--stay-awake" in c


def test_nunca_apaga_a_tela_do_celular(m):
    m.main(["celular"])
    m.main(["extra"])
    for c in scrcpys(m):
        assert not [a for a in c if "turn-screen-off" in a or a == "-S"]


def test_sem_cabo_vai_pela_tailscale_e_solta(m):
    m.estado["cabo"] = False
    assert m.main(["celular", "--leve"]) == 0
    (c,) = scrcpys(m)
    assert c[1:3] == ["-s", "100.99.1.2:5555"] and "--video-bit-rate=2M" in c and "--stay-awake" not in c
    assert m.estado["chamadas"][-1] == ["adb", "disconnect", "100.99.1.2:5555"]


def test_extra_cria_tela_nova_com_app(m):
    assert m.main(["extra", "--app", "org.fossify.notes"]) == 0
    (c,) = scrcpys(m)
    assert "--new-display=1440x900/160" in c and "--start-app=org.fossify.notes" in c


def test_extra_padrao_abre_o_navegador(m):
    m.main(["extra"])
    assert "--start-app=org.fossify.notes" in scrcpys(m)[0]  # o Fennec fica preto na tela virtual (05/11)


@pytest.mark.parametrize("ruim", ["a;b", "x y", "../z", ""])
def test_app_com_nome_estranho_e_recusado(m, ruim):
    assert m.main(["extra", "--app", ruim]) == 2
    assert not scrcpys(m)


def test_pc_sem_sunshine_manda_instalar(m, capsys):
    assert m.main(["pc"]) == 2
    assert "segunda-tela-instalar.cmd" in capsys.readouterr().out


def test_pc_liga_o_sunshine_parado(m):
    m.estado["sunshine"] = False
    assert m.main(["pc"]) == 0
    assert ["sc", "start", "SunshineService"] in m.estado["chamadas"]


def test_sem_conexao_nao_abre(m):
    m.estado["cabo"] = False

    antigo = m._executa

    def recusa(cmd, **kw):
        if cmd[:2] == ["adb", "connect"]:
            m.estado["chamadas"].append(cmd)
            return R(1, "failed")
        return antigo(cmd, **kw)
    m._executa = recusa
    assert m.main(["celular"]) == 1
    assert not scrcpys(m)


def test_menu_tela_extra_pergunta_o_app(m, monkeypatch):
    respostas = iter(["2", "4"])
    monkeypatch.setattr("builtins.input", lambda *_: next(respostas))
    chamado = {}
    monkeypatch.setattr(m, "extra", lambda app, leve: chamado.setdefault("app", app) and 0)
    m.menu()
    assert chamado["app"] == "com.termux"


def test_escolha_invalida_cai_no_padrao(m, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *_: "99")
    assert m.escolhe_app() == m.APP_PADRAO == "org.fossify.notes"


def wms(m):
    """So as MUDANCAS de tamanho (wm size WxH / reset); as consultas `wm size` ficam de fora (desde 12/11 toda abertura
    e o `normal` consultam o tamanho forcado de verdade)."""
    return [c[4:] for c in m.estado["chamadas"] if c[:1] == ["adb"] and c[3:5] == ["shell", "wm"] and len(c) > 6]


def test_forma_para_16x9_e_16x10():
    import importlib.util as iu
    spec = iu.spec_from_file_location("st", SCRIPT)
    mod = iu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.forma_para((720, 1600), 1920, 1080) == (720, 1280)
    assert mod.forma_para((720, 1600), 1440, 900) == (720, 1152)
    assert mod.forma_para((720, 1600), 1080, 1920) == (720, 1280)  # monitor em pe: mesma proporcao
    assert mod.forma_para((720, 1600), 3440, 1440) is None  # monitor mais comprido que o celular: nada a mudar
    assert mod.forma_para(None, 1920, 1080) is None


def test_alvo_e_a_tv_e_nunca_o_virtual(m):
    tv = {"nome": "TV", "x": 9, "y": 0, "w": 1920, "h": 1080, "principal": False, "tv": True, "virtual": False}
    vir = {"nome": "V", "x": 0, "y": 0, "w": 1600, "h": 720, "principal": True, "tv": False, "virtual": True}
    pri = {"nome": "P", "x": 0, "y": 0, "w": 1440, "h": 900, "principal": True, "tv": False, "virtual": False}
    assert m.monitor_alvo([pri, vir, tv])["nome"] == "TV"
    assert m.monitor_alvo([vir, pri])["nome"] == "P"
    assert m.monitor_alvo([vir]) is None


def test_preencher_muda_o_tamanho_e_volta_depois_do_scrcpy(m):
    assert m.main(["celular", "--preencher"]) == 0
    (c,) = scrcpys(m)
    assert "--fullscreen" in c and "--window-x=1480" in c and "--window-y=40" in c
    ordem = [x for x in m.estado["chamadas"] if x[0] == "scrcpy.exe" or (x[3:5] == ["shell", "wm"] and len(x) > 6)]
    assert [x[4:] if x[0] == "adb" else "scrcpy" for x in ordem] == [
        ["wm", "size", "720x1280"], "scrcpy", ["wm", "size", "reset"]]
    assert not m.MARCA.exists() and m.estado["forcado"] is None


def test_preencher_volta_mesmo_se_o_scrcpy_falhar(m):
    antigo = m._executa

    def quebra(cmd, **kw):
        if cmd[0] == "scrcpy.exe":
            raise OSError("caiu")
        return antigo(cmd, **kw)
    m._executa = quebra
    with pytest.raises(OSError):
        m.main(["celular", "--preencher"])
    assert wms(m)[-1] == ["wm", "size", "reset"] and not m.MARCA.exists()


def test_preencher_pela_tailscale_volta_antes_de_soltar(m):
    m.estado["cabo"] = False
    m.main(["celular", "--preencher"])
    ch = m.estado["chamadas"]
    reset = max(i for i, c in enumerate(ch) if c[-1:] == ["reset"])
    solta = max(i for i, c in enumerate(ch) if c[:2] == ["adb", "disconnect"])
    assert reset < solta


def test_sem_preencher_nao_mexe_no_tamanho(m):
    m.main(["celular"])
    assert wms(m) == []
    assert "--fullscreen" not in scrcpys(m)[0]


def test_marca_esquecida_e_desfeita_na_proxima_vez(m):
    m.MARCA.write_text("720x1280")
    m.main(["celular"])
    assert wms(m) == [["wm", "size", "reset"]] and not m.MARCA.exists()


def test_normal_desfaz(m):
    assert m.main(["normal"]) == 0
    assert wms(m) == [["wm", "size", "reset"]]


def test_tamanho_forcado_de_verdade_e_desfeito_mesmo_sem_marca(m):
    """12/11/2026: o A12 ficou em 720x960 (meia tela preta) com a marca ja apagada; agora a abertura e o `normal`
    olham o Override size real do celular, nao so a marca."""
    m.estado["forcado"] = "720x960"
    m.main(["celular"])
    assert wms(m) == [["wm", "size", "reset"]] and m.estado["forcado"] is None


def test_normal_avisa_quando_o_reset_nao_pega(m, capsys):
    antigo = m._executa

    def teimoso(cmd, **kw):
        if cmd[-1:] == ["reset"]:
            return antigo(cmd[:-1] + ["720x960"], **kw)   # o reset "nao pega": o celular segue forcado
        return antigo(cmd, **kw)
    m.estado["forcado"] = "720x960"
    m.MARCA.write_text("720x960")
    m._executa = teimoso
    assert m.main(["normal"]) == 1
    assert "continua forcada em 720x960" in capsys.readouterr().out and m.MARCA.exists()


def test_menu_6_preenche(m, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *_: "6")
    m.main([])
    assert "--fullscreen" in scrcpys(m)[0]


class Parar:
    """Evento falso: deixa a vigia dar N olhadas e para."""
    def __init__(self, n):
        self.n = n

    def wait(self, _):
        self.n -= 1
        return self.n < 0


PC = {"hwnd": 1, "tv": False, "virtual": False, "cheia": False, "w": 1440, "h": 900}
PC_CHEIA = dict(PC, cheia=True)
TV = {"hwnd": 1, "tv": True, "virtual": False, "cheia": False, "w": 1920, "h": 1080}
TV_CHEIA = dict(TV, cheia=True)


def roda_vigia(m, posicoes, cheia_ok=True, redimensiona=True):
    fila = list(posicoes)
    m.onde_esta = lambda titulo: fila.pop(0) if fila else None
    pedidos = []
    m.poe_tela_cheia = lambda hwnd: pedidos.append(hwnd) or cheia_ok
    a = m.Ajuste("RQ8")
    m.vigia(a, Parar(len(posicoes)), redimensiona=redimensiona)
    return a, pedidos


def test_so_espelho_a_vigia_so_poe_tela_cheia_e_nao_mexe_no_celular(m):
    """--so-espelho (12/11/2026): nunca muda a tela do celular; na TV so pede tela cheia (com faixas)."""
    a, pedidos = roda_vigia(m, [PC, TV, TV_CHEIA, PC], redimensiona=False)
    assert pedidos == [1] and wms(m) == [] and a.atual is None and not m.MARCA.exists()


def test_quer_tamanho(m):
    f = (720, 1600)
    assert m.quer_tamanho(f, None) is None
    assert m.quer_tamanho(f, PC) is None
    assert m.quer_tamanho(f, PC_CHEIA) == (720, 1152)
    assert m.quer_tamanho(f, TV) == (720, 1280)
    assert m.quer_tamanho(f, dict(TV_CHEIA, virtual=True)) is None


def test_janela_vai_para_a_tv_e_volta(m):
    a, pedidos = roda_vigia(m, [PC, TV, TV_CHEIA, TV_CHEIA, PC])
    assert pedidos == [1]  # tela cheia pedida UMA vez na chegada
    assert wms(m) == [["wm", "size", "720x1280"], ["wm", "size", "reset"]]
    assert a.atual is None and not m.MARCA.exists()


def test_sai_da_tela_cheia_na_tv_e_nao_e_forcado_de_novo(m):
    a, pedidos = roda_vigia(m, [TV, TV_CHEIA, TV, TV])
    assert pedidos == [1] and a.atual == (720, 1280)


def test_tela_cheia_recusada_avisa_e_preenche_mesmo_assim(m, capsys):
    a, pedidos = roda_vigia(m, [TV], cheia_ok=False)
    assert "Alt+F" in capsys.readouterr().out and a.atual == (720, 1280)


def test_tela_cheia_no_monitor_do_pc_tambem_preenche(m):
    a, pedidos = roda_vigia(m, [PC_CHEIA])
    assert pedidos == [] and a.atual == (720, 1152)


def test_fechar_a_janela_desfaz_o_que_a_vigia_fez(m):
    fila = [TV_CHEIA]
    m.onde_esta = lambda titulo: fila.pop(0) if fila else None
    m.poe_tela_cheia = lambda hwnd: True
    antigo = m._executa

    def lento(cmd, **kw):  # o scrcpy fica aberto um pouco, para a vigia olhar
        if cmd[0] == "scrcpy.exe":
            import time
            time.sleep(0.2)
        return antigo(cmd, **kw)
    m._executa = lento
    m.main(["celular"])   # o padrao: na TV o celular toma a proporcao dela, e volta ao fechar
    assert wms(m)[-2:] == [["wm", "size", "720x1280"], ["wm", "size", "reset"]] and not m.MARCA.exists()


def test_so_espelho_pela_linha_de_comando_nao_mexe_no_celular(m):
    fila = [TV_CHEIA, TV_CHEIA]
    m.onde_esta = lambda titulo: fila.pop(0) if fila else None
    m.poe_tela_cheia = lambda hwnd: True
    antigo = m._executa

    def lento(cmd, **kw):
        if cmd[0] == "scrcpy.exe":
            import time
            time.sleep(0.2)
        return antigo(cmd, **kw)
    m._executa = lento
    m.main(["celular", "--so-espelho"])
    assert wms(m) == [] and not m.MARCA.exists()


def test_melhor_modo_16x9_e_a_tv_em_4x3(m):
    """12/11/2026: a TV sem fio do Windows entrou em 1024x768 (barras pretas); o script escolhe 1920x1080@60."""
    modos = [(1920, 1200, 30), (1920, 1080, 60), (1920, 1080, 30), (1600, 1200, 60), (1024, 768, 60)]
    assert m.melhor_modo_16x9(modos) == (1920, 1080, 60)
    assert m.melhor_modo_16x9([(1600, 1200, 60), (1024, 768, 60)]) is None
    assert m.e_16x9(1920, 1080) and m.e_16x9(1280, 720) and not m.e_16x9(1024, 768) and not m.e_16x9(1920, 1200)


def test_ajustar_tvs_so_mexe_na_tv_fora_de_16x9(m):
    trocas = []
    m.modos_da_tela = lambda nome: ([(1920, 1080, 60), (1024, 768, 60)], (1024, 768, 60))
    m.mudar_resolucao = lambda nome, w, h, hz: trocas.append((nome, w, h, hz)) or True
    lista = [{"nome": "PC", "x": 0, "y": 0, "w": 1440, "h": 900, "principal": True, "tv": False, "virtual": False},
             {"nome": "TV", "x": 1440, "y": 0, "w": 1024, "h": 768, "principal": False, "tv": True, "virtual": False},
             {"nome": "TV2", "x": 0, "y": 0, "w": 1920, "h": 1080, "principal": False, "tv": True, "virtual": False}]
    feitos = m.ajustar_tvs(lista)
    assert trocas == [("TV", 1920, 1080, 60)] and feitos == [("TV", (1024, 768), (1920, 1080, 60), True)]


def test_vigia_tv_estende_quando_a_tv_esta_duplicada_e_depois_ajusta(m):
    """12/11/2026: no modo DUPLICAR o monitor do PC e a TV dividem 1024x768 (barras nos dois); o vigia estende e,
    na volta seguinte, poe a TV em 16:9."""
    chamadas = []
    m.estender_telas = lambda: chamadas.append("estender") or True
    m.modos_da_tela = lambda nome: ([(1920, 1080, 60), (1024, 768, 60)], (1024, 768, 60))
    m.mudar_resolucao = lambda nome, w, h, hz: chamadas.append((nome, w, h, hz)) or True
    m.time.sleep = lambda s: None
    dup = [{"nome": "D1", "x": 0, "y": 0, "w": 1024, "h": 768, "principal": True, "tv": True, "virtual": False, "monitores": 2}]
    assert m.vigia_tv_uma_volta(dup) == [("estender", True)]
    ext = [{"nome": "D1", "x": 0, "y": 0, "w": 1440, "h": 900, "principal": True, "tv": False, "virtual": False, "monitores": 1},
           {"nome": "D7", "x": 1440, "y": 0, "w": 1024, "h": 768, "principal": False, "tv": True, "virtual": False, "monitores": 1}]
    assert m.vigia_tv_uma_volta(ext) == [("D7", True)]
    assert chamadas == ["estender", ("D7", 1920, 1080, 60)]
    assert m.vigia_tv_uma_volta(ext[:1]) == []   # sem TV: nao faz nada


def test_cabo_solto_no_meio_segue_pela_tailscale(m):
    """12/11/2026: comecou no cabo, o cabo saiu (o scrcpy sai com 2): reabre pela Tailscale sozinho, sem --stay-awake."""
    saidas = [2, 0]
    antigo = m._executa

    def cai_uma_vez(cmd, **kw):
        if cmd[0] == "scrcpy.exe":
            m.estado["chamadas"].append(cmd)
            if saidas[0] == 2:
                m.estado["cabo"] = False   # o cabo saiu
            return m.R(saidas.pop(0), "") if hasattr(m, "R") else type("R", (), {"returncode": saidas.pop(0)})()
        return antigo(cmd, **kw)
    m._executa = cai_uma_vez
    assert m.main(["celular"]) == 0
    c1, c2 = scrcpys(m)
    assert c1[1:3] == ["-s", "RQ8"] and "--stay-awake" in c1
    assert c2[1:3] == ["-s", "100.99.1.2:5555"] and "--stay-awake" not in c2



def test_pc_ajusta_o_teto_pela_conexao_e_guarda_o_original(m):
    m.estado["sunshine"] = True
    assert m.main(["pc"]) == 0
    conf = m.SUNSHINE_CONF.read_text(encoding="utf-8")
    assert "output_name = {x}" in conf and "max_bitrate = 15000" in conf and "amd_enforce_hrd = enabled" in conf  # cabo = usb
    assert m.COPIA_CONF.read_text(encoding="utf-8") == "output_name = {x}\n"
    assert ["sc", "start", "SunshineService"] in m.estado["chamadas"]


def test_perfil_igual_nao_reinicia_e_transmitindo_nao_derruba(m):
    m.aplicar_perfil("dados")
    m.estado["chamadas"].clear()
    assert m.aplicar_perfil("dados")[0] is False and m.estado["chamadas"] == []
    (m.SUNSHINE_CONF.with_name("sunshine.log")).write_text("x CLIENT CONNECTED\n", encoding="utf-8")
    mudou, msg = m.aplicar_perfil("wifi")
    assert mudou and "vale ao sair" in msg and ["sc", "stop", "SunshineService"] not in m.estado["chamadas"]
    assert m.COPIA_CONF.read_text(encoding="utf-8") == "output_name = {x}\n", "a copia e sempre a original"


def test_sem_cabo_le_a_conexao_do_celular(m):
    m.estado["cabo"] = False
    assert m.caminho_do_celular("100.99.1.2:5555") == "dados"
    antigo = m._executa
    m._executa = lambda cmd, **kw: m.estado.__class__ and (type("R", (), {"returncode": 0, "stdout": "1", "stderr": ""})()
                                                            if "dumpsys" in " ".join(cmd) else antigo(cmd, **kw))
    assert m.caminho_do_celular("100.99.1.2:5555") == "wifi"


def test_so_pelo_cabo_cria_e_desfaz_a_regra(m):
    m.so_pelo_cabo(True)
    cmds = [" ".join(c) for c in m.estado["chamadas"] if c[0] == "powershell"]
    assert any("New-NetFirewallRule" in c and "-InterfaceAlias 'Wi-Fi'" in c and "Block" in c for c in cmds)
    m.estado["chamadas"].clear()
    m.so_pelo_cabo(False)
    cmds = [" ".join(c) for c in m.estado["chamadas"] if c[0] == "powershell"]
    assert any("Remove-NetFirewallRule" in c for c in cmds) and not any("New-NetFirewallRule" in c for c in cmds)


def _tela(nome, w, h, virtual=False, monitores=1, tv=False, principal=False):
    return {"nome": nome, "x": 0, "y": 0, "w": w, "h": h, "principal": principal, "tv": tv, "virtual": virtual, "monitores": monitores}


def test_monitor_do_celular_volta_ao_tamanho_depois_de_duplicar(m):
    feitos = []
    m.modos_da_tela = lambda nome: ([(1920, 1080, 60), (1600, 720, 60)], None)
    m.mudar_resolucao = lambda nome, w, h, hz: feitos.append((nome, w, h, hz)) or True
    lista = [_tela("D1", 1920, 1080, principal=True), _tela("D9", 1920, 1080, virtual=True)]
    assert m.vigia_celular_uma_volta(lista) == [("celular-tamanho", True)]
    assert feitos == [("D9", 1600, 720, 60)]
    assert m.vigia_celular_uma_volta([_tela("D1", 1920, 1080, principal=True), _tela("D9", 1600, 720, virtual=True)]) == []


def test_celular_duplicado_sozinho_volta_a_estender(m):
    m.estender_telas = lambda: True
    lista = [_tela("D9", 1920, 1080, virtual=True, monitores=2, principal=True), _tela("D8", 1920, 1080, tv=True)]
    assert m.vigia_celular_uma_volta(lista) == [("celular-estender", True)]
    assert m.vigia_celular_uma_volta([_tela("D1", 1920, 1080)]) == [], "sem o celular nao faz nada"


def test_sunshine_preso_no_monitor_1_refaz_a_sessao_uma_vez(m):
    feitos = []
    m.reiniciar_sessao_moonlight = lambda: feitos.append("sessao") or True
    log = m.SUNSHINE_CONF.with_name("sunshine.log")
    linhas = lambda *xs: log.write_text(chr(10).join(xs) + chr(10), encoding="utf-8")
    linhas("CLIENT CONNECTED", "Capture size : 1600x720", "Desktop resolution [1440x900]")
    lista = [_tela("D1", 1440, 900, principal=True), _tela("D9", 1600, 720, virtual=True)]
    assert m.vigia_celular_uma_volta(lista) == [("celular-sessao", True)] and feitos == ["sessao"]
    assert m.vigia_celular_uma_volta(lista) == [] and feitos == ["sessao"], "uma vez por sessao, nunca em laco"
    linhas("x", "CLIENT CONNECTED", "Desktop resolution [1440x900]", "Capture size : 1600x720")
    assert m.vigia_celular_uma_volta(lista) == [], "capturando o celular: nada a fazer"
    linhas("CLIENT CONNECTED", "Desktop resolution [1440x900]", "CLIENT DISCONNECTED")
    assert m.vigia_celular_uma_volta(lista) == [], "sem sessao: nada a fazer"


def test_tela_claude_desligada_nunca_fotografa_a_tela_do_celular(m, tmp_path, capsys):
    m.TELA_CLAUDE = tmp_path / "tela-claude.txt"   # nao existe = desligada
    assert m.tela_claude_foto(str(tmp_path / "f.png")) == 1
    assert "desligada" in capsys.readouterr().out
    assert not any("screencap" in " ".join(c) for c in m.estado["chamadas"])
