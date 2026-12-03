"""Testes do modulo Magisk a12-embeeded (scripts/root/) e do montador. Nenhum toca aparelho.

Os .sh do modulo rodam com bash de verdade num /sys, /proc, /dev e /data FALSOS (A12_RAIZ_TESTE), com id,
getprop, sleep, swapoff, swapon e mkswap falsos no PATH. O modulo e copiado para tmp (o post-fs-data grava em MODDIR).
"""
import os
import pathlib
import re
import shutil
import subprocess
import zipfile

import pytest

AQUI = pathlib.Path(__file__).resolve().parent
FONTE = AQUI.parent / "root" / "modulo-a12"
SCRIPTS_SH = sorted(FONTE.glob("*.sh")) + [FONTE / "META-INF/com/google/android/update-binary"]

CHAVES_LIGA = ["APLICAR", "DEBLOAT", "ZRAM", "SWAPPINESS", "ESCALONADOR", "GOVERNADOR", "CALOR_SDHMS"]
NUNCA = ["com.samsung.android.kgclient", "com.samsung.android.app.appsedge", "com.android.bips",
         "com.sec.android.gallery3d", "com.sec.android.app.myfiles", "com.osp.app.signin", "com.android.vending",
         "com.google.android.gms", "com.sec.android.app.launcher", "com.samsung.android.honeyboard"]


# ---------------- montador (Python) ----------------

@pytest.fixture
def montador(importa_script):
    return importa_script("root/montar-modulo.py", copiar_lotes_json=True)


def _estado(m, pacotes_off, ativos=(), caminho=lambda p: f"/system/app/{p.split('.')[-1]}/{p.split('.')[-1]}.apk"):
    u_f = "".join(f"package:{caminho(p)}={p}\n" for p in list(pacotes_off) + list(ativos))
    d = "".join(f"package:{p}\n" for p in pacotes_off)
    inst = d + "".join(f"package:{p}\n" for p in ativos)
    return m.ler_estado_texto(u_f, d, inst)


def test_estado_conta_desativado_e_removido(montador):
    u_f = ("package:/system/app/A/A.apk=x.a\npackage:/system/app/B/B.apk=x.b\npackage:/system/app/C/C.apk=x.c\n")
    e = montador.ler_estado_texto(u_f, "package:x.a\n", "package:x.a\npackage:x.c\n")
    assert e["desligados"] == {"x.a", "x.b"}   # a desativado, b removido para o usuario 0, c ativo
    assert e["caminhos"]["x.b"] == "/system/app/B/B.apk"


@pytest.mark.parametrize("apk,pasta", [
    ("/system/priv-app/X/X.apk", "/system/priv-app/X"),
    ("/product/app/Y/Y.apk", "/product/app/Y"),
    ("/vendor/app/Z/Z.apk", "/vendor/app/Z"),
    ("/data/app/~~a==/x-b==/base.apk", None),
    ("/apex/com.android.x/priv-app/T@1/T.apk", None),
    ("/system/app/Solto.apk", None),
    ("/system/framework/fw.apk", None),
    ("/system/app/../priv-app/X/X.apk", None),
])
def test_pasta_do_apk(montador, apk, pasta):
    assert montador.pasta_do_apk(apk) == pasta


