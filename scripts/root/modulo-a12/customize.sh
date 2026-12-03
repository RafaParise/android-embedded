#!/system/bin/sh
# customize.sh - instalador do modulo a12-embeeded (o Magisk le dentro do proprio instalador: ui_print, abort,
# set_perm_recursive, $MODPATH e $API vem dele). Instalar: app Magisk > Modulos > Instalar do armazenamento >
# a12-embeeded-v*.zip (gerado por scripts/root/montar-modulo.py --aplicar). Nao muda nada do sistema:
# so copia o ajustes.conf padrao (tudo DESLIGADO, APLICAR=0) para /data/adb/a12-embeeded/, sem sobrescrever o seu.
# DESFAZER: app Magisk > Modulos > a12-embeeded > Remover e reiniciar (roda o uninstall.sh).
# Boot seguro: veja o cabecalho do post-fs-data.sh.

SKIPUNZIP=0

modelo=$(getprop ro.product.model)
case "$modelo" in
  SM-A125*) ui_print "- aparelho $modelo: ok" ;;
  *) abort "! aparelho $modelo: este modulo e so do Galaxy A12 (SM-A125M)" ;;
esac
[ "$API" = 31 ] || ui_print "! aviso: API $API (o modulo foi feito e medido no Android 12 = API 31)"

DADOS=/data/adb/a12-embeeded
mkdir -p "$DADOS/antes"
if [ -f "$DADOS/ajustes.conf" ]; then
  ui_print "- mantendo o seu $DADOS/ajustes.conf"
else
  cp "$MODPATH/ajustes.conf" "$DADOS/ajustes.conf"
  ui_print "- ajustes.conf padrao copiado (tudo DESLIGADO, APLICAR=0 = simulacao)"
fi
chmod 700 "$DADOS"
set_perm_recursive "$MODPATH" 0 0 0755 0644
ui_print "- edite $DADOS/ajustes.conf, ligue UMA chave por vez e reinicie"
ui_print "- registro: $DADOS/registro.log"
