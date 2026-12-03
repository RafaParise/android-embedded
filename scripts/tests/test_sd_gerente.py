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


@pytest.fixture
def sd(tmp_path):
    interna, cartao, dados, bat = (tmp_path / n for n in ("interna", "cartao", "dados", "bat"))
    for d in (interna, cartao, dados, bat):
        d.mkdir()
    (bat / "status").write_text("Charging\n")
    (bat / "temp").write_text("300\n")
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
               "SD_AGORA": str(agora), "SD_USO_INTERNA": "50", "SD_USO_CARTAO": "50", "SD_TELA_APAGADA": "1"}
        env.update(env_extra or {})
        p = subprocess.Popen(["/bin/sh", str(SCRIPT), *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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
    velho = sd.arquivo("Download/x.pdf", 30)
    ajuste(sd)
    rc, s = sd.roda("ciclo")
    assert motivo in s and velho.exists() and not any(sd.cartao.rglob("x.pdf"))


def test_tela_acesa_e_cartao_cheio_nao_mexem(sd):
    sd.ligar()
    velho = sd.arquivo("Music/m.mp3", 30)
    assert "tela acesa" in sd.roda("ciclo", env_extra={"SD_TELA_APAGADA": "0"})[1]
    assert "acima de 95%" in sd.roda("ciclo", env_extra={"SD_USO_CARTAO": "96"})[1]
    assert velho.exists()


def test_cartao_ausente_nao_mexe(sd):
    sd.ligar()
    velho = sd.arquivo("Music/m.mp3", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_CARTAO": str(sd.tmp / "nao-existe")})
    assert "cartao nao montado" in s and velho.exists()


def test_destino_igual_so_apaga_a_origem_e_desfazer_nao_tira_do_cartao(sd):
    sd.ligar()
    conteudo = b"mesma foto"
    o = sd.arquivo("Pictures/p.png", 30, conteudo)
    d = sd.cartao / "Pictures/p.png"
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
    o = sd.arquivo("Download/doc.pdf", 30)
    falso = tmp_path / "falso"
    falso.mkdir()
    (falso / "cp").write_text('#!/bin/sh\nprintf corrompido > "$2"\n')
    (falso / "cp").chmod(0o755)
    rc, s = sd.roda("ciclo", path_extra=str(falso))
    assert o.exists() and "levou 0 arquivo" in s and "ficaram 1" in s
    assert not any(sd.cartao.rglob("doc.pdf*")), "nem o parcial fica"
    assert "FICOU (conferencia" in (sd.dados / "log").read_text()


def test_interna_cheia_leva_mais_cedo(sd):
    sd.ligar()
    a20 = sd.arquivo("DCIM/Camera/a20.jpg", 20)
    a5 = sd.arquivo("DCIM/Camera/a5.jpg", 5)
    sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "75"})   # 30 dias -> 15
    assert not a20.exists() and a5.exists()
    sd.roda("ciclo", env_extra={"SD_USO_INTERNA": "90"})   # -> 3 dias
    assert not a5.exists()


def test_escondidos_parciais_e_pastas_escondidas_ficam(sd):
    sd.ligar()
    fica = [sd.arquivo(r, 60) for r in ("DCIM/.thumbnails/t.jpg", "DCIM/Camera/.pending-1-x.jpg", "Download/a.crdownload",
                                         "Download/b.part", "DCIM/Camera/c.jpg.sdparcial", "Download/.trashed-1-y.pdf")]
    vai = sd.arquivo("Download/ok.pdf", 60)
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
    o = sd.arquivo("Recordings/r.m4a", 30)
    soma = md5(o)
    sd.roda("ciclo")
    assert not o.exists()
    rc, s = sd.roda("desfazer")
    assert "1 arquivo(s) de volta" in s and md5(o) == soma and not (sd.cartao / "Recordings/r.m4a").exists()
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
        sd.arquivo(f"Download/{i}.bin", 30)
    rc, s = sd.roda("ciclo", env_extra={"SD_MAX_ARQ": "2"})
    assert "levou 2 arquivo" in s and len(list((sd.interna / "Download").iterdir())) == 3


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


def test_conferir_backup_so_libera_com_o_mesmo_md5():
    o1, o2, o3 = (f"/storage/emulated/0/DCIM/Camera/{n}.jpg" for n in "abc")
    manifesto = {"DCIM/Camera/a.jpg": "1" * 32, "DCIM/Camera/b.jpg": "2" * 32}
    faltam = sdg.conferir_backup([o1, o2, o3, "/outro/x"], manifesto, {o1: "1" * 32, o2: "9" * 32, o3: "3" * 32})
    assert [m for _, m in faltam] == ["md5 do backup diferente do celular", "nao esta no backup do PC", "fora da memoria interna"]
    assert sdg.conferir_backup([o1], manifesto, {o1: "1" * 32}) == []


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
