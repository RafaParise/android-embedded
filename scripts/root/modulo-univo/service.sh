#!/system/bin/sh
# service.sh - modulo univo-sistema (Magisk): o Univo como parte do sistema (pedido do Rafael, 02/12/2026).
# No boot: (1) liga o vigia nativo a12m (calor, memoria, pressao, tuneis) como uid shell; (2) com a tela acesa, a cada
# 60 s grava 1 linha com o NOME DO PACOTE em frente. Nunca texto, titulo, tela, URL, rede ou conteudo de app; dado de
# aluno nunca entra. Vai para o spool que o univo-telemetria do PC le pelo adb; longe do PC, acumula (teto de 5 GB).
#   su -c sh /data/adb/modules/univo-sistema/service.sh --estado
# (4) MODO JOGO (02/12): `cel jogo ligar` cria $JOGO: servidor desligado, a12m parado, telemetria pausada; app pesado na
# frente (lista PESADOS) pausa so a telemetria, sozinho. Cada minuto de uso leva bateria (%) e temperatura (decimos de C).
# (3) MODO SERVIDOR (02/12): o PC (univo-unificado/bin/servidor.py, timer de 1 min) grava o aval em $AVAL; aqui o
# servidor do celular (cel servidor = OmniRoute 20129) liga com aval novo e ativo=1, e DESLIGA com aval velho (PC
# desligado, fora de casa sem a ponte) ou app pesado na frente (lista igual a cel_pesados do servidor.json).
# DESFAZER: remover o modulo no app Magisk (ou apagar a pasta) e reiniciar. Os dados ficam em $SPOOL.
SPOOL=/data/local/tmp/univo-tel/spool
MOTOR=/data/local/tmp/a12m/a12m
PIDF=/data/adb/univo-sistema.pid
TETO_KB=5000000
AVAL=/data/local/tmp/univo-servidor.aval
SERV=/data/adb/univo-sistema/servidor.estado
JOGO=/data/data/com.termux/files/home/.cache/modo-jogo  # cel jogo ligar (Termux, sem root) cria; aqui so se le
PESADOS=" io.github.rafaparise.arena com.retroarch com.retroarch.aarch64 com.limelight net.sourceforge.opencamera org.ppsspp.ppsspp com.github.stenzek.duckstation "

vivo() { p=$(cat "$PIDF" 2>/dev/null); [ -n "$p" ] && grep -q univo-sistema "/proc/$p/cmdline" 2>/dev/null; }

if [ "$1" = --estado ]; then
  vivo && echo "uso de apps: ligado" || echo "uso de apps: parado"
  pidof a12m >/dev/null && echo "a12m: ligado" || echo "a12m: parado"
  echo "banco: $(du -sh $SPOOL 2>/dev/null | cut -f1)"
  echo "servidor do celular (ultima decisao; o cel servidor pode recusar, ex.: sem chaves): $(cat $SERV 2>/dev/null || echo nunca decidido) | aval: $(cat $AVAL 2>/dev/null || echo nenhum)"
  echo "undervolt: $(cat /proc/eem/EEM_DET_L/eem_offset) passo(s) de 6,25 mV$( [ -f /data/adb/univo-sistema/uv-desligado ] && echo ' (DESLIGADO pela trava)')"; exit 0
fi
[ "$(id -u)" = 0 ] || { echo "precisa de root"; exit 3; }
vivo && { echo "ja esta ligado"; exit 0; }
echo $$ > "$PIDF"
until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 5; done
sleep 20
# Undervolt (02/12/2026): offset EEM -8 (-50 mV; estresse passou ate -10, 2 passos de margem). Trava: boot por pane do kernel ou
# watchdog desliga sozinho (arquivo uv-desligado). Desfazer: apagar /data/adb/univo-sistema/uv.conf e reiniciar.
UV=/data/adb/univo-sistema; mkdir -p $UV
motivo=$(getprop sys.boot.reason)
case "$motivo" in *panic*|*watchdog*|*kernel*|*hw_reset*) touch $UV/uv-desligado; echo "$(date) boot por $motivo: undervolt DESLIGADO" >> $UV/uv.log ;; esac
o=$(grep -E '^OFFSET=-?[0-9]+$' $UV/uv.conf 2>/dev/null | cut -d= -f2)
if [ -n "$o" ] && [ "$o" -ge -10 ] && [ "$o" -le 0 ] && [ ! -f $UV/uv-desligado ]; then
  sleep 100
  for b in EEM_DET_L EEM_DET_2L; do echo "$o" > /proc/eem/$b/eem_offset; done
  echo "$(date) offset $o aplicado (boot: $motivo)" >> $UV/uv.log
