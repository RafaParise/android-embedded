#!/usr/bin/env python3
"""lawnchair-ajustes.py - muda preferencias do Lawnchair 15 (DataStore) por root (Rafael, 02/12/2026: nomes debaixo dos icones).

  python3 scripts/root/lawnchair-ajustes.py                       mostra as preferencias de agora
  python3 scripts/root/lawnchair-ajustes.py chave=valor [...]     grava (0.75 = numero; true/false; -chave apaga) e reabre a tela inicial
  python3 scripts/root/lawnchair-ajustes.py --restaurar           volta o arquivo guardado em diagnostico/lawnchair-prefs-antes.pb
Deitado, o Lawnchair esconde os nomes se a linha for baixa: diminuir home_icon_size_factor devolve os nomes.
"""
import pathlib
import struct
import subprocess
import sys

ARQ = "/data/data/app.lawnchair/files/datastore/preferences.preferences_pb"
ANTES = pathlib.Path(__file__).resolve().parents[2] / "diagnostico" / "lawnchair-prefs-antes.pb"


def varint(b, i):
    v = d = 0
    while True:
        v |= (b[i] & 127) << d
        d += 7
        i += 1
        if b[i - 1] < 128:
            return v, i


def de_bytes(b):
    """mapa do DataStore: chave -> bytes do Value (cru, para nao perder tipo)."""
    r, i = {}, 0
    while i < len(b):
        assert b[i] == 0x0A
        n, i = varint(b, i + 1)
        e, i = b[i:i + n], i + n
        k, j = varint(e, 1)
        chave = e[j:j + k].decode()
        n, j = varint(e, j + k + 1)
        r[chave] = e[j:j + n]
    return r


def para_bytes(m):
    def campo(b):
        n, o = len(b), b""
        while n > 127:
            o, n = o + bytes([n & 127 | 128]), n >> 7
        return o + bytes([n]) + b
    return b"".join(b"\x0a" + campo(b"\x0a" + campo(k.encode()) + b"\x12" + campo(v)) for k, v in m.items())


def valor(t):
    if t in ("true", "false"):
        return bytes([8, t == "true"])
    try:
        return b"\x15" + struct.pack("<f", float(t))
    except ValueError:
        return b"\x2a" + bytes([len(t.encode())]) + t.encode()


def su(cmd, entrada=None):
    return subprocess.run(["adb", "exec-in" if entrada is not None else "exec-out", f"su -c '{cmd}'"], input=entrada, capture_output=True, timeout=60).stdout


def gravar(b):
    subprocess.run(["adb", "shell", "am force-stop app.lawnchair"], timeout=30)
    su(f"cat > {ARQ}", b)
    subprocess.run(["adb", "shell", "am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null"], timeout=30)


def main(a):
    if a == ["--restaurar"]:
        gravar(ANTES.read_bytes())
        return 0
    cru = su(f"cat {ARQ}")
    m = de_bytes(cru)
    if not a:
        for k, v in m.items():
            print(k, "=", v)
        return 0
    if not ANTES.exists():
        ANTES.write_bytes(cru)
    for t in a:
        if t.startswith("-"):
            m.pop(t[1:], None)
        else:
            k, v = t.split("=", 1)
            m[k] = valor(v)
    novo = para_bytes(m)
    assert de_bytes(novo) == m
    gravar(novo)
    print("gravado" if su(f"cat {ARQ}") == novo else "o arquivo mudou depois de gravar: confira")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
