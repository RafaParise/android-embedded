#!/usr/bin/env bash
# arena-copiar-do-celular.sh - copia a biblioteca de jogos do ARENA do A12 (cartao SD, ARENA-jogos) para o PC Linux,
# sistema por sistema, para o ARENA do Linux achar (pastas_de_procura do dados/config.json do arena-console).
# (07/12/2026, pedido do Rafael: "tem muito mais jogos no ARENA do meu cel que no Linux, exporte eles e os saves").
# SO COPIA (adb pull): nada e apagado no celular nem no PC. Sistema ja copiado (mesma contagem e mesmos bytes) e pulado.
#   arena-copiar-do-celular.sh                  os sistemas LEVES (sem PS2, PS3, XBOX360, PSP, Wii: ~23 GB)
#   arena-copiar-do-celular.sh "PSP" "Wii"      so esses
#   ARENA_DESTINO=/outro/disco arena-copiar-do-celular.sh ...   outro destino (padrao ~/Jogos/ARENA-jogos)
# Trava: para se o disco de destino ficar com menos de 15 GB livres depois do sistema (btrfs cheio fica lento e trava).
# Licao (memoria): copia grande do celular com a TV sem fio ligada derrubou a TV; o script avisa se ela estiver ligada.
# Desfazer: apagar a pasta do sistema em ~/Jogos/ARENA-jogos (o original segue no cartao do celular).
set -u
ORIGEM=/storage/1A2B-3C4D/ARENA-jogos
DEST="${ARENA_DESTINO:-$HOME/Jogos/ARENA-jogos}"
GRANDES="PS2 PS3 XBOX360 PSP Wii"
MIN_LIVRE_GB=${MIN_LIVRE_GB:-15}
mkdir -p "$DEST"
adb get-state >/dev/null 2>&1 || { echo "celular fora do adb"; exit 1; }
if command -v kscreen-doctor >/dev/null && kscreen-doctor -o 2>/dev/null | grep -qi 'virtual\|networkdisplay'; then
  echo "AVISO: TV sem fio ligada (copia grande ja a derrubou antes)."
fi
# --por-arquivo SISTEMA: um arquivo (ou pasta de jogo) por vez, do MAIOR para o menor; pula os nomes de $ARENA_PULAR
# (um por linha: duplicatas); o que nao couber no destino (folga de $MIN_LIVRE_GB GB) vai para $ARENA_RESERVA (folga de
# 1 GB; outro disco, que tambem entra nas pastas_de_procura do ARENA). 07/12/2026: PS2 (142 GB) com o NVMe e o HD de 1 TB.
if [ "${1:-}" = "--por-arquivo" ]; then
  s="$2"; RES="${ARENA_RESERVA:-}"
  mkdir -p "$DEST/$s"; [ -n "$RES" ] && mkdir -p "$RES/$s"
  adb shell "cd '$ORIGEM/$s' && for f in *; do echo \"\$(du -sk \"\$f\" | cut -f1) \$f\"; done" 2>/dev/null | tr -d '\r' | sort -rn |
  while read -r kb nome; do
    [ -n "$nome" ] || continue
    if [ -n "${ARENA_PULAR:-}" ] && printf '%s\n' "$ARENA_PULAR" | grep -qxF "$nome"; then echo "pulado (duplicata): $nome"; continue; fi
    if [ -e "$DEST/$s/$nome" ] || { [ -n "$RES" ] && [ -e "$RES/$s/$nome" ]; }; then
      onde="$DEST/$s/$nome"; [ -e "$onde" ] || onde="$RES/$s/$nome"
      [ "$(du -sk "$onde" | cut -f1)" -ge $(( kb * 98 / 100 )) ] && { echo "ja copiado: $nome"; continue; }
    fi
    alvo="$DEST/$s"
    if [ $(( ($(df -k --output=avail "$DEST" | tail -1) - kb) / 1048576 )) -lt "$MIN_LIVRE_GB" ]; then
      if [ -n "$RES" ] && [ $(( ($(df -k --output=avail "$RES" | tail -1) - kb) / 1048576 )) -ge 1 ]; then alvo="$RES/$s"
      else echo "SEM ESPACO: $nome ($(( kb / 1048576 )) GB)"; continue; fi
    fi
    echo "copiando: $nome ($(( kb / 1024 )) MB) -> $alvo"
    adb pull "$ORIGEM/$s/$nome" "$alvo/" 2>&1 | tail -1
  done
  echo "Pronto: $s. Livre: $(df -h --output=avail "$DEST" | tail -1 | tr -d ' ') em $DEST${RES:+, $(df -h --output=avail "$RES" | tail -1 | tr -d ' ') em $RES}"
  exit 0
fi
sistemas=()
if [ $# -gt 0 ]; then sistemas=("$@"); else
  while IFS= read -r s; do
    case " $GRANDES " in *" $s "*) continue ;; esac
    sistemas+=("$s")
  done < <(adb shell "cd '$ORIGEM' && for d in */; do echo \"\${d%/}\"; done" 2>/dev/null | tr -d '\r')
fi
for s in "${sistemas[@]}"; do
  read -r n_cel b_cel < <(adb shell "cd '$ORIGEM/$s' 2>/dev/null && find . -type f | wc -l | tr '\n' ' ' && du -sk . | cut -f1" 2>/dev/null | tr -d '\r')
  [ -n "${n_cel:-}" ] || { echo "nao achei no celular: $s"; continue; }
  if [ -d "$DEST/$s" ]; then
    n_pc=$(find "$DEST/$s" -type f | wc -l)
    [ "$n_pc" = "$n_cel" ] && { echo "ja copiado: $s ($n_pc arquivos)"; continue; }
  fi
  livre_kb=$(df -k --output=avail "$DEST" | tail -1)
  if [ $(( (livre_kb - b_cel) / 1048576 )) -lt "$MIN_LIVRE_GB" ]; then
    echo "PULADO por espaco: $s ($(( b_cel / 1048576 )) GB; ficaria com menos de $MIN_LIVRE_GB GB livres)"; continue
  fi
  echo "copiando: $s ($n_cel arquivos, $(( b_cel / 1024 )) MB)"
  adb pull "$ORIGEM/$s" "$DEST/" 2>&1 | tail -1
  n_pc=$(find "$DEST/$s" -type f | wc -l)
  [ "$n_pc" = "$n_cel" ] && echo "  ok: $n_pc arquivos" || echo "  INCOMPLETO: $n_pc de $n_cel (rode de novo)"
done
echo "Pronto. Destino: $DEST ($(df -h --output=avail "$DEST" | tail -1 | tr -d ' ') livres)"
