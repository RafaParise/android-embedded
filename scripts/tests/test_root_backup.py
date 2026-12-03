"""root/backup-root.py e root/pos-root.py: travas (so leitura de particao, nomes seguros, sem root = codigo 3),
simulacao que nao muda nada e a conferencia. O adb nunca e aberto: todo subprocess e falso."""
import hashlib
import io
import json
import subprocess
import tarfile

import pytest

# by-name real do A12 (lido em 01/12, so leitura)
BY_NAME = ("boot boot_para bota btd cache dtbo efs efuse expdb frp gz1 keydata keyrefuge lk md1img md_udc metadata misc "
           "mmcblk0 mmcblk0boot0 mmcblk0boot1 nvcfg nvdata nvram omr optics para param persistent prism proinfo protect1 "
           "protect2 recovery reserved scp1 sec1 sec_efs seccfg spmfw spu sspm_1 steady super tee1 tzar uh up_param "
           "userdata vbmeta vbmeta_samsung vbmeta_vendor").split()


@pytest.fixture
def b(importa_script):
    return importa_script("root/backup-root.py")


@pytest.fixture
def pr(importa_script):
    return importa_script("root/pos-root.py")


class Resp:
    def __init__(self, out="", cod=0, err=""):
        self.returncode, self.stdout, self.stderr = cod, out.encode(), err.encode()


def adb_falso(monkeypatch, mod, respostas, root=True):
    """Troca o subprocess.run do modulo: responde pelo primeiro trecho que casar e registra cada comando."""
    chamadas = []

    def run(cmd, **kw):
        texto = " ".join(cmd)
        chamadas.append(texto)
        if "id -u" in texto:
            return Resp("0\n") if root else Resp("", 127, "/system/bin/sh: su: inaccessible or not found")
        for trecho, out in respostas.items():
            if trecho in texto:
                return Resp(out)
        return Resp("")

    monkeypatch.setattr(mod.subprocess, "run", run)
    return chamadas


# --- nomes e comandos ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ruim", ["", "semponto", "a.b;reboot", "a.b c", "a.b'x", "../a.b", "a.b/c", "a.b$(id)"])
def test_pacote_com_caractere_perigoso_e_recusado(b, ruim):
    with pytest.raises(ValueError):
        b.valida_pacote(ruim)


def test_particoes_tira_userdata_super_cache_e_disco_inteiro(b):
    entra, fora = b.particoes_a_copiar(BY_NAME)
    assert set(fora) == {"userdata", "super", "cache", "mmcblk0", "mmcblk0boot0", "mmcblk0boot1"}
    for essencial in b.PARTICOES_ESSENCIAIS:
        assert essencial in entra
    assert "vbmeta_samsung" in entra and "vbmeta_vendor" in entra


def test_particao_com_nome_estranho_fica_fora(b):
    entra, fora = b.particoes_a_copiar(["boot", "x;dd", "a b"])
    assert entra == ["boot"] and set(fora) == {"x;dd", "a b"}


@pytest.mark.parametrize("nome", [n for n in BY_NAME])
def test_comando_de_particao_so_le(b, nome):
    cmd = b.comando_leitura_particao(nome)
    assert cmd.startswith("dd if=/dev/block/by-name/%s " % nome)
    assert "of=" not in cmd


@pytest.mark.parametrize("ruim", ["boot of=/dev/block/by-name/boot", "../boot", "boot;reboot"])
def test_comando_de_particao_recusa_nome_ruim(b, ruim):
    with pytest.raises(ValueError):
        b.comando_leitura_particao(ruim)


def test_nenhum_comando_do_script_escreve_em_particao(b):
    texto = open(b.__file__, encoding="utf-8").read()
    assert "of=/dev" not in texto and "of=$" not in texto
    assert "flash" not in texto.lower()  # nenhuma gravacao de imagem


def test_tar_do_app_tira_cache_e_lib(b):
    cmd = b.comando_tar_app("org.exemplo.app", ["/data/data/org.exemplo.app", "/data/user_de/0/org.exemplo.app"])
    assert cmd.startswith("tar -czf - -C / ")
    for sub in ("cache", "code_cache", "lib"):
        assert "--exclude=data/data/org.exemplo.app/%s" % sub in cmd
        assert "--exclude=data/user_de/0/org.exemplo.app/%s" % sub in cmd
    assert cmd.endswith("data/data/org.exemplo.app data/user_de/0/org.exemplo.app")