def test_candidatos_filtra_protegido_ativo_sdhms_e_data_app(montador):
    lotes = {
        "OK": {"aplicavel": True, "pacotes": ["com.x.lixo", "com.x.ativo", "com.sec.android.sdhms", "com.x.atualizado"]},
        "FOSS": {"aplicavel": True, "substitutos": {"com.sec.android.gallery3d": "org.fossify.gallery"},
                 "pacotes": ["com.sec.android.gallery3d"]},
        "NAO": {"aplicavel": False, "pacotes": ["com.x.naoaprovado"]},
    }
    cam = lambda p: "/data/app/~~q/x/base.apk" if p == "com.x.atualizado" else f"/system/app/{p}/{p}.apk"
    e = _estado(montador, ["com.x.lixo", "com.sec.android.sdhms", "com.x.atualizado", "com.sec.android.gallery3d",
                           "com.x.naoaprovado"], ativos=["com.x.ativo"], caminho=cam)
    inc, exc = montador.candidatos(lotes, e, montador.protegidos())
    assert [i["pacote"] for i in inc] == ["com.x.lixo"]
    motivos = {p: m for p, _, m in exc}
    assert "ATIVO" in motivos["com.x.ativo"]
    assert "CALOR_SDHMS" in motivos["com.sec.android.sdhms"]
    assert "fora de app/priv-app" in motivos["com.x.atualizado"]
    assert "protegido" in motivos["com.sec.android.gallery3d"]   # substituto NAO libera o .replace
    assert "com.x.naoaprovado" not in motivos and all(i["pacote"] != "com.x.naoaprovado" for i in inc)
    assert "com.sec.android.sdhms" in montador.linha_calor(e)


def test_lotes_reais_nunca_incluem_protegido(montador):
    """Mesmo se TODO pacote dos lotes reais estivesse desativado em /system/app, nada protegido entra."""
    import json
    lotes = json.loads((montador.RAIZ / "scripts" / "lotes-bloatware.json").read_text(encoding="utf-8"))
    todos = {p for l in lotes.values() if isinstance(l, dict) for p in l.get("pacotes", [])}
    e = _estado(montador, sorted(todos | set(NUNCA)), caminho=lambda p: f"/system/app/{p}/{p}.apk")
    lotes["TESTE"] = {"aplicavel": True, "pacotes": NUNCA}
    inc, _ = montador.candidatos(lotes, e, montador.protegidos())
    regras = montador.protegidos()
    assert inc, "esperava alguma pasta incluida"
    for i in inc:
        assert not any(re.search(rx, i["pacote"], re.I) for rx in regras), i
        assert i["pacote"] not in NUNCA and i["pacote"] != "com.sec.android.sdhms"


def test_sem_estado_nao_inclui_nada(montador):
    inc, exc = montador.candidatos({"A": {"aplicavel": True, "pacotes": ["com.x.y"]}}, None, montador.protegidos())
    assert inc == [] and "sem estado" in exc[0][2]


def test_simulacao_nao_grava_e_aplicar_gera_zip(montador, tmp_path, capsys):
    pasta = tmp_path / "estado"
    pasta.mkdir()
    (pasta / "pacotes-u-f.txt").write_text("package:/system/priv-app/Lixo/Lixo.apk=com.samsung.android.app.omcagent\n"
                                           "package:/system/priv-app/SDHMS/SDHMS.apk=com.sec.android.sdhms\n")
    (pasta / "pacotes-d.txt").write_text("package:com.samsung.android.app.omcagent\npackage:com.sec.android.sdhms\n")
    (pasta / "pacotes-instalados.txt").write_text("package:com.samsung.android.app.omcagent\npackage:com.sec.android.sdhms\n")
    assert montador.main(["--estado", str(pasta)]) == 0
    saida = capsys.readouterr().out
    assert "SIMULACAO" in saida and "/system/priv-app/Lixo" in saida
    assert not (montador.RAIZ / "diagnostico").exists()

    assert montador.main(["--estado", str(pasta), "--aplicar"]) == 0
    zp = montador.RAIZ / "diagnostico" / "root-modulo" / "a12-embeeded-v1.zip"
    with zipfile.ZipFile(zp) as z:
        nomes = set(z.namelist())
        for n in ["module.prop", "customize.sh", "post-fs-data.sh", "service.sh", "uninstall.sh", "ajustes.conf",
                  "comum.sh", "debloat.lista", "calor.lista", "META-INF/com/google/android/update-binary",
                  "META-INF/com/google/android/updater-script"]:
            assert n in nomes
        for info in z.infolist():
            if info.filename.endswith(".sh") or info.filename.endswith("update-binary"):
                assert (info.external_attr >> 16) & 0o111, info.filename
            assert b"\r\n" not in z.read(info)
        assert "/system/priv-app/Lixo|com.samsung.android.app.omcagent|A1" in z.read("debloat.lista").decode()
        assert "SDHMS" in z.read("calor.lista").decode()
        assert re.search(r"^id=a12-embeeded$", z.read("module.prop").decode(), re.M)
        assert z.read("META-INF/com/google/android/updater-script").decode().strip() == "#MAGISK"
    rev = (montador.RAIZ / "diagnostico" / "root-modulo" / "debloat-lista.txt").read_text()
    assert "EXCLUIDOS" in rev and "CALOR_SDHMS" in rev


