#!/usr/bin/env bash
# arena-ligar-jogos.sh - faz o ARENA do PC Linux enxergar os jogos copiados do celular SEM mover nem duplicar nada
# (08/12/2026, PEDIDOS-07-12 P16). As "pastas de procura" do ARENA so ACHAM jogos para mover, e a lista de pastas extras
# (armazenamento.py) so funciona no Android; o indexador lista ARQUIVO que e atalho, mas nao entra em PASTA que e atalho.
# Entao: em jogos/pessoais/<console> do arena-console cria pastas de verdade com um ATALHO por arquivo de jogo
# (cp -rs), apontando para ~/Jogos/ARENA-jogos e /var/mnt/hdd1tb/ARENA-jogos. Atalho nao ocupa espaco, o git do ARENA
# ignora jogos/* e o backup do Drive pula atalhos (--skip-links): os 100+ GB nao vao a lugar nenhum.
# Rodar de novo depois de cada copia: tira os atalhos quebrados (ex.: ISO que virou CHD) e cria os que faltam.
#   arena-ligar-jogos.sh              liga          arena-ligar-jogos.sh --desfazer   tira so os atalhos (os jogos ficam)
set -u
ARENA="${ARENA_DIR:-$HOME/Projetos/arena-console}"
DEST="$ARENA/jogos/pessoais"
ORIGENS=("$HOME/Jogos/ARENA-jogos" "/var/mnt/hdd1tb/ARENA-jogos")
[ -d "$DEST" ] || { echo "nao achei $DEST"; exit 1; }
aponta_para_origem() {  # o atalho $1 aponta para uma das ORIGENS?
  local alvo; alvo=$(readlink "$1")
  for o in "${ORIGENS[@]}"; do case "$alvo" in "$o"/*) return 0 ;; esac; done
  return 1
}
# 1) tira os atalhos que este script criou e que estao quebrados (ou todos, com --desfazer)
tirados=0
while IFS= read -r -d '' l; do
  aponta_para_origem "$l" || continue
  if [ "${1:-}" = --desfazer ] || [ ! -e "$l" ]; then unlink "$l" && tirados=$((tirados + 1)); fi
done < <(find "$DEST" -type l -print0)
[ "${1:-}" = --desfazer ] && { echo "desfeito: $tirados atalhos tirados (os jogos continuam em ~/Jogos e no HD)"; exit 0; }
# 2) cria os que faltam (pasta de verdade + atalho por arquivo; nunca sobrescreve o que ja existe)
for o in "${ORIGENS[@]}"; do
  [ -d "$o" ] || continue
  for c in "$o"/*/; do
    c=${c%/}; nome=$(basename "$c")
    mkdir -p "$DEST/$nome"
    cp -rsn "$c/." "$DEST/$nome/" 2>/dev/null
  done
done
total=$(find "$DEST" -type l | while IFS= read -r l; do aponta_para_origem "$l" && echo; done | wc -l)
echo "ARENA: $total atalhos de jogos em $DEST ($tirados quebrados tirados). Abra o ARENA e atualize a lista."
