#!/data/data/com.termux/files/usr/bin/bash
# instalar-reserva.sh - instala DO ZERO a reserva do OmniRoute no Termux (receita de memoria/OMNIROUTE-CELULAR.md de 01/11;
# virou script em 03/12/2026, quando a instalacao sumiu do aparelho sem registro). Roda como o usuario do Termux, NUNCA root.
#   bash instalar-reserva.sh baixar     npm install em segundo plano (~8 min; log em ~/omniroute-instalacao.log)
#   bash instalar-reserva.sh preparar   o que o postinstall faria + ~/.omniroute/.env (segredos aleatorios, so se faltar)
#                                       + quarentena dos pacotes so de painel (reversivel: mv de volta)
#   bash instalar-reserva.sh chave      liga, cria a chave LOCAL (cliente-local.key, modo 600, nunca impressa) e desliga
#   bash instalar-reserva.sh estado
# Chave de PROVEDOR nao passa por aqui: entra pelo omniroute-celular.ps1 -Ativar (o Rafael copia; regra de 01/11).
# Desfazer tudo: npm rm -g omniroute; apagar ~/.omniroute e $PREFIX/lib/omniroute-quarentena.
set -u
VER="${OMNI_VERSAO:-3.8.54}"
PFX="${PREFIX:-/data/data/com.termux/files/usr}"
GW="${IA_GW_DIR:-$PFX/lib/node_modules/omniroute}"
Q="${OMNI_QUARENTENA:-$PFX/lib/omniroute-quarentena}"
D="${IA_GW_DADOS:-$HOME/.omniroute}"
PORTA="${IA_GW_PORTA:-20129}"
LOG="$HOME/omniroute-instalacao.log"
PAINEL="monaco-editor mermaid @mermaid-js @lobehub lucide-react recharts"

[ "$(id -u)" = 0 ] && { echo "NAO rode como root (o Termux fica sem root de proposito)"; exit 3; }

baixar() {
  [ -f "$GW/bin/omniroute.mjs" ] && { echo "ja instalado em $GW"; return 0; }
  if pgrep -f "[i]nstall.*omniroute" >/dev/null 2>&1; then echo "instalacao ja em andamento: tail $LOG"; return 0; fi
  NODE_OPTIONS=--max-old-space-size=900 nohup npm install -g "omniroute@$VER" --omit=optional --ignore-scripts \
    --legacy-peer-deps --no-audit --no-fund --prefer-offline --maxsockets=3 --loglevel=warn > "$LOG" 2>&1 &
  echo "baixando omniroute@$VER em segundo plano (~8 min): tail $LOG"
}

hex() { od -An -tx1 -N32 /dev/urandom | tr -d ' \n'; }

preparar() {
  [ -f "$GW/bin/omniroute.mjs" ] || { echo "falta baixar (bash instalar-reserva.sh baixar)"; return 1; }
  mkdir -p "$GW/dist/node_modules/@swc" || return 1
  local p
  for p in sql.js node-machine-id @swc/helpers; do
    [ -d "$GW/dist/node_modules/$p" ] && continue
    [ -d "$GW/node_modules/$p" ] || { echo "falta $p no pacote (instalacao incompleta?)"; return 1; }
    cp -r "$GW/node_modules/$p" "$GW/dist/node_modules/$p" || return 1
  done
  ( umask 077; mkdir -p "$D" ); chmod 700 "$D"
  if [ -s "$D/.env" ]; then
    echo ".env ja existe (mantido: o banco depende dos segredos dele)"
  else
    ( umask 077
      { echo "OMNIROUTE_SERVER_HOST=127.0.0.1"; echo "JWT_SECRET=$(hex)"; echo "API_KEY_SECRET=$(hex)"; echo "INITIAL_PASSWORD=$(hex)"
        echo "REQUIRE_API_KEY=true"; echo "ENABLE_REQUEST_LOGS=false"
        echo "APP_LOG_RETENTION_DAYS=2"; echo "APP_LOG_MAX_FILES=2"; echo "CALL_LOG_RETENTION_DAYS=1"; echo "CALL_LOG_MAX_ENTRIES=500"
        for v in OMNIROUTE_DISABLE_BACKGROUND_SERVICES OMNIROUTE_DISABLE_LOCAL_HEALTHCHECK OMNIROUTE_DISABLE_CREDENTIAL_HEALTH_CHECK \
                 OMNIROUTE_DISABLE_CONVERSATION_TRACKING OMNIROUTE_NO_UPDATE_NOTIFIER OMNIROUTE_NO_SUDO OMNIROUTE_SKIP_SYSTEM_TRUST \
                 OMNIROUTE_SKIP_DNS_WRITE SKIP_ANTIGRAVITY_DNS; do echo "$v=true"; done
      } > "$D/.env" )
    chmod 600 "$D/.env"
    echo ".env criado (modo 600, segredos aleatorios; nada impresso)"
  fi
  mkdir -p "$Q"
  for p in $PAINEL; do
    [ -e "$GW/node_modules/$p" ] || continue
    mkdir -p "$(dirname "$Q/$p")" && mv "$GW/node_modules/$p" "$Q/$p" && echo "quarentena: $p"
  done
  echo "preparado"
}

