#!/usr/bin/env bash
# hotspot-teste-pc.sh - prova o hotspot do A12 com o PROPRIO PC como cliente (07/12/2026, PEDIDOS-07-12 P2: "tente testar
# com o meu PC, nao tenho acesso ao Redmi"). O PC sai para a internet pelo CABO (enp5s0, rota principal); so o Wi-Fi
# (wlp4s0, rota reserva) entra no hotspot, entao a internet do PC e a sessao do Claude nao caem.
#   hotspot-teste-pc.sh            conecta o wlp4s0 ao hotspot, mede 6 vezes (internet e DNS) SO por ele e volta ao Wi-Fi de casa
#   hotspot-teste-pc.sh --ficar    conecta e mede, mas deixa o Wi-Fi no hotspot (para testes seguidos)
#   hotspot-teste-pc.sh --voltar   so devolve o Wi-Fi do PC a rede de casa
# A senha do hotspot e lida do celular pelo root e vai ao nmcli pela entrada padrao (nunca na tela, em arquivo ou argumento).
set -u
SERIAL="${ANDROID_SERIAL:-10.0.10.50:5555}"
IF=wlp4s0
CASA="${HOTSPOT_TESTE_CASA:-$(nmcli -t -f NAME,DEVICE connection show --active | awk -F: -v i="$IF" '$2==i{print $1; exit}')}"
ARQ=/data/misc/apexdata/com.android.wifi/WifiConfigStoreSoftAp.xml
volta() { [ -n "$CASA" ] && nmcli connection up "$CASA" ifname "$IF" >/dev/null 2>&1 && echo "Wi-Fi do PC de volta em casa"; }
[ "${1:-}" = --voltar ] && { volta; exit 0; }

xml=$(adb -s "$SERIAL" shell "su -c 'cat $ARQ'" 2>/dev/null | tr -d '\r') || true
[ -n "$xml" ] || { echo "sem root pelo adb ou sem a configuracao do hotspot (ligue o liberar-root no Magisk)"; exit 3; }
ssid=$(sed -n 's/.*<string name="\(WifiSsid\|SSID\)">\(.*\)<\/string>.*/\2/p' <<<"$xml" | head -1 | sed 's/^&quot;//; s/&quot;$//')
[ -n "$ssid" ] || { echo "nao achei o nome do hotspot no celular"; exit 4; }
adb -s "$SERIAL" shell 'dumpsys wifi | grep -q "SoftAp: .*toggleState=true"' 2>/dev/null \
    || { echo "o hotspot do celular esta DESLIGADO: ligue o Roteador Wi-Fi e rode de novo"; exit 5; }
echo "hotspot: $ssid (senha lida do celular, nao mostrada)"
nmcli device wifi rescan ifname "$IF" >/dev/null 2>&1; sleep 4
sed -n 's/.*<string name="Passphrase">\(.*\)<\/string>.*/\1/p' <<<"$xml" | head -1 \
    | nmcli --ask device wifi connect "$ssid" ifname "$IF" >/dev/null 2>&1 \
    || { echo "o PC nao conectou ao hotspot"; volta; exit 6; }
sleep 3
ip4=$(ip -4 -o addr show "$IF" | awk '{print $4}')
echo "PC no hotspot: $IF = $ip4"
ok=0
for i in 1 2 3 4 5 6; do
    c=$(curl -s -o /dev/null -m 8 --interface "$IF" -w '%{http_code}' http://connectivitycheck.gstatic.com/generate_204)
    d=$(curl -s -o /dev/null -m 8 --interface "$IF" -w '%{http_code}' https://www.google.com/generate_204)
    echo "  teste $i: http $c  https+DNS $d"
    [ "$c" = 204 ] && [ "$d" = 204 ] && ok=$((ok + 1))
    sleep 5
done
echo "RESULTADO: $ok de 6 testes com internet pelo hotspot"
[ "${1:-}" = --ficar ] || volta
[ "$ok" -ge 5 ]
