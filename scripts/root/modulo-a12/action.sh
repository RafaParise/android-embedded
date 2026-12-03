#!/system/bin/sh
# action.sh - botao "Acao" do modulo no app Magisk (v28+): so MOSTRA o estado (chaves, valores, pastas escondidas).
# Nada muda. O mesmo que: su -c sh /data/adb/modules/a12-embeeded/service.sh --estado
MODDIR=${0%/*}
. "$MODDIR/comum.sh"
precisa_root
mostrar_estado
exit 0
