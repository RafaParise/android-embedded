#!/system/bin/sh
# instalar.sh - poe o Open Camera como app de SISTEMA pelo Magisk (09/12/2026, pedido do Rafael: "toda requisicao de
# camera deve usar o Open Camera"). Android 11+: so camera pre-instalada atende IMAGE_CAPTURE/VIDEO_CAPTURE
# [Certo: mudanca de comportamento do Android 11, "media capture intents"]; sem a camera Samsung ninguem atendia.
# Copia o APK ja instalado (mesma assinatura: os dados e ajustes ficam) para o modulo. Vale depois de REINICIAR.
#   su -c 'sh instalar.sh'            instala o modulo (idempotente)
# DESFAZER: Magisk > Modulos > desligar "A12 Open Camera como camera do sistema" e reiniciar
#           (ou: su -c 'touch /data/adb/modules/a12-opencamera/remove' e reiniciar).
# NAO abre a camera dos apps que usam a camera direto (WhatsApp, gov.br, navegadores): isso o Android nao permite.
set -e
M=/data/adb/modules/a12-opencamera
APK=$(pm path net.sourceforge.opencamera | head -1 | cut -d: -f2)
[ -f "$APK" ] || { echo "Open Camera nao instalado"; exit 1; }
mkdir -p "$M/system/app/OpenCamera"
cp "$APK" "$M/system/app/OpenCamera/OpenCamera.apk"
chmod 755 "$M" "$M/system" "$M/system/app" "$M/system/app/OpenCamera"
chmod 644 "$M/system/app/OpenCamera/OpenCamera.apk"
cat > "$M/module.prop" <<'P'
id=a12-opencamera
name=A12 Open Camera como camera do sistema
version=v1.0
versionCode=1
author=android-embeeded
description=Open Camera em /system/app (sem gravar a particao): no Android 11+ so camera do sistema atende "tirar foto" dos outros apps.
P
rm -f "$M/disable" "$M/remove"
echo "ok: modulo pronto ($(du -k "$M/system/app/OpenCamera/OpenCamera.apk" | cut -f1) KB); reinicie para valer"
