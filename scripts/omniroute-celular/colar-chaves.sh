#!/usr/bin/env bash
# colar-chaves.sh - janela do Konsole (PC Linux) para o Rafael COLAR as chaves de provedor da reserva do OmniRoute do celular
# (03/12/2026, pedido dele: "um processo via konsole para eu colar a chave e levar para o celular"). Alternativa ao
# omniroute-celular.ps1 -Ativar (que vigia a area de transferencia).
#   bash scripts/omniroute-celular/colar-chaves.sh            pede NVIDIA, Gemini e OpenRouter (Enter vazio pula um)
#   bash scripts/omniroute-celular/colar-chaves.sh groq cohere huggingface nous-research   os que faltam desde 07/12
#   bash scripts/omniroute-celular/colar-chaves.sh gemini     so os provedores dados
# A chave: nao aparece na tela (read -s), nao vai ao historico, a arquivo do PC nem a argumento de comando; segue pela ENTRADA
# PADRAO do ssh ate o omni-local do Termux, que a guarda so no banco do OmniRoute do celular (~/.omniroute, modo 700).
# Regra de 01/11: so chaves NOVAS, criadas para o celular; nunca as do PC.
set -u
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=10 -i "$HOME/.ssh/a12_termux" -p 8022 localhost)
SERIAL="${ANDROID_SERIAL:-10.0.10.50:5555}"
PATH="$PATH:$HOME/Projetos/ferramentas"

declare -A NOME=([nvidia]="NVIDIA (build.nvidia.com, comeca com nvapi-)" [gemini]="Google AI Studio (comeca com AIza ou AQ.)"
                 [openrouter]="OpenRouter (comeca com sk-or-)" [groq]="Groq (console.groq.com, comeca com gsk_)"
                 [cohere]="Cohere (dashboard.cohere.com, chave Trial)" [huggingface]="Hugging Face (huggingface.co/settings/tokens, comeca com hf_)"
                 [nous-research]="Nous Research (portal.nousresearch.com)")
declare -A FORMATO=([nvidia]='^nvapi-[A-Za-z0-9_-]{20,}$' [gemini]='^(AIza[0-9A-Za-z_-]{30,}|AQ\.[A-Za-z0-9_-]{20,})$'
                    [openrouter]='^sk-or-[A-Za-z0-9_-]{20,}$' [groq]='^gsk_[A-Za-z0-9]{20,}$' [cohere]='^[A-Za-z0-9]{30,}$'
                    [huggingface]='^hf_[A-Za-z0-9]{20,}$' [nous-research]='^[A-Za-z0-9_.-]{20,}$')
provs=("$@"); [ ${#provs[@]} -gt 0 ] || provs=(nvidia gemini openrouter)
for p in "${provs[@]}"; do [ -n "${FORMATO[$p]:-}" ] || { echo "provedor desconhecido: $p"; exit 2; }; done

celular() { "${SSH[@]}" "$@"; }
fim() { echo; read -rp "Aperte Enter para fechar esta janela. " _; }
trap 'unset chave; echo; echo "Interrompido."; celular "bash ~/bin/omni-local desligar" >/dev/null 2>&1' INT

echo "== Reserva do OmniRoute do celular: colar as chaves =="
adb -s "$SERIAL" forward tcp:8022 tcp:8022 >/dev/null 2>&1
celular 'bash ~/bin/instalar-reserva.sh estado' | head -3 || { echo "Nao falei com o Termux (cabo/DMZ e sshd)."; fim; exit 1; }
echo "Ligando o OmniRoute do celular (1 a 2 minutos)..."
celular 'bash ~/bin/omni-local ligar' || { echo "O OmniRoute do celular nao ligou."; fim; exit 1; }

aceitos=0
for p in "${provs[@]}"; do
  while :; do
    echo
    IFS= read -rsp "Cole a chave ${NOME[$p]} e aperte Enter (Enter vazio = pular): " chave; echo
    chave=$(printf '%s' "$chave" | tr -d '[:space:]')
    [ -z "$chave" ] && { echo "[$p] pulado."; break; }
    if ! [[ "$chave" =~ ${FORMATO[$p]} ]]; then
      echo "[$p] isso nao tem o formato da chave (${#chave} caracteres). Copie a chave INTEIRA pelo botao de copiar do site e tente de novo."
      unset chave; continue
    fi
    if printf '%s\n' "$chave" | celular "bash ~/bin/omni-local provedor $p"; then
      echo "[$p] ACEITA pelo OmniRoute do celular."; aceitos=$((aceitos + 1)); unset chave; break
    fi
    unset chave
    echo "[$p] recusada (veja a linha acima). Crie outra chave e cole de novo, ou Enter vazio para pular."
  done
done

if [ "$aceitos" -gt 0 ]; then
  echo; echo "Montando os combos e testando..."
  celular 'bash ~/bin/omni-local combos; bash ~/bin/omni-local testar; bash ~/bin/omni-local pronto'
  r=$?
  [ $r = 0 ] && echo "RESERVA PRONTA: com o PC fora do ar, o ia do celular liga o OmniRoute local sozinho." \
             || echo "A reserva NAO ficou pronta (o combo codigo nao respondeu; veja acima)."
else
  echo "Nenhuma chave aceita: nada mudou."
fi
celular 'bash ~/bin/omni-local desligar' >/dev/null 2>&1
command -v wl-copy >/dev/null 2>&1 && wl-paste 2>/dev/null | grep -qE '^(nvapi-|sk-or-|AIza|AQ\.)' && wl-copy --clear && echo "(area de transferencia limpa)"
fim
