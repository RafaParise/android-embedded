"""Testes do gerente do cartao (scripts/root/modulo-sd/sd-gerente.sh): roda o motor de verdade numa pasta temporaria,
com interna, cartao, bateria, cache e tela falsos. Nada toca o aparelho."""
import hashlib
import os
import subprocess
import time
import types
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "root" / "modulo-sd" / "sd-gerente.sh"
DIA = 86400


CONCHAS = ["/bin/sh"] + [c for c in ("/home/linuxbrew/.linuxbrew/bin/mksh",) if os.path.exists(c)]   # mksh = conta em 32 bits, como o A12


@pytest.fixture(params=CONCHAS, ids=lambda c: c.rsplit("/", 1)[-1])
def sd(tmp_path, request):
    interna, cartao, dados, bat = (tmp_path / n for n in ("interna", "cartao", "dados", "bat"))
    for d in (interna, cartao, dados, bat):
        d.mkdir()
    (bat / "status").write_text("Charging\n")
    (bat / "temp").write_text("300\n")
    (bat / "capacity").write_text("80\n")
    cache = tmp_path / "drop_caches"
    cache.write_text("")
    agora = int(time.time())

    def arquivo(rel, dias, conteudo=None):
        p = interna / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(conteudo if conteudo is not None else os.urandom(2048))
        t = agora - dias * DIA
        os.utime(p, (t, t))
        return p

    def roda(*args, env_extra=None, path_extra=None):
        env = {"PATH": (f"{path_extra}:" if path_extra else "") + "/usr/bin:/bin", "SD_INTERNA": str(interna),
               "SD_CARTAO": str(cartao), "SD_DADOS": str(dados), "SD_CACHE": str(cache), "SD_BATERIA": str(bat),
               "SD_AGORA": str(agora), "SD_USO_INTERNA": "50", "SD_USO_CARTAO": "50", "SD_TELA_APAGADA": "1",
               "SD_CAMERA": "0"}
        env.update(env_extra or {})
        p = subprocess.Popen([request.param, str(SCRIPT), *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        saida, _ = p.communicate(timeout=60)
        return p.returncode, saida

    def ligar():
        (dados / "modo").write_text("ligado\n")

    def diario():
        f = dados / "diario.tsv"
        return f.read_text() if f.exists() else ""

    return types.SimpleNamespace(interna=interna, cartao=cartao, dados=dados, bat=bat, cache=cache, arquivo=arquivo,
                                 roda=roda, ligar=ligar, diario=diario, agora=agora, tmp=tmp_path)


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def test_script_e_ascii_sem_cr_e_sintaxe_sh_ok():
    b = SCRIPT.read_bytes()
    assert b"\r" not in b and all(c < 128 for c in b)
    p = subprocess.Popen(["/bin/sh", "-n", str(SCRIPT)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert p.communicate(timeout=20)[0] == "" and p.returncode == 0


def test_padrao_e_simulacao_nao_move_nada_e_lista_so_o_velho(sd):
    velho = sd.arquivo("DCIM/Camera/a.jpg", 40)
    novo = sd.arquivo("DCIM/Camera/b.jpg", 2)
    rc, s = sd.roda("ciclo")
    assert rc == 0 and "SIMULACAO: levaria 1 arquivo" in s
    assert velho.exists() and novo.exists() and not any(sd.cartao.rglob("*.jpg"))
    lista = (sd.dados / "simulacao").read_text()
    assert "a.jpg" in lista and "b.jpg" not in lista


def test_ligado_e_carregando_leva_confere_apaga_e_anota(sd):
    sd.ligar()
    velho = sd.arquivo("DCIM/Camera/2026/a.jpg", 40)
    soma, mtime = md5(velho), velho.stat().st_mtime
    novo = sd.arquivo("DCIM/Camera/b.jpg", 2)
    rc, s = sd.roda("ciclo")
    destino = sd.cartao / "DCIM/Camera/2026/a.jpg"
    assert rc == 0 and "levou 1 arquivo" in s
    assert not velho.exists() and destino.exists() and md5(destino) == soma
    assert abs(destino.stat().st_mtime - mtime) < 2, "a data original vai junto (galeria em ordem)"
    assert novo.exists(), "arquivo recente fica na interna"
    assert "\tmovido" in sd.diario() and soma in sd.diario()
    assert sd.cache.read_text().strip() == "3", "descartou o cache antes de conferir"
    assert not list(sd.cartao.rglob("*.sdparcial"))


@pytest.mark.parametrize("ajuste, motivo", [
    (lambda sd: (sd.bat / "status").write_text("Discharging\n"), "nao esta carregando"),
    (lambda sd: (sd.bat / "temp").write_text("415\n"), "bateria quente"),
])
def test_sem_carga_ou_quente_nao_mexe(sd, ajuste, motivo):
    sd.ligar()
    velho = sd.arquivo("Music/x.mp3", 30)
    ajuste(sd)
    rc, s = sd.roda("ciclo")
    assert motivo in s and velho.exists() and not any(sd.cartao.rglob("x.mp3"))


def test_cartao_cheio_nao_mexe_e_tudo_fica_na_interna(sd):
    sd.ligar()
    velho = sd.arquivo("Music/m.mp3", 30)
    assert "acima de 95%" in sd.roda("ciclo", env_extra={"SD_USO_CARTAO": "96"})[1]
    assert velho.exists()


# ---- 08/12/2026 (Rafael: "sempre mandar o resto para o cartao"): com a tela acesa e em uso, carregando, roda um ciclo LEVE
def test_tela_acesa_e_em_uso_roda_leve_com_teto(sd):
    sd.ligar()
    a = sd.arquivo("Music/a.mp3", 30, os.urandom(300 * 1024))
    b = sd.arquivo("Music/b.mp3", 30, os.urandom(300 * 1024))
    rc, s = sd.roda("ciclo", env_extra={"SD_TELA_APAGADA": "0", "SD_OCIOSO_MIN": "2", "SD_MAX_KB_LEVE": "400"})
    assert rc == 0 and "leve" in s
    assert [a.exists(), b.exists()].count(False) == 1, "o teto do ciclo leve (400 KB) deixa um para a proxima"


def test_tela_acesa_sem_carga_continua_sem_rodar(sd):
    sd.ligar()
    (sd.bat / "status").write_text("Discharging\n")
    velho = sd.arquivo("Music/m.mp3", 30)
    assert "nao esta carregando" in sd.roda("ciclo", env_extra={"SD_TELA_APAGADA": "0", "SD_OCIOSO_MIN": "2"})[1]
    assert velho.exists()


def test_cartao_ausente_nao_mexe(sd):
    sd.ligar()
    velho = sd.arquivo("Music/m.mp3", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_CARTAO": str(sd.tmp / "nao-existe")})
    assert "cartao nao montado" in s and velho.exists()


def test_destino_igual_so_apaga_a_origem_e_desfazer_nao_tira_do_cartao(sd):
    sd.ligar()
    conteudo = b"mesma foto"
    o = sd.arquivo("Pictures/WhatsApp/p.png", 30, conteudo)
    d = sd.cartao / "Pictures/WhatsApp/p.png"
    d.parent.mkdir(parents=True)
    d.write_bytes(conteudo)
    sd.roda("ciclo")
    assert not o.exists() and d.read_bytes() == conteudo and "\tja_estava" in sd.diario()
    rc, s = sd.roda("desfazer")
    assert o.read_bytes() == conteudo and d.exists(), "ja estava no cartao antes: continua la"


def test_destino_diferente_ganha_sufixo_e_nada_se_perde(sd):
    sd.ligar()
    o = sd.arquivo("Movies/f.mp4", 30, b"filme novo")
    d = sd.cartao / "Movies/f.mp4"
    d.parent.mkdir(parents=True)
    d.write_bytes(b"outro filme")
    sd.roda("ciclo")
    assert d.read_bytes() == b"outro filme" and (sd.cartao / "Movies/f-sd2.mp4").read_bytes() == b"filme novo"
    assert not o.exists()


def test_copia_corrompida_fica_na_interna(sd, tmp_path):
    sd.ligar()
    o = sd.arquivo("Music/doc.mp3", 30)
    falso = tmp_path / "falso"
    falso.mkdir()
    (falso / "cp").write_text('#!/bin/sh\nprintf corrompido > "$2"\n')
    (falso / "cp").chmod(0o755)
    rc, s = sd.roda("ciclo", path_extra=str(falso))
    assert o.exists() and "levou 0 arquivo" in s and "ficaram 1" in s
    assert not any(sd.cartao.rglob("doc.mp3*")), "nem o parcial fica"
    assert "FICOU (conferencia" in (sd.dados / "log").read_text()


def test_interna_cheia_leva_mais_cedo(sd):
    sd.ligar()
    a20 = sd.arquivo("DCIM/Camera/a20.jpg", 20)
    a5 = sd.arquivo("DCIM/Camera/a5.jpg", 5)
    a2 = sd.arquivo("DCIM/Camera/a2.jpg", 2)
    sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "75"})   # 7 dias -> 4
    assert not a20.exists() and not a5.exists() and a2.exists()
    sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "90"})   # emergencia: tudo que nao mudou nos ultimos 30 min
    assert not a2.exists()


def test_escondidos_parciais_e_pastas_escondidas_ficam(sd):
    sd.ligar()
    fica = [sd.arquivo(r, 60) for r in ("DCIM/.thumbnails/t.jpg", "DCIM/Camera/.pending-1-x.jpg", "Download/a.crdownload",
                                         "Music/b.part", "DCIM/Camera/c.jpg.sdparcial", "Music/.trashed-1-y.mp3")]
    vai = sd.arquivo("Music/ok.mp3", 60)
    sd.roda("ciclo")
    assert all(f.exists() for f in fica) and not vai.exists()


def test_fora_da_lista_nunca_e_tocado(sd):
    sd.ligar()
    fica = [sd.arquivo(r, 400) for r in ("Android/data/com.x/files/a.bin", "Android/media/com.whatsapp.w4b/m.jpg",
                                          "ARENA/jogos/snes/z.sfc", "Documents/notas.txt")]
    sd.roda("ciclo")
    assert all(f.exists() for f in fica)


def test_desfazer_traz_de_volta_conferindo(sd):
    sd.ligar()
    o = sd.arquivo("Movies/r.mp4", 30)
    soma = md5(o)
    sd.roda("ciclo")
    assert not o.exists()
    rc, s = sd.roda("desfazer")
    assert "1 arquivo(s) de volta" in s and md5(o) == soma and not (sd.cartao / "Movies/r.mp4").exists()
    assert "\tdesfeito" in sd.diario()


def test_regras_conf_vence_o_padrao(sd):
    sd.ligar()
    (sd.dados / "regras.conf").write_text("# so documentos\nDocuments|Docs-antigos|10\n")
    d = sd.arquivo("Documents/n.txt", 20)
    foto = sd.arquivo("DCIM/Camera/f.jpg", 90)
    sd.roda("ciclo")
    assert (sd.cartao / "Docs-antigos/n.txt").exists() and not d.exists() and foto.exists()


def test_limite_de_arquivos_por_ciclo(sd):
    sd.ligar()
    for i in range(5):
        sd.arquivo(f"Music/{i}.mp3", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_MAX_ARQ": "2"})
    assert "levou 2 arquivo" in s and len(list((sd.interna / "Music").iterdir())) == 3


def test_trava_impede_dois_ciclos(sd):
    (sd.dados / "trava").mkdir()
    rc, s = sd.roda("ciclo")
    assert rc == 3 and "outro ciclo" in s


def test_estado_mostra_modo_e_por_que_nao_roda(sd):
    (sd.bat / "status").write_text("Discharging\n")
    rc, s = sd.roda("estado")
    assert "modo: simular" in s and "nao esta carregando" in s


# ---- sd-gerente.py (PC): a conferencia contra o backup decide se pode sair da simulacao
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("sdg", SCRIPT.parents[1] / "sd-gerente.py")
sdg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sdg)


def test_lista_da_simulacao_le_as_origens():
    t = "levaria: /storage/emulated/0/DCIM/Camera/a b.jpg -> /storage/1A2B-3C4D/DCIM/Camera/a b.jpg (10 bytes, regra DCIM/Camera: 30 dias)\n"
    assert sdg.lista_da_simulacao(t) == ["/storage/emulated/0/DCIM/Camera/a b.jpg"]


def test_conferir_backup_so_libera_com_o_mesmo_md5(tmp_path):
    o1, o2, o3 = (f"/storage/emulated/0/DCIM/Camera/{n}.jpg" for n in "abc")
    (tmp_path / "arquivos" / "DCIM" / "Camera").mkdir(parents=True)
    (tmp_path / "arquivos" / "DCIM" / "Camera" / "a.jpg").write_bytes(b"a")
    ma = hashlib.md5(b"a").hexdigest()
    manifesto = {"DCIM/Camera/a.jpg": ma, "DCIM/Camera/b.jpg": "2" * 32}
    faltam = sdg.conferir_backup([o1, o2, o3, "/outro/x"], manifesto, {o1: ma, o2: "9" * 32, o3: "3" * 32}, pasta=tmp_path)
    assert [m for _, m in faltam] == ["md5 do backup diferente do celular", "nao esta no backup do PC", "fora da memoria interna"]
    assert sdg.conferir_backup([o1], manifesto, {o1: ma}, pasta=tmp_path) == []


@pytest.mark.parametrize("texto, pode", [("level: 80\nstatus: 2\n", True), ("level: 100\nstatus: 5\n", True),
                                         ("level: 100\nstatus: 3\n", False), ("level: 2\nstatus: 2\n", False), ("", False)])
def test_trava_de_bateria(texto, pode):
    assert sdg.bateria_ok(texto)[0] is pode


def test_modulo_tem_o_que_o_magisk_pede():
    prop = (SCRIPT.parent / "module.prop").read_text()
    assert "id=a12-sd" in prop and "versionCode=" in prop
    for f in ("service.sh", "sd-gerente.sh", "module.prop"):
        b = (SCRIPT.parent / f).read_bytes()
        assert b"\r" not in b and all(c < 128 for c in b), f


def test_sem_carga_so_com_a_autorizacao_do_dia_e_50_por_cento(monkeypatch):
    monkeypatch.delenv("A12_SEM_CARGA", raising=False)
    assert not sdg.bateria_ok("level: 95\nstatus: 3\n")[0]
    monkeypatch.setenv("A12_SEM_CARGA", "2026-12-03")
    assert sdg.sem_carga_autorizada(95, hoje="2026-12-03") and not sdg.sem_carga_autorizada(49, hoje="2026-12-03")
    assert not sdg.sem_carga_autorizada(95, hoje="2026-12-04"), "autorizacao de ontem nao vale hoje"


# 03/12/2026: no A12 a restauracao pos-root zerou as datas (video de 17/10 com data de 02/12): vale a data do NOME se mais antiga
def _nome(sd, dias, molde):
    import datetime
    d = datetime.date.fromtimestamp(sd.agora) - datetime.timedelta(days=dias)
    return molde.format(d.strftime("%Y%m%d"))


@pytest.mark.parametrize("molde", ["{}_161832.mp4", "Screenshot_{}-204457_e-Titulo.jpg", "IMG-{}-WA0028.jpg", "VID_{}_220000.mp4", "PXL_{}_101010123.jpg"])
def test_data_do_nome_vence_a_data_restaurada(sd, molde):
    sd.ligar()
    velho = sd.arquivo("DCIM/Camera/" + _nome(sd, 47, molde), 0)   # data do arquivo = hoje (restaurado)
    novo = sd.arquivo("DCIM/Camera/" + _nome(sd, 5, molde), 0)
    sd.roda("ciclo")
    assert not velho.exists() and novo.exists(), molde


def test_numero_que_nao_e_data_nao_engana(sd):
    sd.ligar()
    f = sd.arquivo("Music/pedido_99999999_x.mp3", 0)
    g = sd.arquivo("Music/nota_20261399.mp3", 0)   # mes 13: nao e data
    h = sd.arquivo("Music/fatura_20991231.mp3", 0)  # futuro: ignora
    sd.roda("ciclo")
    assert f.exists() and g.exists() and h.exists()


def test_arquivo_de_3_gb_nao_estoura_a_conta_de_32_bits(sd):
    """03/12/2026: no A12 o limite de 4 GB em bytes virava 0 (mksh) e nada era levado. Arquivo esparso de 3 GB."""
    sd.ligar()
    f = sd.interna / "Movies" / "grande.mp4"
    f.parent.mkdir(parents=True)
    with open(f, "wb") as h:
        h.truncate(3 * 1024 ** 3)
    t = sd.agora - 30 * DIA
    os.utime(f, (t, t))
    rc, s = sd.roda("simular")
    assert "levaria 1 arquivo(s), 3072 MB" in s


def _esparso(caminho, mb, dias, agora):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "wb") as h:
        h.truncate(mb * 1024 * 1024)
    os.utime(caminho, (agora - dias * DIA, agora - dias * DIA))