def test_tar_sem_pasta_recusa(b):
    with pytest.raises(ValueError):
        b.comando_tar_app("org.exemplo.app", [])


def test_gid_do_cache(b):
    assert b.gid_cache(10123) == 20123
    assert b.gid_cache(1010123) == 20123   # usuario 10, mesmo appId


def test_restaurar_corrige_dono_sem_seguir_link_e_roda_restorecon(b):
    cmds = b.comandos_restaurar_app("org.exemplo.app", 10200, "/data/local/tmp/x.tar.gz")
    assert cmds[0] == "tar -xzf /data/local/tmp/x.tar.gz -C /"
    tudo = "\n".join(cmds)
    assert "-path /data/data/org.exemplo.app/lib -prune" in tudo
    assert "chown -h 10200:10200" in tudo and "chown -R 10200:20200" in tudo
    assert tudo.count("restorecon -RF") == 2
    assert cmds[-1] == "rm -f /data/local/tmp/x.tar.gz"


@pytest.mark.parametrize("uid", [0, 1000, 9999, "10200", None])
def test_restaurar_recusa_uid_de_sistema(b, uid):
    with pytest.raises(ValueError):
        b.comandos_restaurar_app("org.exemplo.app", uid, "/data/local/tmp/x.tar.gz")


def test_meta_le_dono_modo_e_selinux(b):
    t = "/data/data/a.b|10200|10200|700|u:object_r:app_data_file:s0:c200,c256,c512,c768\nlixo\n"
    assert b.le_meta_stat(t) == {"/data/data/a.b": {"uid": 10200, "gid": 10200, "modo": "700",
                                                    "selinux": "u:object_r:app_data_file:s0:c200,c256,c512,c768"}}


def test_risco_banco_governo_whatsapp(b):
    for p in ("br.gov.meugovbr", "com.whatsapp", "com.whatsapp.w4b", "com.santander.app", "br.com.bradesco.next",
              "br.gov.sp.educacao.sed.android"):
        assert b.em_risco(p)
    for p in ("app.organicmaps", "org.fossify.gallery", "com.termux"):
        assert not b.em_risco(p)


def test_denylist_do_pos_root_e_risco_no_backup(b, pr):
    assert all(b.em_risco(p) for p in pr.DENYLIST)


def test_filtra_so(b):
    assert b.filtra_pacotes(["a.b", "c.d"], "c.d, x.y") == ["c.d"]
    with pytest.raises(ValueError):
        b.filtra_pacotes(["a.b"], "a.b;rm")


# --- sem root -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sub", [["apps"], ["apps", "--aplicar"], ["particoes", "--aplicar"], ["restaurar-apps", "--aplicar"]])
def test_sem_root_codigo_3_e_nada_mais(b, monkeypatch, capsys, sub):
    chamadas = adb_falso(monkeypatch, b, {}, root=False)
    assert b.main(sub + ["--serial", "10.0.10.50:5555"]) == 3
    assert "precisa de root (etapa 2)" in capsys.readouterr().out
    assert len(chamadas) == 1 and "-s 10.0.10.50:5555 shell su -c 'id -u'" in chamadas[0]


# --- simulacao ----------------------------------------------------------------------------------------------------------
def test_simulacao_de_apps_nao_para_app_nem_grava(b, monkeypatch, tmp_path, capsys):
    chamadas = adb_falso(monkeypatch, b, {"pm list packages -3": "package:app.organicmaps\npackage:com.whatsapp.w4b\n"})
    assert b.main(["apps", "--pasta", str(tmp_path / "bk")]) == 0
    out = capsys.readouterr().out
    assert "SIMULACAO" in out and "RISCO" in out
    assert not (tmp_path / "bk").exists()
    assert not any("force-stop" in c or "exec-out" in c or "tar " in c for c in chamadas)


