#!/usr/bin/env bash
# chromium-sem-senhas.sh - desliga o "salvar senhas" do Chromium (Flatpak do Flathub) no Linux e instala a extensao oficial
# do Bitwarden (07/12/2026; o cofre e o Vaultwarden do A12, memoria/COFRE-SENHAS.md). Sem root: politica na extensao
# Flatpak do USUARIO (org.chromium.Chromium.Policy.system-policies), que o Chromium le como politica OBRIGATORIA.
# 07/12 (noite): a KeePassXC-Browser fica bloqueada (o cofre agora e o Bitwarden; o Senhas.kdbx ficou congelado).
# Vale para todos os perfis (o seu e o Navegador do Claude) ao reabrir; conferido em chrome://policy em 07/12.
# NAO apaga as senhas ja guardadas no Chromium: so esconde e para de oferecer.
#   chromium-sem-senhas.sh            aplica          chromium-sem-senhas.sh --desfazer   volta como era
set -eu
P="$HOME/.local/share/flatpak/extension/org.chromium.Chromium.Policy.system-policies/x86_64/1/policies/managed"
F="$P/sem-senhas-no-navegador.json"
if [ "${1:-}" = --desfazer ]; then
  mv -f "$F" "$F.desfeito" 2>/dev/null && echo "desfeito: reabra o Chromium" || echo "nada a desfazer"
  exit 0
fi
mkdir -p "$P"
cat > "$F" <<'JSON'
{
  "PasswordManagerEnabled": false,
  "PasswordLeakDetectionEnabled": false,
  "AutofillCreditCardEnabled": false,
  "ExtensionInstallForcelist": ["nngceckbapebfimnlniiiahkandclblb;https://clients2.google.com/service/update2/crx"],
  "ExtensionInstallBlocklist": ["oboonakemofpalcgghocfoadofidjkkk"]
}
JSON
echo "pronto: feche e reabra o Chromium (chrome://policy mostra PasswordManagerEnabled = false)"
