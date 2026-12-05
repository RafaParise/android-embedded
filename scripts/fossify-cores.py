#!/usr/bin/env python3
"""fossify-cores.py - os apps Fossify (Telefone, Mensagens, Contatos, Arquivos, Galeria, Calendario, Relogio, Notas, Calculadora)
com a MESMA estetica do resto do A12: fundo preto #000000, texto branco e azul do Univo #0078D4 (pedido do Rafael, 05/12/2026:
"revise todos os apps que podem ser personalizados com a mesma estetica").

  python3 scripts/fossify-cores.py [-s SERIAL]              simulacao: mostra o que mudaria (nada muda)
  python3 scripts/fossify-cores.py [-s SERIAL] --aplicar    grava (precisa do root: o Magisk pergunta ao shell)
  python3 scripts/fossify-cores.py [-s SERIAL] --desfazer   volta as preferencias guardadas antes

Como: o app e parado, o Prefs.xml ganha as chaves de cor do Fossify Commons (nomes conferidos no proprio APK em 05/12:
text_color, background_color, primary_color_2, accent_color, is_using_system_theme e as custom_* da tela "Personalizar cores")
e volta com o dono, a permissao e o contexto do SELinux de antes. A cor do ICONE do app (app_icon_color) NAO e mexida: no Fossify
ela troca o atalho do app por outro (alias) e o pacote de icones e a barra de baixo perdem o app.
Copia de antes: /data/adb/fossify-cores-antes/<pacote>.xml (no celular).
"""
import argparse
import subprocess
import sys

PRETO, BRANCO, AZUL = -16777216, -1, -16746284  # ARGB com sinal: #FF000000, #FFFFFFFF, #FF0078D4
CORES = {"text_color": BRANCO, "background_color": PRETO, "primary_color_2": AZUL, "primary_color": AZUL, "accent_color": AZUL,
         "custom_text_color": BRANCO, "custom_background_color": PRETO, "custom_primary_color": AZUL, "custom_accent_color": AZUL}
BOOLEANOS = {"is_using_system_theme": False}
GUARDA = "/data/adb/fossify-cores-antes"


def linhas_xml():
    """As linhas que entram no Prefs.xml (uma por chave)."""
    return ([f'    <int name="{k}" value="{v}" />' for k, v in CORES.items()]
            + [f'    <boolean name="{k}" value="{str(v).lower()}" />' for k, v in BOOLEANOS.items()])


def com_cores(xml):
    """Prefs.xml (texto) -> o mesmo com as chaves de cor trocadas ou acrescentadas; as outras chaves ficam como estavam."""
    nomes = set(CORES) | set(BOOLEANOS)
    corpo = [l for l in (xml or "").splitlines()
             if l.strip() and not any(f'name="{n}"' in l for n in nomes)
             and l.strip() not in ("<map>", "</map>", "<map />") and not l.startswith("<?xml")]
    return ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n" + "\n".join(corpo + linhas_xml()) + "\n</map>\n")


def adb(serial, *cmd, entrada=None):
    r = subprocess.run(["adb", "-s", serial, *cmd] if serial else ["adb", *cmd], input=entrada, capture_output=True,
                       text=True, timeout=60)
    return r.stdout or ""


def su(serial, comando, entrada=None):
    return adb(serial, "shell", f"su -c '{comando}'", entrada=entrada)


def pacotes(serial):
    saida = adb(serial, "shell", "pm list packages -e --user 0")
    return sorted(l.split(":", 1)[1].strip() for l in saida.splitlines() if l.startswith("package:org.fossify."))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-s", "--serial", default="")
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--desfazer", action="store_true")
    a = ap.parse_args(argv)
    lista = pacotes(a.serial)
    if not lista:
        print("Nenhum app Fossify ativo (ou o adb nao enxerga o celular).")
        return 1
    if su(a.serial, "id -u").strip() != "0":
        print("Sem root no shell agora (o Magisk pergunta: toque em Permitir no celular, ou o pacote liberar-root-60min).")
        return 2
    for p in lista:
        prefs = f"/data/data/{p}/shared_prefs/Prefs.xml"
        if a.desfazer:
            tem = su(a.serial, f"if [ -f {GUARDA}/{p}.xml ]; then echo xml; elif [ -f {GUARDA}/{p}.sem ]; then echo sem; fi").strip()
            if tem == "sem":
                su(a.serial, f"am force-stop {p}; rm -f {prefs}")
                print(f"  {p}: voltou ao padrao (nao tinha preferencias antes)")
                continue
            if tem != "xml":
                print(f"  {p}: sem copia de antes (nada feito)")
                continue
            su(a.serial, f"am force-stop {p}; u=$(stat -c %u /data/data/{p}); mkdir -p /data/data/{p}/shared_prefs; "
                         f"cp {GUARDA}/{p}.xml {prefs}; chown $u:$u {prefs}; chmod 660 {prefs}; restorecon {prefs} 2>/dev/null")
            print(f"  {p}: voltou ao de antes")
            continue
        atual = su(a.serial, f"cat {prefs} 2>/dev/null")
        novo = com_cores(atual)
        if not a.aplicar:
            print(f"  [simulacao] {p}: {len(CORES) + len(BOOLEANOS)} chaves de cor (preto, branco, azul #0078D4)")
            continue
        # copia so na 1a vez; app que ainda nao tinha Prefs.xml ganha a marca .sem (desfazer = apagar o arquivo)
        su(a.serial, f"mkdir -p {GUARDA}; if [ ! -f {GUARDA}/{p}.xml ] && [ ! -f {GUARDA}/{p}.sem ]; then "
                     f"if [ -f {prefs} ]; then cp {prefs} {GUARDA}/{p}.xml; else touch {GUARDA}/{p}.sem; fi; fi")
        su(a.serial, f"am force-stop {p}; u=$(stat -c %u /data/data/{p}); mkdir -p /data/data/{p}/shared_prefs; "
                     f"cat > {prefs}; chown $u:$u /data/data/{p}/shared_prefs {prefs}; chmod 660 {prefs}; "
                     f"restorecon -R /data/data/{p}/shared_prefs 2>/dev/null", entrada=novo)
        confere = su(a.serial, f"grep -c -e primary_color_2 -e is_using_system_theme {prefs}").strip()
        print(f"  {p}: {'ok' if confere == '2' else 'CONFERIR (' + confere + ')'}")
    if not a.aplicar and not a.desfazer:
        print("SIMULACAO: nada mudou (use --aplicar).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