def test_simulacao_de_particoes_nao_le_bloco(b, monkeypatch, tmp_path, capsys):
    chamadas = adb_falso(monkeypatch, b, {"ls /dev/block/by-name": " ".join(BY_NAME)})
    assert b.main(["particoes", "--pasta", str(tmp_path / "bk")]) == 0
    out = capsys.readouterr().out
    assert "userdata" in out.split("ficam fora:")[1] and "SIMULACAO" in out
    assert not any("dd " in c or "sha256sum" in c for c in chamadas)
    assert not (tmp_path / "bk").exists()


def test_simulacao_de_restaurar_pula_risco(b, monkeypatch, tmp_path, capsys):
    pasta = tmp_path / "bk"
    pasta.mkdir()
    (pasta / "manifesto.json").write_text(json.dumps({"apps": {
        "app.organicmaps": {"arquivo": "apps/app.organicmaps/dados.tar.gz", "sha256": "x"},
        "com.whatsapp.w4b": {"arquivo": "apps/com.whatsapp.w4b/dados.tar.gz", "sha256": "y"}}, "particoes": {}}))
    chamadas = adb_falso(monkeypatch, b, {})
    assert b.main(["restaurar-apps", "--pasta", str(pasta)]) == 0
    out = capsys.readouterr().out
    assert "fora (banco/governo/WhatsApp" in out and "com.whatsapp.w4b" in out.split("fora (")[1]
    assert len(chamadas) == 1   # so o teste de root
    assert not any(p.name.startswith("desfazer") for p in pasta.iterdir())


# --- copia e conferencia ------------------------------------------------------------------------------------------------
def tar_gz(itens):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for nome, dado in itens:
            i = tarfile.TarInfo(nome)
            i.size = len(dado)
            t.addfile(i, io.BytesIO(dado))
    return buf.getvalue()


def test_fluxo_grava_e_devolve_sha(b, monkeypatch, tmp_path):
    dado = tar_gz([("data/data/a.b/shared_prefs/x.xml", b"<map/>")])

    class PopenFalso:
        def __init__(self, cmd, **kw):
            assert cmd[-2] == "exec-out" and cmd[-1].startswith("su -c ")
            self.stdout, self.stderr, self.returncode = io.BytesIO(dado), io.BytesIO(b""), 0

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(b.subprocess, "Popen", PopenFalso)
    dest = tmp_path / "apps" / "a.b" / "dados.tar.gz"
    sha, tam = b.fluxo_root_para_arquivo("tar -czf - -C / data/data/a.b", dest)
    assert sha == hashlib.sha256(dado).hexdigest() and tam == len(dado)
    assert b.sha256_arquivo(dest) == sha and b.tar_valido(dest) == 1
    assert not dest.with_name("dados.tar.gz.parcial").exists()


def test_fluxo_com_erro_nao_deixa_arquivo_final(b, monkeypatch, tmp_path):
    class PopenFalso:
        def __init__(self, cmd, **kw):
            self.stdout, self.stderr, self.returncode = io.BytesIO(b"meio"), io.BytesIO(b"su: denied"), 1

        def wait(self, timeout=None):
            return 1

    monkeypatch.setattr(b.subprocess, "Popen", PopenFalso)
    with pytest.raises(RuntimeError):
        b.fluxo_root_para_arquivo("dd if=/dev/block/by-name/boot", tmp_path / "boot.img")
    assert not (tmp_path / "boot.img").exists()


def test_tar_corrompido_e_detectado(b, tmp_path):
    p = tmp_path / "x.tar.gz"
    bom = tar_gz([("a", b"1" * 5000)])
    p.write_bytes(bom[:-12] + b"\0" * 12)
    with pytest.raises(Exception):
        b.tar_valido(p)


