#!/system/bin/sh
# uninstall.sh - modulo a12-retro (Magisk). Roda ao remover o modulo (app Magisk > Modulos > Remover, no reinicio).
# A fonte sobreposta some sozinha: a pasta system/ mora dentro do modulo, que o Magisk apaga. Aqui so se guarda a
# pasta de dados com o registro (/data/adb/a12-retro.removido-DATA), sem apagar nada.
# DESFAZER a remocao: instalar o .zip de novo (o retro.conf guardado pode voltar a mao).
DADOS=/data/adb/a12-retro
[ -d "$DADOS" ] && mv "$DADOS" "$DADOS.removido-$(date +%Y%m%d-%H%M%S)"
exit 0
