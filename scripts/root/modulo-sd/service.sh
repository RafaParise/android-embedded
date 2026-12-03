#!/system/bin/sh
# a12-sd: sobe o laco do gerente do cartao (um so; reinstalar nao cria outro), com a menor prioridade de CPU e de disco.
# Parar: Magisk > Modulos > a12-sd > desligar ou remover. Estado: sh /data/adb/modules/a12-sd/sd-gerente.sh estado
MODDIR=${0%/*}
D=/data/adb/a12-sd
mkdir -p "$D"
p=$(cat "$D/laco.pid" 2>/dev/null)
[ -n "$p" ] && [ -d "/proc/$p" ] && grep -q sd-gerente "/proc/$p/cmdline" 2>/dev/null && exit 0
[ -f "$D/modo" ] || echo simular > "$D/modo"
if command -v ionice >/dev/null 2>&1; then P="ionice -c 3 nice -n 19"; else P="nice -n 19"; fi
# shellcheck disable=SC2086 # P sao varias palavras de proposito
$P sh "$MODDIR/sd-gerente.sh" laco </dev/null >/dev/null 2>&1 &
echo $! > "$D/laco.pid"
