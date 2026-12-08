#!/usr/bin/env bash
# gravar-a12.sh - grava o firmware do A12 (SM-A125M, A125MUBS6CXJ1) no modo Download, pelo samloader-rs.
# IRREVERSIVEL: so com o "sim" do Rafael na mensagem do dia, a frase dele no terminal (confirmar-irreversivel.sh) e o cabo DIRETO.
# Quem roda: o Claude ou o univo-windows (o PC grava; o celular nao grava a si mesmo). Plano: memoria/ROOT-PLANO.md 11 e 16.
#   bash gravar-a12.sh magisk     mostra o que faria (simulacao): AP com Magisk + BL + CP + CSC originais (apaga os dados)
#   bash gravar-a12.sh original   idem, com o AP ORIGINAL = o RESGATE se o celular ficar reiniciando (volta sem root)
#   ... --aplicar                 confere os hashes, confere o aparelho no modo Download e GRAVA
# Nunca gravar so boot/vbmeta/recovery. Desfazer o magisk: "original --aplicar" (apaga os dados de novo; o Knox nao volta).
set -euo pipefail
SAM="$HOME/Projetos/ferramentas/samloader/samloader"
B="$HOME/Backups/A12-firmware"
modo="${1:-}"; aplicar="${2:-}"
case "$modo" in
  magisk)   AP="$B/magisk/magisk_patched-31100_AP_A125MUBS6CXJ1.tar" ;;
  original) AP=$(ls "$B"/fw/AP_A125MUBS6CXJ1_*.tar.md5) ;;
  *) sed -n '2,9p' "$0"; exit 2 ;;
esac
BL=$(ls "$B"/fw/BL_A125MUBS6CXJ1_*.tar.md5)
CP=$(ls "$B"/fw/CP_A125MUBS6CXJ1_*.tar.md5)
CSC=$(ls "$B"/fw/CSC_OWO_A125MOWO6CXJ1_*.tar.md5)
printf 'AP : %s\nBL : %s\nCP : %s\nCSC: %s\n' "$(basename "$AP")" "$(basename "$BL")" "$(basename "$CP")" "$(basename "$CSC")"

echo "Conferindo os arquivos..."
(cd "$B/fw" && md5sum --quiet -c ../md5-firmware.txt)
[ "$modo" = magisk ] && (cd "$B/magisk" && sha256sum --quiet -c sha256.txt)
echo "Arquivos integros."

if [ "$aplicar" != "--aplicar" ]; then echo "SIMULACAO: nada foi gravado."; exit 0; fi

info=$(timeout 30 "$SAM" detect 2>&1) || { echo "Celular fora do modo Download."; exit 1; }
grep -q 'SM-A125M' <<<"$info" && grep -q 'A125MUBS6CXJ1' <<<"$info" || { echo "Aparelho ou bootloader diferente do esperado. Nada gravado."; exit 1; }
# 06/12/2026: a trava comum do irreversivel (o Rafael digita a frase num terminal; vale para o Claude e para os Univo)
bash "$(dirname "$0")/../confirmar-irreversivel.sh" "GRAVAR-$modo" "Grava o firmware ($modo) no A12: APAGA os dados do celular." || { echo "Nada gravado."; exit 1; }
echo "SM-A125M com o bootloader certo. GRAVANDO: nao toque no cabo nem no celular."
"$SAM" flash -b "$BL" -a "$AP" -c "$CP" -s "$CSC"
echo "Gravacao terminada (codigo $?)."
