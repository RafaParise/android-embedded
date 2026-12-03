#!/system/bin/sh
# desfazer: para o laco; os dados ficam em /data/local/tmp/univo-tel
kill $(cat /data/adb/univo-sistema.pid) 2>/dev/null
rm -f /data/adb/univo-sistema.pid