def test_download_leva_tudo_depois_de_1_dia_menos_documento(sd):
    """08/12/2026: todo download vai ao cartao (o pedido do Rafael); documento fica na interna, que e criptografada."""
    sd.ligar()
    doc = sd.arquivo("Download/holerite.pdf", 60)
    planilha = sd.arquivo("Download/notas.XLSX", 60)
    pequeno = sd.arquivo("Download/musica.zip", 2)
    hoje = sd.arquivo("Download/novo.zip", 0)
    _esparso(sd.interna / "Download" / "instalador.iso", 60, 20, sd.agora)
    sd.roda("ciclo")
    assert doc.exists() and planilha.exists() and hoje.exists()
    assert not pequeno.exists() and (sd.cartao / "Download" / "musica.zip").exists()
    assert (sd.cartao / "Download" / "instalador.iso").exists()


def test_dashcam_interna_vai_para_dashcam_do_cartao_no_dia_seguinte(sd):
    sd.ligar()
    ontem = sd.arquivo("DCIM/OpenCamera/" + _nome(sd, 2, "VID_{}_061318.mp4"), 0)
    hoje = sd.arquivo("DCIM/OpenCamera/" + _nome(sd, 0, "VID_{}_061318.mp4"), 0)
    sd.roda("ciclo")
    assert not ontem.exists() and (sd.cartao / "Dashcam" / ontem.name).exists() and hoje.exists()


