#!/system/bin/sh
# service.sh - modulo a12-embeeded (Magisk). O Magisk roda sem argumento no boot (late_start), como root.
#
# O que faz: espera o boot completo, zera a contagem de boots falhos e aplica os ajustes ligados no ajustes.conf
#   (zram, swappiness, escalonador de E/S, governador). Antes de mudar grava o valor original em
#   /data/adb/a12-embeeded/antes/. Chave voltou a 0 = restaura o original. Padrao: APLICAR=0 = SIMULACAO.
# Uso (root):
#   su -c sh /data/adb/modules/a12-embeeded/service.sh --estado     mostra chaves e valores atuais (nada muda)
#   su -c sh /data/adb/modules/a12-embeeded/service.sh --simular    mostra o que faria (nada muda)
#   su -c sh /data/adb/modules/a12-embeeded/service.sh --agora      aplica ja, conforme o conf (sem esperar o boot)
#   su -c sh /data/adb/modules/a12-embeeded/service.sh --desfazer   DESFAZER: volta tudo de antes/ sem reiniciar
# Reiniciar tambem desfaz: estes valores nao sobrevivem ao boot sem o modulo.
# Boot seguro: veja o cabecalho do post-fs-data.sh (modo de seguranca do Android desliga os modulos do Magisk).

MODDIR=${0%/*}
. "$MODDIR/comum.sh"

esperar_boot() {
  i=0
  until [ "$(getprop sys.boot_completed)" = 1 ]; do
    i=$((i + 1)); [ "$i" -gt 120 ] && { log "boot nao completou em 10 min; ajustes NAO aplicados"; exit 0; }
    sleep 5
  done
  sleep 30   # deixa o sistema assentar (o zram e mexido com swapoff)
}

case "$1" in
  "") precisa_root; esperar_boot ;;
  --agora) precisa_root ;;
  --simular) precisa_root; SIMULAR=1 ;;
  --estado) precisa_root; mostrar_estado; exit 0 ;;
  --desfazer) precisa_root; desfazer_tudo; exit 0 ;;
  *) echo "uso: service.sh [--estado|--simular|--agora|--desfazer]"; exit 2 ;;
esac

echo 0 > "$TENT" 2>/dev/null   # o boot chegou ao fim: zera a contagem do post-fs-data
definir_modo
ajustes_todos
exit 0
