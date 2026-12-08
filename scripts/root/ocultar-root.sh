#!/usr/bin/env bash
# ocultar-root.sh - Zygisk e DenyList do Magisk: banco, governo, SEDUC, WhatsApp e carteira nao enxergam o root.
#   bash scripts/root/ocultar-root.sh             SIMULACAO: mostra o que esta instalado e falta na lista (so le)
#   bash scripts/root/ocultar-root.sh --aplicar   liga Zygisk e DenyList e poe os apps na lista (vale depois de REINICIAR)
#   bash scripts/root/ocultar-root.sh --desfazer  desliga os dois (a lista fica guardada; reiniciar)
# Serial: ANDROID_SERIAL. Nao instala modulo nenhum e nao muda a identidade do aparelho.
set -euo pipefail
APPS="br.gov.meugovbr br.gov.dataprev.carteiradigital br.gov.serpro.cnhe br.gov.sp.educacao.sed.android
br.gov.sp.educacao.saladofuturo br.gov.sp.educacao.saladofuturo.professores br.gov.sp.policiamilitar.sp190
br.gov.sp.prodesp.sousp br.gov.sp.prodesp.pptdigital br.jus.tse.eleitoral.etitulo br.gov.caixa.tem
br.com.bradesco.next com.santander.app com.mercadopago.wallet com.primety.sodexomobile com.raizen.acelera
com.whatsapp com.whatsapp.w4b com.azure.authenticator com.google.android.apps.walletnfcrel
com.microsoft.teams com.microsoft.office.outlook com.microsoft.office.word com.ordoc.app br.com.vivo com.instagram.android
com.elektro.elektrofacil br.com.sabesp.android.sabespmobile"
modo="${1:-simular}"
raiz() { adb shell "su -c '$1'" | tr -d '\r'; }
cfg() { raiz "magisk --sqlite \"REPLACE INTO settings (key,value) VALUES(\\\"$1\\\",$2)\"" >/dev/null; }
raiz id | grep -q 'uid=0' || { echo "sem root pelo adb"; exit 3; }
case "$modo" in
  simular|--aplicar) ;;
  --desfazer) cfg denylist 0; cfg zygisk 0; echo "Zygisk e DenyList desligados; reinicie."; exit 0 ;;
  *) sed -n '2,6p' "$0"; exit 2 ;;
esac
tem=$(adb shell pm list packages | tr -d '\r' | sed 's/^package://')
lista=$(raiz "magisk --denylist ls" || true)
[ "$modo" = --aplicar ] && { cfg zygisk 1; cfg denylist 1; }
for p in $APPS; do
  grep -qx "$p" <<<"$tem" || continue
  if grep -q "^$p|" <<<"$lista"; then echo "ja esta  $p"; continue; fi
  if [ "$modo" = --aplicar ]; then raiz "magisk --denylist add $p" >/dev/null || true; echo "posto    $p"; else echo "falta    $p"; fi
done
if [ "$modo" = --aplicar ]; then
  raiz "magisk --sqlite \"SELECT key,value FROM settings\""
  echo "na lista: $(raiz "magisk --denylist ls" | cut -d'|' -f1 | sort -u | wc -l) app(s). Reinicie para valer."
else echo "SIMULACAO: nada mudou."; fi
