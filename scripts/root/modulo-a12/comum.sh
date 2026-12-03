# comum.sh - funcoes do modulo a12-embeeded (lido por post-fs-data.sh, service.sh, uninstall.sh e action.sh).
# Nao roda sozinho. Quem le precisa definir MODDIR antes.
# A12_RAIZ_TESTE: so para os testes no PC (prefixo falso para /sys, /proc, /dev e /data). No aparelho fica vazio.

R="${A12_RAIZ_TESTE:-}"
DADOS="$R/data/adb/a12-embeeded"
ANTES="$DADOS/antes"
REG="$DADOS/registro.log"
TENT="$DADOS/boots-sem-concluir"
CONF="$DADOS/ajustes.conf"
[ -f "$CONF" ] || CONF="$MODDIR/ajustes.conf"
SIMULAR="${SIMULAR:-0}"
EFETIVO=0

precisa_root() {
  if [ "$(id -u 2>/dev/null)" != "0" ]; then
    echo "precisa de root (etapa 2): este script roda pelo Magisk ou com su -c"
    exit 3
  fi
}

log() {
  echo "$*"
  mkdir -p "$DADOS" 2>/dev/null
  echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$REG" 2>/dev/null
}

# chave NOME PADRAO: le NOME=valor do ajustes.conf sem executar o arquivo (so letras, numeros, _ . -)
chave() {
  _v=""
  [ -f "$CONF" ] && _v=$(sed -n "s/^$1=\([A-Za-z0-9_.-]*\).*/\1/p" "$CONF" | tail -n 1)
  if [ -n "$_v" ]; then echo "$_v"; else echo "$2"; fi
}

# definir_modo: EFETIVO=1 so com APLICAR=1 no conf e sem --simular
definir_modo() {
  EFETIVO=0
  if [ "$SIMULAR" != 1 ] && [ "$(chave APLICAR 0)" = 1 ]; then EFETIVO=1; fi
  if [ "$EFETIVO" = 1 ]; then log "modo: APLICAR"; else log "modo: SIMULACAO (nada muda)"; fi
}

numero() {  # numero VALOR MIN MAX
  case "$1" in ''|*[!0-9]*) return 1 ;; esac
  [ "$1" -ge "$2" ] && [ "$1" -le "$3" ]
}

selecionado() { sed -n 's/.*\[\([^]]*\)\].*/\1/p' "$1"; }

listado() {  # listado ARQUIVO VALOR: o valor aparece na lista do kernel (com ou sem colchetes)
  tr -d '[]' < "$1" | tr ' ' '\n' | grep -qx "$2"
}

escrever() {  # escrever ARQUIVO VALOR
  if [ "$EFETIVO" = 1 ]; then
    if echo "$2" > "$1" 2>/dev/null; then log "ok: $1 = $2"; else log "FALHOU: $1 = $2"; fi
  else
    log "simulacao: $1 = $2"
  fi
}

guardar_antes() {  # guardar_antes NOME VALOR: so a 1a vez (o original do kernel)
  [ -f "$ANTES/$1" ] && return 0
  if [ "$EFETIVO" = 1 ]; then
    mkdir -p "$ANTES" && echo "$2" > "$ANTES/$1" && log "antes: $1 = $2"
  else
    log "simulacao: guardaria antes/$1 = $2"
  fi
}

restaurar_um() {  # restaurar_um NOME ARQUIVO
  [ -f "$ANTES/$1" ] || return 0
  escrever "$2" "$(cat "$ANTES/$1")"
  [ "$EFETIVO" = 1 ] && rm -f "$ANTES/$1"
  return 0
}

ajuste_swappiness() {
  f="$R/proc/sys/vm/swappiness"
  [ -f "$f" ] || { log "swappiness: $f nao existe"; return 0; }
  if [ "$(chave SWAPPINESS 0)" = 1 ]; then
    v=$(chave SWAPPINESS_VALOR 100)
    numero "$v" 0 200 || { log "swappiness: valor invalido '$v'; nada feito"; return 0; }
    guardar_antes swappiness "$(cat "$f")"
    escrever "$f" "$v"
  else
    restaurar_um swappiness "$f"
  fi
}