def test_conferir_acha_divergente_e_faltando(b, tmp_path, capsys):
    pasta = tmp_path / "2026-12-02"
    (pasta / "particoes").mkdir(parents=True)
    (pasta / "particoes" / "boot.img").write_bytes(b"boot")
    (pasta / "particoes" / "dtbo.img").write_bytes(b"mexido")
    sha = lambda d: hashlib.sha256(d).hexdigest()
    b.grava_manifesto(pasta, {"apps": {}, "particoes": {
        "boot": {"arquivo": "particoes/boot.img", "sha256": sha(b"boot")},
        "dtbo": {"arquivo": "particoes/dtbo.img", "sha256": sha(b"dtbo")},
        "efs": {"arquivo": "particoes/efs.img", "sha256": sha(b"efs")}}})
    ok, ruins, faltam = b.confere_pasta(pasta)
    assert ok == ["particoes/boot.img"] and ruins == ["particoes/dtbo.img"] and faltam == ["particoes/efs.img"]
    assert b.main(["conferir", "--pasta", str(pasta)]) == 1
    assert b.ultima_pasta(tmp_path) == pasta


def test_conferir_tudo_ok_sem_celular(b, tmp_path):
    pasta = tmp_path / "bk"
    (pasta / "apps" / "a.b").mkdir(parents=True)
    (pasta / "apps" / "a.b" / "dados.tar.gz").write_bytes(b"t")
    b.grava_manifesto(pasta, {"particoes": {}, "apps": {"a.b": {"arquivo": "apps/a.b/dados.tar.gz",
                                                                "sha256": hashlib.sha256(b"t").hexdigest(), "apks": []}}})
    assert b.main(["conferir", "--pasta", str(pasta)]) == 0   # nenhum subprocess (a trava do conftest reprovaria)


# --- pos-root -----------------------------------------------------------------------------------------------------------
def lido_ok(pr):
    pacotes = "\n".join("package:%s  installer=com.android.vending" % p for p in ("br.gov.meugovbr", "com.whatsapp.w4b", "com.tailscale.ipn"))
    pacotes += "\npackage:dev.ukanth.ufirewall  installer=org.fdroid.fdroid\npackage:org.adaway  installer=org.fdroid.fdroid"
    pacotes += "\npackage:com.machiav3lli.backup  installer=com.looker.droidify\n"
    return {
        "magisk": "31.1:MAGISK:R\n31100\n",
        "zygisk": "value=0\n",
        "modulos": "zygisksu|name=NeoZygisk|version=v2.1|on\nplayintegrityfix|name=Play Integrity Fork|version=v19|on\n"
                   "a12-embeeded|name=A12 Embeeded|version=1.0|on\n",
        "denylist_status": "ATIVA\n",
        "denylist": "br.gov.meugovbr|br.gov.meugovbr\ncom.whatsapp.w4b|com.whatsapp.w4b\n",
        "tsu": "/data/data/com.termux/files/usr/bin/tsu\n",
        "kit": "/data/data/com.termux/files/usr/bin/cel\n",
        "pacotes": pacotes,
        "vpn": "com.tailscale.ipn\n",
    }


def test_pos_root_tudo_ok(pr):
    res = pr.avalia(lido_ok(pr), copia={"br.gov.meugovbr", "com.tailscale.ipn"})
    assert [r[0] for r in res] == [p[0] for p in pr.PASSOS]
    assert all(r[2] == "ok" for r in res), [r for r in res if r[2] != "ok"]


def test_pos_root_aponta_o_que_falta(pr):
    lido = lido_ok(pr)
    lido["denylist"] = "br.gov.meugovbr|br.gov.meugovbr\n"
    lido["zygisk"] = "value=1\n"                     # embutido E NeoZygisk: conflito
    lido["modulos"] = lido["modulos"].replace("a12-embeeded|name=A12 Embeeded|version=1.0|on", "a12-embeeded|name=A12|version=1.0|off")
    lido["magisk"] = "30.6:MAGISK:R\n30600\n"
    lido["pacotes"] = lido["pacotes"].replace("package:org.adaway  installer=org.fdroid.fdroid", "")
    res = {r[0]: r for r in pr.avalia(lido, copia={"br.gov.meugovbr", "org.sumiu"})}
    for chave in ("denylist", "zygisk", "modulo", "magisk", "fdroid", "copia"):
        assert res[chave][2] == "falta" and res[chave][4], chave
    assert "com.whatsapp.w4b" in res["denylist"][3]
    assert "ATENCAO" in res["zygisk"][3]
    assert "org.sumiu" in res["copia"][3]
    assert res["pif"][2] == "ok" and res["tsu"][2] == "ok"


