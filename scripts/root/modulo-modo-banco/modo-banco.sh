#!/system/bin/sh
# a12-modo-banco (05/12/2026, Rafael: "os apps botoes e o restante devem estar alinhados com os apps que eu uso como o
# mercado pago"). O Mercado Pago pediu para fechar o aFreeRDP e o Botoes (acessibilidade + acesso remoto) antes de abrir.
# Apps sensiveis: so os de extras.txt (dinheiro e documento). Le, do buffer de eventos do Android, cada app que vem para a frente (wm_resume_activity, sem ficar consultando):
#   app sensivel na frente  -> guarda a lista de acessibilidade, tira Botoes e KDE Connect dela e fecha aFreeRDP/aRDP
#   outro app na frente     -> devolve a lista guardada (os apps remotos o Rafael reabre quando quiser)
# Uso: modo-banco.sh vigiar | estado | devolver      Log: /data/adb/a12-modo-banco.log
M=${MODO_BANCO_DIR:-/data/adb/modules/a12-modo-banco}
SALVO=${MODO_BANCO_SALVO:-/data/adb/a12-modo-banco.acess}
# 07/12/2026: o Next se ENCERRA (TerminateException do antifraude) com a depuracao ADB ligada [Certo: teste no A12 com o ADB
# desligado ele abriu e ficou]. Apps de sem-adb.txt: o ADB desliga enquanto estao na frente e volta ao sair.
ADB_SALVO=${MODO_BANCO_ADB:-/data/adb/a12-modo-banco.adb}
L=${MODO_BANCO_LOG:-/data/adb/a12-modo-banco.log}
TIRAR="br.kit.botoes/ org.kde.kdeconnect_tp/ app.lawnchair/"  # 08/12: o Lawnchair (dois toques = desligar a tela) tambem sai e volta
REMOTOS="com.freerdp.afreerdp com.iiordanov.freeaRDP"

reg() { echo "$(date '+%F %T') $*" >> "$L"; }
tel() { # 06/12/2026 (telemetria maxima): evento no spool que o univo-tel do PC le (pasta do shell; arquivo novo = do shell)
  _d=${MODO_BANCO_SPOOL:-/data/local/tmp/univo-tel/spool}; [ -d "$_d" ] || return 0
  _f="$_d/$(date +%Y%m%d).jsonl"; _n=0; [ -e "$_f" ] || _n=1
  printf '{"ts":%s,"tipo":"evento","dispositivo":"a12","nome":"%s","detalhe":%s}\n' "$(date +%s)" "$1" "$2" >> "$_f" 2>/dev/null
  [ "$_n" = 1 ] && { chown 2000:2000 "$_f"; chmod 600 "$_f"; } 2>/dev/null
  return 0
}

sensiveis() {
  { grep -v '^#' "$M/extras.txt" 2>/dev/null; grep -v '^#' "$M/sem-adb.txt" 2>/dev/null; } | tr -d '\r ' | grep . | sort -u
}

sem_adb() {
  grep -v '^#' "$M/sem-adb.txt" 2>/dev/null | tr -d '\r ' | grep -qx "$1"
}

