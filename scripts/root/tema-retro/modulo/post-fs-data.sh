#!/system/bin/sh
# post-fs-data.sh - modulo a12-retro (Magisk). Roda cedo no boot, como root, ANTES de o Magisk montar os modulos
# (por isso a pasta system/ criada aqui ja vale neste boot) e BLOQUEIA o boot: so coisa rapida.
#
# O que faz: (1) conta boots que nao chegaram ao fim (o service.sh zera quando o boot termina); no 3o seguido o
#   modulo se desliga sozinho (arquivo "disable" e pasta system/ apagada); (2) com FONTE=1 no retro.conf E um
#   fonte/retro.ttf valido (TrueType/OpenType), monta system/fonts/ com a fonte pixel no lugar das fontes latinas
#   (Roboto-Regular.ttf = sans-serif do fonts.xml; SEC-*.ttf = fonte "Padrao" da Samsung). Emoji, coreano etc. ficam.
#   Sem isso, apaga system/ e o Magisk nao sobrepoe nada.
# DESFAZER: FONTE=0 no retro.conf e reiniciar; ou remover o modulo no app Magisk.

MODDIR=${0%/*}
DADOS=/data/adb/a12-retro
LOG=$DADOS/registro.log
mkdir -p "$DADOS"
reg() { echo "$(date '+%Y-%m-%d %H:%M:%S') post-fs-data: $*" >> "$LOG"; }

# (1) trava de boot
n=$(cat "$DADOS/boots-pendentes" 2>/dev/null)
case "$n" in ''|*[!0-9]*) n=0 ;; esac
n=$((n + 1))
echo "$n" > "$DADOS/boots-pendentes"
if [ "$n" -ge 3 ]; then
  rm -rf "$MODDIR/system"
  touch "$MODDIR/disable"
  reg "3 boots sem terminar: modulo DESLIGADO (apague $MODDIR/disable e $DADOS/boots-pendentes para tentar de novo)"
  exit 0
fi

# (2) le a chave sem executar o arquivo (so FONTE=0/1)
FONTE=$(grep -E '^FONTE=[01]$' "$DADOS/retro.conf" 2>/dev/null | tail -n 1 | cut -d= -f2)
TTF=$MODDIR/fonte/retro.ttf

fonte_valida() {
  [ -s "$TTF" ] || return 1
  magia=$(head -c 4 "$TTF" | od -An -tx1 | tr -d ' \n')
  case "$magia" in 00010000|74727565|4f54544f) return 0 ;; esac   # TrueType, 'true', 'OTTO'
  return 1
}

rm -rf "$MODDIR/system"
if [ "$FONTE" != 1 ]; then
  reg "FONTE desligada: nada sobreposto"
  exit 0
fi
if ! fonte_valida; then
  reg "FONTE=1 mas fonte/retro.ttf ausente ou invalida: nada sobreposto"
  exit 0
fi
mkdir -p "$MODDIR/system/fonts"
for f in Roboto-Regular.ttf SEC-Light.ttf SEC-Regular.ttf SEC-Medium.ttf SEC-Bold.ttf; do
  [ -f "/system/fonts/$f" ] || continue
  # 07/12/2026: o Fennec/Firefox acha a fonte pelo NOME INTERNO ("Roboto"), nao pelo arquivo; com o nome "Univo 5x7" ele nao
  # achava o sans-serif e caia numa fonte monoespacada (CPF do gov.br com vaos). retro-roboto.ttf = o mesmo desenho com nome Roboto.
  src="$TTF"; [ "$f" = Roboto-Regular.ttf ] && [ -s "$MODDIR/fonte/retro-roboto.ttf" ] && src="$MODDIR/fonte/retro-roboto.ttf"
  cp "$src" "$MODDIR/system/fonts/$f"
  chmod 644 "$MODDIR/system/fonts/$f"
  chcon u:object_r:system_file:s0 "$MODDIR/system/fonts/$f" 2>/dev/null
done
# data, hora e nomes dos botoes (familia sec-roboto-light e relogios): fonte Univo 5x7, feita por codigo (fonte_univo.py)
if [ -s "$MODDIR/fonte/univo.ttf" ]; then
  for f in SEC-Regular-Kor.ttf SEC-Medium-Kor.ttf Clock2019L-RM.ttf Clock2021.ttf Clock2021_Fixed.ttf AndroidClock.ttf; do
    [ -f "/system/fonts/$f" ] || continue
    cp "$MODDIR/fonte/univo.ttf" "$MODDIR/system/fonts/$f"
    chmod 644 "$MODDIR/system/fonts/$f"
    chcon u:object_r:system_file:s0 "$MODDIR/system/fonts/$f" 2>/dev/null
  done
fi
# 03/12/2026 (Rafael: "toda a fonte em pixel art programado, numerais tudo mesmo"): as demais fontes latinas do sistema
# (numeros da Samsung, serifadas, Droid, Source Sans e decorativas) com a Univo; as de largura fixa com a Univo Mono.
copia() {  # copia ORIGEM ARQUIVO...: so os que existem no sistema
  o=$1; shift
  [ -s "$o" ] || return 0
  for f in "$@"; do
    [ -f "/system/fonts/$f" ] || continue
    cp "$o" "$MODDIR/system/fonts/$f"
    chmod 644 "$MODDIR/system/fonts/$f"
    chcon u:object_r:system_file:s0 "$MODDIR/system/fonts/$f" 2>/dev/null
  done
}
copia "$MODDIR/fonte/univo.ttf" SECNum-3L.ttf SECNum-3R.ttf DroidSans.ttf DroidSans-Bold.ttf NotoSerif-Regular.ttf NotoSerif-Bold.ttf \
  NotoSerif-Italic.ttf NotoSerif-BoldItalic.ttf SourceSansPro-Regular.ttf SourceSansPro-Bold.ttf SourceSansPro-Italic.ttf \
  SourceSansPro-BoldItalic.ttf SourceSansPro-SemiBold.ttf SourceSansPro-SemiBoldItalic.ttf CarroisGothicSC-Regular.ttf ComingSoon.ttf \
  DancingScript-Regular.ttf DancingScript-Bold.ttf
copia "$MODDIR/fonte/univo-mono.ttf" DroidSansMono.ttf CutiveMono.ttf
reg "FONTE ligada: $(ls "$MODDIR/system/fonts" | tr '\n' ' ')"
exit 0
