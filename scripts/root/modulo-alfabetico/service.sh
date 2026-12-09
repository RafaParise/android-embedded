#!/system/bin/sh
# a12-alfabetico: o atalho Ordem-A-Z do Termux:Widget so cria um arquivo vazio; este vigia (root) ve o arquivo e ordena.
# O arquivo nao carrega comando nenhum: qualquer um que o crie so consegue pedir a ordenacao.
MODDIR=${0%/*}
G=/data/data/com.termux/files/home/.cache/ordenar-az
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 10; done
while :; do
  # 08/12/2026: app de banco/governo na frente (modo banco ATIVO) = espera ele fechar; ordenar no meio derrubava o
  # Lawnchair e a acessibilidade e mandava para a tela inicial
  if [ -e "$G" ] && [ ! -s /data/adb/a12-modo-banco.acess ]; then
    rm -f "$G"
    sh "$MODDIR/ordenar.sh"
  fi
  sleep 3
done