def test_pictures_do_projeto_e_gravacoes_ficam(sd):
    sd.ligar()
    fica = [sd.arquivo(r, 90) for r in ("Pictures/Papel-de-parede/p.png", "Pictures/fundo-terminal.png", "Recordings/ligacao.m4a")]
    sd.roda("ciclo")
    assert all(f.exists() for f in fica)


def test_conferir_backup_formato_real_do_copia_a12_e_arquivo_presente(tmp_path):
    """03/12/2026: o arquivos.json do copia-a12 guarda {"pc": caminho, "md5": ...}; e o arquivo TEM de existir no PC com esse md5."""
    (tmp_path / "arquivos" / "DCIM").mkdir(parents=True)
    (tmp_path / "arquivos" / "DCIM" / "a.jpg").write_bytes(b"foto")
    m = hashlib.md5(b"foto").hexdigest()
    o = "/storage/emulated/0/DCIM/a.jpg"
    man = {"DCIM/a.jpg": {"pc": "DCIM/a.jpg", "md5": m}}
    assert sdg.conferir_backup([o], man, {o: m}, pasta=tmp_path) == []
    (tmp_path / "arquivos" / "DCIM" / "a.jpg").write_bytes(b"outra")
    assert sdg.conferir_backup([o], man, {o: m}, pasta=tmp_path)[0][1] == "copia no PC diferente (ou corrompida)"
    (tmp_path / "arquivos" / "DCIM" / "a.jpg").unlink()
    assert sdg.conferir_backup([o], man, {o: m}, pasta=tmp_path)[0][1] == "arquivo do backup nao existe no PC"


