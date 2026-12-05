#!/system/bin/sh
# Botao "Acao" do modulo no app do Magisk
echo "Organizando a tela inicial em ordem alfabetica..."
sh /data/adb/modules/a12-alfabetico/ordenar.sh && echo "Pronto." || echo "Falhou (veja /data/adb/a12-alfabetico.log)."