ajuste_escalonador() {
  d=$(chave ES_DISPOSITIVO mmcblk0)
  f="$R/sys/block/$d/queue/scheduler"
  if [ "$(chave ESCALONADOR 0)" = 1 ]; then
    [ -f "$f" ] || { log "escalonador: $f nao existe"; return 0; }
    v=$(chave ESCALONADOR_VALOR mq-deadline)
    listado "$f" "$v" || { log "escalonador: '$v' fora da lista do kernel ($(cat "$f")); nada feito"; return 0; }
    guardar_antes "escalonador_$d" "$(selecionado "$f")"
    escrever "$f" "$v"
  else
    for a in "$ANTES"/escalonador_*; do   # todos os dispositivos ja mexidos, mesmo se ES_DISPOSITIVO mudou
      [ -f "$a" ] || continue
      dd="${a##*/escalonador_}"
      restaurar_um "escalonador_$dd" "$R/sys/block/$dd/queue/scheduler"
    done
  fi
}

ajuste_governador() {
  liga=$(chave GOVERNADOR 0)
  v=$(chave GOVERNADOR_VALOR schedutil)
  for p in "$R"/sys/devices/system/cpu/cpufreq/policy*; do
    [ -f "$p/scaling_governor" ] || continue
    n="governador_${p##*/}"
    if [ "$liga" = 1 ]; then
      if [ "$v" = performance ]; then
        log "governador: 'performance' recusado (RADAR-DESEMPENHO: esquenta e o SDHMS fecha o app visivel)"; return 0
      fi
      listado "$p/scaling_available_governors" "$v" || { log "governador: '$v' fora da lista de ${p##*/}; nada feito"; continue; }
      guardar_antes "$n" "$(cat "$p/scaling_governor")"
      escrever "$p/scaling_governor" "$v"
    else
      restaurar_um "$n" "$p/scaling_governor"
    fi
  done
}

zram_refazer() {  # zram_refazer ALGORITMO BYTES
  z="$R/sys/block/zram0"; dev="$R/dev/block/zram0"
  if [ "$EFETIVO" != 1 ]; then
    log "simulacao: zram -> $1, $2 bytes (swapoff, reset, comp_algorithm, disksize, mkswap, swapon)"; return 0
  fi
  for c in swapoff swapon mkswap; do
    command -v "$c" >/dev/null 2>&1 || { log "zram: falta o comando $c; nada feito"; return 1; }
  done
  swapoff "$dev" || { log "zram: swapoff falhou (memoria cheia?); nada feito"; return 1; }
  echo 1 > "$z/reset"
  echo "$1" > "$z/comp_algorithm"
  echo "$2" > "$z/disksize"
  if mkswap "$dev" >/dev/null 2>&1 && swapon "$dev"; then
    log "ok: zram $1 $2 bytes"
  else
    log "FALHOU: zram sem swap ate reiniciar (reiniciar volta o padrao do aparelho)"; return 1
  fi
}

ajuste_zram() {
  z="$R/sys/block/zram0"
  [ -f "$z/comp_algorithm" ] || { log "zram: $z nao existe"; return 0; }
  if [ "$(chave ZRAM 0)" = 1 ]; then
    alg=$(chave ZRAM_ALGORITMO zstd); mb=$(chave ZRAM_TAMANHO_MB 4096)
    listado "$z/comp_algorithm" "$alg" || { log "zram: '$alg' fora da lista do kernel ($(cat "$z/comp_algorithm")); nada feito"; return 0; }
    numero "$mb" 512 6144 || { log "zram: tamanho invalido '$mb' (512 a 6144 MB); nada feito"; return 0; }
    bytes=$((mb * 1048576))
    a_alg=$(selecionado "$z/comp_algorithm"); a_tam=$(cat "$z/disksize")
    if [ "$a_alg" = "$alg" ] && [ "$a_tam" = "$bytes" ]; then log "zram: ja esta em $alg $bytes"; return 0; fi
    guardar_antes zram_algoritmo "$a_alg"
    guardar_antes zram_tamanho "$a_tam"
    zram_refazer "$alg" "$bytes"
  elif [ -f "$ANTES/zram_algoritmo" ] && [ -f "$ANTES/zram_tamanho" ]; then
    o_alg=$(cat "$ANTES/zram_algoritmo"); o_tam=$(cat "$ANTES/zram_tamanho")
    if [ "$(selecionado "$z/comp_algorithm")" = "$o_alg" ] && [ "$(cat "$z/disksize")" = "$o_tam" ]; then
      log "zram: ja no original ($o_alg $o_tam)"
    else
      zram_refazer "$o_alg" "$o_tam" || return 0
    fi
    [ "$EFETIVO" = 1 ] && rm -f "$ANTES/zram_algoritmo" "$ANTES/zram_tamanho"
  fi
  return 0
}

ajustes_todos() {
  ajuste_swappiness
  ajuste_escalonador
  ajuste_governador
  ajuste_zram
}

