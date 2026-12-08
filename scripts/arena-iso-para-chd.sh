#!/usr/bin/env bash
# arena-iso-para-chd.sh - comprime as ISOs de PS2 copiadas do celular em CHD (sem perda: o emulador le igual) e apaga a
# ISO do PC SO depois que o `chdman verify` aprova o CHD. A ISO original continua no cartao do celular.
# (07/12/2026, pedido do Rafael: "de preferencia aos jogos de PS2"; o PC nao tinha espaco para os 133 GB em ISO+CHD.)
#   arena-iso-para-chd.sh PASTA [PASTA...]          converte as .iso dessas pastas (ex.: ~/Jogos/ARENA-jogos/PS2)
#   ESPERAR_UNIDADE=arena-ps2 arena-iso-para-chd.sh ...   espera a copia (servico do usuario) terminar antes
# Precisa do chdman (brew install rom-tools). Desfazer: copiar a ISO do celular de novo (arena-copiar-do-celular.sh).
set -u
command -v chdman >/dev/null || { echo "falta o chdman (brew install rom-tools)"; exit 1; }
if [ -n "${ESPERAR_UNIDADE:-}" ]; then
  while systemctl --user is-active -q "$ESPERAR_UNIDADE"; do sleep 60; done
fi
ganho=0
for pasta in "$@"; do
  [ -d "$pasta" ] || continue
  while IFS= read -r -d '' iso; do
    chd="${iso%.*}.chd"
    if [ -s "$chd" ]; then echo "ja existe o CHD: $(basename "$chd")"; continue; fi
    # a copia pode ter ficado pela metade: so converte ISO de tamanho multiplo de 2048 (setor de DVD)
    if [ $(( $(stat -c %s "$iso") % 2048 )) -ne 0 ]; then echo "ISO incompleta (pula): $(basename "$iso")"; continue; fi
    echo "convertendo: $(basename "$iso")"
    if chdman createdvd -i "$iso" -o "$chd" >/dev/null 2>&1 && chdman verify -i "$chd" 2>&1 | grep -q -i "verification complete\|verificacao completa\|SHA1 verification successful"; then
      antes=$(stat -c %s "$iso"); depois=$(stat -c %s "$chd")
      ganho=$(( ganho + antes - depois ))
      unlink "$iso"
      echo "  ok: $(( antes / 1048576 )) MB -> $(( depois / 1048576 )) MB (ISO do PC apagada; a do celular fica)"
    else
      [ -f "$chd" ] && unlink "$chd"
      echo "  FALHOU: a ISO fica como esta"
    fi
  done < <(find "$pasta" -maxdepth 2 -type f -iname '*.iso' -print0)
done
echo "Pronto: $(( ganho / 1048576 )) MB liberados."