def test_ler_aparelho_so_le_e_usa_serial(montador, monkeypatch):
    chamadas = []

    def falso(cmd, **kw):
        chamadas.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "package:/system/app/A/A.apk=x.a\n" if "-u -f" in cmd[-1] else "", "")

    monkeypatch.setattr(montador.subprocess, "run", falso)
    e, _ = montador.ler_aparelho("1.2.3.4:5555")
    assert e["desligados"] == {"x.a"}
    assert len(chamadas) == 3
    for c in chamadas:
        assert c[:4] == ["adb", "-s", "1.2.3.4:5555", "shell"]
        assert c[4].startswith("pm list packages")


def test_ajustes_conf_tudo_desligado():
    conf = (FONTE / "ajustes.conf").read_text(encoding="utf-8")
    for k in CHAVES_LIGA:
        assert re.search(rf"^{k}=0$", conf, re.M), k
    assert not re.search(r"keybox|trickystore", conf, re.I)


def test_fonte_sem_crlf_e_sem_dado_pessoal():
    for p in FONTE.rglob("*"):
        if p.is_file():
            t = p.read_bytes()
            assert b"\r\n" not in t, p
            assert not re.search(rb"@[a-z0-9-]+\.(com|br|gov)", t, re.I), p   # nenhum e-mail
            assert not re.search(rb"([0-9a-f]{2}:){5}[0-9a-f]{2}", t, re.I), p   # nenhum MAC


