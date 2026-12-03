#!/system/bin/sh
# post-fs-data.sh - modulo a12-embeeded (Magisk). Roda cedo no boot, como root, e BLOQUEIA o boot: so coisa rapida aqui.
#
# O que faz: (1) conta boots que nao chegaram ao fim; no 3o seguido o modulo se desliga sozinho (arquivo "disable",
#   pastas escondidas apagadas); (2) refaz as pastas .replace do debloat (DEBLOAT=1) e do SDHMS (CALOR_SDHMS=1)
#   a partir de debloat.lista e calor.lista. Nada e gravado em particao: o Magisk so sobrepoe na memoria.
#   Com APLICAR=0 (padrao) so escreve no registro o que faria.
# Uso manual (so para ver): su -c sh /data/adb/modules/a12-embeeded/post-fs-data.sh --simular
#
# BOOT SEGURO / DESFAZER:
#   - chave em 0 em /data/adb/a12-embeeded/ajustes.conf e reiniciar = pastas voltam;
#   - app Magisk > Modulos > desligar o a12-embeeded e reiniciar;
#   - celular travado no logo: o Magisk desliga TODOS os modulos ao iniciar no Modo de seguranca do Android
#     (no A12: segurar Volume para baixo quando aparecer o logo) [Provavel: FAQ do Magisk];
#   - com o adb do PC durante o boot: adb wait-for-device shell magisk --remove-modules [Provavel: FAQ do Magisk];
#   - e este proprio script desliga o modulo depois de 3 boots seguidos sem concluir.

MODDIR=${0%/*}
. "$MODDIR/comum.sh"
[ "$1" = "--simular" ] && SIMULAR=1
precisa_root
definir_modo

if [ "$EFETIVO" = 1 ]; then
  t=$(cat "$TENT" 2>/dev/null); numero "$t" 0 99 || t=0
  t=$((t + 1)); echo "$t" > "$TENT"
  if [ "$t" -ge 3 ]; then
    log "3 boots seguidos sem concluir: modulo DESLIGADO (disable) e pastas escondidas apagadas"
    rm -rf "$MODDIR/system"
    touch "$MODDIR/disable"
    echo 0 > "$TENT"
    exit 0
  fi
fi

sincronizar_debloat
exit 0
