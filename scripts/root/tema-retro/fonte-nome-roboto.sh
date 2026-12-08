#!/usr/bin/env bash
# fonte-nome-roboto.sh - leva ao modulo a12-retro do A12 a fonte pixel com o NOME INTERNO "Roboto" (07/12/2026, P4 do
# PEDIDOS-07-12: CPF do gov.br com vaos enormes no Fennec). O Fennec/Firefox procura o sans-serif pelo nome "Roboto"
# dentro do arquivo; a nossa fonte se chamava "Univo 5x7", ele nao achava e caia numa monoespacada. O desenho e o mesmo.
#   fonte-nome-roboto.sh            leva e aplica (root: o Magisk pergunta, o Rafael toca); vale ao REINICIAR o celular
#   fonte-nome-roboto.sh --desfazer volta o post-fs-data.sh e tira a retro-roboto.ttf (vale ao reiniciar)
set -u
SERIAL="${ANDROID_SERIAL:-10.0.10.50:5555}"
AQUI=$(cd "$(dirname "$0")" && pwd); RAIZ=$(cd "$AQUI/../../.." && pwd)
M=/data/adb/modules/a12-retro
a() { adb -s "$SERIAL" "$@"; }
if [ "${1:-}" = --desfazer ]; then
  a shell "su -c 'cp -p $M/post-fs-data.sh.antes-nome-roboto $M/post-fs-data.sh && rm -f $M/fonte/retro-roboto.ttf && echo desfeito'" ; exit $?
fi
a push "$RAIZ/diagnostico/tema-retro/fonte/retro-roboto.ttf" /data/local/tmp/retro-roboto.ttf >/dev/null || exit 1
a push "$AQUI/modulo/post-fs-data.sh" /data/local/tmp/post-fs-data.sh >/dev/null || exit 1
a shell "su -c '[ -d $M ] || { echo sem o modulo a12-retro; exit 4; }
  [ -e $M/post-fs-data.sh.antes-nome-roboto ] || cp -p $M/post-fs-data.sh $M/post-fs-data.sh.antes-nome-roboto
  cp /data/local/tmp/retro-roboto.ttf $M/fonte/retro-roboto.ttf && cp /data/local/tmp/post-fs-data.sh $M/post-fs-data.sh &&
  chmod 644 $M/fonte/retro-roboto.ttf && chmod 755 $M/post-fs-data.sh && rm -f /data/local/tmp/retro-roboto.ttf /data/local/tmp/post-fs-data.sh &&
  echo aplicado: reinicie o celular para valer'" || { echo "sem root: toque em Permitir no Magisk (ou instale o liberar-root-60min) e rode de novo"; exit 3; }