def test_pos_root_denylist_desligada_e_falta(pr):
    lido = lido_ok(pr)
    lido["denylist_status"] = "DESLIGADA\n"
    assert {r[0]: r[2] for r in pr.avalia(lido, copia=set())}["denylist"] == "falta"


def test_pos_root_fdroid_por_outra_loja_avisa_sem_reprovar(pr):
    lido = lido_ok(pr)
    lido["pacotes"] = lido["pacotes"].replace("org.adaway  installer=org.fdroid.fdroid", "org.adaway  installer=com.android.vending")
    r = {x[0]: x for x in pr.avalia(lido, copia=set())}["fdroid"]
    assert r[2] == "ok" and "nao e F-Droid" in r[3]


def test_pos_root_sem_copia_no_pc_e_falta(pr):
    assert {r[0]: r[2] for r in pr.avalia(lido_ok(pr), copia=None)}["copia"] == "falta"


def test_pos_root_padrao_so_mostra_roteiro(pr, capsys):
    assert pr.main([]) == 0   # nenhum subprocess: a trava do conftest reprovaria
    out = capsys.readouterr().out
    assert "SIMULACAO" in out and "br.gov.sp.educacao.sed.android" in out


def test_pos_root_sem_root_codigo_3(pr, monkeypatch, capsys):
    chamadas = adb_falso(monkeypatch, pr, {}, root=False)
    assert pr.main(["--conferir", "--serial", "10.0.10.50:5555"]) == 3
    assert "precisa de root (etapa 2)" in capsys.readouterr().out and len(chamadas) == 1


def test_pos_root_conferir_le_e_so_le(pr, monkeypatch, capsys, tmp_path):
    lido = lido_ok(pr)
    chamadas = adb_falso(monkeypatch, pr, {"magisk -v": lido["magisk"], "--sqlite": lido["zygisk"], "/data/adb/modules/*": lido["modulos"],
                                           "--denylist status": lido["denylist_status"], "--denylist ls": lido["denylist"],
                                           "usr/bin/tsu": lido["tsu"], "bin/cel": lido["kit"], "pm list packages": lido["pacotes"],
                                           "always_on_vpn_app": lido["vpn"]})
    monkeypatch.setattr(pr, "COPIA_A12", tmp_path)
    (tmp_path / "estado.json").write_text(json.dumps({"pacotes": {"terceiros": ["br.gov.meugovbr"]}}))
    assert pr.main(["--conferir", "--json"]) == 0
    res = json.loads(capsys.readouterr().out)
    assert all(r["estado"] == "ok" for r in res)
    proibido = ("install", "pm enable", "pm disable", "disable-user", "uninstall", "settings put", "rm ", "--add", "--rm", "force-stop", "pm clear")
    assert not any(p in c for c in chamadas for p in proibido), chamadas


# --- revisao 01/12: restaurar para quando o pm clear ou o tar -x falham ------------------------------------------------
@pytest.mark.parametrize("falha", ["pm clear", "tar -xzf"])
def test_restaura_app_para_se_clear_ou_extracao_falham(b, monkeypatch, tmp_path, falha):
    monkeypatch.setattr(b, "backup_app", lambda *a, **k: {"pulado": "teste"})
    chamadas = []

    def adb(*a, timeout=600, entrada=None):
        texto = " ".join(a)
        chamadas.append(texto)
        if "pm path" in texto:
            return 0, "package:/data/app/x/base.apk\n", ""
        if "stat -c" in texto:
            return 0, "10234\n", ""
        if falha in texto:
            return 1, "Failed\n", "erro"
        if "pm clear" in texto:
            return 0, "Success\n", ""
        return 0, "", ""

    monkeypatch.setattr(b, "adb", adb)
    with pytest.raises(RuntimeError):
        b.restaura_app("app.organicmaps", tmp_path, {"arquivo": "apps/a/dados.tar.gz"}, tmp_path / "desfazer-x")
    assert not any("chown" in c or "restorecon" in c for c in chamadas)   # nada depois da falha
    assert any("rm -f" in c and "restaura-app.organicmaps" in c for c in chamadas)   # o tar temporario sai
