#!/system/bin/sh
# sd-gerente.sh - Gerente do cartao (modulo Magisk a12-sd), Rafael 03/12/2026. Desenho: memoria/SD-GERENTE.md
# Leva para o cartao PORTATIL os arquivos que ja esfriaram (fotos, videos, musica, downloads) e deixa na interna tudo o que
# executa (apps, dados de app, Termux: nunca entram na lista). Cada arquivo: copia -> sync -> descarta o cache -> md5 dos dois
# lados -> so entao apaga a origem e anota no diario. Qualquer falha = o arquivo fica onde estava.
#   sd-gerente.sh ciclo      uma passada (respeita o modo: "simular" so anota o que faria; "ligado" leva de verdade)
#   sd-gerente.sh simular    uma passada SO anotando, qualquer que seja o modo
#   sd-gerente.sh estado     modo, cartao, uso da interna e do cartao, ultimo ciclo
#   sd-gerente.sh desfazer [AAAA-MM-DD]   traz de volta (pelo diario) o que foi levado desde a data (padrao: tudo)
#   sd-gerente.sh laco       o que o service.sh roda: espera o boot assentar, um ciclo e depois de hora em hora
# Variaveis (testes): SD_INTERNA SD_CARTAO SD_DADOS SD_CACHE SD_BATERIA SD_AGORA SD_USO_INTERNA SD_USO_CARTAO SD_TELA_APAGADA
#   SD_OCIOSO_MIN (minutos sem toque) SD_CAMERA (1 = Open Camera aberto)
# 06/12/2026 (Rafael: "interna sempre vazia ou quase, tudo no cartao"): a tela fica SEMPRE acesa no cabo (stay_on 7) e o
# gerente nunca rodava ("tela acesa"), e 18 GB de dashcam lotaram a interna. Agora: tela apagada OU 15 min sem toque;
# interna >= 85% = emergencia (roda fora da tomada com bateria >= 30%, leva tudo que nao mudou nos ultimos 30 min);
# nunca com o Open Camera aberto; idades menores; de hora em hora.
# Desfazer o modulo: Magisk > Modulos > a12-sd > remover (os arquivos no cartao continuam la, comuns).

INTERNA=${SD_INTERNA:-/storage/emulated/0}
DADOS=${SD_DADOS:-/data/adb/a12-sd}
CACHE=${SD_CACHE:-/proc/sys/vm/drop_caches}
BAT=${SD_BATERIA:-/sys/class/power_supply/battery}
DIARIO=$DADOS/diario.tsv
LOG=$DADOS/log
MAX_KB=${SD_MAX_KB:-4194304}   # 4 GB por ciclo, em KB: o sh do Android (mksh) faz conta em 32 bits; byte passa de 2^31
MAX_ARQ=${SD_MAX_ARQ:-2000}
mkdir -p "$DADOS"

agora() { [ -n "${SD_AGORA:-}" ] && echo "$SD_AGORA" || date +%s; }
data_txt() { date '+%F %T'; }
anota() {
  [ -f "$LOG" ] && [ "$(stat -c %s "$LOG" 2>/dev/null || echo 0)" -gt 524288 ] && mv -f "$LOG" "$LOG.1"
  echo "$(data_txt) $*" >> "$LOG"
}
modo() { m=$(cat "$DADOS/modo" 2>/dev/null); [ "$m" = ligado ] && echo ligado || echo simular; }
tel() { # 06/12/2026 (telemetria maxima): evento no spool que o univo-tel do PC le pelo adb (pasta do shell; so numeros e
  # palavras fixas). $1 nome, $2 detalhe JSON raso. Arquivo novo fica do shell (2000), senao o leitor nao abre.
  _d=${SD_SPOOL:-/data/local/tmp/univo-tel/spool}; [ -d "$_d" ] || return 0
  _f="$_d/$(date +%Y%m%d).jsonl"; _n=0; [ -e "$_f" ] || _n=1
  printf '{"ts":%s,"tipo":"evento","dispositivo":"a12","nome":"%s","detalhe":%s}\n' "$(date +%s)" "$1" "$2" >> "$_f" 2>/dev/null
  [ "$_n" = 1 ] && { chown 2000:2000 "$_f"; chmod 600 "$_f"; } 2>/dev/null
  return 0
}

