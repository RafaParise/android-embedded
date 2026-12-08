#!/usr/bin/env bash
# importar-keepass.sh - leva TODAS as senhas do Senhas.kdbx (KeePass) para o cofre Vaultwarden do A12 (07/12/2026,
# memoria/COFRE-SENHAS.md). Roda numa janela do Konsole: o RAFAEL digita a frase do KeePass e a senha mestra do cofre
# (nao aparecem na tela, nao vao a historico, arquivo, argumento nem IA).
# Caminho dos dados: KeePassXC exporta XML para /dev/shm (memoria RAM, modo 600) -> Bitwarden CLI importa no cofre ->
# o XML e apagado com sobrescrita -> o CLI sai da conta. Licao de 06/12: o keepassxc-cli do Flatpak nao le senha do
# Konsole: a frase vai pela entrada padrao.
#   bash scripts/cofre/importar-keepass.sh [ARQUIVO.kdbx]      (padrao: ~/Documentos/Senhas.kdbx)
# Desfazer: no cofre web, os itens importados podem ser apagados (Cofre > selecionar > Excluir).
set -u
KDBX="${1:-$HOME/Documentos/Senhas.kdbx}"
SERVIDOR="https://a12-cofre.SEU-TAILNET.ts.net"
umask 077
X="/dev/shm/kp-$$.xml"
limpa() { [ -f "$X" ] && shred -u "$X" 2>/dev/null; rm -f "$X"; unset FRASE BW_MP BW_SESSION; bw logout >/dev/null 2>&1; }
trap 'limpa; echo; echo "Interrompido: nada ficou no disco."' INT TERM
fim() { limpa; echo; read -rp "Aperte Enter para fechar esta janela. " _; exit "${1:-0}"; }

[ -f "$KDBX" ] || { echo "Nao achei $KDBX"; fim 1; }
command -v bw >/dev/null || { echo "Falta o Bitwarden CLI (brew install bitwarden-cli)"; fim 1; }
echo "Importar as senhas do KeePass ($KDBX) para o cofre $SERVIDOR"
echo
printf 'Frase do KeePass (nao aparece): '; IFS= read -rs FRASE; echo
printf '%s' "$FRASE" | flatpak run --filesystem="$(dirname "$KDBX")":ro --command=keepassxc-cli org.keepassxc.KeePassXC \
  export --format xml "$KDBX" > "$X" 2>/dev/null
unset FRASE
if ! grep -q "<KeePassFile" "$X" 2>/dev/null; then echo "O KeePass nao abriu (frase errada?). Nada foi importado."; fim 1; fi
echo "KeePass aberto: $(grep -c "<Entry>" "$X") itens (exportados so para a memoria RAM)."
echo
bw config server "$SERVIDOR" >/dev/null 2>&1 || { echo "Nao consegui apontar o CLI para o cofre"; fim 1; }
printf 'E-mail da sua conta do cofre: '; IFS= read -r EMAIL
printf 'Senha mestra do cofre (nao aparece): '; IFS= read -rs BW_MP; echo
export BW_MP
BW_SESSION=$(bw login "$EMAIL" --passwordenv BW_MP --raw 2>/dev/null)
unset BW_MP
[ -n "$BW_SESSION" ] || { echo "O cofre recusou o login (e-mail ou senha mestra). Nada foi importado."; fim 1; }
export BW_SESSION
echo "Importando..."
bw import keepass2xml "$X" 2>&1 | grep -v -i "session" | tail -2
bw sync >/dev/null 2>&1
echo "Itens no cofre agora: $(bw list items 2>/dev/null | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))' 2>/dev/null || echo '?')"
echo "Pronto: abra o Bitwarden no celular e no PC e puxe para baixo (sincronizar). O XML temporario foi apagado."
fim 0