fi
mkdir -p "$SPOOL"; chown -R shell:shell /data/local/tmp/univo-tel
[ -x "$MOTOR" ] && ! pidof a12m >/dev/null && su 2000 -c "setsid nohup $MOTOR vigiar >/dev/null 2>&1 </dev/null &"
servidor_quer() { # 1 = ligar: aval com ate 300 s, ativo=1, sem modo jogo e nada pesado na frente
  [ -f "$AVAL" ] && [ ! -f "$JOGO" ] || { echo 0; return; }
  ts=$(sed -n 's/.*ts=\([0-9]*\).*/\1/p' "$AVAL"); at=$(sed -n 's/.*ativo=\([01]\).*/\1/p' "$AVAL")
  [ -n "$ts" ] && [ $(( $(date +%s) - ts )) -le 300 ] && [ "$at" = 1 ] || { echo 0; return; }
  case "$PESADOS" in *" $1 "*) echo 0 ;; *) echo 1 ;; esac
}
servidor_ciclo() { # so age na troca; o Termux faz o trabalho (RUN_COMMAND, como o proprio app)
  [ -x /data/data/com.termux/files/home/bin/cel ] || return  # Termux fechado (celular nao desbloqueado desde o boot)
  q=$(servidor_quer "$1"); ant=$(cut -c1 "$SERV" 2>/dev/null)
  [ "$q" = "${ant:-x}" ] && return
  acao=desligar; [ "$q" = 1 ] && acao=ligar
  am startservice --user 0 -n com.termux/com.termux.app.RunCommandService -a com.termux.RUN_COMMAND \
    --es com.termux.RUN_COMMAND_PATH /data/data/com.termux/files/home/bin/cel \
    --esa com.termux.RUN_COMMAND_ARGUMENTS "servidor,$acao" --ez com.termux.RUN_COMMAND_BACKGROUND true >/dev/null 2>&1 && \
    echo "$q $(date '+%d/%m %H:%M') $acao" > "$SERV"
}
v=0
while :; do
  sleep 60
  app=$(dumpsys activity activities 2>/dev/null | grep -m1 -E 'mResumedActivity|topResumedActivity' | sed -n 's/.* \([A-Za-z0-9._]*\)\/.*/\1/p')
  servidor_ciclo "$app"
  if [ -f "$JOGO" ]; then  # modo jogo pedido: vigia parado e nada de telemetria
    p=$(pidof a12m) && kill $p 2>/dev/null
    continue
  fi
  [ -x "$MOTOR" ] && ! pidof a12m >/dev/null && su 2000 -c "setsid nohup $MOTOR vigiar >/dev/null 2>&1 </dev/null &"
  case "$PESADOS" in *" $app "*) continue ;; esac  # jogo/gravacao aberto sem pedir: so nao grava telemetria
  [ "$(dumpsys deviceidle get screen 2>/dev/null)" = true ] || continue
  case "$app" in ''|*[!A-Za-z0-9._]*) continue ;; esac
  v=$((v + 1))
  [ $((v % 60)) = 1 ] && kb=$(du -sk "$SPOOL" | cut -f1)
  [ "${kb:-0}" -lt "$TETO_KB" ] || continue
  f=$SPOOL/$(date +%Y%m%d).jsonl
  bat=$(cat /sys/class/power_supply/battery/capacity 2>/dev/null); tc=$(cat /sys/class/power_supply/battery/temp 2>/dev/null)
  case "$bat$tc" in ''|*[!0-9-]*) bat=0; tc=0 ;; esac
  echo "{\"ts\":$(date +%s),\"tipo\":\"evento\",\"dispositivo\":\"a12\",\"nome\":\"uso_app\",\"detalhe\":{\"app\":\"$app\",\"segundos\":60,\"bateria\":$bat,\"temp_dc\":$tc}}" >> "$f"
  chown shell:shell "$f" 2>/dev/null
done