cartao() { # /storage/XXXX-XXXX do primeiro cartao portatil montado (ou SD_CARTAO)
  [ -n "${SD_CARTAO:-}" ] && { echo "$SD_CARTAO"; return; }
  u=$(grep -o '/mnt/media_rw/[0-9A-F]\{4\}-[0-9A-F]\{4\}' /proc/mounts 2>/dev/null | head -1)
  [ -n "$u" ] && echo "/storage/${u##*/}"
}
uso() { # $1 = pasta -> % usado (inteiro)
  df -P "$1" 2>/dev/null | awk 'NR==2 {sub("%","",$5); print $5+0}'
}
uso_interna() { [ -n "${SD_USO_INTERNA:-}" ] && echo "$SD_USO_INTERNA" || uso "$INTERNA"; }
uso_cartao() { [ -n "${SD_USO_CARTAO:-}" ] && echo "$SD_USO_CARTAO" || uso "$1"; }

carregando() { s=$(cat "$BAT/status" 2>/dev/null); [ "$s" = Charging ] || [ "$s" = Full ]; }
temperatura() { t=$(cat "$BAT/temp" 2>/dev/null || echo 0); echo $((t / 10)); }
nivel() { n=$(cat "$BAT/capacity" 2>/dev/null); case "$n" in ''|*[!0-9]*) echo 0 ;; *) echo "$n" ;; esac; }
ocioso_min() { # minutos desde o ultimo toque (mLastUserActivityTime e uptime em ms desde o boot)
  [ -n "${SD_OCIOSO_MIN:-}" ] && { echo "$SD_OCIOSO_MIN"; return; }
  u=$(dumpsys power 2>/dev/null | grep -o 'mLastUserActivityTime[^=]*=[0-9]*' | head -1 | sed 's/.*=//')
  up=$(cut -d. -f1 /proc/uptime 2>/dev/null)
  case "$u$up" in ''|*[!0-9]*) echo 0; return ;; esac
  echo $(( (up - u / 1000) / 60 ))
}
# 08/12/2026: o Open Camera fica com o processo vivo no fundo SEM usar a camera e o gerente passou a manha toda em
# "camera aberta". Vale a lista de clientes ATIVOS do servico de camera; sem essa lista (dumpsys falhou), o jeito antigo.
camera_aberta() {
  [ -n "${SD_CAMERA:-}" ] && { [ "$SD_CAMERA" = 1 ]; return; }
  # direto no cano: no A12 o printf e externo e o texto do dumpsys estoura "Argument list too long" (medido)
  c=$(dumpsys media.camera 2>/dev/null | sed -n '/^Active Camera Clients:/{n;p;q;}')
  case "$c" in
    '') pidof net.sourceforge.opencamera >/dev/null 2>&1 ;;   # sem a lista: o jeito antigo
    '[]') return 1 ;;
    *) return 0 ;;
  esac
}
emergencia() { [ "$(uso_interna)" -ge "${SD_EMERGENCIA:-85}" ]; }
tela_apagada() {
  [ -n "${SD_TELA_APAGADA:-}" ] && { [ "$SD_TELA_APAGADA" = 1 ]; return; }
  dumpsys power 2>/dev/null | grep -q 'mWakefulness=Asleep\|mWakefulness=Dozing'
}

pode_rodar() { # motivo de NAO rodar (vazio = pode)
  c=$(cartao)
  [ -n "$c" ] && [ -d "$c" ] || { echo "cartao nao montado"; return; }
  t="$c/.sd-gerente-teste"
  { echo ok > "$t" && rm -f "$t"; } 2>/dev/null || { echo "cartao sem gravacao"; return; }
  camera_aberta && { echo "camera aberta (dashcam usa o cartao)"; return; }
  [ "$(temperatura)" -lt 40 ] || { echo "bateria quente ($(temperatura) C)"; return; }
  if emergencia; then   # interna quase cheia: o Android fecha apps e recusa instalar; vale mais que poupar bateria
    carregando || [ "$(nivel)" -ge 30 ] || { echo "nao esta carregando (interna cheia, mas bateria $(nivel)%)"; return; }
  else
    carregando || { echo "nao esta carregando"; return; }
    # 08/12/2026: tela acesa e em uso nao impede mais: o ciclo() roda LEVE (teto menor, disco e CPU em prioridade minima)
  fi
  [ "$(uso_cartao "$c")" -lt 95 ] || { echo "cartao acima de 95%"; return; }
}

