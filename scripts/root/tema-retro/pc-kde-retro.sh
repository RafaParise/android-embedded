#!/usr/bin/env bash
# pc-kde-retro.sh - tema retro no PC Linux (KDE Plasma 6, Bazzite): fonte pixel + preto #000000 e azul do Univo #0078D4
# (regra do Rafael, 01/12/2026; ROOT-PLANO.md secao 12). So mexe na conta do usuario, sem sudo.
#
#   bash scripts/root/tema-retro/pc-kde-retro.sh            SIMULACAO: mostra o que mudaria (nada grava)
#   bash scripts/root/tema-retro/pc-kde-retro.sh --aplicar  instala a fonte em ~/.local/share/fonts/a12-retro/,
#        cria o esquema de cores "RetroTerminal" e troca as fontes do KDE (geral, fixa, menu, barra, janela, pequena)
#   bash scripts/root/tema-retro/pc-kde-retro.sh --desfazer volta as fontes e o esquema de cores gravados no ultimo
#        --aplicar (~/.local/state/a12-retro/antes-*.conf) e tira a fonte instalada
#
# Antes: python3 scripts/root/tema-retro/baixar-fonte.py --aplicar (a fonte fica em diagnostico/tema-retro/fonte/).
# Licenca da fonte: CC BY-SA 4.0, VileR (int10h.org); a LICENCA.txt vai junto para a pasta da fonte.
set -euo pipefail

AQUI=$(cd "$(dirname "$0")" && pwd)
RAIZ=$(cd "$AQUI/../../.." && pwd)
FONTE_ORIG="$RAIZ/diagnostico/tema-retro/fonte/retro.ttf"
LIC_ORIG="$RAIZ/diagnostico/tema-retro/fonte/LICENCA.txt"
DIR_FONTE="$HOME/.local/share/fonts/a12-retro"
DIR_CORES="$HOME/.local/share/color-schemes"
ESQUEMA="RetroTerminal"
ESTADO="$HOME/.local/state/a12-retro"
TAM="${TAM_FONTE:-12}"
# grupo|chave das fontes do KDE, todas no kdeglobals (WM/activeFont = titulo das janelas)
CHAVES="General|font General|fixed General|menuFont General|toolBarFont General|smallestReadableFont WM|activeFont"

modo=simular
case "${1:-}" in
  "") ;;
  --aplicar) modo=aplicar ;;
  --desfazer) modo=desfazer ;;
  *) echo "uso: $0 [--aplicar|--desfazer]"; exit 2 ;;
esac

for c in kreadconfig6 kwriteconfig6 fc-scan fc-cache plasma-apply-colorscheme; do
  command -v "$c" >/dev/null || { echo "falta $c (KDE Plasma 6/fontconfig)"; exit 3; }
done

ler() { kreadconfig6 --file kdeglobals --group "$1" --key "$2" 2>/dev/null || true; }

escrever_esquema() {   # preto e azul; selecao invertida (fundo azul, letra preta); cinza #909090 so no inativo
  local P="0,0,0" V="0,120,212" C="144,144,144" s
  {
    printf '[General]\nColorScheme=%s\nName=Retro Terminal\n\n' "$ESQUEMA"
    for s in View Window Button Tooltip Complementary Header; do
      printf '[Colors:%s]\nBackgroundNormal=%s\nBackgroundAlternate=%s\nForegroundNormal=%s\nForegroundInactive=%s\n' "$s" "$P" "$P" "$V" "$C"
      printf 'ForegroundActive=%s\nForegroundLink=%s\nForegroundVisited=%s\nForegroundNegative=%s\nForegroundNeutral=%s\n' "$V" "$V" "$V" "$V" "$V"
      printf 'ForegroundPositive=%s\nDecorationFocus=%s\nDecorationHover=%s\n\n' "$V" "$V" "$V"
    done
    printf '[Colors:Selection]\nBackgroundNormal=%s\nBackgroundAlternate=%s\nForegroundNormal=%s\nForegroundActive=%s\n' "$V" "$V" "$P" "$P"
    printf 'ForegroundInactive=%s\nForegroundLink=%s\nForegroundVisited=%s\nDecorationFocus=%s\nDecorationHover=%s\n\n' "$P" "$P" "$P" "$V" "$V"
    printf '[WM]\nactiveBackground=%s\nactiveForeground=%s\ninactiveBackground=%s\ninactiveForeground=%s\n' "$P" "$V" "$P" "$C"
  } > "$DIR_CORES/$ESQUEMA.colors"
}

