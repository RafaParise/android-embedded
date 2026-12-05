#!/usr/bin/env python3
"""teclado-abnt2.py - teclado FISICO em ABNT2 com QUALQUER teclado de tela (Rafael, 03/12/2026: sem o teclado da Samsung,
que manda telemetria). Na One UI so o Samsung Keyboard aplicava o layout Brasileiro; com outro (HeliBoard) todo teclado
fisico caia no ingles (licao de 29/11). Com root: o Generic.kcm do sistema ganha o layout Brasileiro do PROPRIO Android
(keyboard_layout_brazilian.kcm do InputDevices.apk) e vale para todo teclado fisico (Dell no hub, PC pelo scrcpy).

  python3 scripts/root/teclado-abnt2.py gerar      le os 2 arquivos do A12 e monta scripts/root/modulo-teclado/ (so le o celular)
  python3 scripts/root/teclado-abnt2.py testar     poe o arquivo novo POR CIMA do original so ate reiniciar (mount --bind) e
                                                   manda reconectar o teclado; nada fica gravado no sistema
  python3 scripts/root/teclado-abnt2.py instalar   modulo Magisk a12-teclado (vale no proximo boot)
  python3 scripts/root/teclado-abnt2.py desfazer   tira o modulo (e o bind, se houver)

Teclado fisico em layout ingles (EUA) passaria a sair errado: so vale porque os teclados do Rafael sao ABNT2.
"""
import pathlib
import re
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
MODULO = AQUI / "modulo-teclado"
KCM = "/system/usr/keychars/Generic.kcm"
APK = "/system/priv-app/InputDevices/InputDevices.apk"
BR = "res/raw/keyboard_layout_brazilian.kcm"
MOD = "/data/adb/modules/a12-teclado"


def blocos(texto):
    """[(nome_da_tecla, texto_do_bloco)] na ordem do arquivo."""
    return [(x.group(1), x.group(0)) for x in re.finditer(r"^key (\S+) \{.*?^\}", texto, re.S | re.M)]


def juntar(generic, brasileiro):
    """Generic (FULL) com as teclas do Brasileiro (OVERLAY) no lugar das de mesmo nome; teclas novas no fim;
    os 'map key' do Brasileiro antes das teclas."""
    br = dict(blocos(brasileiro))
    usadas = set()

    def troca(x):
        nome = x.group(1)
        if nome in br:
            usadas.add(nome)
            return br[nome]
        return x.group(0)

    corpo = re.sub(r"^key (\S+) \{.*?^\}", troca, generic, flags=re.S | re.M)
    novas = [b for n, b in blocos(brasileiro) if n not in usadas]
    mapas = re.findall(r"^map key .*$", brasileiro, re.M)
    cab = ("# Generic.kcm + keyboard_layout_brazilian.kcm do Android (teclado-abnt2.py, projeto Android Embeeded, 03/12/2026)\n"
           + "\n".join(mapas) + "\n\n")
    corpo = re.sub(r"^type FULL\s*$", "type FULL\n\n" + cab.rstrip() + "\n", corpo, count=1, flags=re.M)
    return corpo.rstrip() + "\n\n" + "\n\n".join(novas) + "\n"


def adb(*a, limite=120):
    r = subprocess.run(["adb", *a], capture_output=True, text=True, timeout=limite)
    return r.returncode, (r.stdout + r.stderr).strip()


def su(cmd):
    assert "'" not in cmd
    return adb("shell", f"su -mm -c '{cmd}'")[1]


def gerar():
    import zipfile
    with tempfile.TemporaryDirectory() as t:
        t = pathlib.Path(t)
        for remoto in (KCM, APK):
            cod, s = adb("pull", remoto, str(t / pathlib.Path(remoto).name))
            if cod:
                sys.exit("nao copiei " + remoto + ": " + s)
        generic = (t / "Generic.kcm").read_text(encoding="utf-8")
        with zipfile.ZipFile(t / "InputDevices.apk") as z:
            brasileiro = z.read(BR).decode("utf-8")
    novo = juntar(generic, brasileiro)
    destino = MODULO / "system" / "usr" / "keychars" / "Generic.kcm"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(novo.encode("utf-8"))
    (MODULO / "module.prop").write_bytes(
        b"id=a12-teclado\nname=A12 Teclado fisico ABNT2\nversion=v1.0\nversionCode=1\nauthor=android-embeeded\n"
        b"description=Generic.kcm com o layout Brasileiro do proprio Android: todo teclado fisico em ABNT2 com qualquer teclado de tela.\n")
    print(f"gerado {destino} ({len(blocos(novo))} teclas, {novo.count('map key')} remapeamentos)")


def testar():
    arq = MODULO / "system" / "usr" / "keychars" / "Generic.kcm"
    if not arq.exists():
        sys.exit("rode antes: gerar")
    adb("push", str(arq), "/data/local/tmp/Generic-abnt2.kcm")
    print(su("cp /data/local/tmp/Generic-abnt2.kcm /data/adb/Generic-abnt2.kcm && chmod 644 /data/adb/Generic-abnt2.kcm && "
             f"chcon u:object_r:system_file:s0 /data/adb/Generic-abnt2.kcm && mount --bind /data/adb/Generic-abnt2.kcm {KCM} && "
             f"rm /data/local/tmp/Generic-abnt2.kcm && head -c 120 {KCM}"))
    print("Ativo ate reiniciar. Reconecte o teclado (desligar e ligar o receptor) e teste: c cedilha, acentos, / ?")


def instalar():
    arq = MODULO / "system" / "usr" / "keychars" / "Generic.kcm"
    if not arq.exists():
        sys.exit("rode antes: gerar")
    tmp = "/data/local/tmp/a12-teclado"
    adb("shell", f"mkdir -p {tmp}")
    adb("push", str(MODULO / "module.prop"), f"{tmp}/module.prop")
    adb("push", str(arq), f"{tmp}/Generic.kcm")
    print(su(f"mkdir -p {MOD}/system/usr/keychars && cp {tmp}/module.prop {MOD}/ && cp {tmp}/Generic.kcm {MOD}/system/usr/keychars/ && "
             f"chmod 644 {MOD}/system/usr/keychars/Generic.kcm && rm -r {tmp} && echo modulo a12-teclado instalado, vale no proximo boot"))


def desfazer():
    print(su(f"umount {KCM} 2>/dev/null; rm -f /data/adb/Generic-abnt2.kcm; [ -d {MOD} ] && touch {MOD}/remove; "
             "echo desfeito: o bind saiu agora e o modulo sai no proximo boot"))


if __name__ == "__main__":
    acoes = {"gerar": gerar, "testar": testar, "instalar": instalar, "desfazer": desfazer}
    if len(sys.argv) != 2 or sys.argv[1] not in acoes:
        sys.exit(__doc__)
    acoes[sys.argv[1]]()
