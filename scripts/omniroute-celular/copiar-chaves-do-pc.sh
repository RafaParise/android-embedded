#!/usr/bin/env bash
# copiar-chaves-do-pc.sh - copia TODAS as credenciais de provedor do OmniRoute do PC para o OmniRoute do celular
# (07/12/2026, decisao do Rafael na conversa: "Todas do PC", depois do aviso de que isso suspende a regra de 01/11 "nunca
# copiar as chaves do PC" e de que, se o celular (com root) for perdido ou invadido, TODAS vazam juntas).
# Caminho: `omniroute auth export --force --out` grava o JSON numa pasta de MEMORIA (/dev/shm, modo 600) -> vai pela
# ENTRADA PADRAO do ssh ao `omni-local importar-do-pc` (API local do celular; as do PC substituem as do celular) -> o
# arquivo e apagado com shred. Nenhuma chave aparece na tela, em argumento, no git ou numa IA: so "provedor: ok|falhou".
#   bash scripts/omniroute-celular/copiar-chaves-do-pc.sh
# Desfazer / celular perdido: trocar (rotacionar) as chaves nos sites de cada provedor e no PC; no celular,
# `omni-local tirar PROVEDOR` apaga a conexao.
set -u
umask 077
F="/dev/shm/omni-exp-$$.json"
trap 'shred -u "$F" 2>/dev/null; rm -f "$F"' EXIT INT TERM
SSH=(ssh -p 8022 -i "$HOME/.ssh/a12_termux" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=10 -o BatchMode=yes localhost)
adb forward tcp:8022 tcp:8022 >/dev/null 2>&1 || true
"${SSH[@]}" 'curl -s -m 3 -o /dev/null -w "%{http_code}" http://127.0.0.1:20129/api/monitoring/health' 2>/dev/null | grep -q 200 \
  || { echo "o OmniRoute do celular nao respondeu (cel servidor ligar no Termux) ou o celular esta fora do adb"; exit 1; }
(cd /tmp && timeout 90 omniroute auth export --force --out "$F" >/dev/null 2>&1)
[ -s "$F" ] || { echo "o OmniRoute do PC nao exportou (ele esta ligado?)"; exit 1; }
# 07/12/2026 (licao): a NVIDIA do PC estava vencida e sobrescreveu a do celular, que funcionava (resgatada do arquivo
# principal do banco, antes do checkpoint do WAL). Agora so vai o que passa no teste DO PC; o resto fica como esta no celular.
validos=""
for p in $(python3 -I -c 'import json,sys; print(" ".join(sorted({c.get("provider","") for c in json.load(open(sys.argv[1])) if c.get("apiKey") or c.get("accessToken")})))' "$F"); do
  if (cd /tmp && timeout 90 omniroute providers test "$p" 2>/dev/null | grep -q -E "OK|passed"); then validos="$validos $p"; else echo "PC: $p falhou no teste do PC: NAO vai ao celular"; fi
done
python3 -I -c 'import json,sys; v=set(sys.argv[2].split()); d=[c for c in json.load(open(sys.argv[1])) if c.get("provider") in v]; json.dump(d, open(sys.argv[1],"w"))' "$F" "$validos"
echo "PC: vao ao celular (testados no PC):$validos"
"${SSH[@]}" 'bash ~/bin/omni-local importar-do-pc' < "$F"
