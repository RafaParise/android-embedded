#!/system/bin/sh
# a12-maximo (08/12/2026, pedido do Rafael: "libere o brilho e som máximos possíveis, eu assumo os riscos").
# BRILHO: o painel aceita 306 (o "modo sol" da Samsung, potência 254) e o Android para em 255 (potência 211, ~20% menos).
#   Barra no máximo (255) = o painel vai a 306. Bateria >= 44,0 °C = volta a 255 (e só reforça de novo abaixo de 42,0 °C).
# SOM: o alto-falante é do amplificador SMA1303 (I2C 18-001e). "Speaker Volume" 118 = -1 dB (0,5 dB por passo, máx.
#   167 = +23,5 dB). Sobe para ALVO_SOM (padrão 130 = +5 dB) e liga o "Comp/Limiter" do próprio amplificador (protege o
#   alto-falante dos picos). Ajuste: /data/adb/a12-maximo/som (número 0..150) ou "off" para não mexer.
# Desfazer: Magisk > Módulos > a12-maximo > remover e reiniciar (ou: echo off > /data/adb/a12-maximo/brilho e /som).
B=${MAX_BRILHO:-/sys/class/backlight/panel/brightness}
T=${MAX_TEMP:-/sys/class/power_supply/battery/temp}
CFG=${MAX_CFG:-/data/adb/a12-maximo}
L=${MAX_LOG:-/data/adb/a12-maximo.log}
P=/data/data/com.termux/files/usr
AMIXER=${MAX_AMIXER:-$P/bin/amixer}
QUENTE=440   # décimos de grau
FRIO=420

reg() { echo "$(date '+%F %T') $*" >> "$L"; }
cfg() { [ -f "$CFG/$1" ] && tr -d '\r\n ' < "$CFG/$1" || echo "$2"; }

quente=0
cfg_brilho=on
v=0
brilho() {  # uma volta. 08/12: sem cat/tr a cada segundo (read do proprio shell = sem abrir processo; 8,7% -> medido abaixo)
  [ "$cfg_brilho" = off ] && return 0
  v=; read -r v 2>/dev/null < "$B"; [ -n "$v" ] || { v=0; return 0; }   # sem \n no fim o read da 1, mas le
  t=; read -r t 2>/dev/null < "$T"; [ -n "$t" ] || t=0
  if [ "$t" -ge "$QUENTE" ] 2>/dev/null; then
    [ "$quente" = 0 ] && reg "bateria ${t} (decimos de grau): sem reforco de brilho"
    quente=1
  elif [ "$t" -lt "$FRIO" ] 2>/dev/null; then
    quente=0
  fi
  if [ "$v" = 255 ] && [ "$quente" = 0 ]; then
    echo 306 > "$B"
  elif [ "$v" = 306 ] && [ "$quente" = 1 ]; then
    echo 255 > "$B"
  fi
}

amix() { LD_LIBRARY_PATH=$P/lib ALSA_CONFIG_PATH=$P/share/alsa/alsa.conf "$AMIXER" -c 0 "$@" 2>/dev/null; }

som() {  # confere e reaplica (o driver pode voltar ao padrão depois de suspender)
  alvo=$(cfg som 130)
  [ "$alvo" = off ] && return 0
  case "$alvo" in ''|*[!0-9]*) return 0 ;; esac
  [ "$alvo" -gt 150 ] && alvo=150   # teto do módulo: +15 dB
  [ -x "$AMIXER" ] || return 0
  atual=$(amix cget numid=143 | sed -n 's/.*: values=\([0-9]*\).*/\1/p')
  [ -n "$atual" ] || return 0
  if [ "$atual" != "$alvo" ]; then
    amix cset numid=162 on >/dev/null      # Speaker Comp/Limiter: liga ANTES de subir
    amix cset numid=143 "$alvo" >/dev/null
    reg "som: Speaker Volume $atual -> $alvo, limitador ligado"
  fi
}

case "${1:-vigiar}" in
  vigiar)
    mkdir -p "$CFG"
    reg "vigia ligado (brilho=$(cfg brilho on), som=$(cfg som 130))"
    n=0
    while :; do
      if [ $((n % 30)) = 0 ]; then cfg_brilho=$(cfg brilho on); som; fi
      brilho
      n=$((n + 1))
      # tela apagada (brilho 0): 3 s bastam (ao acender, o Android sobe a barra e o reforco vem em ate 3 s)
      if [ "$v" = 0 ]; then sleep 3; else sleep 1; fi
    done ;;
  uma-volta) cfg_brilho=$(cfg brilho on); brilho ;;   # testes
  som) som ;;
esac
