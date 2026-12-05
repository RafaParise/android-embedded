#!/system/bin/sh
# firewall.sh (modulo Magisk a12-firewall) - corta a internet PROPRIA dos apps listados em /data/adb/a12-firewall/apps.txt
# (um pacote por linha; "#" comenta). Mesma cadeia do rede-root ("a12emb"), ligada por UMA regra em oem_out (ou no topo
# do OUTPUT), em IPv4 e IPv6. Trafego que o app ENCAMINHA (ex.: VPN Hotspot repassando o hotspot) nao passa pelo OUTPUT
# com o UID dele: continua. Primeiro uso (03/12/2026): telemetria Firebase do VPN Hotspot (a versao do GitHub traz
# Analytics e Crashlytics e o app nao precisa de internet propria).
#
#   sh firewall.sh aplicar   refaz a cadeia pela lista (o service.sh chama no boot)
#   sh firewall.sh estado    mostra as regras
#   sh firewall.sh limpar    tira a cadeia e o gancho (DESFAZ tudo; ou remova o modulo no Magisk e reinicie)
#
# Nunca bloqueia: UID < 10000 (sistema), Android, Play/gms, WebView, Tailscale, Termux, launcher, teclado, SystemUI,
# Knox e a conta Samsung (regras do CLAUDE.md do projeto).
LISTA=${A12FW_LISTA:-/data/adb/a12-firewall/apps.txt}
DADOS=${A12FW_DADOS:-/data/data}
LOG=${A12FW_LOG:-/data/adb/a12-firewall/log}
C=a12emb

diz() { echo "$*"; echo "$(date '+%F %T' 2>/dev/null) $*" >> "$LOG" 2>/dev/null; }

protegido() {
  case "$1" in
    com.android.*|android|com.google.android.gms*|com.google.android.webview|com.google.android.gsf*) return 0 ;;
    com.tailscale.*|com.termux*|*launcher*|*systemui*|*keyboard*|*honeyboard*|*inputmethod*) return 0 ;;
    com.samsung.android.knox*|com.samsung.android.kgclient|com.osp.app.signin|com.sec.android.app.launcher) return 0 ;;
  esac
  return 1
}

uid_de() {  # A12FW_UIDS="pacote=uid ..." so nos testes; no aparelho, o dono de /data/data/PACOTE
  for par in $A12FW_UIDS; do [ "${par%%=*}" = "$1" ] && { echo "${par#*=}"; return; }; done
  [ -d "$DADOS/$1" ] && stat -c %u "$DADOS/$1" 2>/dev/null
}

pai() {  # oem_out existe no Android para isso; sem ela, OUTPUT
  if "$1" -w -S oem_out >/dev/null 2>&1; then echo oem_out; else echo OUTPUT; fi
}

aplicar() {
  pacotes=$(sed -e 's/#.*//' -e 's/[[:space:]]//g' "$LISTA" 2>/dev/null | grep -v '^$')
  [ -n "$pacotes" ] || { diz "lista vazia ($LISTA): nada a bloquear"; return 0; }
  for b in iptables ip6tables; do
    "$b" -w -N "$C" 2>/dev/null
    "$b" -w -F "$C"
    p=$(pai "$b")
    "$b" -w -C "$p" -j "$C" 2>/dev/null || "$b" -w -I "$p" -j "$C"
  done
  for pk in $pacotes; do
    if protegido "$pk"; then diz "RECUSADO (protegido): $pk"; continue; fi
    u=$(uid_de "$pk")
    [ -n "$u" ] || { diz "nao instalado: $pk"; continue; }
    if [ "$u" -lt 10000 ]; then diz "RECUSADO (uid de sistema $u): $pk"; continue; fi
    for b in iptables ip6tables; do
      "$b" -w -A "$C" ! -o lo -m owner --uid-owner "$u" -j REJECT
    done
    diz "bloqueado: $pk (uid $u)"
  done
}

limpar() {
  for b in iptables ip6tables; do
    for p in oem_out OUTPUT; do
      while "$b" -w -C "$p" -j "$C" 2>/dev/null; do "$b" -w -D "$p" -j "$C"; done
    done
    "$b" -w -F "$C" 2>/dev/null
    "$b" -w -X "$C" 2>/dev/null
  done
  diz "firewall limpo (cadeia $C removida)"
}

case "$1" in
  aplicar) aplicar ;;
  limpar) limpar ;;
  estado) for b in iptables ip6tables; do echo "== $b"; "$b" -w -S "$C" 2>/dev/null || echo "(sem a cadeia $C)"; done ;;
  *) echo "Uso: sh firewall.sh aplicar|estado|limpar"; exit 2 ;;
esac
