#!/system/bin/sh
# painel/coletor.sh (05/12/2026, pedido do Rafael: widget com RAM, CPU, temperatura e uso de cada núcleo).
# Roda como o usuário shell (adb), SÓ LÊ, e escreve o que o app Botões não consegue ler sozinho (o Android nega
# /proc/stat e as zonas térmicas aos apps) em /sdcard/Android/data/br.kit.botoes/files/sistema.txt:
#   uso por núcleo e total (duas amostras do /proc/stat), temperatura do processador (AP), da bateria (BAT) e do
#   rádio (PA) pelo dumpsys thermalservice, troca (zram) e, a cada 10 min, a pasta de jogos do ARENA e o cartão.
# Economia: o app toca o arquivo "pedido" a cada atualização com a tela acesa; sem toque há 30 s, o coletor só dorme.
# Liga/para: `cel painel ligar|parar|status` (no Termux). Desfazer: `cel painel parar` (nada no aparelho muda).
O=/sdcard/Android/data/br.kit.botoes/files
F=$O/sistema.txt
PED=$O/pedido
PID=/data/local/tmp/painel-coletor.pid
CARTAO=${CARTAO:-/storage/1A2B-3C4D}
JOGOS=$CARTAO/ARENA-jogos
echo $$ > "$PID"
renice -n 10 -p $$ >/dev/null 2>&1  # 08/12 "process lasso": laco de fundo cede a CPU ao app da tela (desfaz: apagar a linha)
anterior=""
volta=0
arena=""
while [ -d "$O" ]; do
  agora=$(date +%s)
  m=$(stat -c %Y "$PED" 2>/dev/null || echo 0)
  if [ $((agora - m)) -gt 30 ]; then anterior=""; sleep 15; continue; fi
  atual=$(grep '^cpu' /proc/stat)
  if [ $((volta % 3)) = 0 ]; then
    termico=$(dumpsys thermalservice 2>/dev/null | awk -F'[{}=, ]+' '/Temperature\{mValue=/ {
      for (i = 1; i < NF; i++) { if ($i == "mValue") v = $(i + 1); if ($i == "mName") n = $(i + 1) }
      if ((n == "AP" || n == "BAT" || n == "PA") && !(n in visto)) { visto[n] = 1; printf "temp_%s=%s\n", n, v } }')
  fi
  if [ $((volta % 120)) = 0 ] && [ -d "$JOGOS" ]; then
    arena=$(for d in "$JOGOS"/*/; do
      n=$(ls "$d" 2>/dev/null | wc -l); [ "$n" -gt 0 ] && echo "$n	$(basename "$d")"
    done | sort -rn | awk -F'\t' '{ c++; t += $1; if (c <= 4) lista = lista (c > 1 ? ", " : "") $2 " " $1 }
      END { printf "arena_consoles=%d\narena_arquivos=%d\narena_maiores=%s\n", c, t, lista }')
    cartao=$(df -k "$CARTAO" 2>/dev/null | awk 'NR == 2 { printf "cartao_total_kb=%s\ncartao_livre_kb=%s\n", $2, $4 }')
  fi
  if [ -n "$anterior" ]; then
    uso=$(printf '%s\n%s\n' "$anterior" "$atual" | awk '{ t = 0; for (i = 2; i <= NF; i++) t += $i; o = $5 + $6
      if ($1 in T) { dt = t - T[$1]; d = dt - (o - O[$1]); printf "uso_%s=%d\n", $1, (dt > 0 ? 100 * d / dt : 0) }
      else { T[$1] = t; O[$1] = o } }')
    {
      echo "quando=$agora"
      echo "$uso"
      echo "$termico"
      grep -E '^(SwapTotal|SwapFree):' /proc/meminfo | awk '{ printf "%s_kb=%s\n", tolower($1), $2 }' | tr -d ':'
      echo "$arena"
      echo "$cartao"
    } | grep . > "$F.novo" && mv -f "$F.novo" "$F"
  fi
  anterior=$atual
  volta=$((volta + 1))
  sleep 5
done
rm -f "$PID"