regras() { # pasta_interna|pasta_cartao|idade_dias[|tamanho_minimo_KB]  (arquivo regras.conf vence o padrao)
  # 03/12/2026: o cartao NAO e criptografado (a interna e): documento pessoal e gravacao ficam na interna; Download so o que
  # passa de 50 MB; Pictures/ tem arquivos do projeto (papel de parede, fundo do Termux, icones): so Pictures/WhatsApp vai.
  if [ -s "$DADOS/regras.conf" ]; then grep -v '^[[:space:]]*#' "$DADOS/regras.conf" | grep '|'; return; fi
  # 06/12: idades menores (interna quase vazia) e Pictures/Univo (imagens que o app do Univo salva)
  printf '%s\n' "DCIM/OpenCamera|Dashcam|1" "DCIM/Camera|DCIM/Camera|7" "DCIM/Screenshots|DCIM/Screenshots|7" \
    "Movies|Movies|1" "Music|Music|1" "Pictures/WhatsApp|Pictures/WhatsApp|7" "Pictures/Univo|Pictures/Univo|7" \
    "Download|Download|1||$DOCS"
}
# 08/12/2026 (Rafael: "downloads sempre no cartao"): o cartao NAO e criptografado; documento (pode ter dado pessoal) fica
# na interna. 5o campo da regra = extensoes que ficam (minusculas, separadas por virgula).
DOCS=pdf,doc,docx,odt,rtf,xls,xlsx,ods,csv,txt,json,ppt,pptx,odp,key,kdbx,pem,p12,pfx,vcf
idade_ajustada() { # $1 = idade da regra; interna cheia = leva mais cedo (06/12: nunca MAIS tarde que a regra; antes, a 85%
  # a dashcam de 1 dia virava 3)
  u=$(uso_interna)
  if [ "$u" -ge "${SD_EMERGENCIA:-85}" ]; then echo 0
  elif [ "$u" -ge 70 ]; then echo $(( ($1 + 1) / 2 ))
  else echo "$1"; fi
}