# desfazer_tudo [sem_zram]: restaura todo antes/ agora (como se as chaves estivessem em 0), mesmo com APLICAR=0.
# sem_zram (uninstall.sh, que roda no meio do boot): o zram ja nasce no padrao a cada boot e mexer nele com swapoff
# antes do fim do boot e arriscado; so apaga o registro dele.
desfazer_tudo() {
  EFETIVO=1
  log "desfazer: restaurando o que esta em $ANTES"
  CONF=/dev/null
  ajuste_swappiness
  ajuste_escalonador
  ajuste_governador
  if [ "$1" = sem_zram ]; then
    rm -f "$ANTES/zram_algoritmo" "$ANTES/zram_tamanho"
  else
    ajuste_zram
  fi
}

# criar_replace LISTA: cada linha "/system/priv-app/Pasta|pacote|lote" vira $MODDIR/system/.../Pasta/.replace
criar_replace() {
  [ -f "$1" ] || { log "debloat: $1 nao existe"; return 0; }
  _n=0
  while IFS='|' read -r dir pac _lote; do
    case "$dir" in ''|'#'*) continue ;; esac
    case "$dir" in *..*|*' '*) log "debloat: caminho recusado '$dir'"; continue ;; esac
    case "$dir" in
      /system/app/*|/system/priv-app/*) alvo="$MODDIR/system/${dir#/system/}" ;;
      /product/app/*|/product/priv-app/*|/system_ext/app/*|/system_ext/priv-app/*|/vendor/app/*|/vendor/priv-app/*)
        alvo="$MODDIR/system$dir" ;;
      *) log "debloat: caminho fora de app/priv-app recusado '$dir'"; continue ;;
    esac
    if [ "$EFETIVO" = 1 ]; then
      mkdir -p "$alvo" && touch "$alvo/.replace" && _n=$((_n + 1))
    else
      log "simulacao: esconderia $dir ($pac)"; _n=$((_n + 1))
    fi
  done < "$1"
  log "debloat: $_n pasta(s) de $(basename "$1")"
}

# sincronizar_debloat: refaz $MODDIR/system do zero a cada boot conforme DEBLOAT e CALOR_SDHMS
sincronizar_debloat() {
  if [ -n "$MODDIR" ] && [ -d "$MODDIR/system" ]; then
    if [ "$EFETIVO" = 1 ]; then
      rm -rf "$MODDIR/system"   # o modulo nao tem outro arquivo em system/: so as pastas .replace criadas aqui
    elif [ "$SIMULAR" != 1 ]; then
      # APLICAR voltou a 0 no boot: e desfazer (sem isso as pastas de um APLICAR=1 antigo ficariam escondidas)
      log "APLICAR=0: apagando as pastas escondidas de antes (desfazer do debloat)"
      rm -rf "$MODDIR/system"
    fi
  fi
  [ "$(chave DEBLOAT 0)" = 1 ] && criar_replace "$MODDIR/debloat.lista"
  [ "$(chave CALOR_SDHMS 0)" = 1 ] && { log "AVISO: CALOR_SDHMS=1 (protecao termica dos apps escondida)"; criar_replace "$MODDIR/calor.lista"; }
  return 0
}

mostrar_estado() {
  echo "conf: $CONF  (APLICAR=$(chave APLICAR 0) DEBLOAT=$(chave DEBLOAT 0) ZRAM=$(chave ZRAM 0) SWAPPINESS=$(chave SWAPPINESS 0) ESCALONADOR=$(chave ESCALONADOR 0) GOVERNADOR=$(chave GOVERNADOR 0) CALOR_SDHMS=$(chave CALOR_SDHMS 0))"
  [ -f "$R/sys/block/zram0/comp_algorithm" ] && echo "zram: $(cat "$R/sys/block/zram0/comp_algorithm") $(cat "$R/sys/block/zram0/disksize" 2>/dev/null) bytes"
  [ -f "$R/proc/sys/vm/swappiness" ] && echo "swappiness: $(cat "$R/proc/sys/vm/swappiness")"
  d=$(chave ES_DISPOSITIVO mmcblk0)
  [ -f "$R/sys/block/$d/queue/scheduler" ] && echo "escalonador $d: $(cat "$R/sys/block/$d/queue/scheduler")"
  for p in "$R"/sys/devices/system/cpu/cpufreq/policy*; do
    [ -f "$p/scaling_governor" ] && echo "governador ${p##*/}: $(cat "$p/scaling_governor")"
  done
  echo "pastas escondidas agora: $(find "$MODDIR/system" -name .replace 2>/dev/null | wc -l)"
  echo "antes/: $(ls "$ANTES" 2>/dev/null | tr '\n' ' ')"
  echo "boots sem concluir: $(cat "$TENT" 2>/dev/null || echo 0)"
}
