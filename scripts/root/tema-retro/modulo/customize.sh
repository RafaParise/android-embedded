#!/system/bin/sh
# customize.sh - instalador do modulo a12-retro (Magisk: ui_print, abort, set_perm_recursive, $MODPATH, $API).
# Instalar: app Magisk > Modulos > Instalar do armazenamento > a12-retro-v*.zip (scripts/root/tema-retro/baixar-fonte.py montar).
# Nao muda nada do sistema na instalacao: so copia o retro.conf padrao (FONTE=0) para /data/adb/a12-retro/.
# DESFAZER: app Magisk > Modulos > a12-retro > Remover e reiniciar. Boot travado: Magisk tira o modulo no modo seguro,
# ou o proprio post-fs-data.sh se desliga no 3o boot que nao chega ao fim.

SKIPUNZIP=0
modelo=$(getprop ro.product.model)
case "$modelo" in
  SM-A125*) ui_print "- aparelho $modelo: ok" ;;
  *) abort "! aparelho $modelo: este modulo e so do Galaxy A12 (SM-A125M)" ;;
esac
[ "$API" = 31 ] || ui_print "! aviso: API $API (feito para o Android 12 / One UI 4.1)"

DADOS=/data/adb/a12-retro
mkdir -p "$DADOS"
if [ -f "$DADOS/retro.conf" ]; then
  ui_print "- mantendo o seu $DADOS/retro.conf"
else
  cp "$MODPATH/retro.conf" "$DADOS/retro.conf"
  ui_print "- retro.conf padrao copiado (FONTE=0 = nada muda)"
fi
chmod 700 "$DADOS"
rm -rf "$MODPATH/system"   # a pasta system/ so nasce no post-fs-data.sh, e so com FONTE=1 e fonte valida
if [ -s "$MODPATH/fonte/retro.ttf" ]; then
  ui_print "- fonte pixel presente (licenca em fonte/LICENCA.txt)"
else
  ui_print "- sem fonte/retro.ttf: o modulo fica instalado e inerte"
fi
set_perm_recursive "$MODPATH" 0 0 0755 0644
ui_print "- para ligar: FONTE=1 em $DADOS/retro.conf e reinicie; registro em $DADOS/registro.log"
