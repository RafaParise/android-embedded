#!/system/bin/sh
# a12-painel: liga o overlay br.embeeded.painel depois do boot e desliga SOZINHO se o SystemUI cair (nao tenta de novo).
# Voltar a tentar: rm /data/adb/a12-painel.falhou | Desligar: cmd overlay disable --user 0 br.embeeded.painel + touch /data/adb/a12-painel.falhou
P=br.embeeded.painel
F=/data/adb/a12-painel.falhou
L=/data/adb/a12-painel.log
[ -f "$F" ] && exit 0
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 5; done
sleep 60
cmd overlay list 2>/dev/null | grep -q "$P" || { echo "$(date '+%F %T') overlay nao aparece" >> "$L"; exit 0; }
if cmd overlay list | grep -q "\[x\] $P"; then echo "$(date '+%F %T') ja ligado" >> "$L"; else
  cmd overlay enable --user 0 "$P"
  sleep 15
fi
# 03/12/2026: "cores" (br.embeeded.cores, alvo "android") NAO entra: ele vale para TODOS os apps, e os da DenyList do Magisk
# (bancos, gov.br) nao enxergam o arquivo do modulo -> "Failed to open APK UnivoCores: I/O error" em loop, travando o Santander
# na abertura. inicio/ajustes miram lawnchair/settings (fora da DenyList), entao seguem. Fica desligado de proposito.
cmd overlay disable --user 0 br.embeeded.cores 2>/dev/null
for e in inicio ajustes; do  # data da tela inicial e Configuracoes (NAO a paleta do Android; ver acima)
  cmd overlay list | grep -q "br.embeeded.$e" && cmd overlay enable --user 0 br.embeeded.$e
done
sleep 10
A=$(pidof com.android.systemui)
sleep 25
D=$(pidof com.android.systemui)
if [ -z "$D" ] || [ "$A" != "$D" ]; then
  for e in painel inicio ajustes cores; do cmd overlay disable --user 0 br.embeeded.$e; done
  touch "$F"
  echo "$(date '+%F %T') SystemUI instavel ($A -> $D): desligado" >> "$L"
else
  echo "$(date '+%F %T') ligado, SystemUI $D" >> "$L"
fi
