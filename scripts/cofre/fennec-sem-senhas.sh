#!/usr/bin/env bash
# fennec-sem-senhas.sh - desliga o "salvar senhas" do Fennec (F-Droid) no A12 (07/12/2026; o cofre e o Vaultwarden do A12,
# memoria/COFRE-SENHAS.md). Grava um user.js no perfil do Fennec (precisa de root: o Magisk pergunta, o Rafael toca).
# Fecha o Fennec antes (o user.js so vale ao abrir). NAO apaga os logins ja guardados: so para de oferecer e de preencher.
#   fennec-sem-senhas.sh [--desfazer]      (do PC, pelo adb; ANDROID_SERIAL escolhe o aparelho)
set -u
SERIAL="${ANDROID_SERIAL:-10.0.10.50:5555}"
PKG=org.mozilla.fennec_fdroid
MARCA="// cofre-senhas 07/12/2026"
if pgrep -f scrcpy >/dev/null 2>&1; then echo "aviso: webcam/espelho ligado; so uso adb shell (nada de reconectar)"; fi
adb -s "$SERIAL" shell am force-stop "$PKG"
if [ "${1:-}" = --desfazer ]; then
  adb -s "$SERIAL" shell "su -c 'for f in /data/data/$PKG/files/mozilla/*/user.js; do [ -f \"\$f\" ] && sed -i \"/cofre-senhas 07\\/12\\/2026/,+2d\" \"\$f\" && echo desfeito: \$f; done'"
  exit 0
fi
adb -s "$SERIAL" shell "su -c 'n=0; for d in /data/data/$PKG/files/mozilla/*.default*; do [ -d \"\$d\" ] || continue; f=\"\$d/user.js\"; grep -q \"cofre-senhas 07/12/2026\" \"\$f\" 2>/dev/null || { dono=\$(stat -c %u:%g \"\$d\"); printf \"%s\n%s\n%s\n\" \"$MARCA\" \"user_pref(\\\"signon.rememberSignons\\\", false);\" \"user_pref(\\\"signon.autofillForms\\\", false);\" >> \"\$f\"; chown \$dono \"\$f\"; chmod 600 \"\$f\"; restorecon \"\$f\" 2>/dev/null; }; n=\$((n+1)); echo perfil: \$(basename \$d); done; [ \$n -gt 0 ] || echo nenhum perfil achado'" \
  || { echo "sem root (toque em Permitir no aviso do Magisk e rode de novo)"; exit 3; }
echo "pronto: abra o Fennec; em Configuracoes > Logins e senhas, 'Salvar logins' deve estar desligado"
