#!/usr/bin/env bash
# sincronizar-combos.sh - leva as combos do OmniRoute do PC para o OmniRoute do celular (07/12/2026, PEDIDOS-07-12 P13).
# So NOMES e MODELOS (nenhuma chave: o script recusa se achar algo com cara de segredo). No celular, `omni-local combos`
# usa so os modelos dos provedores que existem la (chaves proprias do celular, regra de 01/11) e entende os apelidos.
# Roda sozinho depois que o PC remonta as combos (ExecStartPost do omniroute-combos.service) e a mao quando quiser.
# Celular fora do adb ou servidor do celular desligado = nao faz nada (tenta na proxima).
set -u
J=$(mktemp --suffix=.json); trap 'rm -f "$J"' EXIT
python3 -I - "$J" <<'PY' || exit 1
import json, os, re, sqlite3, sys
c = sqlite3.connect(f"file:{os.path.expanduser('~/.omniroute/storage.sqlite')}?mode=ro", uri=True)
out = []
for nome, data in c.execute("select name, data from combos order by sort_order"):
    d = json.loads(data)
    if re.search(r"(sk-|nvapi-|AIza|gsk_|hf_|AQ\.)[A-Za-z0-9_-]{10,}", json.dumps(d)):
        sys.exit(f"combo {nome} parece ter segredo: nada foi enviado")
    out.append({k: d[k] for k in ("name", "strategy", "enabled", "models", "config", "description") if k in d})
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
print(f"{len(out)} combos do PC exportadas (sem segredo)")
PY
SSH=(ssh -p 8022 -i "$HOME/.ssh/a12_termux" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o ConnectTimeout=10 -o BatchMode=yes)
adb forward tcp:8022 tcp:8022 >/dev/null 2>&1 || true
"${SSH[@]}" localhost 'curl -s -m 3 -o /dev/null -w "%{http_code}" http://127.0.0.1:20129/api/monitoring/health' 2>/dev/null | grep -q 200 \
  || { echo "celular fora ou servidor do celular desligado: tento na proxima"; exit 0; }
scp -q -P 8022 -i "$HOME/.ssh/a12_termux" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR -o BatchMode=yes "$J" localhost:.cache/combos-pc.json \
  && "${SSH[@]}" localhost 'bash ~/bin/omni-local combos ~/.cache/combos-pc.json 2>&1 | tail -8'
