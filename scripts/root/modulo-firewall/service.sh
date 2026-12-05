#!/system/bin/sh
# a12-firewall: no boot, refaz a cadeia a12emb pela lista /data/adb/a12-firewall/apps.txt (as regras somem ao reiniciar).
MODDIR=${0%/*}
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 5; done
sleep 20
sh "$MODDIR/firewall.sh" aplicar >/dev/null 2>&1