chave() {
  [ -s "$D/cliente-local.key" ] && { echo "chave local ja existe (mantida)"; return 0; }
  [ -s "$D/.env" ] || { echo "falta preparar"; return 1; }
  local ligou=0 jar cod
  if ! curl -s -o /dev/null -m 4 "http://127.0.0.1:$PORTA/api/monitoring/health"; then bash "$HOME/bin/omni-local" ligar || return 1; ligou=1; fi
  jar=$(mktemp); chmod 600 "$jar"
  cod=$(grep -m1 '^INITIAL_PASSWORD=' "$D/.env" | cut -d= -f2- | tr -d '\n' \
    | python3 -I -c 'import json,sys;print(json.dumps({"password":sys.stdin.read()}))' \
    | curl -s -m 20 -c "$jar" -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' --data-binary @- \
      "http://127.0.0.1:$PORTA/api/auth/login")
  if [ "$cod" != 200 ]; then echo "login recusado (HTTP $cod)"; rm -f "$jar"; [ $ligou = 1 ] && bash "$HOME/bin/omni-local" desligar; return 1; fi
  curl -s -m 30 -b "$jar" -H 'Content-Type: application/json' -d '{"name":"celular-local"}' "http://127.0.0.1:$PORTA/api/keys" \
    | python3 -I -c '
import json, os, sys
try:
    d = json.load(sys.stdin)
except ValueError:
    sys.exit("resposta sem JSON ao criar a chave")
k = d.get("key") or (d.get("data") or {}).get("key") if isinstance(d, dict) else None
if not k:
    sys.exit("a resposta nao trouxe a chave")
caminho = sys.argv[1]
fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.write(fd, (k + "\n").encode())
os.close(fd)
print("chave local gravada em " + caminho + " (modo 600; nao impressa)")' "$D/cliente-local.key"
  cod=$?
  rm -f "$jar"
  [ $ligou = 1 ] && bash "$HOME/bin/omni-local" desligar
  return $cod
}

estado() {
  [ -f "$GW/bin/omniroute.mjs" ] && echo "pacote: $(python3 -I -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' "$GW/package.json")" || echo "pacote: NAO instalado"
  pgrep -f "[i]nstall.*omniroute" >/dev/null 2>&1 && echo "npm: baixando agora (tail $LOG)"
  [ -s "$D/.env" ] && echo ".env: sim" || echo ".env: nao"
  [ -s "$D/cliente-local.key" ] && echo "chave local: sim" || echo "chave local: nao"
  [ -e "$D/pronto" ] && echo "pronto: sim" || echo "pronto: nao (falta o -Ativar com as chaves de provedor)"
}

case "${1:-}" in
  baixar) baixar ;;
  preparar) preparar ;;
  chave) chave ;;
  estado) estado ;;
  *) sed -n '2,10p' "$0"; exit 2 ;;
esac