@pytest.mark.parametrize("arq", SCRIPTS_SH, ids=lambda p: p.name)
def test_sintaxe_bash_n(arq):
    p = subprocess.Popen(["/bin/bash", "-n", str(arq)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out, _ = p.communicate(timeout=20)
    assert p.returncode == 0, out


# ---------------- modulo no aparelho falso (bash) ----------------

FALSOS = {
    "id": '#!/bin/bash\n[ "$1" = -u ] && echo "${FALSO_UID:-0}" || echo "uid=${FALSO_UID:-0}"\n',
    "getprop": '#!/bin/bash\n[ "$1" = sys.boot_completed ] && echo 1 || echo SM-A125M\n',
    "sleep": "#!/bin/bash\nexit 0\n",
    "swapoff": '#!/bin/bash\necho "swapoff $*" >> "$FALSO_LOG"\n',
    "swapon": '#!/bin/bash\necho "swapon $*" >> "$FALSO_LOG"\n',
    "mkswap": '#!/bin/bash\necho "mkswap $*" >> "$FALSO_LOG"\n',
}


@pytest.fixture
def aparelho(tmp_path):
    raiz = tmp_path / "aparelho"
    mod = tmp_path / "modulo"
    shutil.copytree(FONTE, mod)
    (mod / "debloat.lista").write_text("# cabecalho\n/system/priv-app/Lixo|com.x.lixo|A1\n/product/app/Pg|com.x.pg|G1\n"
                                       "/system/app/../framework|com.x.mau|X\n/data/app/q|com.x.dados|X\n")
    (mod / "calor.lista").write_text("/system/priv-app/SDHMS|com.sec.android.sdhms|CALOR\n")
    z = raiz / "sys/block/zram0"
    z.mkdir(parents=True)
    (z / "comp_algorithm").write_text("lzo [lz4] zstd\n")
    (z / "disksize").write_text("4294967296\n")
    (raiz / "dev/block").mkdir(parents=True)
    q = raiz / "sys/block/mmcblk0/queue"
    q.mkdir(parents=True)
    (q / "scheduler").write_text("[mq-deadline] kyber bfq none\n")
    (raiz / "proc/sys/vm").mkdir(parents=True)
    (raiz / "proc/sys/vm/swappiness").write_text("60\n")
    for pol in ("policy0", "policy4"):
        c = raiz / "sys/devices/system/cpu/cpufreq" / pol
        c.mkdir(parents=True)
        (c / "scaling_governor").write_text("schedutil\n")
        (c / "scaling_available_governors").write_text("conservative powersave performance schedutil\n")
    dados = raiz / "data/adb/a12-embeeded"
    dados.mkdir(parents=True)
    shutil.copy(FONTE / "ajustes.conf", dados / "ajustes.conf")
    binf = tmp_path / "bin"
    binf.mkdir()
    for n, t in FALSOS.items():
        (binf / n).write_text(t)
        (binf / n).chmod(0o755)

    class A:
        pass

    a = A()
    a.raiz, a.mod, a.dados, a.log = raiz, mod, dados, tmp_path / "falso.log"
    a.log.write_text("")

    def conf(**kv):
        t = (dados / "ajustes.conf").read_text()
        for k, v in kv.items():
            t = re.sub(rf"^{k}=.*$", f"{k}={v}", t, flags=re.M)
        (dados / "ajustes.conf").write_text(t)

    def rodar(script, *args, uid="0"):
        env = {"PATH": f"{binf}:/usr/bin:/bin", "A12_RAIZ_TESTE": str(raiz), "FALSO_UID": uid,
               "FALSO_LOG": str(a.log), "HOME": str(tmp_path)}
        p = subprocess.Popen(["/bin/bash", str(mod / script), *args], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)
        out, _ = p.communicate(timeout=30)
        return p.returncode, out

    def ler(rel):
        return (raiz / rel).read_text().strip()

    a.conf, a.rodar, a.ler = conf, rodar, ler
    return a


@pytest.mark.parametrize("script", ["service.sh", "post-fs-data.sh", "uninstall.sh", "action.sh"])
def test_sem_root_sai_3(aparelho, script):
    rc, out = aparelho.rodar(script, uid="10234")
    assert rc == 3 and "precisa de root (etapa 2)" in out
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"


def test_padrao_nao_muda_nada(aparelho):
    rc, out = aparelho.rodar("service.sh")
    assert rc == 0 and "SIMULACAO" in out
    rc, out = aparelho.rodar("post-fs-data.sh")
    assert rc == 0
    assert not (aparelho.mod / "system").exists()
    assert aparelho.ler("sys/block/zram0/comp_algorithm") == "lzo [lz4] zstd"
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert aparelho.log.read_text() == ""


def test_chaves_ligadas_com_aplicar_0_so_simulam(aparelho):
    aparelho.conf(ZRAM=1, SWAPPINESS=1, ESCALONADOR=1, GOVERNADOR=1, GOVERNADOR_VALOR="conservative", DEBLOAT=1)
    rc, out = aparelho.rodar("service.sh", "--agora")
    assert rc == 0 and "simulacao: zram -> zstd" in out and "simulacao:" in out
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert aparelho.ler("sys/devices/system/cpu/cpufreq/policy0/scaling_governor") == "schedutil"
    assert aparelho.log.read_text() == ""
    assert not (aparelho.dados / "antes").exists() or not list((aparelho.dados / "antes").iterdir())
    rc, out = aparelho.rodar("post-fs-data.sh")
    assert "simulacao: esconderia /system/priv-app/Lixo" in out and not (aparelho.mod / "system").exists()


def test_aplica_guarda_antes_e_desfaz(aparelho):
    aparelho.conf(APLICAR=1, ZRAM=1, ZRAM_TAMANHO_MB=3072, SWAPPINESS=1, SWAPPINESS_VALOR=150, ESCALONADOR=1,
                  ESCALONADOR_VALOR="bfq", GOVERNADOR=1, GOVERNADOR_VALOR="conservative")
    rc, out = aparelho.rodar("service.sh", "--agora")
    assert rc == 0, out
    assert aparelho.ler("proc/sys/vm/swappiness") == "150"
    assert aparelho.ler("sys/block/mmcblk0/queue/scheduler") == "bfq"
    assert aparelho.ler("sys/devices/system/cpu/cpufreq/policy4/scaling_governor") == "conservative"
    assert aparelho.ler("sys/block/zram0/comp_algorithm") == "zstd"
    assert aparelho.ler("sys/block/zram0/disksize") == str(3072 * 1048576)
    log = aparelho.log.read_text()
    assert log.index("swapoff") < log.index("mkswap") < log.index("swapon")
    antes = aparelho.dados / "antes"
    assert (antes / "swappiness").read_text().strip() == "60"
    assert (antes / "escalonador_mmcblk0").read_text().strip() == "mq-deadline"
    assert (antes / "zram_algoritmo").read_text().strip() == "lz4"
    assert (antes / "zram_tamanho").read_text().strip() == "4294967296"

    # 2a vez nao sobrescreve o original guardado
    rc, _ = aparelho.rodar("service.sh", "--agora")
    assert (antes / "swappiness").read_text().strip() == "60"

    rc, out = aparelho.rodar("service.sh", "--desfazer")
    assert rc == 0, out
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert aparelho.ler("sys/block/mmcblk0/queue/scheduler") == "mq-deadline"
    assert aparelho.ler("sys/devices/system/cpu/cpufreq/policy0/scaling_governor") == "schedutil"
    assert aparelho.ler("sys/block/zram0/comp_algorithm") == "lz4"
    assert aparelho.ler("sys/block/zram0/disksize") == "4294967296"
    assert list(antes.iterdir()) == []


def test_chave_volta_a_0_restaura_no_boot(aparelho):
    aparelho.conf(APLICAR=1, SWAPPINESS=1, SWAPPINESS_VALOR=10)
    aparelho.rodar("service.sh", "--agora")
    assert aparelho.ler("proc/sys/vm/swappiness") == "10"
    aparelho.conf(SWAPPINESS=0)
    aparelho.rodar("service.sh")
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert not (aparelho.dados / "antes" / "swappiness").exists()


def test_recusas(aparelho):
    (aparelho.raiz / "sys/block/zram0/comp_algorithm").write_text("lzo [lz4]\n")
    aparelho.conf(APLICAR=1, ZRAM=1, GOVERNADOR=1, GOVERNADOR_VALOR="performance", SWAPPINESS=1,
                  SWAPPINESS_VALOR="300", ESCALONADOR=1, ESCALONADOR_VALOR="noop")
    rc, out = aparelho.rodar("service.sh", "--agora")
    assert rc == 0
    assert "performance' recusado" in out and "fora da lista do kernel" in out and "valor invalido" in out
    assert aparelho.ler("sys/devices/system/cpu/cpufreq/policy0/scaling_governor") == "schedutil"
    assert aparelho.ler("sys/block/zram0/comp_algorithm") == "lzo [lz4]"
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert aparelho.ler("sys/block/mmcblk0/queue/scheduler") == "[mq-deadline] kyber bfq none"
    assert "swapoff" not in aparelho.log.read_text()


def test_conf_nao_e_executado(aparelho, tmp_path):
    alvo = tmp_path / "invadido"
    aparelho.conf(APLICAR=f"1; touch {alvo}")
    aparelho.rodar("service.sh", "--agora")
    assert not alvo.exists()


def test_debloat_cria_replace_e_desfaz(aparelho):
    aparelho.conf(APLICAR=1, DEBLOAT=1)
    rc, out = aparelho.rodar("post-fs-data.sh")
    assert rc == 0, out
    assert (aparelho.mod / "system/priv-app/Lixo/.replace").exists()
    assert (aparelho.mod / "system/product/app/Pg/.replace").exists()
    assert "recusado" in out
    assert len(list((aparelho.mod / "system").rglob(".replace"))) == 2
    assert not (aparelho.mod / "system/priv-app/SDHMS").exists()   # calor fica de fora com CALOR_SDHMS=0
    aparelho.conf(DEBLOAT=0)
    aparelho.rodar("post-fs-data.sh")
    assert not (aparelho.mod / "system").exists()


def test_calor_sdhms_so_com_a_chave(aparelho):
    aparelho.conf(APLICAR=1, CALOR_SDHMS=1)
    rc, out = aparelho.rodar("post-fs-data.sh")
    assert "AVISO: CALOR_SDHMS=1" in out
    assert (aparelho.mod / "system/priv-app/SDHMS/.replace").exists()
    assert not (aparelho.mod / "system/priv-app/Lixo").exists()


def test_tres_boots_sem_concluir_desligam_o_modulo(aparelho):
    aparelho.conf(APLICAR=1, DEBLOAT=1)
    aparelho.rodar("post-fs-data.sh")
    aparelho.rodar("post-fs-data.sh")
    assert not (aparelho.mod / "disable").exists()
    rc, out = aparelho.rodar("post-fs-data.sh")
    assert (aparelho.mod / "disable").exists() and not (aparelho.mod / "system").exists()
    assert "DESLIGADO" in out


def test_boot_concluido_zera_contagem(aparelho):
    aparelho.conf(APLICAR=1)
    aparelho.rodar("post-fs-data.sh")
    aparelho.rodar("post-fs-data.sh")
    aparelho.rodar("service.sh")
    aparelho.rodar("post-fs-data.sh")
    assert not (aparelho.mod / "disable").exists()


def test_uninstall_restaura_e_guarda_registro(aparelho):
    aparelho.conf(APLICAR=1, SWAPPINESS=1, SWAPPINESS_VALOR=5)
    aparelho.rodar("service.sh", "--agora")
    rc, out = aparelho.rodar("uninstall.sh")
    assert rc == 0, out
    assert aparelho.ler("proc/sys/vm/swappiness") == "60"
    assert not aparelho.dados.exists()
    guardadas = list(aparelho.dados.parent.glob("a12-embeeded.removido-*"))
    assert len(guardadas) == 1 and (guardadas[0] / "registro.log").exists()


def test_estado_mostra_e_nao_muda(aparelho):
    rc, out = aparelho.rodar("service.sh", "--estado")
    assert rc == 0 and "APLICAR=0" in out and "governador policy0: schedutil" in out
    rc, out = aparelho.rodar("action.sh")
    assert rc == 0 and "zram:" in out


def test_uninstall_nao_mexe_no_zram_no_boot(aparelho):
    aparelho.conf(APLICAR=1, ZRAM=1)
    aparelho.rodar("service.sh", "--agora")
    aparelho.log.write_text("")
    rc, out = aparelho.rodar("uninstall.sh")
    assert rc == 0, out
    assert "swapoff" not in aparelho.log.read_text()   # no meio do boot nada de swapoff; o boot ja volta o padrao


def test_aplicar_volta_a_0_desfaz_debloat_no_boot_mas_simular_nao(aparelho):
    """Revisao 01/12: com APLICAR=0 as pastas de um APLICAR=1 antigo nao podem ficar escondidas."""
    aparelho.conf(APLICAR=1, DEBLOAT=1)
    aparelho.rodar("post-fs-data.sh")
    assert (aparelho.mod / "system/priv-app/Lixo/.replace").exists()
    aparelho.conf(APLICAR=0, DEBLOAT=1)
    aparelho.rodar("post-fs-data.sh", "--simular")          # manual: so mostra, nao mexe
    assert (aparelho.mod / "system/priv-app/Lixo/.replace").exists()
    rc, out = aparelho.rodar("post-fs-data.sh")              # boot com APLICAR=0: desfaz
    assert rc == 0 and not (aparelho.mod / "system").exists()
