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
# 08/12/2026: com os 12 nucleos o chdman (LZMA por thread) chegou a 5,9 GB de RAM e o OOM killer o matou no meio, deixando
# CHD pela metade. Medido no Naruto (memoria propria): 1 nucleo 1,2 GB, 3 nucleos 2,6 GB, zlib sem LZMA 3,9 GB (mais rapido
# = mais buffer na fila). CHD_NUCLEOS padrao 1; rode dentro de systemd-run -p MemoryMax=3G para so ele cair.
verificado() { chdman verify -i "$1" 2>&1 | grep -q -i "verification complete\|verificacao completa\|SHA1 verification successful"; }
ganho=0
for pasta in "$@"; do
  [ -d "$pasta" ] || continue
  while IFS= read -r -d '' iso; do
    chd="${iso%.*}.chd"
    parcial="$chd.parcial"
    # 08/12/2026: conversao interrompida deixava um .chd pela metade com o nome final ("CHD has no checksum") e a rodada
    # seguinte pulava a ISO achando que ja estava pronta. Agora grava em .chd.parcial e so renomeia depois do verify.
    [ -f "$parcial" ] && unlink "$parcial"
    if [ -s "$chd" ]; then
      logico=$(chdman info -i "$chd" 2>/dev/null | sed -n 's/^Logical size: *//p' | tr -d ',. bytes')
      if [ "$logico" = "$(stat -c %s "$iso")" ] && verificado "$chd"; then
        unlink "$iso"; echo "ja existe o CHD (conferido): $(basename "$chd"); ISO do PC apagada"
      else
        echo "CHD pela metade (refaz): $(basename "$chd")"; unlink "$chd"
      fi
      [ -f "$iso" ] || continue
    fi
    # a copia pode ter ficado pela metade: so converte ISO de tamanho multiplo de 2048 (setor de DVD)
    tam=$(stat -c %s "$iso")
    if [ $(( tam % 2048 )) -ne 0 ]; then echo "ISO incompleta (pula): $(basename "$iso")"; continue; fi
    # pior caso o CHD tem o tamanho da ISO; sobra MIN_LIVRE_GB para o sistema
    livre=$(df -B1 --output=avail "$(dirname "$iso")" | tail -1)
    if [ "$livre" -lt $(( tam + ${MIN_LIVRE_GB:-3} * 1073741824 )) ]; then
      echo "SEM ESPACO para converter: $(basename "$iso") ($(( livre / 1073741824 )) GB livres)"; continue
    fi
    echo "convertendo: $(basename "$iso")"
    if chdman createdvd -np "${CHD_NUCLEOS:-1}" -i "$iso" -o "$parcial" >/dev/null 2>&1 && verificado "$parcial" && mv -n "$parcial" "$chd"; then
      antes=$(stat -c %s "$iso"); depois=$(stat -c %s "$chd")
      ganho=$(( ganho + antes - depois ))
      unlink "$iso"
      echo "  ok: $(( antes / 1048576 )) MB -> $(( depois / 1048576 )) MB (ISO do PC apagada; a do celular fica)"
    else
      [ -f "$parcial" ] && unlink "$parcial"
      echo "  FALHOU: a ISO fica como esta"
    fi
  done < <(find "$pasta" -maxdepth 2 -type f -iname '*.iso' -print0)
done
echo "Pronto: $(( ganho / 1048576 )) MB liberados."