def test_avisa_a_galeria_do_destino_e_da_origem(sd, tmp_path):
    """03/12/2026 no A12: 13 de 14 arquivos levados seguiam na Galeria pelo caminho velho (root grava por baixo do MediaProvider)."""
    sd.ligar()
    log = tmp_path / "am.log"
    am = tmp_path / "content"
    am.write_text(f'#!/bin/sh\necho "$*" >> "{log}"\n')
    am.chmod(0o755)
    o = sd.arquivo("Music/m.mp3", 30)
    sd.roda("ciclo", env_extra={"SD_CONTENT": str(am)})
    chamadas = log.read_text()
    assert f"--arg {sd.cartao}/Music/m.mp3" in chamadas and f"--arg {o}" in chamadas
    assert "--method scan_file" in chamadas
    log.write_text("")
    sd.roda("desfazer", env_extra={"SD_CONTENT": str(am)})
    assert f"--arg {o}" in log.read_text()


def test_log_sem_data_repetida(sd):
    sd.roda("ciclo")
    linha = (sd.dados / "log").read_text().splitlines()[-1]
    assert linha.count(":") == 2 + linha.split(" ", 2)[2].count(":"), linha


@pytest.mark.parametrize("hora_utc", [1, 2, 23])
def test_arquivo_de_hoje_nao_sai_a_noite_no_fuso_de_brasilia(sd, hora_utc):
    """03/12/2026: das 21h a meia-noite (Brasilia) ja e o dia seguinte em UTC; o arquivo com a data LOCAL de hoje
    nao pode parecer de ontem (a dashcam saia no mesmo dia)."""
    import datetime
    fuso = -3 * 3600
    agora = int(datetime.datetime(2026, 12, 4, hora_utc, 30, tzinfo=datetime.timezone.utc).timestamp())
    local_hoje = datetime.datetime.fromtimestamp(agora + fuso, datetime.timezone.utc).strftime("%Y%m%d")
    local_ontem = datetime.datetime.fromtimestamp(agora + fuso - 2 * 86400, datetime.timezone.utc).strftime("%Y%m%d")
    sd.ligar()
    hoje = sd.arquivo(f"DCIM/OpenCamera/VID_{local_hoje}_215500.mp4", 0)
    velho = sd.arquivo(f"DCIM/OpenCamera/VID_{local_ontem}_215500.mp4", 0)
    sd.roda("ciclo", env_extra={"SD_AGORA": str(agora), "SD_FUSO": str(fuso)})
    assert hoje.exists(), "o video de hoje saiu antes da hora"
    assert not velho.exists() and (sd.cartao / "Dashcam" / velho.name).exists()



