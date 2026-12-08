#!/usr/bin/env bash
# importar-arquivos.sh - guarda ARQUIVOS DE SENHA em texto (txt, json, codigos de recuperacao) como NOTAS SEGURAS no cofre
# Vaultwarden do A12 e, se o Rafael digitar APAGAR, apaga com sobrescrita as copias em texto do Linux (07/12/2026, P15 de
# memoria/PEDIDOS-07-12.md; cofre: memoria/COFRE-SENHAS.md). Opcional: as senhas exportadas do Edge (CSV) entram junto.
# Roda numa janela do Konsole: o RAFAEL digita o e-mail e a senha mestra do cofre (nao aparecem, nao vao a historico,
# arquivo, argumento nem IA). O conteudo dos arquivos nunca aparece na tela: so nomes e "ok".
#   bash scripts/cofre/importar-arquivos.sh                       procura os 3 arquivos conhecidos na pasta pessoal
#   bash scripts/cofre/importar-arquivos.sh ARQ1 ARQ2 ...         esses arquivos
#   bash scripts/cofre/importar-arquivos.sh --edge senhas.csv     + as senhas do Edge (Configuracoes > Senhas > Exportar)
# Copias com o MESMO conteudo viram UMA nota. Antes de apagar, cada copia e conferida contra a nota gravada no cofre.
# Desfazer: no cofre (web ou app), apagar as notas "Arquivo: ..." (a lixeira do cofre guarda 30 dias). As copias apagadas
# NAO voltam (por isso so com APAGAR digitado e depois de conferidas no cofre); a origem do Windows/OneDrive fica intacta.
set -u
SERVIDOR="https://a12-cofre.SEU-TAILNET.ts.net"
umask 077
EDGE=""
ARQS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --edge) EDGE="${2:-}"; shift 2 ;;
    *) ARQS+=("$1"); shift ;;
  esac
