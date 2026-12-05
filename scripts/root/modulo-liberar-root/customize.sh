# a12-liberar-root (04/12/2026): o Magisk 31 recusa o shell sem mostrar o aviso (su: request rejected (2000)); o "toque" do Rafael
# passa a ser INSTALAR este pacote no app do Magisk (Modulos > Instalar do armazenamento). Roda como root SO na instalacao:
# poe uma regra do shell (uid 2000) com prazo de 60 min (policy 2 = permitir; until = hora do fim) e se marca para sair no proximo boot.
SKIPUNZIP=1
MIN=60
ATE=$(( $(date +%s) + MIN * 60 ))
LOG=/sdcard/Download/liberar-root.log
{
  echo "data=$(date) ate=$ATE id=$(id)"
  magisk --sqlite "REPLACE INTO policies (uid,policy,until,logging,notification) VALUES(2000,2,$ATE,1,1)" 2>&1
  echo "rc=$?"
  echo "--- policies:"
  magisk --sqlite "SELECT uid,policy,until FROM policies" 2>&1
} > "$LOG" 2>&1
echo "$(date '+%F %T') liberado ate $(date -d @$ATE '+%H:%M' 2>/dev/null || echo $ATE)" >> /data/adb/a12-liberacoes-root.log
ui_print "- Root do shell (Claude local) LIBERADO por $MIN minutos."
ui_print "- Depois disso o Magisk volta a negar sozinho."
ui_print "- NAO precisa reiniciar. Pode fechar."
unzip -o "$ZIPFILE" module.prop -d "$MODPATH" >&2
touch "$MODPATH/remove"
