#!/system/bin/sh
# uninstall.sh - modulo a12-embeeded (Magisk). O Magisk roda ao remover o modulo (app Magisk > Modulos > Remover,
# no reinicio seguinte). Restaura o que estiver em antes/ (menos o zram, que o proprio boot ja volta ao padrao) e guarda a pasta de dados com o registro
# (/data/adb/a12-embeeded.removido-DATA), sem apagar nada do usuario.
# O debloat some sozinho: as pastas .replace moram dentro do modulo, que o Magisk apaga.
# DESFAZER a remocao: instalar o .zip de novo (o ajustes.conf guardado pode voltar a mao para /data/adb/a12-embeeded/).

MODDIR=${0%/*}
. "$MODDIR/comum.sh"
precisa_root
desfazer_tudo sem_zram   # zram: o boot ja volta ao padrao do aparelho
[ -d "$DADOS" ] && mv "$DADOS" "$DADOS.removido-$(date +%Y%m%d-%H%M%S)"
exit 0