# ---- 06/12/2026: a tela fica SEMPRE acesa no cabo (stay_on 7) e o gerente nunca rodava; 18 GB de dashcam lotaram a interna
def test_tela_acesa_mas_parado_ha_15_min_roda(sd):
    sd.ligar()
    velho = sd.arquivo("Music/m.mp3", 3)
    rc, s = sd.roda("ciclo", env_extra={"SD_TELA_APAGADA": "0", "SD_OCIOSO_MIN": "20"})
    assert "levou 1" in s and not velho.exists(), s


def test_emergencia_roda_fora_da_tomada_com_bateria(sd):
    sd.ligar()
    (sd.bat / "status").write_text("Discharging\n")
    v = sd.arquivo("DCIM/OpenCamera/VID_a.mp4", 0.1)          # 2 h e pouco atras
    rc, s = sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "99", "SD_TELA_APAGADA": "0", "SD_OCIOSO_MIN": "0"})
    assert "levou 1" in s and not v.exists() and (sd.cartao / "Dashcam" / "VID_a.mp4").exists(), s


def test_emergencia_com_bateria_baixa_nao_roda(sd):
    sd.ligar()
    (sd.bat / "status").write_text("Discharging\n")
    (sd.bat / "capacity").write_text("20\n")
    v = sd.arquivo("Music/m.mp3", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "99"})
    assert "nao esta carregando" in s and v.exists()


