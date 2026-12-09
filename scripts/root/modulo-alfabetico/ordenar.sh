#!/system/bin/sh
# a12-alfabetico (04/12/2026): ordena a tela inicial do Lawnchair (Ordenar.java pelo app_process) e reabre a tela inicial.
# Copia de antes: /data/adb/a12-alfabetico-antes.db | log: /data/adb/a12-alfabetico.log
M=/data/adb/modules/a12-alfabetico
P=app.lawnchair
B=$(ls -t /data/data/$P/databases/launcher_*.db 2>/dev/null | grep -v -e journal -e wal -e shm | head -1)  # 05/12: o nome muda com a grade (dock 6 = launcher_5_4_6.db)
T=/data/local/tmp/a12-alfa
L=${ALFA_LOG:-/data/adb/a12-alfabetico.log}
SALVO=${MODO_BANCO_SALVO:-/data/adb/a12-modo-banco.acess}   # lista guardada pelo modo banco (app de banco/governo na frente)
LAWN="app.lawnchair/app.lawnchair.LawnchairAccessibilityService"

# 08/12/2026 (pedido do Rafael: "nao atrapalhar o Mercado Pago e os apps adaptados"): o force-stop faz o Android TIRAR o
# servico de acessibilidade do Lawnchair (os dois toques que apagam a tela param), e as vezes so 5-10 s depois.
# Com o modo banco ATIVO, a lista viva NAO e tocada (o banco veria o servico): o Lawnchair entra na lista GUARDADA, que o
# modo banco devolve ao sair. Sem modo banco, entra na lista viva.
garantir() {
  if [ -s "$SALVO" ]; then
    g=$(cat "$SALVO")
    case "$g" in *"$LAWN"*) return 0 ;; esac
    if [ -n "$g" ]; then printf '%s' "$g:$LAWN" > "$SALVO"; else printf '%s' "$LAWN" > "$SALVO"; fi
    echo "$(date '+%F %T') lawnchair na lista guardada do modo banco" >> "$L"
    return 0
  fi
  a=$(settings get secure enabled_accessibility_services)
  case "$a" in
    *"$LAWN"*) return 0 ;;
    ''|null) settings put secure enabled_accessibility_services "$LAWN" ;;
    *) settings put secure enabled_accessibility_services "$a:$LAWN" ;;
  esac
  settings put secure accessibility_enabled 1
  echo "$(date '+%F %T') lawnchair devolvido a acessibilidade" >> "$L"
}
[ "$1" = garantir ] && { garantir; exit 0; }   # testes

# quem estava na frente: so volta para a tela inicial se ela ja estava la (nunca tirar o Rafael do Mercado Pago)
frente=$(dumpsys activity activities 2>/dev/null | grep -m1 -E 'topResumedActivity|mResumedActivity' | sed -n 's/.* \([A-Za-z0-9._]*\)\/.*/\1/p')
[ -f "$B" ] || { echo "$(date '+%F %T') sem banco do Lawnchair" >> "$L"; exit 1; }
rm -rf "$T"; mkdir -p "$T"
pm list packages -e --user 0 > "$T/ativos.txt"
am force-stop $P
cp "$B" "$T/novo.db"; cp "$B" /data/adb/a12-alfabetico-antes.db
[ -f "$B-wal" ] && cp "$B-wal" "$T/novo.db-wal"
if ! CLASSPATH="$M/ordenar.dex" app_process / Ordenar "$T/novo.db" 4 5 "$T/ativos.txt" >> "$L" 2>&1; then
  echo "$(date '+%F %T') falhou: nada gravado" >> "$L"; rm -rf "$T"
  garantir; ( sleep 8; garantir; sleep 7; garantir ) &
  [ "$frente" = "$P" ] && am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1; exit 1
fi
u=$(stat -c %u /data/data/$P)
# 08/12/2026: o Android reabre a tela inicial logo depois do force-stop do comeco; o Lawnchair aberto regravava a posicao
# antiga de um item novo por cima do banco ordenado ("Item position overlap" e o item sumia). Parar de novo antes de gravar
# e depois de gravar, para ele so ler o banco novo.
am force-stop $P
cp "$T/novo.db" "$B"; rm -f "$B-journal" "$B-wal" "$B-shm"
chown "$u:$u" "$B"; chmod 660 "$B"; restorecon "$B"
am force-stop $P
sleep 3  # o Android tira o servico com atraso depois do force-stop: confere aos 3, 8 e 15 s
garantir
( sleep 5; garantir; sleep 7; garantir ) &
rm -rf "$T"
echo "$(date '+%F %T') ordenado (frente: ${frente:-?})" >> "$L"
[ "$frente" = "$P" ] && am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1
exit 0