pacote_da_linha() {
  # wm_resume_activity: [0,244902945,359,com.foo/.Bar]                     -> com.foo
  # wm_create_activity: [0,244902945,359,com.foo/.Bar,android.intent.action.MAIN,NULL,NULL,270532608] -> com.foo
  #   (06/12/2026: o Mercado Pago ja estava aberto em segundo plano e pediu a conferencia do Play ANTES de qualquer
  #   resume/processo novo; a CRIACAO da tela e o 1o sinal)
  # am_proc_start (so de tela): [0,9123,10234,com.foo,top-activity,{com.foo/com.foo.Main}] -> com.foo (ANTES da 1a tela:
  # o Mercado Pago confere a acessibilidade logo ao abrir; esperar a tela aparecer chegava tarde). Processo de servico: ignora.
  # 10/12/2026 (auditoria): o am_proc_start de SERVICO vem SEM chaves ("[0,pid,uid,pacote,service,pacote/.InitService]") e
  # passava como tela aberta: o e-Titulo sobe um servico a cada boot e o modo banco ficava ligado a noite toda. Agora vale
  # o 4o campo: pacote sem "/" = am_proc_start, e so conta se o 5o campo for de tela (com ou sem chaves).
  case "$(echo "$1" | cut -d, -f4)" in
    */*) ;;
    *) case "$(echo "$1" | cut -d, -f5)" in activity|top-activity|pre-top-activity|next-activity|next-top-activity) ;; *) return 0 ;; esac ;;
  esac
  echo "$1" | sed -n 's/^.*[,{]\([A-Za-z0-9_.]*\)\/.*$/\1/p'
}

# 06/12/2026: telas DE PASSAGEM no meio do app de banco nao contam como "saiu": senha/digital (Configuracoes, biometria
# da Samsung), o aviso do proprio Play, o Google, permissoes, teclado e a aba de navegador que o banco abre por dentro.
# Antes elas devolviam o Botoes no meio do caminho e o Play pedia para fecha-lo.
NEUTROS="android com.android.systemui com.android.settings com.android.vending com.google.android.gms com.google.android.gsf
com.samsung.android.biometrics.app.setting com.google.android.permissioncontroller com.android.permissioncontroller
helium314.keyboard com.google.android.webview com.android.intentresolver com.samsung.android.authfw"
neutro() {  # $1 = pacote, $2 = linha inteira
  case "$2" in *customtabs*|*ExternalAppBrowser*|*CustomTab*) return 0 ;; esac
  for n in $NEUTROS; do [ "$1" = "$n" ] && return 0; done
  return 1
}

curar() {  # o "Fechar app" do Play mata o Botoes e o servico dele fica parado: tira e devolve na lista = o Android religa
  a=$(settings get secure enabled_accessibility_services)
  case "$a" in *br.kit.botoes/*) ;; *) return 0 ;; esac
  pidof br.kit.botoes >/dev/null 2>&1 && return 0
  sem=$(echo "$a" | tr ':' '\n' | grep -v '^br.kit.botoes/' | paste -sd: -)
  if [ -n "$sem" ]; then settings put secure enabled_accessibility_services "$sem"
  else settings delete secure enabled_accessibility_services >/dev/null 2>&1; fi
  sleep 1
  settings put secure enabled_accessibility_services "$a"
  settings put secure accessibility_enabled 1
  reg "Botoes estava parado (fechado pelo Play?): religado"
  tel modo_banco '{"acao":"religou_botoes"}'
}

LAWN="app.lawnchair/app.lawnchair.LawnchairAccessibilityService"
BOTOES="br.kit.botoes/br.kit.botoes.Servico"
garantir_servico() {  # $1 = pacote, $2 = servico. 08/12/2026: o Android TIRA da lista o servico de um app forcado a parar
  # (force-stop do Ordem-A-Z, "Fechar app" da Play, cache de icones): os dois toques, os botoes de volume e a trava de
  # toque paravam. Fora do modo banco, o servico volta na lista (o Android religa).
  [ -s "$SALVO" ] && return 0
  pm path "$1" >/dev/null 2>&1 || return 0
  a=$(settings get secure enabled_accessibility_services)
  case "$a" in *"$2"*) return 0 ;; esac
  if [ -z "$a" ] || [ "$a" = null ]; then novo="$2"; else novo="$a:$2"; fi
  settings put secure enabled_accessibility_services "$novo"
  settings put secure accessibility_enabled 1
  reg "$1 estava fora da acessibilidade (force-stop?): devolvido"
  tel modo_banco "{\"acao\":\"religou\",\"app\":\"$1\"}"
}
ATRASO=${MODO_BANCO_ATRASO:-4}
garantir_agora() { garantir_servico app.lawnchair "$LAWN"; garantir_servico br.kit.botoes "$BOTOES"; }
# o Android tira o servico COM ATRASO depois do force-stop (visto em 08/12: 1 s depois de devolvido, sumiu de novo):
# confere agora e de novo ATRASO segundos depois, em segundo plano (o vigia segue lendo os eventos)
garantir_lawnchair() {
  garantir_agora
  [ "$ATRASO" -gt 0 ] 2>/dev/null && ( sleep "$ATRASO"; garantir_agora ) &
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
    tel modo_banco "{\"acao\":\"entrou\",\"app\":\"$(echo "$1" | tr -cd 'A-Za-z0-9._' | cut -c1-80)\"}"
  fi
  for r in $REMOTOS; do am force-stop "$r" 2>/dev/null; done
  if sem_adb "$1" && [ ! -s "$ADB_SALVO" ]; then
    estado=$(settings get global adb_enabled)
    case "$estado" in 0|1) ;; *) estado=1 ;; esac
    printf '%s' "$estado" > "$ADB_SALVO"
    printf '%s %s 0' "$(date +%s)" "$1" > "$ADB_SALVO.app"   # quando, qual app, ja reaberto?
    settings put global adb_enabled 0
    reg "entrou ($1): depuracao ADB desligada (antifraude); volta ao sair"
    tel modo_banco "{\"acao\":\"adb_desligado\",\"app\":\"$(echo "$1" | tr -cd 'A-Za-z0-9._' | cut -c1-80)\"}"
  fi
  reg "entrou ($1): acessibilidade sem Botoes/KDE Connect, remotos fechados"
}

devolver_adb() {
  [ -s "$ADB_SALVO" ] || return 0
  [ "$(cat "$ADB_SALVO")" = 1 ] && settings put global adb_enabled 1
  rm -f "$ADB_SALVO" "$ADB_SALVO.app"
  reg "saiu: depuracao ADB devolvida"
  tel modo_banco '{"acao":"adb_devolvido"}'
}

devolver() {
  devolver_adb
  [ -s "$SALVO" ] || return 0
  settings put secure enabled_accessibility_services "$(cat "$SALVO")"
  settings put secure accessibility_enabled 1
  rm -f "$SALVO"
  reg "saiu: acessibilidade devolvida"
  tel modo_banco '{"acao":"saiu"}'
}

reabrir() {  # o ADB desliga TARDE para o antifraude (ms): se o app morreu ate 15 s depois de abrir, reabre UMA vez, ja sem ADB
  [ -s "$ADB_SALVO.app" ] || return 1
  read -r t0 app ja < "$ADB_SALVO.app"
  [ "$ja" = 0 ] && [ $(( $(date +%s) - t0 )) -le 15 ] || return 1
  printf '%s %s 1' "$t0" "$app" > "$ADB_SALVO.app"
  # o antifraude ve o adbd de pe (init.svc.adbd): espera ele PARAR de fato (ate 10 s) e o app morrer de vez
  i=0; while [ "$(getprop init.svc.adbd)" = running ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i + 1)); done
  am force-stop "$app" 2>/dev/null; sleep 1
  monkey -p "$app" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  reg "reaberto ($app): morreu ao abrir com o ADB ainda ligado; agora sem ADB"
  tel modo_banco "{\"acao\":\"reabriu\",\"app\":\"$(echo "$app" | tr -cd 'A-Za-z0-9._' | cut -c1-80)\"}"
  return 0
}

vigiar() {
  lista=$(sensiveis)
  reg "vigia ligado ($(echo "$lista" | grep -c .) apps sensiveis)"
  devolver  # reiniciou no meio do modo banco
  while read -r linha; do
    p=$(pacote_da_linha "$linha")
    [ -n "$p" ] || continue
    if echo "$lista" | grep -qx "$p"; then entrar "$p"
    elif neutro "$p" "$linha"; then :
    elif reabrir; then :
    else devolver; curar; garantir_lawnchair; fi
  done
}

case "${1:-vigiar}" in
  vigiar) logcat -b events -v raw -T 1 -s wm_create_activity wm_restart_activity wm_resume_activity am_proc_start 2>/dev/null | vigiar ;;
  vigiar-entrada) vigiar ;;  # testes: linhas pela entrada padrao
  devolver) devolver ;;
  estado) [ -s "$SALVO" ] && echo "modo banco: ATIVO" || echo "modo banco: inativo"; sensiveis | sed 's/^/  /' ;;
esac
