#!/system/bin/sh
MODDIR=${0%/*}
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 10; done
sleep 30
while :; do  # se o logcat cair, volta em 10 s
  sh "$MODDIR/modo-banco.sh" vigiar
  sleep 10
done
