#!/system/bin/sh
# a12-alfabetico (04/12/2026): ordena a tela inicial do Lawnchair (Ordenar.java pelo app_process) e reabre a tela inicial.
# Copia de antes: /data/adb/a12-alfabetico-antes.db | log: /data/adb/a12-alfabetico.log
M=/data/adb/modules/a12-alfabetico
P=app.lawnchair
B=$(ls -t /data/data/$P/databases/launcher_*.db 2>/dev/null | grep -v -e journal -e wal -e shm | head -1)  # 05/12: o nome muda com a grade (dock 6 = launcher_5_4_6.db)
T=/data/local/tmp/a12-alfa
L=/data/adb/a12-alfabetico.log
[ -f "$B" ] || { echo "$(date '+%F %T') sem banco do Lawnchair" >> "$L"; exit 1; }
rm -rf "$T"; mkdir -p "$T"
pm list packages -e --user 0 > "$T/ativos.txt"
am force-stop $P
cp "$B" "$T/novo.db"; cp "$B" /data/adb/a12-alfabetico-antes.db
[ -f "$B-wal" ] && cp "$B-wal" "$T/novo.db-wal"
if ! CLASSPATH="$M/ordenar.dex" app_process / Ordenar "$T/novo.db" 4 5 "$T/ativos.txt" >> "$L" 2>&1; then
  echo "$(date '+%F %T') falhou: nada gravado" >> "$L"; rm -rf "$T"
  am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1; exit 1
fi
u=$(stat -c %u /data/data/$P)
cp "$T/novo.db" "$B"; rm -f "$B-journal" "$B-wal" "$B-shm"
chown "$u:$u" "$B"; chmod 660 "$B"; restorecon "$B"
rm -rf "$T"
echo "$(date '+%F %T') ordenado" >> "$L"
am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1
