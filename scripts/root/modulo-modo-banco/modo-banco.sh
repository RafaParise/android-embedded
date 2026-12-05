#!/system/bin/sh
# a12-modo-banco (05/12/2026, Rafael: "os apps botoes e o restante devem estar alinhados com os apps que eu uso como o
# mercado pago"). O Mercado Pago pediu para fechar o aFreeRDP e o Botoes (acessibilidade + acesso remoto) antes de abrir.
# Apps sensiveis: so os de extras.txt (dinheiro e documento). Le, do buffer de eventos do Android, cada app que vem para a frente (wm_resume_activity, sem ficar consultando):
#   app sensivel na frente  -> guarda a lista de acessibilidade, tira Botoes e KDE Connect dela e fecha aFreeRDP/aRDP
#   outro app na frente     -> devolve a lista guardada (os apps remotos o Rafael reabre quando quiser)
# Uso: modo-banco.sh vigiar | estado | devolver      Log: /data/adb/a12-modo-banco.log
M=${MODO_BANCO_DIR:-/data/adb/modules/a12-modo-banco}
SALVO=${MODO_BANCO_SALVO:-/data/adb/a12-modo-banco.acess}
L=${MODO_BANCO_LOG:-/data/adb/a12-modo-banco.log}
TIRAR="br.kit.botoes/ org.kde.kdeconnect_tp/"
REMOTOS="com.freerdp.afreerdp com.iiordanov.freeaRDP"

reg() { echo "$(date '+%F %T') $*" >> "$L"; }

sensiveis() {
  grep -v '^#' "$M/extras.txt" 2>/dev/null | tr -d '\r ' | grep . | sort -u
}

pacote_da_linha() {
  # wm_resume_activity: [0,244902945,359,com.foo/.Bar]                     -> com.foo
  # am_proc_start (so de tela): [0,9123,10234,com.foo,top-activity,{com.foo/com.foo.Main}] -> com.foo (ANTES da 1a tela:
  # o Mercado Pago confere a acessibilidade logo ao abrir; esperar a tela aparecer chegava tarde). Processo de servico: ignora.
  case "$1" in
    *,activity,*|*,top-activity,*|*,next-activity,*|*,next-top-activity,*) ;;
    *,*,*,*,*,*) return 0 ;;
  esac
  echo "$1" | sed -n 's/^.*[,{]\([A-Za-z0-9_.]*\)\/.*$/\1/p'
}

sem_remotos() {  # lista de acessibilidade sem os servicos de TIRAR
  echo "$1" | tr ':' '\n' | while read -r s; do
    tira=0
    for t in $TIRAR; do case "$s" in "$t"*) tira=1 ;; esac; done
    [ "$tira" = 0 ] && [ -n "$s" ] && echo "$s"
  done | paste -sd: -
}

entrar() {  # $1 = pacote sensivel
  if [ ! -s "$SALVO" ]; then
    atual=$(settings get secure enabled_accessibility_services)
    [ "$atual" = null ] && atual=""
    printf '%s' "$atual" > "$SALVO"
    novo=$(sem_remotos "$atual")
    if [ -n "$novo" ]; then settings put secure enabled_accessibility_services "$novo"
    else settings delete secure enabled_accessibility_services >/dev/null 2>&1; fi
  fi
  for r in $REMOTOS; do am force-stop "$r" 2>/dev/null; done
  reg "entrou ($1): acessibilidade sem Botoes/KDE Connect, remotos fechados"
}

devolver() {
  [ -s "$SALVO" ] || return 0
  settings put secure enabled_accessibility_services "$(cat "$SALVO")"
  settings put secure accessibility_enabled 1
  rm -f "$SALVO"
  reg "saiu: acessibilidade devolvida"
}

vigiar() {
  lista=$(sensiveis)
  reg "vigia ligado ($(echo "$lista" | grep -c .) apps sensiveis)"
  devolver  # reiniciou no meio do modo banco
  while read -r linha; do
    p=$(pacote_da_linha "$linha")
    [ -n "$p" ] || continue
    if echo "$lista" | grep -qx "$p"; then entrar "$p"; else devolver; fi
  done
}

case "${1:-vigiar}" in
  vigiar) logcat -b events -v raw -T 1 -s wm_resume_activity am_proc_start 2>/dev/null | vigiar ;;
  vigiar-entrada) vigiar ;;  # testes: linhas pela entrada padrao
  devolver) devolver ;;
  estado) [ -s "$SALVO" ] && echo "modo banco: ATIVO" || echo "modo banco: inativo"; sensiveis | sed 's/^/  /' ;;
esac