done
if [ ${#ARQS[@]} -eq 0 ]; then
  while IFS= read -r -d '' f; do ARQS+=("$f"); done < <(find "$HOME" -maxdepth 5 -type f \( -name 'API e senhas*' \
    -o -name 'client_secret_*.json' -o -name 'github-recovery-codes*' \) -not -path "$HOME/.cache/*" \
    -not -path "$HOME/.local/share/Trash/*" -print0 2>/dev/null)
fi
limpa() { unset BW_MP BW_SESSION; bw logout >/dev/null 2>&1; }
trap 'limpa; echo; echo "Interrompido."' INT TERM
fim() { limpa; echo; read -rp "Aperte Enter para fechar esta janela. " _; exit "${1:-0}"; }
command -v bw >/dev/null || { echo "Falta o Bitwarden CLI (brew install bitwarden-cli)"; fim 1; }
[ ${#ARQS[@]} -gt 0 ] || [ -n "$EDGE" ] || { echo "Nenhum arquivo para guardar."; fim 0; }

# agrupa por conteudo (md5): uma nota por conteudo distinto
declare -A NOME_DE COPIAS
for f in "${ARQS[@]}"; do
  [ -f "$f" ] || { echo "nao achei: $f"; continue; }
  h=$(md5sum "$f" | cut -d' ' -f1)
  [ -n "${NOME_DE[$h]:-}" ] || NOME_DE[$h]=$(basename "$f")
  COPIAS[$h]+="$f"$'\n'
done
echo "Vou guardar no cofre $SERVIDOR:"
for h in "${!NOME_DE[@]}"; do echo "  nota \"Arquivo: ${NOME_DE[$h]}\" ($(printf '%s' "${COPIAS[$h]}" | grep -c .) copia(s) no Linux)"; done
[ -n "$EDGE" ] && echo "  + senhas do Edge: $EDGE"
echo
bw config server "$SERVIDOR" >/dev/null 2>&1 || { echo "Nao consegui apontar o CLI para o cofre"; fim 1; }
printf 'E-mail da sua conta do cofre: '; IFS= read -r EMAIL
EMAIL=$(printf '%s' "$EMAIL" | sed -E 's/^[[:space:]]+//; s/[[:space:].]+$//')   # 07/12: ponto no fim ("...com.") fez o cofre recusar 2x
printf 'Senha mestra do cofre (nao aparece): '; IFS= read -rs BW_MP; echo
export BW_MP
BW_SESSION=$(bw login "$EMAIL" --passwordenv BW_MP --raw 2>/dev/null)
unset BW_MP
[ -n "$BW_SESSION" ] || { echo "O cofre recusou o login (e-mail ou senha mestra). Nada foi guardado."; fim 1; }
export BW_SESSION
bw sync >/dev/null 2>&1

GUARDADAS=()
for h in "${!NOME_DE[@]}"; do
  nome="Arquivo: ${NOME_DE[$h]}"
  orig=$(printf '%s' "${COPIAS[$h]}" | head -n 1)
  # ja existe nota com esse nome e o mesmo conteudo? entao nao duplica
  ja=$(bw list items --search "$nome" 2>/dev/null | python3 -I -c '
import json, sys
n = lambda s: s.replace("\r\n", "\n").strip()
nome, alvo = sys.argv[1], n(open(sys.argv[2], encoding="utf-8", errors="replace").read())
for i in json.load(sys.stdin):
    if i.get("name") == nome and n(i.get("notes") or "") == alvo:
        print("sim"); break' "$nome" "$orig")
  if [ "$ja" = sim ]; then echo "ja estava no cofre: $nome"; GUARDADAS+=("$h"); continue; fi
  if ! python3 -I -c 'import sys; open(sys.argv[1], encoding="utf-8").read()' "$orig" 2>/dev/null; then
    echo "NAO e texto (fica fora): ${NOME_DE[$h]}"; continue
  fi
  bw get template item 2>/dev/null | python3 -I -c '
import json, sys
t = json.load(sys.stdin)
t.update(type=2, name=sys.argv[1], notes=open(sys.argv[2], encoding="utf-8").read(), login=None, card=None,
         identity=None, secureNote={"type": 0}, fields=[], folderId=None, favorite=False)
print(json.dumps(t))' "$nome" "$orig" | bw encode | bw create item >/dev/null 2>&1 \
    && { echo "guardada: $nome"; GUARDADAS+=("$h"); } || echo "FALHOU: $nome (nada apagado)"
done
if [ -n "$EDGE" ]; then
  if [ -f "$EDGE" ]; then
    bw import chromecsv "$EDGE" 2>&1 | grep -v -i session | tail -1
    shred -u "$EDGE" 2>/dev/null && echo "CSV do Edge apagado com sobrescrita."
  else echo "nao achei o CSV do Edge: $EDGE"; fi
fi
bw sync >/dev/null 2>&1

# confere cada nota no cofre (conteudo igual ao arquivo) antes de oferecer apagar
CONFERIDAS=()
for h in "${GUARDADAS[@]}"; do
  orig=$(printf '%s' "${COPIAS[$h]}" | head -n 1)
  ok=$(bw list items --search "Arquivo: ${NOME_DE[$h]}" 2>/dev/null | python3 -I -c '
import json, sys
n = lambda s: s.replace("\r\n", "\n").strip()
alvo = n(open(sys.argv[1], encoding="utf-8", errors="replace").read())
print("sim" if alvo and any(n(i.get("notes") or "") == alvo for i in json.load(sys.stdin)) else "nao")' "$orig")
  [ "$ok" = sim ] && CONFERIDAS+=("$h") || echo "nao conferiu no cofre: ${NOME_DE[$h]} (copias ficam)"
done
echo
echo "${#CONFERIDAS[@]} nota(s) conferida(s) no cofre."
[ ${#CONFERIDAS[@]} -gt 0 ] || fim 0
echo "Copias em TEXTO no Linux que podem ser apagadas com sobrescrita (o conteudo ja esta no cofre):"
for h in "${CONFERIDAS[@]}"; do printf '%s' "${COPIAS[$h]}" | sed 's/^/  /'; done
printf 'Digite APAGAR para apagar essas copias (qualquer outra coisa mantem): '; IFS= read -r R
if [ "$R" = APAGAR ]; then
  for h in "${CONFERIDAS[@]}"; do
    while IFS= read -r f; do [ -n "$f" ] && shred -u "$f" && echo "apagado: $f"; done <<< "${COPIAS[$h]}"
  done
  echo "No Windows (OneDrive\\Desktop) os originais continuam: o Claude apaga pelo Windows portatil quando voce pedir."
else
  echo "Mantidas."
fi
fim 0
