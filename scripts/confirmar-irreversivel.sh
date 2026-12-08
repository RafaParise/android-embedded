#!/usr/bin/env bash
# confirmar-irreversivel.sh - a trava comum do que NAO tem volta (06/12/2026, pedido do Rafael: os Univo fazem tudo,
# sem depender do Claude; a trava sai de "quem executa" e vai para o script). Vale igual para o Claude, o univo-windows
# e o univo-android: o script irreversivel chama esta trava antes de apagar, formatar, gravar firmware ou desbloquear.
#
# Uso (dentro de outro script):  bash confirmar-irreversivel.sh ACAO "o que vai acontecer"   -> saida 0 = o Rafael confirmou
# O Rafael digita, num terminal de verdade (Konsole no PC, Termux no celular):   SIM ACAO DD/MM   (a data de hoje)
# A frase e lida de /dev/tty, nunca da entrada padrao: um agente rodando o script sem terminal nao passa daqui (saida 3),
# e o Univo NUNCA digita a frase pelo Rafael (regra da persona e do GUIA-SISTEMAS-E-CONTAS.md).
# Teste sem terminal: CONFIRMAR_TTY=/caminho/arquivo (so os testes usam).
set -u
acao=${1:-}; descricao=${2:-}
[ -n "$acao" ] || { echo "uso: confirmar-irreversivel.sh ACAO \"descricao\"" >&2; exit 2; }
tty_=${CONFIRMAR_TTY:-/dev/tty}
esperado="SIM $acao $(date +%d/%m)"
if ! { : <"$tty_"; } 2>/dev/null; then
    echo "TRAVA: '$acao' nao tem volta e precisa do Rafael num terminal de verdade (Konsole no PC ou Termux no celular)." >&2
    echo "Abra o comando num terminal e ele digita: $esperado" >&2
    exit 3
fi
{
    echo
    echo "================  ACAO SEM VOLTA: $acao  ================"
    [ -n "$descricao" ] && echo "$descricao"
    echo "Confira: bateria >= 3% e carregando, copia/backup conferido, portao das contas feito (GUIA-SISTEMAS-E-CONTAS.md)."
    echo "Para seguir, o RAFAEL digita exatamente:  $esperado"
    printf "> "
} >&2
IFS= read -r resposta <"$tty_" || resposta=""
if [ "$resposta" = "$esperado" ]; then
    echo "Confirmado pelo Rafael: $acao" >&2
    mkdir -p "$HOME/.local/state" 2>/dev/null && echo "$(date '+%F %T') $acao confirmado" >>"$HOME/.local/state/irreversivel.log" 2>/dev/null
    exit 0
fi
echo "Frase diferente: nada foi feito." >&2
exit 1