def test_arquivo_mexido_ha_pouco_fica_mesmo_na_emergencia(sd):
    sd.ligar()
    p = sd.interna / "DCIM" / "OpenCamera" / "VID_gravando.mp4"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"x" * 100)
    os.utime(p, (sd.agora - 600, sd.agora - 600))              # 10 min
    sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "99"})
    assert p.exists()


def test_open_camera_aberto_nao_disputa_o_cartao(sd):
    sd.ligar()
    v = sd.arquivo("Music/m.mp3", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_CAMERA": "1"})
    assert "camera aberta" in s and v.exists()


def test_regras_novas_deixam_a_interna_quase_vazia(sd):
    sd.ligar()
    foto8, foto6 = sd.arquivo("DCIM/Camera/f8.jpg", 8), sd.arquivo("DCIM/Camera/f6.jpg", 6)
    musica = sd.arquivo("Music/m2.mp3", 2)
    sd.roda("ciclo")
    assert not foto8.exists() and foto6.exists() and not musica.exists()



def test_ciclo_vira_evento_para_as_ias(sd):
    import json
    sp = sd.tmp / "spool"
    sp.mkdir()
    sd.ligar()
    sd.arquivo("Music/m.mp3", 30)
    sd.roda("ciclo", env_extra={"SD_SPOOL": str(sp)})
    sd.roda("ciclo", env_extra={"SD_SPOOL": str(sp), "SD_CAMERA": "1"})
    ev = [json.loads(l) for f in sp.glob("*.jsonl") for l in f.read_text().splitlines()]
    assert ev[0]["nome"] == "sd_gerente" and ev[0]["detalhe"]["acao"] == "levou" and ev[0]["detalhe"]["arquivos"] == 1
    assert ev[0]["detalhe"]["leve"] == 0
    assert ev[1]["detalhe"] == {"acao": "nao_rodou", "motivo": "camera_aberta", "interna_uso_pct": 50}


def _bin_falso(sd, camera, pidof_ok):
    b = sd.tmp / "binfalso"
    b.mkdir(exist_ok=True)
    (b / "dumpsys").write_text("#!/bin/sh\n" + (f"printf 'outra coisa\\nActive Camera Clients:\\n{camera}\\nAllowed user IDs: 0\\n'\n" if camera is not None else "exit 1\n"))
    (b / "pidof").write_text(f"#!/bin/sh\nexit {0 if pidof_ok else 1}\n")
    for f in b.iterdir():
        f.chmod(0o755)
    return b


def test_open_camera_no_fundo_sem_usar_a_camera_nao_trava_o_gerente(sd):
    """08/12/2026: processo vivo no fundo + lista de clientes ativos vazia = a camera NAO esta em uso."""
    sd.ligar()
    sd.arquivo("DCIM/Camera/a.jpg", 40)
    rc, s = sd.roda("ciclo", env_extra={"SD_CAMERA": ""}, path_extra=_bin_falso(sd, "[]", pidof_ok=True))
    assert "camera aberta" not in s, s


def test_camera_em_uso_de_verdade_segura_o_gerente(sd):
    sd.ligar()
    rc, s = sd.roda("ciclo", env_extra={"SD_CAMERA": ""},
                    path_extra=_bin_falso(sd, "[(Camera ID: 0, Cost: 100, PID: 4321, Score: 0, State: 0)]", pidof_ok=True))
    assert "camera aberta" in s, s


def test_sem_lista_da_camera_fica_o_jeito_antigo(sd):
    sd.ligar()
    rc, s = sd.roda("ciclo", env_extra={"SD_CAMERA": ""}, path_extra=_bin_falso(sd, None, pidof_ok=True))
    assert "camera aberta" in s, s