if [ "$modo" = desfazer ]; then
  antes=$(ls -1t "$ESTADO"/antes-*.conf 2>/dev/null | head -n 1 || true)
  [ -n "$antes" ] || { echo "nada a desfazer (sem $ESTADO/antes-*.conf)"; exit 0; }
  while IFS='=' read -r chave valor; do
    grupo=${chave%%|*}; k=${chave#*|}
    if [ "$grupo" = ESQUEMA ]; then
      if [ -n "$valor" ]; then plasma-apply-colorscheme "$valor" >/dev/null || true; fi
      continue
    fi
    if [ -n "$valor" ]; then kwriteconfig6 --file kdeglobals --group "$grupo" --key "$k" "$valor"
    else kwriteconfig6 --file kdeglobals --group "$grupo" --key "$k" --delete; fi
  done < "$antes"
  rm -f "$DIR_FONTE"/retro.ttf "$DIR_FONTE"/LICENCA.txt; rmdir "$DIR_FONTE" 2>/dev/null || true
  fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
  mv "$antes" "$antes.desfeito"
  echo "desfeito a partir de $antes (o esquema $ESQUEMA.colors fica em $DIR_CORES, sem uso; saia e entre na sessao para tudo pegar)"
  exit 0
fi

if [ -s "$FONTE_ORIG" ]; then
  FAMILIA=$(fc-scan --format '%{family[0]}' "$FONTE_ORIG")
elif [ "$modo" = simular ]; then
  FAMILIA="(fonte ainda nao baixada)"
else
  echo "sem fonte em $FONTE_ORIG: rode antes baixar-fonte.py --aplicar"; exit 4
fi
[ -n "$FAMILIA" ] || { echo "fc-scan nao leu a familia da fonte"; exit 4; }
# formato do QFont do Qt 6: familia,tamanho,-1,5,peso 400,... (o KDE aceita e regrava no proprio formato)
VALOR="$FAMILIA,$TAM,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"

echo "fonte: $FAMILIA ($TAM pt) | esquema: $ESQUEMA (preto #000000, azul do Univo #0078D4)"
for par in $CHAVES; do echo "  ${par%%|*}/${par#*|}: '$(ler "${par%%|*}" "${par#*|}")' -> '$VALOR'"; done
echo "  esquema de cores: '$(ler General ColorScheme)' -> '$ESQUEMA'"

if [ "$modo" = simular ]; then
  echo "SIMULACAO: nada gravado. Para fazer: --aplicar (desfaz com --desfazer)."
  exit 0
fi

mkdir -p "$ESTADO" "$DIR_FONTE" "$DIR_CORES"
antes="$ESTADO/antes-$(date +%Y%m%d-%H%M%S).conf"
{
  for par in $CHAVES; do echo "$par=$(ler "${par%%|*}" "${par#*|}")"; done
  echo "ESQUEMA|ColorScheme=$(ler General ColorScheme)"
} > "$antes"
cp "$FONTE_ORIG" "$DIR_FONTE/retro.ttf"
[ -f "$LIC_ORIG" ] && cp "$LIC_ORIG" "$DIR_FONTE/LICENCA.txt"
fc-cache -f "$DIR_FONTE" >/dev/null
escrever_esquema
for par in $CHAVES; do kwriteconfig6 --file kdeglobals --group "${par%%|*}" --key "${par#*|}" "$VALOR"; done
plasma-apply-colorscheme "$ESQUEMA" >/dev/null
echo "aplicado; o antes ficou em $antes. Programas abertos pegam a fonte ao reabrir (ou saia e entre na sessao)."
