#!/usr/bin/env bash
# retomar-sozinho.sh - reserva da madrugada (08/12/2026, pedido do Rafael: "mesmo que acabe o limite da sessao, que ele
# retome o trabalho sozinho"). Disparado por timer de uso unico (systemd-run --on-calendar). TRAVAS:
#   - so roda se o Claude da sessao estiver PARADO: nenhum commit neste projeto nos ultimos 50 min;
#   - so um por vez; teto de 45 min;
#   - claude-livre (modelos gratuitos do OmniRoute) SEM terminal: so Read/Grep/Glob/Edit/Write, e a instrucao manda escrever
#     SO em memoria/livre/ (rascunhos que o Claude revisa depois; nada vai ao celular, ao git ou a outro arquivo).
# Registro: diagnostico/retomar-sozinho.log. Desfazer: systemctl --user stop 'run-*.timer' dos disparos (systemctl --user
# list-timers) e apagar memoria/livre/ depois de ler.
set -u
P="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
LOG="$P/diagnostico/retomar-sozinho.log"
mkdir -p "$P/diagnostico" "$P/memoria/livre"
reg() { echo "$(date '+%F %T') $*" >> "$LOG"; }
ultimo=$(git -C "$P" log -1 --format=%ct 2>/dev/null || echo 0)
if [ $(( $(date +%s) - ultimo )) -lt 3000 ]; then reg "pulado: o Claude da sessao fez commit ha menos de 50 min"; exit 0; fi
if pgrep -f "claude-livre|ANTHROPIC_MODEL=codigo" >/dev/null 2>&1 && [ -e "$P/memoria/livre/.rodando" ]; then
  reg "pulado: outra retomada rodando"; exit 0
fi
touch "$P/memoria/livre/.rodando"
trap 'rm -f "$P/memoria/livre/.rodando"' EXIT
reg "comecou"
cd "$P" || exit 1
PEDIDO="Voce e a reserva da madrugada do Claude Code neste projeto (o Claude da sessao parou por limite de uso).
Leia memoria/ESTADO.md (o 'Proximo passo' tem a FILA) e o CLAUDE.md desta pasta.
REGRA DURA: escreva SO dentro de memoria/livre/ (crie arquivos novos .md la). Nao edite NENHUM outro arquivo, nao apague nada.
Escolha da FILA os itens que sao desenho e texto (ex.: o desenho do 'chat e univo do Termux como um so', o plano da
otimizacao com o que medir antes e depois, a lista de eventos da telemetria que precisam dizer o MOTIVO de cada erro) e
escreva para cada um um rascunho objetivo com: o que existe hoje (cite arquivo:linha que voce LEU), o que mudar, riscos e
como testar. Marque [Certo] so o que voce leu. No fim, escreva memoria/livre/RELATORIO-$(date +%Y%m%d-%H%M).md com o que fez."
# --bare etc. (08/12): sem eles o contexto do Claude Code (CLAUDE.md, plugins, MCP, ganchos) nao cabia nos modelos gratuitos
# ("Request too large" as 04:30 e "Autocompact is thrashing" as 06:30); o pedido ja manda ler o CLAUDE.md.
timeout 2700 "$HOME/.local/bin/claude-livre" --bare --strict-mcp-config --disable-slash-commands --no-session-persistence \
  -p "$PEDIDO" --permission-mode acceptEdits --tools Read Grep Glob Edit Write \
  >> "$LOG" 2>&1
reg "terminou (codigo $?)"
# confere a regra dura: algo fora de memoria/livre mudou? anota para o Claude desfazer (nao desfaz sozinho)
fora=$(git -C "$P" status --porcelain | grep -v ' memoria/livre/' | grep -v '^?? memoria/livre/' | grep -v 'diagnostico/' || true)
[ -n "$fora" ] && reg "ATENCAO: mudou fora de memoria/livre (o Claude revisa): $(echo "$fora" | tr '\n' ' ' | cut -c1-400)"
exit 0
