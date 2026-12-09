#!/system/bin/sh
MODDIR=${0%/*}
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 10; done
sleep 20
while :; do  # se cair, volta em 10 s
  sh "$MODDIR/maximo.sh" vigiar
  sleep 10
done