dias_civil() { # $1 ano $2 mes $3 dia -> dias desde 1970-01-01 (calendario civil, aritmetica pura: sem depender do date)
  _cy=$1; _cm=${2#0}; _cdd=${3#0}
  [ "$_cm" -le 2 ] && _cy=$((_cy - 1))
  _era=$((_cy / 400)); _yoe=$((_cy - _era * 400)); _mp=$(((_cm + 9) % 12))
  _doy=$(((153 * _mp + 2) / 5 + _cdd - 1)); _doe=$((_yoe * 365 + _yoe / 4 - _yoe / 100 + _doy))
  echo $((_era * 146097 + _doe - 719468))
}
fuso() { # segundos do fuso do aparelho (Brasilia = -10800); SD_FUSO vence (testes). O nome do arquivo traz a data LOCAL.
  [ -n "${SD_FUSO:-}" ] && { echo "$SD_FUSO"; return; }
  _z=$(date +%z 2>/dev/null)
  case "$_z" in
    [+-][0-9][0-9][0-9][0-9]) _s=${_z%????}; _h=${_z#?}; _h=${_h%??}; _m=${_z#???}; echo $(( ${_s}1 * (${_h#0} * 3600 + ${_m#0} * 60) )) ;;
    *) echo 0 ;;
  esac
}
data_do_nome() { # $1 nome do arquivo -> segundos da data escrita no nome (20261017_..., Screenshot_20261102-..., IMG-20240509-WA...)
  # 03/12/2026: a restauracao pos-root zerou a data dos arquivos do A12; o nome da camera e do WhatsApp guarda a verdadeira
  for _t in $(printf '%s' "$1" | tr -c '0-9' ' '); do
    [ ${#_t} -eq 8 ] || continue
    case $_t in 19*|20*) ;; *) continue ;; esac
    _a=${_t%????}; _r=${_t#????}; _me=${_r%??}; _di=${_r#??}
    [ "${_me#0}" -ge 1 ] && [ "${_me#0}" -le 12 ] && [ "${_di#0}" -ge 1 ] && [ "${_di#0}" -le 31 ] || continue
    _dd=$(dias_civil "$_a" "$_me" "$_di")   # compara em DIAS: segundos de 2038 em diante estouram os 32 bits do mksh
    # 03/12/2026: "hoje" no fuso do aparelho (em UTC, das 21h a meia-noite o arquivo de hoje parecia de ontem)
    _f=$(fuso); [ "$_dd" -lt $((($(agora) + _f) / 86400)) ] && { echo $((_dd * 86400 - _f)); return; }
  done
}
md5() { md5sum "$1" 2>/dev/null | cut -d' ' -f1; }
avisa_galeria() { # 03/12/2026: copia e apaga como root passam POR BAIXO do MediaProvider: a Galeria ficava com o caminho velho
  # scan_file do MediaProvider: sincrono (o broadcast se perdia no A12); arquivo novo entra, arquivo apagado sai da Galeria
  for _f in "$@"; do ${SD_CONTENT:-content} call --uri content://media/ --method scan_file --arg "$_f" >/dev/null 2>&1; done
}
descarta_cache() { sync; echo 3 > "$CACHE" 2>/dev/null; }
livre_nome() { # destino ocupado por OUTRO conteudo -> nome-sd2.ext, nome-sd3.ext...
  d=$1; n=2; base=${d%.*}; ext=${d##*.}; [ "$base" = "$d" ] && ext="" || ext=".$ext"
  while [ -e "$base-sd$n$ext" ]; do n=$((n + 1)); done
  echo "$base-sd$n$ext"
}

leva() { # $1 origem $2 destino -> 0 levado | 1 ficou (motivo no log)
  o=$1; d=$2; mkdir -p "${d%/*}" || { anota "FICOU (pasta) $o"; return 1; }
  t0=$(stat -c '%s %Y' "$o" 2>/dev/null) || return 1
  if [ -e "$d" ]; then
    descarta_cache
    if [ "$(md5 "$o")" = "$(md5 "$d")" ]; then
      rm -f "$o" && printf '%s\t%s\t%s\t%s\t%s\tja_estava\n' "$(data_txt)" "$o" "$d" "${t0% *}" "$(md5 "$d")" >> "$DIARIO"
      avisa_galeria "$d" "$o"
      return 0
    fi
    d=$(livre_nome "$d")
  fi
  p="$d.sdparcial"
  $NICE cp "$o" "$p" 2>/dev/null || { rm -f "$p"; anota "FICOU (copia falhou) $o"; return 1; }
  descarta_cache
  mo=$(md5 "$o"); mp=$(md5 "$p"); t1=$(stat -c '%s %Y' "$o" 2>/dev/null)
  if [ -z "$mo" ] || [ "$mo" != "$mp" ] || [ "$t0" != "$t1" ] || [ "$(stat -c %s "$p")" != "${t0% *}" ]; then
    rm -f "$p"; anota "FICOU (conferencia: md5 ou tamanho diferente, ou o arquivo mudou) $o"; return 1
  fi
  mv "$p" "$d" && touch -r "$o" "$d" 2>/dev/null
  rm -f "$o" || { anota "AVISO: copiado e conferido, mas nao apaguei a origem $o"; return 1; }
  printf '%s\t%s\t%s\t%s\t%s\tmovido\n' "$(data_txt)" "$o" "$d" "${t0% *}" "$mo" >> "$DIARIO"
  avisa_galeria "$d" "$o"
  return 0
}

passada() { # $1 = 1 leva de verdade | 0 so anota
  real=$1; c=$(cartao); lista=$DADOS/lista.$$; n=0; b=0; f=0
  [ -n "$c" ] || { echo "0 0 0"; return; }
  agora_s=$(agora)
  regras > "$DADOS/regras.$$"
  teto=$MAX_KB; [ "${LEVE:-0}" = 1 ] && teto=${SD_MAX_KB_LEVE:-524288}   # leve: 512 MB por ciclo
  while IFS='|' read -r de para idade minkb fora; do
    [ -d "$INTERNA/$de" ] || continue
    id=$(idade_ajustada "$idade"); limite=$((agora_s - id * 86400))
    find "$INTERNA/$de" -type f ! -name '.*' ! -name '*.sdparcial' ! -name '*.tmp' ! -name '*.part' ! -name '*.crdownload' 2>/dev/null > "$lista"
    while IFS= read -r o; do
      case "$o" in */.*) continue ;; esac   # pasta escondida (.thumbnails, .trashed...)
      m=$(stat -c %Y "$o" 2>/dev/null) || continue
      nm=$(data_do_nome "${o##*/}")
      # mexido ha pouco (gravando, baixando) fica; o nome com data de dia anterior vence (restauracao zerou as datas)
      [ -z "$nm" ] && [ "$m" -gt $((agora_s - ${SD_FRESCO_MIN:-30} * 60)) ] && continue
      [ -n "$nm" ] && [ "$nm" -lt "$m" ] && m=$nm   # a mais antiga das duas datas
      [ "$m" -le "$limite" ] || continue
      [ "$n" -lt "$MAX_ARQ" ] && [ "$b" -lt "$teto" ] || break 2
      if [ -n "$fora" ]; then
        ext=$(printf '%s' "${o##*.}" | tr 'A-Z' 'a-z')
        case ",$fora," in *",$ext,"*) continue ;; esac
      fi
      s=$(stat -c %s "$o"); k=$(echo "$s" | awk '{printf "%d", ($1 + 1023) / 1024}')
      [ -n "$minkb" ] && [ "$k" -lt "$minkb" ] && continue
      [ "${LEVE:-0}" = 1 ] && [ $((b + k)) -gt "$teto" ] && [ "$n" -gt 0 ] && break 2
      rel=${o#"$INTERNA/$de"}; d="$c/$para$rel"
      if [ "$real" = 1 ]; then
        carregando || { emergencia && [ "$(nivel)" -ge 30 ]; } || { anota "parou no meio: tirou da carga"; break 2; }
        if leva "$o" "$d"; then n=$((n + 1)); b=$((b + k)); else f=$((f + 1)); fi
      else
        echo "levaria: $o -> $d ($s bytes, regra $de: $id dias)" >> "$DADOS/simulacao"; n=$((n + 1)); b=$((b + k))
      fi
    done < "$lista"
  done < "$DADOS/regras.$$"
  rm -f "$lista" "$DADOS/regras.$$"
  echo "$n $b $f"
}

ciclo() { # $1 = forca simular (1)
  mkdir "$DADOS/trava" 2>/dev/null || { echo "outro ciclo esta rodando"; return 3; }
  trap 'rmdir "$DADOS/trava" 2>/dev/null' EXIT INT TERM
  if [ "${1:-0}" = 1 ] || [ "$(modo)" = simular ]; then
    : > "$DADOS/simulacao"
    # shellcheck disable=SC2046 # passada devolve tres numeros: separar e de proposito
    set -- $(passada 0)
    [ -n "$(cartao)" ] || set -- 0 0 0
    r="$(data_txt) SIMULACAO$([ -n "$(cartao)" ] || echo " (cartao NAO montado)"): levaria $1 arquivo(s), $(( $2 / 1024 )) MB (lista: $DADOS/simulacao)"
  else
    motivo=$(pode_rodar)
    if [ -n "$motivo" ]; then r="$(data_txt) nao rodou: $motivo"
      tel sd_gerente "{\"acao\":\"nao_rodou\",\"motivo\":\"$(echo "$motivo" | sed 's/ (.*//' | tr ' ' '_' | tr -cd 'a-z0-9_' | cut -c1-40)\",\"interna_uso_pct\":$(uso_interna)}"
    else
      LEVE=0; NICE=""
      emergencia || tela_apagada || [ "$(ocioso_min)" -ge "${SD_PARADO_MIN:-15}" ] || LEVE=1
      if [ "$LEVE" = 1 ]; then
        command -v nice >/dev/null 2>&1 && NICE="nice -n 19"
        command -v ionice >/dev/null 2>&1 && NICE="$NICE ionice -c 3"
      fi
      # shellcheck disable=SC2046
      set -- $(passada 1); r="$(data_txt) levou $1 arquivo(s), $(( $2 / 1024 )) MB para o cartao; ficaram $3 (ver log)$([ "$LEVE" = 1 ] && echo " [ciclo leve: tela em uso]")"
      tel sd_gerente "{\"acao\":\"levou\",\"arquivos\":$1,\"mb\":$(( $2 / 1024 )),\"ficaram\":$3,\"leve\":$LEVE,\"interna_uso_pct\":$(uso_interna)}"; fi
  fi
  echo "$r" > "$DADOS/ultimo"; anota "${r#* * }"; echo "$r"
  rmdir "$DADOS/trava" 2>/dev/null; trap - EXIT INT TERM
}

desfazer() { # $1 = AAAA-MM-DD (opcional)
  desde=${1:-0000-00-00}; ok=0; falha=0
  [ -f "$DIARIO" ] || { echo "nada a desfazer (sem diario)"; return 0; }
  cp "$DIARIO" "$DADOS/diario.$$"
  while IFS="$(printf '\t')" read -r quando o d bytes soma st; do
    q=$(echo "${quando%% *}" | tr -d -); case "$q" in *[!0-9]*|"") continue ;; esac
    [ "$q" -lt "$(echo "$desde" | tr -d -)" ] && continue
    case "$st" in movido|ja_estava) ;; *) continue ;; esac
    [ -e "$o" ] && continue
    [ -f "$d" ] || { echo "FALTA no cartao: $d"; falha=$((falha + 1)); continue; }
    mkdir -p "${o%/*}"; cp "$d" "$o.sdparcial" || { falha=$((falha + 1)); continue; }
    descarta_cache
    if [ "$(md5 "$o.sdparcial")" = "$soma" ]; then
      mv "$o.sdparcial" "$o" && touch -r "$d" "$o"
      [ "$st" = movido ] && rm -f "$d"   # "ja_estava": o arquivo ja existia no cartao antes, fica la
      avisa_galeria "$o" "$d"
      printf '%s\t%s\t%s\t%s\t%s\tdesfeito\n' "$(data_txt)" "$o" "$d" "$bytes" "$soma" >> "$DIARIO"; ok=$((ok + 1))
    else rm -f "$o.sdparcial"; echo "md5 diferente, nao trouxe: $d"; falha=$((falha + 1)); fi
  done < "$DADOS/diario.$$"
  rm -f "$DADOS/diario.$$"
  echo "desfeito: $ok arquivo(s) de volta; $falha falha(s)"; anota "desfazer desde $desde: $ok ok, $falha falha(s)"
}

estado() {
  c=$(cartao)
  echo "modo: $(modo)   cartao: ${c:-NAO MONTADO}"
  echo "interna: $(uso_interna)% usada   cartao: $([ -n "$c" ] && uso_cartao "$c")% usado"
  echo "ultimo ciclo: $(cat "$DADOS/ultimo" 2>/dev/null || echo nenhum)"
  echo "agora poderia rodar: $(m=$(pode_rodar); [ -z "$m" ] && echo sim || echo "nao ($m)")"
  [ -f "$DIARIO" ] && echo "diario: $(grep -c 'movido$' "$DIARIO") levados, $(grep -c 'desfeito$' "$DIARIO") desfeitos"
}

case "${1:-estado}" in
  ciclo) ciclo 0 ;;
  simular) ciclo 1 ;;
  estado) estado ;;
  desfazer) desfazer "${2:-}" ;;
  laco)
    until [ "$(getprop sys.boot_completed 2>/dev/null)" = 1 ]; do sleep 10; done
    sleep "${SD_ESPERA_BOOT:-600}"
    while true; do ciclo 0 >/dev/null 2>&1; sleep "${SD_INTERVALO:-3600}"; done ;;
  *) sed -n '2,13p' "$0"; exit 2 ;;
esac
