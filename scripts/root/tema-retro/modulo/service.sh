#!/system/bin/sh
# service.sh - modulo a12-retro (Magisk). Roda depois, sem bloquear o boot: quando o boot termina, zera o contador
# da trava do post-fs-data.sh (boot que chega ao fim = fonte aceita pelo sistema).
DADOS=/data/adb/a12-retro
i=0
while [ "$(getprop sys.boot_completed)" != 1 ] && [ "$i" -lt 300 ]; do sleep 2; i=$((i + 1)); done
[ "$(getprop sys.boot_completed)" = 1 ] && echo 0 > "$DADOS/boots-pendentes"
exit 0
