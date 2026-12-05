#!/system/bin/sh
# a12-alfabetico: o atalho Ordem-A-Z do Termux:Widget so cria um arquivo vazio; este vigia (root) ve o arquivo e ordena.
# O arquivo nao carrega comando nenhum: qualquer um que o crie so consegue pedir a ordenacao.
MODDIR=${0%/*}
G=/data/data/com.termux/files/home/.cache/ordenar-az
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 10; done
while :; do
  if [ -e "$G" ]; then
    rm -f "$G"
    sh "$MODDIR/ordenar.sh"
  fi
  sleep 3
done
