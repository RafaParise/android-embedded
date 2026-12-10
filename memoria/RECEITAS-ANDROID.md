# RECEITAS-ANDROID: como o Univo opera o Galaxy A12 (Android 12, One UI 4)

O Claude escreve; chega ao Univo como `pc-receitas-android` e vale sem internet (`memoria buscar ...`).
Tudo pelo `cel` (porta 5555 do adb: qualquer rede). Marcas: [Conferido 05/11] = o comando existe neste aparelho
(consulta, sem mudar nada); [Sem conferir] = documentação do Android, testar antes de confiar.

## O motor do `ia` agora é o univo-core [06/12/2026, provado no A12]
`ia`, `ia codigo`, `ia auditoria` e `ia rapido` abrem o univo-core (a IA própria do Rafael, ~/projetos/univo-core): mesmo
cérebro (combo do OmniRoute), saber offline (`univo saber buscar`), ponte e busca na web. Sair: `sair` ou Ctrl+D.
Reserva: `IA_MOTOR=qwen ia` abre o Qwen Code de antes. Modelos pequenos (`ia pc`, `ia local`, `ia chat`) seguem no Qwen.

## Trocar de aparelho, resetar, fazer root ou ligar o Windows em outra máquina [06/12/2026]
ANTES de qualquer um desses: o "portão das contas" de `pc-guia-sistemas-e-contas` (seção 0). Dois métodos por conta em
dois aparelhos, códigos de recuperação no cofre, PROVA de login em janela anônima noutro aparelho, cofre em 3 cópias com
SHA-256 igual. Google: aparelho com menos de 7 dias na conta não faz ação sensível (códigos alternativos); depois de um
reset, não trocar nada sensível e esperar. Desde 06/12 VOCÊ EXECUTA (root com `cel sh "su -c ..."`; o resto pelos scripts),
com o "sim" dele no dia e a frase que ELE digita no terminal (`confirmar-irreversivel.sh`); você nunca digita, lê ou guarda
senha, código ou essa frase. Cofre: `pc-cofre-recuperacao`; root: `pc-root-plano`.

## Pedido direto = comando direto (regra do Rafael, 05/11: "ativar apenas falando, sem ficar procurando")
Se o pedido bate com uma linha daqui, rode o comando NA HORA, sem buscar antes, e mostre a saída real.
| Ele fala | Você roda |
|---|---|
| "câmera do celular na aula", "vira webcam do PC" | `cel obs camera` (selfie: `cel obs frontal`); no site: "OBS Virtual Camera" |
| "grava a câmera", "grava um vídeo no PC" | `cel obs gravar` |
| "grava a minha tela" | `cel obs gravar-tela` |
| "para de gravar", "salva" | `cel obs parar-gravacao` |
| "começa a live" / "para a live" | `cel obs tela` (ou `camera`) e `cel obs live` / `cel obs parar-live` |
| "desliga a câmera do PC", "desliga tudo do OBS" | `cel obs desligar` |
| "o que está ligado no PC?" | `cel obs status` |
| "manda minha tela para a TV/aluno", "compartilha esse arquivo/app" | `link tela` / `link arquivo CAMINHO` / `link app PACOTE`; `link parar` |
| "tela com som", "o som não sai na TV/notebook" | `link tela --som` (ScreenStream no modo RTSP; receita no `link`) |
| "internet livre no notebook", "o notebook no hotspot não abre os sites" | `link internet` (proxy; ele configura o proxy no notebook) |
| "grava a viagem", "câmera do carro", "grava enquanto uso o mapa" | `cel viagem iniciar` · `cel viagem parar` · `cel viagem status` |
| "faixa preta na câmera do OBS" | `cel obs verificar` |
| "faixas cinza no navegador", "não fica tela cheia na TV/notebook" | `link tela --preencher` (celular deitado) |
| "o hotspot tirou a VPN", "pausa a saída com o hotspot" | `saida hotspot status` / `saida hotspot manter` / `saida hotspot pausar` |
| "manda essa foto/vídeo/arquivo pro PC" | `cel enviar-pc /sdcard/CAMINHO` (chega em Downloads do PC; últimas fotos: `ls -t /sdcard/DCIM/Camera \| head -3`) |
| "celular como monitor do PC", "segunda tela" | `cel abrir-app com.limelight` e diga: RafaParise > Desktop; para sair de vez: segurar o Desktop > "Sair do Jogo" > SIM |
| "acha a TV", "controla a TV da sala" | `controle-tv procurar` e depois `controle-tv N volume+` / `mudo` / `ok` / `youtube` (sem N: a última TV); a TV precisa estar na mesma rede |
| "o que falta dos meus pedidos?", "organiza meus pedidos" | `pedidos` / `pedidos revisar` (todo pedido novo: `pedidos novo "..."` antes de começar) |
| "desliga o Wi-Fi e os dados", "modo avião" | RECUSADO pelo `cel` (você ficaria sem internet e pararia no meio): diga a ele para usar o painel rápido |
| "liga/desliga a lanterna" | `cel lanterna ligar` / `cel lanterna desligar` |
| "apaga/acende a tela" | `cel tela apagar` / `cel tela acender` |
| "tela acesa no carregador" | `cel acordado ligar` / `desligar` |

## Celular no OBS do PC: aula, gravação e live [Provado 05/11 ~22:15, pedido pelo próprio celular]
- Faixa preta (06/11): ao ligar, o PC mede a tarja na janela do scrcpy (cropdetect), corta, põe a fonte do celular "cobrindo" a tela inteira do OBS e confere a câmera virtual (provado 06/11: "camera virtual SEM faixa"). Avulso: `cel obs verificar` (pelo PC: `webcam-celular.py verificar`). Celular em pé numa tela deitada sempre corta um pouco.
- O que é: a câmera OU a tela do celular entram no OBS do PC (scrcpy; cabo, Wi-Fi ou dados móveis pela Tailscale), e o OBS
  as entrega como "OBS Virtual Camera" (site da aula, Meet, Teams), grava em `D:\Vídeos\Celular OBS` (MP4) ou faz live.
- Do celular: `cel obs camera|frontal|tela|gravar|gravar-tela|parar-gravacao|live|parar-live|desligar|status` (vai pela ponte do PC).
- Do PC ou pelo aFreeRDP: atalho "Celular no OBS" na área de trabalho (menu de 1 a 9).
- A câmera virtual liga SOZINHA, mesmo com o OBS do Estúdio já aberto, e a cena no ar passa para a da webcam
  (05/11: na aula ela estava desligada e o site só mostrava o logo do OBS com a câmera riscada).
- Site sem câmera ou sem "compartilhar tela": o Windows estava NEGANDO câmera e captura de tela (o microfone, permitido,
  funcionava). Liberado em 05/11; se voltar, `cel obs status` avisa e o Claude roda `pc-permissoes-aula.ps1 -Aplicar`.
- Nos dados móveis a câmera gasta ~900 MB por hora: avise antes. Modo câmera escurece a tela do celular (a câmera continua).
- `gravar-tela` leva o som do celular; o microfone do celular fica MUDO sem fone (privacidade, `cel microfone status`).
- Live: o destino e a chave ficam no OBS do PC (o Rafael configura uma vez); nunca peça nem grave a chave.

## Câmera de viagem: Open Camera em janela flutuante sobre o Organic Maps [Provado no A12 em 06/11 ~21:10–21:30]
O Rafael tirou o FadCam (06/11 à noite) e prefere o Open Camera ("dessa vez não fechou e nem esquentou muito", em 720p). O Open Camera
só grava VISÍVEL; por isso o `cel viagem` o abre numa JANELA FLUTUANTE (pop-up da Samsung) no canto de cima, por cima do mapa em tela cheia.
- Ativar: `cel viagem iniciar` (abre o Organic Maps, abre o Open Camera com `am start --windowingMode 5`, põe a janela no canto com
  `am task resize`, toca na barra da janela para dar o foco e aperta volume para cima: no Open Camera isso começa/para a gravação; o volume
  de mídia não muda). `--sem-mapa` não abre o mapa. Parar: botão "Parar" do aviso "Gravando a viagem" ou `cel viagem parar` (para pelo
  volume, confere que o arquivo parou de crescer e só então fecha a janela). Estado: `cel viagem status`. Precisa da conexão do `cel` (5555).
- Sem a conexão: à mão, abra o Organic Maps, depois o Open Camera em janela pop-up (Recentes > ícone do app > Abrir em visualização pop-up) e grave.
- Onde ficam: cartão SD, pasta `Dashcam` (a pasta do Open Camera), `VID_*.mp4` + `.srt` (data, hora e GPS).
- Ajustes do vídeo para viagem, dia e noite (06/11 ~21:10; cópia antes: Open Camera > Configurações > Settings manager > Restore settings >
  `BACKUP_OC_20261106_210930`): 1280x720 (escolha dele: esquenta menos), estabilização ligada, MP4/H.264, taxa de bits padrão (medido ~9 Mbps),
  quadros "Padrão" (à noite a câmera pode baixar os quadros para clarear; o A12 vai até 30), partes de 20 min com "Repetir 10x" (até 3h40
  seguidas; era 1 h), reinício no tamanho máximo ligado, "Travar tela enquanto filma" LIGADO (um toque sem querer não para; deslize para
  destravar), lanterna durante a filmagem desligada, aviso de bateria crítica ligado, legendas .srt ligadas. Foto e detecção de rosto: não mexidos.
- Calor: só AVISO (42 °C aviso; 45 °C aviso com vibração). O SDHMS da Samsung pode fechar a câmera no calor e sem root isso NÃO sai
  (código decompilado em 06/11: só poupa tela inicial, apps de navegação, listas embutidas e da Samsung, Gear VR e modo VR, que o A12 não tem
  — `cmd vr` não existe). Contorno provado: se a câmera cair, a vigia (15 s) acende a tela, espera o desbloqueio se precisar e reabre a
  câmera gravando (queda forçada às 21:24:55, novo arquivo às 21:25:26); o pedaço já gravado NÃO se perde (quem grava é o serviço de mídia do
  Android: o arquivo cortado à força abriu inteiro, 28 s, ffmpeg sem erro). Desiste só depois de 40 tentativas em 10 min.
- Parou pelo próprio Open Camera (ou acabaram as 11 partes)? A vigia respeita e avisa "Gravação parada no Open Camera".
- Lanterna com a câmera gravando: o Android não libera (a câmera está em uso); `cel viagem lanterna` só explica.

## Calor: por que a câmera fechava e o mapa ficava [Certo: código do SDHMS do próprio aparelho, decompilado em 06/11]
- O serviço térmico da Samsung (`com.sec.android.sdhms`, desativado desde 30/10 mas o Android o mantém rodando por ser persistente) tem o
  "Overheat App Kill": fecha à força (`forceStopPackageAsUser`) o app VISÍVEL na tela e apaga a tela. Poupa: tela inicial, apps de
  navegação (lista "Navigation", por isso o Organic Maps fica), a lista "except_ovt" e pacotes protegidos. Também tem `flash_led_disable`
  (o flash pisca/apaga no calor) e `camera_recording_disable`. Remover ou desligar exige root (decidido não fazer).
- Saída (06/11 noite, com o Open Camera): a câmera que o calor fecha VOLTA sozinha pelo `cel viagem` e o que já foi gravado fica salvo (seção acima).

## O celular reiniciou sozinho [06/11 08:05]
- Ver o motivo: `cel sh "getprop sys.boot.reason"`. `kernel_panic,...watchdog_timer...100s` = o sistema ficou 100 s sem responder.
- 06/11 (teste de estresse do Rafael: ScreenStream transmitindo, hotspot ligado e troca para o Wi-Fi da SEDUC): uns 100 s antes, netd, o
  serviço de ancoragem e outros tinham acabado de reiniciar (o Android caiu e recomeçou); depois ficaram parados esperando memória/disco e o
  driver de tela preso numa trava [Provável: registro do kernel]. Sem root não há conserto; diminui o risco: memória folgada antes de estressar
  (fechar o Organic Maps, 572 MB, e o Univo), não trocar de Wi-Fi com hotspot + ScreenStream ligados.

## Univo em potência máxima: frase → ação, troca de cérebro e RAM [Provado no A12 em 06/11 ~16:30–17:30]
- **Frase do jeito dele → comando:** `cel faz "frase"` (normaliza acento e caixa e roda o comando certo; `--lista` mostra as frases;
  `--mostra` só diz o que faria). "falta um detalhe" (saída 3) = perguntar só esse detalhe; "Nao reconheci" (saída 4) = procurar no
  Catálogo do QWEN.md. É a REGRA 1 no topo do QWEN.md: o Univo roda `cel faz` antes de tudo. Conferido no aparelho: "libera a memoria
  do celular" → `cel otimizar`; "grava a viagem" → `cel viagem iniciar`. 27 frases nos testes.
- **Cérebro que troca sozinho (PC ↔ celular):** com a reserva pronta, o `ia`/`univo` põe o CHAVEADOR em 127.0.0.1:20128 (no lugar da
  ponte fixa). Cada pedido vai ao OmniRoute do PC se ele responder; se o PC cair NO MEIO da conversa, vai ao OmniRoute do celular
  (o chaveador o liga sozinho, troca a chave pela local, avisa na barra "PC fora: o Univo seguiu com o OmniRoute do celular"); quando o
  PC volta, volta a ele e desliga a reserva parada há 5 min. O Univo não fecha. Ver qual está valendo: `ia status` (linha "Cerebro agora").
  Medido no A12: PC no ar = rota ao PC; "PC fora" (porta fechada) = 1º pedido respondido pela reserva em 77 s (a reserva sobe em ~70 s,
  precisa de ~800 MB livres: se recusar, `cel otimizar`); ao fechar, chaveador e reserva saem sozinhos. Desligar a troca: `IA_CHAVEADOR=0 ia`.
  Segurança: o chaveador só atende quem manda a chave do Univo (a do `~/.qwen/.env`, comparada em tempo constante); outro app do celular
  que abra a 20128 recebe 401, sem repasse e sem ligar a reserva (provado no A12: certa 200, errada 401, sem chave 401).
  Por que a reserva não fica ligada SEMPRE: custa ~400 MB de RAM o tempo todo (de 3,8 GB), contra o pedido de RAM livre; ela liga sozinha
  quando precisa e a vigia do chaveador a liga assim que o PC some, antes do próximo pedido.
- **Um processo só:** o Univo abria dois `node` (um "supervisor" de ~30 MB); desde 06/11 `QWEN_CODE_NO_RELAUNCH=true` no `ia`
  (no Linux o Qwen 0.26.5 já liga o `gc` no próprio processo; conferido no `cli-entry.js`). Provado: um processo. `IA_RELANCAR=1` volta.
- **Liberar RAM e CPU:** `cel otimizar` (fecha com `am kill` os apps PARADOS em cache, que continuam recebendo avisos; `force-stop` só nos
  utilitários parados (CPU Info, Binary Eye, LocalSend); nada visível, nada com serviço, nenhum `com.android.*`, gms,
  teclado, telefone, SMS, relógio, tela inicial, papel, Termux, Tailscale, KDE Connect, EnforceDoze). Mostra a RAM antes e depois.
  Medido: 1190 → 1584 MB (+393 MB, 17 apps). `cel otimizar --tudo` encerra também o ScreenStream transmitindo à toa (se nenhum `link` estiver no ar).
- **O que fica rodando sempre e por quê (revisado em 06/11):** vigia da tela (`app_process Tela`, 24 MB: o gesto de apagar e o Wi-Fi turbo),
  guarda da `saida` (23 s de CPU em 8 h; espaçar os testes atrasaria a volta da internet quando o PC cai, hoje 33 s: mantido), `guarda`
  (inotifywait, só acorda com arquivo novo), Termux:Boot. Nenhum deles vale trocar: o custo medido é quase zero.
- **Papel de parede:** sem faixa preta em pé e deitado, e deitado ele fica FIXO ao arrastar entre as páginas (app `br.embeeded.papel`, 06/11).

## Regra de ouro para operar qualquer app (o "olho e dedo")
1. `cel abrir-app PACOTE` (ache o pacote: `cel apps texto`), ou `cel abrir TELA` para Configurações.
2. `cel ler` lista o que há na tela, numerado, com o centro de cada item. `cel ler TEXTO` filtra.
3. `cel tocar N` ou `cel tocar "texto"`; campo de texto: tocar nele e `cel digitar "texto"` (sem acento).
4. `cel ler` DE NOVO para conferir que mudou. Nunca encadeie 3 toques sem ler.
5. Mais itens: `cel rolar baixo`; voltar: `cel tecla voltar`; tela inicial: `cel tecla inicio`.
- O `cel tocar` RECUSA botão sem volta (apagar, desinstalar, pagar, Pix, transferir, desligar, reiniciar, permitir depuração).
  Esses ficam com a mão do Rafael: diga a ele o que tocar.
- O `cel ler` mascara e-mail e número longo. Não leia conversas (WhatsApp, SMS) sem ele pedir. Nada da tela vai para a memória.
- O `uiautomator` às vezes falha em tela que ainda anima ("não parou de mexer"): espere 2 s e leia de novo.

## Hora, alarme e timer [Conferido 05/11: Relógio Fossify atende]
- Alarme: `cel sh "am start -a android.intent.action.SET_ALARM --ei android.intent.extra.alarm.HOUR 6 --ei android.intent.extra.alarm.MINUTES 30 --es android.intent.extra.alarm.MESSAGE 'Escola'"` (abre o Relógio já preenchido; confira com `cel ler` e toque em salvar).
- Timer: `cel sh "am start -a android.intent.action.SET_TIMER --ei android.intent.extra.alarm.LENGTH 600"` (segundos).

## Som, Não Perturbe e tela
- Não Perturbe: `cel sh "cmd notification set_dnd priority"` (só prioridade), `alarms` (só alarmes), `on` (silêncio total), `off` [Conferido 05/11].
- Volume da mídia: `cel sh "cmd media_session volume --stream 3 --set 8"` (0 a 15; `--get` lê) [Conferido 05/11: o comando existe].
- Brilho: `cel sh "settings put system screen_brightness_mode 0; settings put system screen_brightness 120"` (0 a 255; modo 1 = automático). Estava em 66 em 05/11.
- Brilho automático (adaptável): JÁ ESTÁ DESLIGADO (`screen_brightness_mode` = 0, conferido em 05/11 21:05). "Onde configuro?": `cel abrir tela` (Configurações > Visor) e diga a ele "Brilho adaptável" lá dentro; não precisa buscar mais nada.
- Lanterna: `cel lanterna ligar` / `cel lanterna desligar` (Termux:API; funciona sem a depuração sem fio). Não procure outra receita.
- Rotação: `cel sh "settings put system accelerometer_rotation 1"` (1 = automática; o Rafael usa automática).
- Noite com o Claude trabalhando (25/11/2026): o vigia da tela apagada pode morrer por falta de memória e a tela dorme e BLOQUEIA (aconteceu em várias manhãs). No cabo: `settings put global stay_on_while_plugged_in 3` (não dorme carregando) + `tela-apagada.py apagar`. Desfazer de manhã: `settings put global stay_on_while_plugged_in 0`. A captura (screencap) sai PRETA com a camada: para ver a tela, `tela-apagada.py acender`, capturar, `apagar` de novo.
- Escurecer sem bloquear: `cel tela apagar` / `cel tela acender`. NUNCA `keyevent 26`/`223` nem `SurfaceControl` (regras do projeto).
- Foto da tela: `cel sh "screencap -p /sdcard/Pictures/Screenshots/univo-$(date +%H%M%S).png"`.
- Gravar a tela: `cel sh "screenrecord --time-limit 30 /sdcard/Movies/univo.mp4"` (até 180 s).

## Bateria, rede e localização
- Economia de energia: `cel sh "settings put global low_power 1"` (0 desliga) [Sem conferir o efeito na One UI; `cmd power set-mode` também existe].
- Economia de dados: `cel economia-dados ligar|desligar|status`.
- Wi-Fi, Bluetooth, dados, modo avião: `cel wifi|bluetooth|dados|aviao ligar|desligar`. Desligar o Wi-Fi não derruba mais o `cel` (a 5555 segue pelos dados), mas avise antes.
- Localização: `cel sh "cmd location set-location-enabled true"` (`is-location-enabled` lê) [Conferido 05/11].
- Painel de notificações: `cel sh "cmd statusbar expand-notifications"`; atalhos rápidos: `expand-settings`; fechar: `collapse`.

## Ligar, mensagem, navegador e mapas (abrem; quem confirma é o Rafael)
- Ligação: `cel sh "am start -a android.intent.action.DIAL -d tel:NUMERO"` só DISCA (abre o Telefone Fossify com o número). Ligar de verdade só com o pedido dele.
- SMS: `cel sh "am start -a android.intent.action.SENDTO -d sms:NUMERO --es sms_body 'texto'"` abre a conversa no Fossify Mensagens [Conferido 05/11]; o envio é com ele.
- Página: `cel sh "am start -a android.intent.action.VIEW -d https://exemplo.com"` (abre no Fennec).
- Mapa: `cel sh "am start -a android.intent.action.VIEW -d 'geo:0,0?q=escola estadual'"` (Organic Maps; a busca principal não acha favoritos importados).
- Câmera: `cel abrir-app net.sourceforge.opencamera` (a intenção de captura não tem app neste aparelho, conferido 05/11).

## Opcionais que o Rafael pediu (05/11): só quando ele pedir
- Permanecer acordado enquanto carrega: `cel acordado status|ligar|desligar` (7 = ligado no cabo, no carregador e sem fio; 0 = desligado; desde 05/11 ~17:35, testado no aparelho). Esquenta a tela se ficar horas ligado: lembre isso a ele.
- Contador de taxa de atualização: a tela do A12 é fixa em 60 Hz; o contador só mostraria 60. Explique e não ligue.
- Opções do desenvolvedor: ficam ESCONDIDAS (`development_settings_enabled 0`) para o gov.br abrir; a depuração continua. Nunca religue o menu sem ele pedir.

## Voz (ditado offline, desde 05/11)
- Ditar: abra o campo de texto e toque no microfone do HeliBoard; ou `cel sh "ime set org.woheller69.whisper/com.whispertflite.WhisperInputMethodService"` e o Rafael segura o botão enquanto fala; volte ao teclado com `cel sh "ime set helium314.keyboard/.latin.LatinIME"`.
- Ver se está pronto: `cel sh "settings get secure voice_recognition_service"` deve mostrar `org.woheller69.whisper/...WhisperRecognitionService`.
- Microfone: só `cel microfone status`; não troque o modo para ditar (o `sempre` estraga o som do JBL). Detalhes: `memoria ler pc-voz-offline`.

## Apps e arquivos
- Lista: `cel apps texto`. Abrir: `cel abrir-app PACOTE`. Fechar à força: `cel sh "am force-stop PACOTE"` (reversível: só fecha).
- Instalar: peça ao Claude (F-Droid com hash conferido); o Univo não instala APK por conta própria. Desinstalar: nunca (bloqueado).
- Procurar arquivo: `cel procurar TEXTO`; nos projetos do cartão: `memoria buscar TEXTO` (o índice tem o texto de todos os arquivos).
- Cartão SD: `/storage/1A2B-3C4D` (exFAT, 477 GB); a memória do Univo fica em `Android/data/com.termux/files/univo-memoria`.

## Compartilhar com qualquer pessoa, de qualquer celular ou PC: `link` [Provado 05/11 ~21:55]
Para quê: mandar a TELA, um ARQUIVO ou um APP para quem não tem nenhum app (celular de aluno nos dados móveis, smart TV,
notebook no Wi-Fi da escola, iPhone, Xiaomi). Abre em qualquer navegador. O Quick Share da Samsung NÃO volta (pedido dele).
- Tela: o Rafael abre o ScreenStream e toca "Iniciar transmissão" (o Android pede confirmação, é a mão dele); depois `link tela`.
  Mostra o link https (Cloudflare, grátis, sem conta), o QR no Termux e copia o link. `--minutos N` (padrão 120, máx. 720);
  `--local` = só os endereços da mesma rede ou do hotspot, sem internet. Sem PIN no ScreenStream, quem tiver o link vê a tela:
  avise; com PIN, um aluno que errar o PIN bloqueia o link para todos (todos chegam pelo mesmo intermediário).
- Arquivo: `link arquivo CAMINHO [CAMINHO...]` (foto, vídeo, PDF); quem abre o link baixa. Recusa senha, chave, `.env`, `.ssh`, MAPAO.
- App: `link app PACOTE` (ache com `cel apps texto`); vira `pacote-versão.apk`. App dividido (split) é recusado: aí use o LocalSend.
- `link status` mostra o que está no ar; `link parar` derruba tudo (o link morre na hora). Ele também para sozinho no fim do tempo.
- No fim, lembre o Rafael de tocar em "Parar" no ScreenStream (a transmissão segue até ele parar).
- Falhou "o túnel não saiu": a internet do celular caiu ou a Cloudflare recusou; o link local (`--local`) continua valendo.
- **Tela COM SOM (06/11): `link tela --som`.** O modo de sempre (Local, MJPEG) NÃO tem som [Certo: README do ScreenStream]. Com som: no ScreenStream, Modo = RTSP (Servidor; padrão porta 8554, caminho `screen` [Certo: `RtspSettings.kt`]), em Áudio ligar "Áudio do dispositivo" (vem desligado), Vídeo = H.264, Iniciar; depois `link tela --som`. O ffmpeg do Termux (`pkg install ffmpeg`, uma vez) copia o vídeo sem recodificar e passa o som para AAC, em HLS; a página toca em qualquer navegador (hls.js 1.5.20, Apache-2.0, baixado uma vez e conferido por SHA-256; sem ele só Safari e algumas TVs). Quem abre toca em "Toque para ouvir o som" (o navegador não toca som sozinho). Atraso: alguns segundos. O comando avisa se veio H.265 ou sem som. O RTSP do ScreenStream não tem senha no modo servidor: quem está na mesma rede consegue abrir `rtsp://IP:8554/screen`. Feito sem o celular (06/11): falta provar no aparelho.
- **Tela cheia no navegador (06/11):** todo `link tela` passa pelo intermediário: fundo PRETO (era cinza, cor do ScreenStream) e dois toques/cliques = tela cheia. `link tela --preencher`: a página diz ao celular o tamanho da tela de quem assiste e o celular desenha nessa proporção (mesma regra do `segunda-tela.py`: 16:9 -> `wm size 720x1280`); precisa do celular DEITADO e da depuração sem fio do `cel`; `link parar` devolve o tamanho normal. Trocou de rede? O link público (https) segue o mesmo e o intermediário acha o ScreenStream no endereço novo; o local muda.
- **Internet para o notebook do hotspot (06/11): `link internet`** — receita em `VPN-SEMPRE-ATIVA.md` (proxy na porta 3128; ele configura o proxy no Windows e DESATIVA ao terminar).

## Telemetria SÓ PELO CABO, em qualquer lugar (19-20/11) — usar SEMPRE o comando `telemetria` do kit
Meta do Rafael (20/11): o A12 mede qualquer aparelho só com o cabo, sem depender de rede, Wi-Fi da escola ou PC de
casa. A ficha fica na fila do A12 (`~/kit/telemetria/fila/`) e vai ao PC depois com `telemetria enviar`, em casa.
| Aparelho no cabo | Comando no Termux do A12 | O que a pessoa faz |
|---|---|---|
| PC com Windows (notebook da escola) | `telemetria coletar pc-cabo --rotulo "Notebook sala 3"` | toca em "Ancoragem USB" no A12; no PC, Win+R e cola UMA linha (`irm http://10.x...:8765/CHAVE/c \| iex`) |
| Outro celular Android | `telemetria coletar cabo --rotulo "Celular X"` (adaptador OTG no A12) | no outro: Depuração USB ligada e "Permitir" |
| PC na mesma rede (sem cabo) | `telemetria coletar pc-rede notebook` | mesma linha, com o IP do Wi-Fi |
| Celular na mesma rede (sem cabo) | no outro `adb tcpip 5555`; no A12 `adb connect IP:5555` e `telemetria coletar android` | "Permitir" uma vez; depois `adb disconnect IP:5555` |
- O que vem do PC (lista fechada): fabricante/modelo, CPU, RAM, disco, GPU, Windows (edição, versão, build), Defender,
  energia, programas (até 150, só nome/versão sem números/editora: SÓ de PC), processos e serviços (contagens e top
  25 de memória). Do celular NUNCA vem lista de apps. Nunca: IP, MAC, serial, IMEI, SSID, nome de pessoa (o
  verificador recusa a ficha inteira, no A12 e de novo no PC).
- PROVADO: notebook da escola (Positivo N8440, i5-1345U, 15,6 GB, Win 11 Pro Education 24H2) pela rede em 20/11;
  Redmi 9i pelo A12 pela rede (adb) em 19/11. Falta: celular no OTG de verdade; PC com Linux/macOS pelo cabo (o
  servidor do cabo só entrega o coletor PowerShell).
- ERROS de 20/11 (já corrigidos): (1) `coletar pc-rede` gravava a ficha e quebrava (`p` inexistente) — a ficha fica
  na fila, `telemetria enviar` resolve; (2) a ponte do PC recusava as seções novas (`sistema`/`apps`/`processos`) e
  passava de 48 KB — atualizada (60 KB, inventário só com alvo pc); ponte reiniciada com `ponte-pc.ps1 -Parar/-Iniciar`;
  (3) ligar a Ancoragem USB troca a rede do A12 e derruba a sessão que o PC abriu por ssh: quando o PC comanda, rodar
  destacado (`setsid nohup bash -lc "telemetria coletar pc-cabo X" > ~/cabo.log 2>&1 &`) e ler o log; nunca `pkill -f`
  com o texto do próprio comando (mata a própria sessão).
- PROVADO SÓ PELO CABO (20/11 00h15): notebook da escola -> A12 pela Ancoragem USB (origem `cabo-usb`), ficha no PC.
  Se a janela do Win+R fecha rápido demais para ler o erro: Win+R `powershell`, colar a linha DENTRO dela; conferir
  `ipconfig | findstr 10.179` (sem resposta = o notebook não pegou a rede do cabo: driver ou bloqueio da escola).
  PowerShell de 32 bits só via os programas do WOW6432Node (17 de 46): o coletor lê as duas visões pelo .NET
  (Registry64/Registry32). O nome da ficha vem de `--rotulo "..."` (o texto solto depois do pc-cabo é ignorado).
- Dizer "funciona" só depois de testar o caso pedido (OUTRO aparelho no cabo), não o próprio A12.
- TODAS as entradas do FortiGate versáteis (20/11): `scripts/fortigate-portas.cmd` (o Rafael aplica, 2 senhas): internet
  (ALL, NAT, sem registro/inspeção = aceleração; nunca para a rede de casa) para a faixa do DHCP das portas 1 e 3-7
  (10.0.20.50-150), da DMZ (10.0.10.50-60) e da porta 2 (10.0.30.10-150); PC gerencia porta 2 e DMZ; DMZ alcança os
  apps de projeto do PC (8000-8099, 8780); DNS com BLOQUEIA_TELEMETRIA nas três. Qualquer aparelho, antigo ou novo:
  DHCP + IPv4. Sem UPnP (FortiOS 5.4 e CGNAT da operadora): console/TV que pede "NAT aberto" fica em NAT restrito.
- Anúncios bloqueados na casa toda, sem instalar nada (20/11): AdGuard DNS (94.140.14.14 / 94.140.15.15; IPv6
  2a10:50c0::ad1:ff / ::ad2:ff; DoH https://dns.adguard-dns.com/dns-query). FortiGate: `config system dns` (as LANs
  usam o DNS dele); ONT Huawei: DNS do DHCP da LAN (o Rafael, no 192.168.1.1); PC: Wi-Fi com DoH do AdGuard (feito).
  Testado: doubleclick/googleadservices = 0.0.0.0, globoplay e google normais. YouTube não sai por DNS. Se um app de
  vídeo travar esperando anúncio: DNS manual só naquele aparelho. Pedido de furar bloqueio de site pirata
  (RedeCanais): recusado; não montar VPN/proxy para isso.
- Porta 2 do FortiGate (switch da bancada, internal2, LAN2 10.0.30.x): sem internet e sem acesso do PC até o Rafael
  aplicar `scripts/fortigate-bancada.cmd` (20/11: internet para a faixa do DHCP .10-.150 (as reservas dos controles
  estão vazias: .10/.11 são faixa comum), nunca para a rede de casa; PC gerencia por ping/SSH/RDP/WinRM/adb/HTTP(S); DNS com BLOQUEIA_TELEMETRIA). Comando de FortiGate é texto
  para o Rafael; ele digita a senha.

## Ligar o PC desligado e teclado no Termux/RDP (19/11)
- PC SUSPENSO (atalho "Suspender PC (Moonlight acorda)" ou Iniciar > Energia > Suspender): o Wi-Fi do PC fica de
  guarda (WoWLAN armado em 19/11, só pacote mágico) e acorda pelo botão do próprio Moonlight ou pelo `ligar-pc`, sem
  passar pelo FortiGate. DESLIGADO de vez: só a placa de cabo, que depende da regra do FortiGate (senha do admin
  esquecida em 19/11; `scripts/fortigate-wol.cmd` aplica quando ele tiver a senha).
- PELOS DADOS MÓVEIS (19/11, ADIADO pelo Rafael: "deixa para lá"): não há aparelho sempre ligado em casa e a senha
  do FortiGate foi esquecida. Caminhos registrados: (a) ponte com celular/tablet Android velho na tomada + Tailscale
  (recomendado, grátis); (b) recuperar a senha: no 60D o console É a porta MGMT USB (mini-USB) e só fala com o
  FortiExplorer (cadastro grátis na Fortinet); a conta maintainer por ela costuma perder a janela de ~15 s (teste da
  própria Fortinet); `scripts/fortigate-recuperar-senha.ps1` serve só para console serial; reset de fábrica apaga a
  configuração (só com o sim). Mesmo com a senha, o 4G depende de a operadora não usar CGNAT (não confirmado).
- "liga o PC" / "acorda o computador": no Termux, `ligar-pc` (manda o pacote mágico à wan1 do FortiGate e espera o
  Sunshine responder até 3 min; `--sem-esperar`, `--status`). Só na rede de casa; pelos dados móveis não alcança. Só
  funciona depois de o Rafael aplicar `diagnostico/fortigate-wol-pc-19-11.cli` no console e ligar o WoL no BIOS.
  O botão de acordar do Moonlight não serve aqui (manda o MAC do Wi-Fi para a rede errada).
- Teclado não volta no Termux: dentro do Qwen Code era o mouse do Qwen (`ui.mouseTracking: false` resolve ao reabrir
  o `ia`); em qualquer programa, a tecla do teclado na barra de teclas extras (canto direito) reabre sem sair do app.
- RDP (aFreeRDP) trocando "/" por ";": na sessão remota, Win+Espaço até "POR ENG (Estados Unidos)"; voltar ao ABNT2
  no teclado físico do PC. Quando o F-Droid tiver o aFreeRDP 3.33.1, ligar "Use Android keyboard layout".
- aFreeRDP: a tecla de teclado (painel da esquerda) só mostra a barra Esc/Tab/Ctrl e o HeliBoard não abre [Certo, 04/12,
  logcat]: com teclado físico ligado (o receptor Dell no hub), o One UI recusa o pedido "explícito" do aFreeRDP
  ("Keyboard is not show because accessory Keyboard is connecting with Explicit"), mesmo com `show_ime_with_hard_keyboard=1`.
  Mesmo com ele aberto, o teclado do celular sai com letras trocadas no PC: o aFreeRDP 3.33.0 manda cada letra como
  Unicode e o KRDP 6.8.3 a reconverte em tecla (`unicodeKeyboardEvent`) [Certo: relato do Rafael 04/12 + código do KRDP].
  **Digitar pelo toque = teclado de tela do PC (Plasma)**: atalho "Teclado na tela" na área de trabalho do PC, ou
  `gdbus call --session --dest org.kde.KWin --object-path /VirtualKeyboard --method org.kde.kwin.VirtualKeyboard.forceActivate`
  (as teclas nascem no próprio PC, sem tradução do RDP). Desde 04/12 há um botão de teclado no CANTO INFERIOR DIREITO do
  painel do PC (widget ícone → `~/.local/share/applications/teclado-na-tela.desktop`; só abre o teclado).
  **Toque impreciso [Certo, 04/12, medido + código do KRDP 6.8]:** o KRDP só move o cursor em evento MOVE; o clique
  (PTR_FLAGS_DOWN) sai onde o cursor JÁ estava. O toque simples do aFreeRDP não manda MOVE antes → clica no lugar velho
  (5 toques em pontos diferentes caíram todos no mesmo pixel). Saída: **aRDP** (freeaRDP 6.5.0, GPL, GitHub
  iiordanov/remote-desktop-clients, assinado por Iordan Iordanov, sha256 do APK arm64 19f8c429...), instalado 04/12.
  O adb responde pela Tailscale fora de casa: `adb connect 100.64.0.2:5555`.

## Dados móveis, hotspot e o PC de longe [Provado 05/11]
- Pelos dados, o PC responde pela Tailscale (100.64.0.1): RDP 3389 (aFreeRDP), ponte 20130, OmniRoute 20128.
- Hotspot ligado (desde 06/11): a saída pelo PC CONTINUA (o celular segue sem filtro). O hotspot em si sai pela rede em uso: com o Wi-Fi da escola, o notebook pega o filtro (use `link internet`); com os dados móveis, sai livre. `saida hotspot pausar` volta ao jeito antigo.
- Escola (06/11): SEDUC-MAQ (notebooks) e SEDUC-ALUNOS (celulares) não se enxergam; o notebook na SEDUC-MAQ não abre `http://10.x...:8080` do celular. Para mostrar a tela no notebook da escola: notebook no hotspot do celular e o endereço do hotspot, ou o link público do `link tela`.
- ScreenStream pela Tailscale: `http://100.64.0.2:8080` (filtros VPN e Público ligados no app). KDE Connect acha o PC pelo IP da Tailscale.

## Doze, compilação e bateria (06/11)
- **Doze profundo mais cedo (ligado):**
  - Com o celular parado, sem cabo e de tela apagada, entra em cerca de 20 min, em vez de cerca de 1 h.
  - Conferir: `cel sh "device_config get device_idle inactive_to"`. O valor 600000 indica ligado.
  - Desfazer: `device_config delete device_idle inactive_to` e `device_config delete device_idle idle_after_inactive_to`.
  - Quem está na lista do Doze (Termux, Tailscale, SED, Relógio) não é afetado.
- **Não sugerir `compile -m speed`:** medido em 06/11, deixa os apps de 15% a 55% mais lentos para abrir neste A12. O padrão é `speed-profile`.
- **Saúde da bateria:** `saude.py` (no PC) mostra a estimativa da Samsung (ASOC, 86% em 06/11). Abaixo de 80% vira atenção.

## Interface do Rafael (05/11)
- Tela inicial da Samsung em "Apenas a Tela inicial" (sem gaveta), 5 páginas (a 5ª vazia, para o papel rolante mostrar a imagem inteira); papel rolante com acessibilidade própria (não desligue). Nunca mude a ordem dos ícones.
- Telefone da Samsung removido; o padrão é o Fossify Telefone (a emergência continua no app da Samsung).
- Segunda tela: no PC, atalho "Segunda tela"; aqui, o Moonlight.

## Repasse do ARENA: partida entre casas (10/11) [Provado 10/11 na rede de casa]
- O que é: o A12 passa os dados de uma casa para a outra quando dois alunos jogam juntos pelo ARENA ("Estamos em casas diferentes"), por um código de 6 números, sem lista pública. O PC é só mais um jogador.
- No Termux: `repasse ligar | desligar | estado | registro | testar`. Sobe sozinho quando o celular liga (linha no `iniciar-a12`). Porta 55440 TCP; parado, perto de 0% de CPU; não grava endereço de ninguém.
- Instalar ou atualizar (do PC, com o cabo): `python C:\Projetos\univo-sync\scripts\repasse_a12.py instalar` (copia o `repasse_proprio.py` do ARENA para `~/arena-repasse/`).
- Para a internet chegar nele: FortiGate (VIP e regra 6 no `provisionar_rede.py` do univo-sync) e porta 55440 encaminhada no roteador da operadora. Explicação das decisões: `C:\Projetos\arena-console\docs\REPASSE-PROPRIO.md`.

## Modelos locais da IA no cartão SD (13/11) [Provado 13/11 no A12]
- `~/modelos/qwen.gguf` e `qwen2.5-1.5b.gguf` (1,5 GB) foram para `/storage/1A2B-3C4D/Android/data/com.termux/files/modelos`;
  em `~/modelos` ficam atalhos (o `ia chat` e o `ia local` não mudaram). Abre do cartão em ~9 s, 14 tokens/s no 0,5B.
- Programa não roda do cartão (o Android não deixa executar de lá): Qwen Code, OmniRoute, glibc e OpenCode ficam na
  memória interna. A memória do Univo (`memoria`) já mora no cartão desde 05/11.

## IA sem o PC: `ia glm` (OpenCode + GLM 5.3 Flash grátis) (13/11) [Provado 13/11 no A12]
- O que é: o agente OpenCode com o GLM 5.3 Flash grátis do OpenCode Zen, direto do celular, só com internet: sem PC, sem OmniRoute, sem conta. Substitui o Ollama do PC (removido em 13/11).
- Usar: `ia glm` (abre na pasta do projeto), `ia glm "pedido"` (já com o pedido). No `ia` automático, se a nuvem do PC estiver fora, ele vem antes do modelo do celular. `ia status` mostra se está pronto.
- Instalar ou atualizar: `ia glm instalar` (glibc-runner do repositório oficial do Termux + binário oficial 1.19.5, SHA-256 conferido; fica em `~/opt/opencode`).
- Configuração em `~/.config/opencode/opencode.jsonc`: personalidade do `~/.qwen/QWEN.md` e as mesmas travas (deny) do Qwen; o `ia` só completa o que falta.
- Medido: ~21 s por resposta curta, ~0,5 GB de memória no pico. O grátis é "por tempo limitado"; sem retenção nem treino pela doc. Nunca mande dado de aluno.

## Relatorio de acompanhamento do estudante (pedido do professor, 17/11) [Ordoc; testado com aluno ficticio]
- O que e: o documento "tudo o que o estudante fez e o que falta nas plataformas" (EP + Tarefa SP), para coordenacao, conselho e responsaveis.
- Quem faz: o app Ordoc, no aparelho (tela "Relatorio do aluno"). O Univo NUNCA recebe nem guarda o nome, a nota ou a tela do aluno.
- Passo a passo: abrir o Ordoc nessa tela -> o professor digita nome, turma e escola -> "Gerar" (marca "Ler a EP de novo" se faz tempo que nao le; leva minutos) -> confere -> "Copiar o documento".
- Precisa: Sala do Futuro logada dentro do Ordoc (a EP e o Tarefa SP entram por ela). Login e do professor.
- Homonimos na turma: o Ordoc nao chuta, pede o nome completo. Fonte que falhou aparece como NAO LIDA, nunca como "nao fez".
- Nome nao encontrado: escreva como esta na chamada (17/11: 'y' em vez de 'i' e sem o sobrenome do cadastro nao achou); o Ordoc mostra os nomes parecidos da turma para o professor tocar no certo. A 1a leitura da EP leva ~40 min; as proximas usam a leitura guardada.

## Aula pratica a partir do pacote da semana (pedido do professor, 18/11) [repositorio aulas-praticas; feito com S24 e S25]
- O que e: o Registro da Aula (atividade que vai para o AVA) com plano, roteiro do professor, guia e um script de demonstracao.
- Fonte da verdade: o pacote da semana na plataforma EP = Material da Aula + Roteiro/Material de Apoio + enunciado do Registro + Pause e Responda (perguntas e respostas). Os tres falam a mesma lingua.
- Quem coleta: o Ordoc (script de leitura `ep_pacote_semana`), no PC pelo `pacote_semana.ps1`; a EP e logada pelo professor. Uma pagina por vez, com pausa.
- Quem escreve: o Claude no PC (modulo + script + `gerar_aulas.py`). O Univo explica o caminho, lembra a semana que falta (`memoria\ESTADO.md` do projeto) e nunca inventa objetivo ou habilidade: copia do slide.
- Cuidado: material da CDN com o mesmo codigo pode ser de outro assunto; roteiro oficial pode ter comando errado; vale o Registro e o slide, e o professor e avisado.
- Caso real variado: ARENA, Univo-Sync (bancada) ou Android Embedded; em Logica, o modelo usa outro tema para nao entregar a resposta.

## Mensagens de status do Univo (spinner), 18/11 [celular e PC, catalogo unico]
- O que e: enquanto o Univo pensa, a 1a frase reage ao assunto do pedido e as seguintes giram (troca a cada 8 s) ate a resposta.
- Ele fala: "as frases de carregamento estao repetindo" / "troca aquela frase" -> Voce: nao edite nada; abra pedido na caixa
  (`caixa pedido "frase de status: ..."`). O catalogo e do Claude: `scripts/celular-kit/status/frases-status.json` (casa-mae).
- Ele fala: "a primeira frase sumiu" -> Voce roda: `python3 ~/.qwen/univo-status/status_univo.py qwen-patch conferir`
  (desligada = o Qwen Code foi atualizado; peca ao Claude reinstalar o kit). Desligar de proposito: `... qwen-patch desfazer`.
- `ia qwen "pergunta"`: o mesmo spinner no terminal (some antes da resposta; Ctrl+C tambem o encerra).
- PC (Hermes): plugin `univo-status` + skin `univo`; desfazer pelo `instalar.ps1 -Desfazer` do univo-windows.


## Otimização completa de Xiaomi/Redmi com MIUI 12.5 (Redmi 9i Sport, 19/11/2026)
- Antes: listas `pm list packages -s/-3/-d` e `settings list global/secure/system` em `diagnostico/<aparelho>-<data>/`
  (fora do git). Nunca tocar em app da Play Store (`pm list packages -3 -i`: instalador `com.android.vending`) nem em
  APK que a pessoa instalou (ex.: app da SED); pré-instalado da Xiaomi que aparece como "-3" (instalador
  `com.xiaomi.discover`, ex.: Glance `com.miui.android.fashiongallery`, WPS lite) pode sair.
- Remoção reversível: `pm uninstall -k --user 0 <pacote>`; desfazer com `cmd package install-existing <pacote>` (gerar
  o DESFAZER.sh na hora). Saíram: telemetria e anúncios (analytics, msa.global, daemon, bugreport, cit, loggerui,
  engineermode/ygps/lbs), quick apps (hybrid), GetApps/Discover, Cleaner, Mi Pay, ShareMe, Mi Connect/Cast, Música,
  Clima, Notas, Agenda Xiaomi, Quick Ball, Scanner, RCS, teclado Mint (o padrão era o Gboard), Facebook de sistema,
  impressão, Google One/Pay Índia/Assistente Go/Lens/Android Auto/Bem-estar digital/Feedback/Turbo/YouTube/Maps/app
  Google/TalkBack. FICAM: Play Store, GMS/GSF, WebView, Chrome (login gov.br), Gmail, Gboard, câmera, galeria (+
  mediaeditor, gallery.player), telefone/contatos, SMS (com.android.mms), rádio FM (miui.fm, fmservice,
  android.fmradio), relógio, calculadora, arquivos, securitycenter (permissões do MIUI), powerkeeper, home,
  thememanager (tirar quebra papel de parede).
- Ajustes: animações 0.5; `wifi_scan_always_enabled 0`, `ble_scan_always_enabled 0`, `mobile_data_always_on 0`; DNS
  privado `dns.adguard-dns.com` (corta rastreador e anúncio; conferido que gov.br, Sala do Futuro, Play e Microsoft
  resolvem); `pm trim-caches 999G`; compilação ART com `setsid sh -c 'cmd package bg-dexopt-job ...' &` (a sessão do
  adb cai e mataria o job). Resultado: RAM livre 1,1 -> 1,8 GB.
- Conta Xiaomi: a PESSOA sai da conta antes (Configurações > Mi Account > Sair, com a senha); só depois remover
  account/finddevice/cloud/xmsf. Com o "Encontrar dispositivo" ligado, o bloqueio fica no servidor da Xiaomi e um
  reset pediria a senha.
- Cabo que cai (o adb reconecta com outro transport_id): comandos curtos com `timeout`, e o que é longo roda destacado
  no aparelho.
- NÃO remover no MIUI 12/12.5 (19/11, 23h): `com.xiaomi.finddevice` (o system_server o procura a cada minuto e, sem
  ele, mostra o aviso "FindMyDevice has been destroyed"); e, por segurança de inicialização, `thememanager` (+.module),
  `xiaomi.account`, `powerkeeper`, `guardprovider`, `cloudservice`, `micloud.sdk`, `micloudsync`. Sem a conta Mi eles
  ficam parados. Achar a origem de aviso que "aparece do nada": `logcat -d -b all | grep -i toast` (pkg=android =
  sistema) e o erro que se repete no mesmo minuto.
- Depois do debloat, SEMPRE um reinício de teste com o cabo ligado: ligar `development_settings_enabled 1` antes (garante
  o adb no boot), `adb reboot`, acompanhar `/proc/uptime` e `sys.boot_completed` (uptime que volta = loop), conferir
  `logcat -b crash`, ANR e as configurações; depois esconder o menu de novo e `adb tcpip 5555`. Redmi 9i: 75 s, 0 loop.
- Loop na inicialização depois de a bateria zerar (Redmi 9i, 744 ciclos em `/sys/class/power_supply/battery/cycle_count`):
  bateria gasta, liga com tensão baixa e reinicia. Não deixar zerar; se zerar, 30 min no carregador antes de ligar.
  Conferir o backup (`bmgr enabled`): no Redmi estava desligado e um reset apagou tudo (a pessoa escolhe; aqui só o
  backup do WhatsApp).
- Toque fantasma: medir parado, sem ninguém encostar, `timeout 15 getevent -l /dev/input/eventN | grep -c
  ABS_MT_POSITION_X` (o N do touchscreen em `getevent -p`) COM e SEM o cabo. Redmi 9i: 16 com cabo, 0 sem = ruído do
  carregador/cabo, não a tela.
- Privacidade do Google sem mexer no resto (19/11): ID de anúncio = `am start -a com.google.android.gms.settings.ADS_PRIVACY`
  (zerado = apagado); uso e diagnósticos e "Personalizar usando dados compartilhados" = Configurações > Google > Todos
  os serviços (a atividade não abre pelo adb); Gboard = `am start -n com.google.android.inputmethod.latin/
  com.google.android.apps.inputmethod.latin.preference.SettingsActivity` > Privacidade: desligar SÓ "Compartilhar
  estatísticas de uso" e "Melhorar para todos" (a personalização local fica). Teclado de app de banco (ex.: Next) vem
  dentro do app da Play: fica. Rolar a lista pelo MEIO da tela (do alto abre o seletor de contas, tela protegida).
- Otimização sem remover nada (MIUI 12.5 / Android 11, 19/11 23h40), tudo com desfazer em `diagnostico/`:
  `settings put secure upload_log_pref 0` e `upload_debug_log_pref 0` (programa de experiência e diagnóstico, que
  continuam LIGADOS mesmo com analytics removido); `global com.android.thememanager.preferences.using_theme_show_ad
  false`; `global pref_key_sys_app_auto_update 0`; `device_config put activity_manager use_compaction true` (RAM < 6
  GB); pacotes Xiaomi mantidos por segurança com `cmd appops set P RUN_ANY_IN_BACKGROUND ignore` (+RUN_IN_BACKGROUND)
  e `am set-standby-bucket P rare` (o grupo "restricted" só existe no Android 12+; app de sistema fica "5"=isento, a
  trava de fundo vale); app da Play que não precisa de fundo (Serasa, BlaBlaCar) só `rare`; `sm fstrim` e `pm
  trim-caches 999G`. App Segurança (pela tela): desligar "Verificar após instalação" e "Atualização automática" do
  Avast (o Play Protect já faz), "Receber recomendações", e "Limpar cache quando bloquear" = Nunca (fechar tudo 1 min
  depois de apagar atrasa notificação e força abertura do zero). NÃO dá: congelar apps em cache (kernel 4.19 sem
  cgroup v2 freeze; precisa 5.2+) e `network_recommendations_enabled` (o Google volta para 1). "type=com.xiaomi" no
  `dumpsys account` sem conta = só o autenticador registrado; conta logada aparece como Account{... type=com.xiaomi}.
- Um celular medindo outro pela rede: no outro, `adb tcpip 5555`; no Termux do A12 `adb connect IP:5555`, o outro
  pergunta "Permitir depuração?" (uma vez), `telemetria coletar android`, depois `adb disconnect`.

## Redmi 9i Sport: segunda manutenção completa (09/12/2026) — auditoria, tela acesa, estacionar, botões, backup
- **Auditoria antes de tudo** (só leitura, fora do git em `diagnostico/redmi9i-AAAAMMDD/antes|depois`): pacotes (-s/-3 -i/-d/-u),
  settings dos 3 espaços, getprop, battery, batterystats, power, meminfo, deviceidle, alarm, thermal, diskstats, logcat crash,
  dropbox, cpuinfo, df. Comparar com a manutenção anterior (`comm` com a lista do DESFAZER antigo) para ver o que VOLTOU
  (Maps/YouTube/app Google voltaram pela Play: são da pessoa, ficam; os do Xiaomi voltaram de propósito em 19/11).
- **Tela acesa no carregador e quente:** `settings get global stay_on_while_plugged_in` = 7 ("manter tela ligada" das opções do
  desenvolvedor, para tomada/USB/sem fio) continua valendo com o menu ESCONDIDO; uma notificação acende a tela e ela não apaga
  mais enquanto carrega. Conserto: `settings put global stay_on_while_plugged_in 0` (conferir `dumpsys power | grep mStayOn`).
  Já estava 7 ANTES de 19/11 (global-antes.txt): a primeira manutenção não pegou. Brilho manual no máximo (2047) somava calor:
  brilho automático ligado.
- **Ajustes que voltam sozinhos** (refazer em toda manutenção): `wifi_scan_always_enabled`, `mobile_data_always_on`, propaganda do
  app de temas, `device_config activity_manager use_compaction` (some no reinício/atualização). Desfazer em
  `diagnostico/redmi9i-20261209/DESFAZER-otimizacao-20261209.sh`.
- **Estacionar sem cortar o que importa:** `scripts/estacionar-apps.py --perfil redmi9i [--estado|--aplicar|--desfazer]`.
  O MIUI já leva quase tudo ao grupo "raro" (40, motivo f do powerkeeper), até banco: a notificação deles atrasava. Três
  grupos: protegidos (WhatsApp, Gmail, bancos, gov.br, Authenticator, Teams, Sala do Futuro: isentos do Doze + fundo liberado),
  estacionados (redes, compras, transporte, Office: "rare", notificação continua), sem fundo (editores e apps de propaganda:
  RUN_ANY_IN_BACKGROUND ignore). Perfil novo = outra entrada em PERFIS.
  **CORREÇÃO (09/12, provado em 3 reinícios): no MIUI isso NÃO dura.** O powerkeeper desfaz no boot a isenção do Doze e o
  appops; a configuração dele fecha o shell (HIDDEN_MODE_PROVIDER). O que dura é a escolha na tela do MIUI:
  `python3 scripts/redmi.py bateria-miui [--aplicar]` abre `com.miui.powerkeeper/.ui.HiddenAppsConfigActivity --es
  package_name P --es package_label P` e toca "Nenhuma restrição" (protegidos; o MIUI passa a isentá-los do Doze) ou
  "Restringir atividade em segundo plano" (sem fundo). A tela é uma janela única: aberta para um app, ignora o próximo e
  não atualiza o "marcado" (fechar com Voltar antes de cada app e reabrir para conferir). Precisa do Redmi desbloqueado.
  Não mexe na economia de bateria GERAL (o ícone não fica amarelo).
- **Botões só de volume:** app `apps/volume` (br.kit.volume, sem permissão nenhuma; mesmo código do Botões do A12). **Energia:**
  `apps/energia` (br.kit.energia, versão simples de 09/12 a pedido do Rafael): o botão do painel só ABRE o menu de energia do
  próprio MIUI (Desligar, Reiniciar, Modo avião, Silencioso) e a pessoa toca; funciona com a tela bloqueada. O serviço de
  acessibilidade liga por 0,3 s (WRITE_SECURE_SETTINGS do adb), chama `GLOBAL_ACTION_POWER_DIALOG`, apaga o próprio nome da
  lista e chama `disableSelf()`; não lê a tela nem faz gesto (banco recusa abrir com acessibilidade ligada).
  No MIUI todo `adb install` pede um toque de confirmação na tela do celular (sem ele: INSTALL_FAILED_USER_RESTRICTED); o
  painel do MIUI usa `sysui_qs_tiles` com o "edit" por último: botão novo entra antes dele.
- **Backup que restaura com o celular sem ligar:** `scripts/backup-redmi.py leve|arquivos|particoes|conferir|restaurar`.
  Sem root e com bootloader travado, o caminho é o modo BROM do chip MediaTek com o `mtkclient` (v2.1.4.1, `uv tool install
  git+https://github.com/bkerler/mtkclient@v2.1.4.1`; regra udev uma vez: `parise-linux/scripts/configurar-como-root-mtk.sh
  --aplicar`). Passo físico: celular desligado, segurar Volume + e Volume − e ligar o cabo. `particoes` lê tudo menos userdata
  e super (com `--sistema`, o super também) e grava SHA256.json; as insubstituíveis são nvram/nvdata/nvcfg/protect/persist/
  proinfo (IMEI e rádio). Destino `~/Backups/Redmi9i/<data>` (modo 700). Os arquivos da pessoa (~16 GB) só com disco livre.
- **Serviços do PC só no A12:** com o Redmi no cabo, o `adb-auto` derrubava a rede do A12 e abria a ponte (20140) e o
  SSH/servidor (8022/20129) NO REDMI, e o `tela-gesto` mandou o vigia do A12 para ele (12 quedas `ClassNotFoundException: Tela`).
  Agora o cabo só conta se `ro.product.model` = SM-A125M e o `tela-apagada.py` escolhe o serial do A12. Celular de outra pessoa
  no cabo: conferir `adb -s SERIAL reverse --list` e `forward --list` e limpar.
- **Por que o Energia não toca "Reiniciar" sozinho (09/12, versão descartada):** os botões do menu do MIUI são nós
  virtuais (`clickable=false`), exigem gesto em 2 passos ("Reiniciar" -> "Toque para reiniciar"), a varredura achava o botão
  do próprio cartão, e confirmar a 0,4 s derrubou o system_server uma vez (NPE em `com.mediatek.res.AsyncDrawableCache`
  carregando `shutdown_progress`; reinício só da interface, o uptime não zera). Abrir o menu e deixar a pessoa tocar é mais
  leve e seguro. Reinício de verdade se prova com `cat /proc/uptime`.
- **Limpeza antes de desligar o modo de desenvolvedor (09/12):** o desligar pelo adb NÃO roda o "restaurar padrões" da tela
  do Android: deixar antes as animações em 0,5 (em 0 algumas rodinhas param e a pessoa não teria como mudar), apagar
  `/sdcard/u.xml`/`ui.xml` (varreduras de tela) e `/data/local/tmp/*`, conferir `adb reverse --list`. A chave do PC
  autorizada no adb fica até alguém tocar "Revogar autorizações" (precisa de root para apagar pelo shell).
- **Porta única para as IAs (regra de ouro, 09/12):** `python3 scripts/redmi.py status|reaplicar [--aplicar]|estacionar
  [--estado|--aplicar|--desfazer]|botoes [--desfazer]|backup-leve|modo-dev-desligar --sim`. Acha o Redmi pelo modelo (cabo antes
  do Wi-Fi; o A12 nunca). O Hermes roda os reversíveis por `projetos.py rodar android-casa redmi-*`. Botões: no MIUI 12.5 ficam
  no Centro de controle expandido (puxar a barrinha e rolar); ícones sempre vetoriais (⏻ em texto vira quadrado).
- Medidas 09/12: reinício em 50 s (75 s em 19/11), 0 falhas; tela apaga sozinha no carregador; 278 -> 275 pacotes; bateria com
  755 ciclos (trocar a bateria evita o loop de inicialização com carga baixa); /data 93% cheio (risco para o sistema: liberar espaço).

## Motor nativo a12m (Rust, só lê) — 20/11/2026
- O que é: sensor do A12 que roda como shell (`/data/local/tmp/a12m/a12m`). Não muda ajuste nenhum.
- Usar pelo PC: `adb -s SERIAL shell /data/local/tmp/a12m/a12m status` (ou `status --json --rotulo X` para comparar com
  o medir.py), `... episodios 20`, `... custo`. Pelo Termux, com o adb loopback do `cel`: `sh_ "/data/local/tmp/a12m/a12m status"`.
- Episódio = "o celular sofreu": início com quem usava CPU/RAM e fim com picos e duração. Muitos episódios na hora da
  aula = olhar o culpado; nenhum = o aparelho aguentou.
- Atualizar: `pwsh -File scripts\rotina-a12.ps1 -SemMedir` (confere SHA-256, manda o binário novo, religa o vigia).
- **No Termux, sem o PC (24/11): `a12-daemon`** (= `cel motor`).
  - Ligue a Depuração por Wi-Fi e rode `a12-daemon` (ou `a12-daemon PORTA`, que faz o `adb connect 127.0.0.1:PORTA` antes).
  - Ele liga o vigia, se não estiver rodando, e mostra o custo e a foto: memória, pressão, temperatura de AP e bateria, túneis da VPN.
  - Outras ações: `a12-daemon status`, `a12-daemon episodios 20`, `a12-daemon parar`.
- **Vigia 0.3 (24/11), a cada 15 s.** Além da pressão, grava:
  - `calor_inicio`/`calor_fim`: bateria ≥ 42 °C ou AP ≥ 48 °C; fecha abaixo de 40 °C e 45 °C;
  - `memoria_baixa_inicio`/`_fim`: abaixo de 500 MB disponíveis; fecha a partir de 650 MB;
  - `tuneis`: a VPN caiu ou voltou (`tun0`).
  - A temperatura vem do `dumpsys thermalservice`, porque o kernel é fechado ao shell.
- Não fazer: rodar o binário a partir do Termux direto (o Termux não lê /proc/stat nem os outros apps); pôr o vigia
  para "agir" (matar app, mudar bucket): o projeto mediu que piora (DECISOES 20/11).


## Botões no painel rápido: Captura, Volume + e Volume − (pedido do Rafael, 25/11/2026) [testado no A12]
- O quê: app próprio "Botões" (`apps/botoes`, 16 KB, pacote `br.kit.botoes`, sem internet) com 3 botões no painel
  rápido (o mesmo onde liga o Wi-Fi), para poupar os botões físicos. Volume = volume de MÍDIA (vídeos e áudios), com a
  barra na tela; Captura fecha o painel e tira o print (vai para DCIM/Screenshots).
- Como: `python apps/botoes/construir.py --instalar` (compila sem Gradle, instala, liga o serviço de captura
  ACRESCENTANDO à lista de acessibilidade e põe os 3 botões com `cmd statusbar add-tile`). Desfazer:
  `python apps/botoes/construir.py --desfazer`.
- Serviço de acessibilidade "Botões: captura de tela": só para a ação global de captura; não lê janelas e só recebe
  eventos do próprio app. Lista de 25/11: KDE Connect + Botões.
- Lições: (1) gravado logo depois do `install`, o Android tirava o serviço da lista: o script espera 3 s e confere;
  (2) `cmd statusbar click-tile` com o painel FECHADO só enfileira o toque (o botão só liga com o painel aberto):
  para testar pelo cabo, `cmd statusbar expand-settings` antes; (3) no silencioso o "volume sugerido" é a campainha
  e não mexe: por isso os botões usam o de mídia; (4) o javac 21 só aceita o android.jar como bootclasspath com
  `-source 8` e sem lambda (usar classe anônima).

## Dois caminhos de adb para o mesmo A12 (26/11/2026)
Com a DMZ (10.0.10.50:5555) e o Tailscale (100.x:5555) ligados, `adb devices` lista o A12 duas vezes e todo script
sem `-s` falha ("ligue o cabo" no tela-apagada.py). Use `ANDROID_SERIAL=10.0.10.50:5555 python scripts\tela-apagada.py
apagar` (o adb respeita a variável) ou `adb -s 10.0.10.50:5555 ...`.

## Teclas de volume, brilho mínimo com imagem e lanterna (app Botões 2.5, 29/11/2026) [testado no A12]
- **Como ativar:** já vem com o app `br.kit.botoes` (`python "C:\Android Embeeded\apps\botoes\construir.py" --instalar`); o
  serviço de acessibilidade "Botões: painel e teclas de volume" precisa estar ligado (o instalador liga).
- **Como usar:** volume para baixo 1 toque = brilho mínimo COM imagem (brilho 1 + "Reduzir brilho extra" 100% + tela sem
  apagar); outro toque, dois toques na tela ou o botão "Brilho mínimo" do painel devolvem tudo. Volume para cima 1 toque =
  lanterna acesa, 2 = piscando, 3 = apagada. Segurar = volume normal. Vibra 1x/2x para confirmar sem olhar.
- **Com a câmera:** Open Camera aberto = volume para cima começa/para o vídeo; para baixo segue no brilho mínimo sem parar a
  gravação. Lanterna enquanto filma: flash "Lanterna" no próprio Open Camera (com a câmera aberta, só o app dela manda na luz).
  Tecla lateral 2x = Open Camera (Ajustes > Recursos avançados > Tecla Lateral > Abrir aplicativo). 1 toque no botão lateral
  continua bloqueando: sem root não se muda.
- **Brilho voltando ao meio:** era o EnforceDoze (troca o brilho automático em 0,1 s; o Android grava 155). A guarda do app
  desfaz só esse salto. Prova: `adb shell dumpsys settings` > History (screen_brightness) junto de screen_brightness_mode.
- **Telemetria:** `/sdcard/Android/media/br.kit.botoes/botoes.jsonl` (brilho_minimo, lanterna, brilho_desfeito; só números).
- **Teste pelo PC:** tecla física não se simula pelo adb; testar pelo botão do painel (`cmd statusbar click-tile
  br.kit.botoes/.TileBrilhoMinimo` com o painel aberto na página dele) e `adb exec-out screencap -p` (sai com imagem).
- Gesto antigo de 3 toques (camada preta): desligado com `python scripts\tela-apagada.py gesto-no-app` (o Wi-Fi turbo segue).

## Modo jogo (02/12/2026) [provado no A12 e no PC]
- **Como ativar:** no Univo ("modo jogo", "vou jogar", "vou gravar jogando") ou `cel jogo ligar`; voltar: "terminei de jogar" /
  `cel jogo desligar`; ver: `cel jogo status`. Só o PC: `cel pc pc-jogo-ligar` ou `python3 ~/Projetos/univo-unificado/bin/servidor.py jogo ligar`.
- **O que faz:** celular: marca `~/.cache/modo-jogo`; o módulo root `univo-sistema` para o vigia a12m, não grava telemetria e
  desliga o servidor do celular (em até 1 min). PC: timers de telemetria, antivírus e backups pausados; aval do servidor `ativo=0`.
  Sem pedir: ARENA, RetroArch, Moonlight, Open Camera, PPSSPP ou DuckStation na frente pausam só a telemetria.
- **Prova:** `pidof a12m` vazio; `su -c sh /data/adb/modules/univo-sistema/service.sh --estado`; `systemctl --user is-active telemetria-bancada.timer`.

## Tela inicial (Lawnchair) e ícones pixel (02/12/2026)
- Ordem alfabética e apps faltando: `python3 scripts/root/lawnchair-alfabetico.py --incluir-faltando --so-incluir --aplicar`
  (depois de `python3 scripts/icones-univo.py exportar`; sem `--aplicar` = simulação; `--exceto pacote1,pacote2` deixa
  fora). Desde 06/12 é o caminho certo: insere os que faltam e a ordem fica com o módulo a12-alfabetico, que desvia do
  Painel Univo e da barra de baixo (o `--aplicar` sem `--so-incluir` é da grade antiga e não conhece os widgets). Precisa
  de root (liberar-root-60min). O banco agora é `launcher_5_4_6.db` (o script acha sozinho). Univo-Core = atalho fixado.
- **Regra do Rafael (06/12/2026):** na tela inicial só entra app que FUNCIONA com root. O Microsoft Authenticator não
  abre com root, então foi desinstalado do A12; o MFA do .gov fica num aparelho sem root (ver "E-mail de professor (.gov)").
  Testados com root em 06/12 e incluídos: Maps, OneDrive (logado), Teams, SOU.SP (chega ao "Entrar com o gov.br"), MJ PDF,
  aRDP Free, Miracast Shortcut, Relógio (Fossify), VLC.
- **Botão Ordem-A-Z (04/12/2026):** módulo Magisk `a12-alfabetico` (`scripts/root/modulo-alfabetico`: `Ordenar.java` → `ordenar.dex`,
  roda com `app_process` e o SQLite do Android, mesma regra do script do PC). Gatilho: atalho `~/.shortcuts/tasks/Ordem-A-Z` do
  Termux:Widget só cria `~/.cache/ordenar-az` vazio; o `service.sh` do módulo (root) vê o arquivo em até 3 s e ordena. Também
  pelo botão **Ação** do módulo no Magisk. Log `/data/adb/a12-alfabetico.log`, cópia de antes `/data/adb/a12-alfabetico-antes.db`.
- **Painel Univo (widget, 05/12/2026):** app Botões 2.9 (`apps/botoes`: `PainelWidget`, `PainelServico`, `Painel`, `Leitura`).
  7 páginas numa faixa 4x1: AGORA (dia, data, bateria, °C, RAM, CPU), CPU (barra por núcleo), MEMÓRIA (RAM, troca, interno,
  cartão), BATERIA (mA, V, mAh, saúde), REDE (Wi-Fi dBm/Mbps, cabo/DMZ, VPN), ARENA (consoles, arquivos de jogos, controles),
  APARELHO. Arrastar para cima/baixo ou tocar = próxima página; atualiza a cada 5 s só com a tela acesa (laço no `Servico`).
  Pôr na tela: segurar a tela vazia > Widgets > Botões > Painel Univo > arrastar para a linha de cima (o Resumo do Lawnchair
  foi desligado em Resumo > Mostrar na tela inicial; religar lá desfaz). Cada widget novo começa numa página diferente.
  O uso por núcleo, o calor do processador, a troca e os jogos vêm do coletor do shell (`painel/coletor.sh`, só lê, dorme
  com a tela apagada): `cel painel ligar|parar|status` (sobe no boot). Sem coletor, a barra do núcleo mostra a frequência.
  `Ordenar.java` (05/12) pula as células de widget; `ordenar.dex` novo no módulo desde 05/12 16:55.
- **App Univo: OUVIR a resposta (05/12/2026):** botão OUVIR/PARAR em cada resposta do Univo. Usa o TextToSpeech do Android
  (Google TTS, voz pt-BR offline, sem conta nem internet nova): ponte `UnivoApp.falar/calar` no `Univo.java`, `<queries>`
  com `TTS_SERVICE` no manifesto (sem isso o Android 11+ esconde o motor). 1ª fala leva ~4 s (carrega a voz). Código e
  link viram "bloco de código"/"link". Compilar: `pwsh scripts/celular-kit/univo-chat/app/compilar.ps1` e
  `adb install -r diagnostico/univo.apk`; a página (`index.html`) vai por scp para `~/kit/univo-chat/`.
- **Chat Univo: travas (05/12/2026):** nome depois de aluno/aluna vira [ALUNO] antes da IA; código de habilidade não dado
  vira [CONFERIR]; preço sem pesquisa = [Palpite]; 429 dentro do fluxo ou resposta vazia = tenta o próximo combo/reserva.
  Avaliar: `python3 ~/kit/univo-chat/avaliar.py` no Termux.
- **App Univo: gerar imagem (05/12/2026):** escreva "desenhe ...", "imagem: ..." ou "gere/crie/faça uma imagem de ...".
  Vai ao Pollinations (gratuito, sem conta; `enhance=true` reescreve e traduz o pedido). Limite grátis medido: 1 imagem a
  cada 45 s por IP (PC e celular dividem o IP); vem com a marca "@pollinations.ai". O pedido sai do celular (nome de aluno
  já mascarado). A imagem fica na conversa (`~/univo-chat/arquivos/`).
- **App Univo: fotos viram vídeo (05/12/2026):** anexe fotos e escreva "faça um vídeo" (ou "monte um slideshow de 5
  segundos cada"): MP4 1280x720 com transição, montado NO celular pelo ffmpeg do Termux (nada sai do aparelho; 3 fotos em
  ~5 s). Até 40 fotos, 1 a 15 s cada (padrão 3).
- **App Univo: SALVAR (05/12/2026):** imagem e vídeo do chat têm o botão SALVAR, que grava na Galeria (Pictures/Univo ou
  Movies/Univo) pelo MediaStore, sem permissão de armazenamento.
- **App Univo: modo agente "faz:" (05/12/2026):** "faz: liga a lanterna", "faz: modo jogo", "faz: a VPN está ligada?"
  roda o `cel faz` (só a tabela fixa de ações; o texto vai como 1 argumento, sem shell, e nunca vira comando). Sem o
  prefixo "faz:" o chat só conversa. Ação desconhecida = mostra a lista (`cel faz --lista`). Medido: ~1 s.
  Fixar o botão: segurar a tela inicial > Widgets > Termux:Widget > Termux shortcut > Ordem-A-Z. Não inclui app novo (isso
  segue pelo `lawnchair-alfabetico.py --incluir-faltando` do PC).
- **Relógio com ponteiros (04/12/2026):** `icones_desenho.relogio_dinamico` gera ícone ADAPTATIVO + layer-list (mostrador,
  horas `rotate` 0→5000, minutos 0→60000) e `<dynamic-clock hourLayerIndex=1 minuteLayerIndex=2>` no appfilter; o Lawnchair 15
  só anima assim. Provado no A12 às 22:47. Depois de instalar o pacote: `am force-stop app.lawnchair` e apagar `app_icons.db`.
- **Telas iniciais livres instaladas para teste (04/12):** Supernova (`com.supernova.launcher`, GPL, sem internet, gaveta em
  páginas horizontais) e Launch-R (`com.resurrect.launch_r`, GPL, inspirado na One UI). Padrão segue o Lawnchair
  (`cmd package set-home-activity app.lawnchair/.LawnchairLauncher`).
- **Univo-Core não abria:** o Termux precisa de `SYSTEM_ALERT_WINDOW` (Android 10+) para o atalho de widget abrir a sessão:
  `appops set com.termux SYSTEM_ALERT_WINDOW allow` (04/12).
- Ícones: `icones-univo.py exportar && gerar && pacote` e `adb install -r diagnostico/icones-Univo/icones-Univo.apk`; PC: `python3 scripts/icones-linux.py --aplicar`.

## Servidor PC + celular e economia de dados (02/12/2026)
- Servidor: timer `univo-servidor.timer` no PC grava o aval; o módulo do celular liga/desliga `cel servidor`. Falta a chave do
  OmniRoute do celular (`omniroute-celular.ps1 -Ativar`, mão do Rafael). Receita completa: `~/Projetos/univo-unificado/docs/SERVIDOR.md`.
- Economia de dados: `python3 scripts/root/economia-dados.py --aplicar` (rode depois de reinstalar qualquer app da lista).

## Interface pixel por código, cores e botões (02/12/2026, precisa do root)
- **Painel, barra, fonte e cores:** `python3 scripts/root/painel-pixel.py gerar` (redesenha, ~4 min) ou `montar` (só cores, fonte e tamanhos),
  depois `instalar` e REINICIAR (PIN do Rafael). Módulo `a12-painel`: 4 sobreposições (`painel`, `inicio`, `ajustes`, `cores`) que o service.sh
  liga 60 s após o boot e desliga se o SystemUI cair (`/data/adb/a12-painel.log`). Desfazer: `desligar` ou `remover`.
- **Fonte 5x7:** `fonte_univo.py` (uv + fonttools + skia-pathops) em `diagnostico/painel-pixel/univo.ttf`; o módulo a12-retro a põe em
  `SEC-*-Kor` e relógios. 26 px = 2 pixels por ponto.
- **Nomes sob os ícones:** `python3 scripts/root/lawnchair-ajustes.py home_icon_size_factor=0.7 home_icon_label_size_factor=0.8`
  (deitado o Lawnchair esconde o nome se a linha for baixa); `--restaurar` desfaz.
- **Botões do painel e teclas de volume:** `python3 scripts/root/botoes-e-ajustes.py --aplicar` (4 grupos: dia a dia, PC, ferramentas,
  desenvolvedor; confere que `development_settings_enabled` = 0); `--desfazer`.

## Painel do OmniRoute e PC como tela do celular (02/12/2026)
- **OmniRoute:** no PC, atalho "PC - OmniRoute (IAs)" (copia a senha para o Ctrl+V); no celular, `cel omniroute`.
- **Ver o PC:** aFreeRDP em 100.64.0.1:3389 (espelha; `parise-linux/scripts/rdp-linux.sh --aplicar`). **Tela extra com som:** atalho
  "Celular - Tela extra" / `parise-linux/scripts/tela-extra.sh ligar --som`, aFreeRDP na porta 3390. Antes o Rafael cria o usuário do
  RDP em `kcmshell6 kcm_krdpserver`. [AINDA NÃO PROVADO no A12]

## Bateria descendo rápido parado (03/12/2026)
- Primeiro: `python scripts/saude.py`. Desde 03/12 ele acusa wake lock parcial preso há 1 h ou mais (quem pediu vem do WorkSource)
  e processo do Termux gastando CPU sem parar.
- Wake lock 'AudioMix' com WorkSource do Termux = pulseaudio ligado. Para desligar: `python3 ~/Projetos/parise-linux/scripts/som.py celular desligar`.
  Desde 03/12 ele carrega `module-suspend-on-idle` e solta o wake lock ~5 s depois do último som.
- Tela acesa com brilho 1 = modo brilho mínimo do app Botões, ligado pelo volume para baixo. Ele prende a tela por 24 h de propósito
  e desliga com outro toque no volume ou puxando a barra de brilho.
- CPU por processo de verdade: compare `/proc/PID/stat` (campos 14 e 15) em 30 s. O `top -n1` engana na primeira amostra.

## Matriz de vias PC <-> celular (03/12/2026)
- No Termux: `cel vias`. Diz por qual rede o celular está (Wi-Fi, dados móveis, hotspot, cabo, ancoragem USB) e testa cada serviço do PC
  (ponte 20130, IAs 20128, RDP 3389/3390, Moonlight 47989, KDE Connect 1716, ARENA 55440) pela Tailscale, pelo cabo/DMZ (10.0.20.100)
  e pelo USB (127.0.0.1 com adb reverse). Só abre e fecha a conexão, nada muda. Cada rodada grava uma linha em `~/.cache/cel-vias.log`.
- Medido em 03/12 no Wi-Fi: pela Tailscale abre tudo; a 3390 só abre com `tela-extra.sh ligar`; o cabo/DMZ continua fechado (regra do FortiGate).
- O USB em 127.0.0.1 não conta para 20128, 55440 e 1716, porque o próprio celular escuta nessas portas.

## Controles de jogo: coleta e perfis (03/12/2026)
- Coleta (PC): `controle-coleta listar` e `controle-coleta coletar N`, uma sessão guiada de 30 s (parado, movimento, botões).
  Grava em `~/.local/share/univo-telemetria/controles/` e no tópico `tel-controles.md` dos Univo.
- Controle por Bluetooth: pareie no A12 (o PC não tem Bluetooth). O coletor lê o celular pelo adb.
- Perfis no PC: `controle-perfil mouse` (analógico direito = mouse, LB/RB = cliques), `controle-perfil padrao` (estilo PS2
  em teclado) e `controle-perfil desligar`. Também ficam no menu "Controle - ...". As teclas ficam em `~/.config/controle-perfil/perfis.json`.

## Play Integrity: app de banco/governo diz "dispositivo não seguro" (03/12/2026, precisa do root)
- `python scripts/root/ocultar-root-integridade.py estado` mostra Zygisk, DenyList, PIF e se há impressão digital.
- `... aplicar` (reversível): completa a DenyList dos alvos instalados, gera a impressão digital pelo autopif4.sh do módulo
  (Pixel Beta; precisa de internet) e reinicia o GMS. `--impressao-nova` troca por uma nova (a Canary expira ~a cada 6 semanas).
- NUNCA põe gms/vending na DenyList nem dá pm clear. `... limpar PKG --sim` é o único que apaga dados (login), e só nos pacotes dados.
- `--desfazer` volta tudo. Depois de aplicar, reiniciar o A12 ajuda a Play Store a revalidar o selo "Dispositivo certificado".
- Integridade FORTE (Santander teimoso): precisa de TrickyStore + keybox válida; não feito (keybox é item cinza, decisão do Rafael).

## App da DenyList (banco/gov) travando na abertura por overlay do painel (03/12/2026)
- Sintoma: Santander (e Mercado Livre) não passavam da abertura; no logcat, "Failed to open APK /product/overlay/UnivoCores/UnivoCores.apk: I/O error" em loop.
- Causa: o overlay `br.embeeded.cores` mira o `android` (sistema todo), então TODO app tenta carregá-lo; os apps da DenyList do Magisk
  não enxergam os arquivos do módulo (é o que a DenyList faz), e o erro de leitura em cada tela trava o app.
- Correção: NÃO ligar o `br.embeeded.cores` (fica desligado no `modulo-painel/service.sh`). Os overlays que miram SystemUI, Configurações
  e Lawnchair seguem (esses pacotes não estão na DenyList). `cmd overlay disable --user 0 br.embeeded.cores` já vale (persiste no reboot).
- Lição: overlay com alvo `android` entregue por módulo Magisk quebra todo app da DenyList. Temas globais de cor e root-com-DenyList não combinam.

## Gerente do cartão (a12-sd, 03/12/2026)
- O que é: módulo Magisk que leva ao cartão a dashcam caída na interna (1 dia), fotos/capturas (7), filmes/música (1) e TODO download
  com 1 dia, menos documento (pdf, doc, planilha, txt, csv, json, chaves: ficam na interna, que é criptografada) (08/12),
  conferindo md5 com o cache descartado; apps e dados de app ficam SEMPRE na interna. Roda de hora em hora carregando, frio, com o
  Open Camera fechado; com a tela acesa e em uso faz um ciclo LEVE (até 512 MB, disco e CPU em prioridade mínima; 08/12);
  interna ≥ 85% = emergência (até fora da tomada, bateria ≥ 30%); cartão ≥ 95% = para e o resto fica na interna.
  Apps e dados de app NUNCA vão ao cartão (cartão adotado corrompeu arquivos e apps perderam dados em 27-28/10).
- Ver: `sh /data/adb/modules/a12-sd/sd-gerente.sh estado` (root) ou, no PC, `python3 scripts/root/sd-gerente.py estado`.
- Ligar de verdade: só pelo PC (`sd-gerente.py ligar`), que confere cada arquivo contra o backup do PC (copia-a12.py).
- O Univo NÃO liga, NÃO desliga e NÃO desfaz (root é do Claude local): se o Rafael pedir, mande para a caixa de recados.
- Desfazer: `sd-gerente.py desfazer [--desde AAAA-MM-DD]`; regras próprias em `/data/adb/a12-sd/regras.conf` (pasta|pasta_no_cartao|dias).

## Tocador único: VLC (03/12/2026)
- Música e vídeo no VLC (org.videolan.vlc). Just Player e Fossify Music saem pelo lote FOSS-player (volta: `--restaurar`).
- Biblioteca do VLC: Configurações > Pastas da biblioteca: marcar Music/Movies da interna E do cartão (o gerente leva para lá).

## Hotspot para professores pela VPN (03/12/2026, precisa do root)
- Decisão do Rafael: professores SIM, alunos NÃO; ele assume o risco (DECISOES 03/12 ~20:40). A senha do hotspot só vai a
  professores (opcional: Hotspot móvel > Configurar > "Somente dispositivos permitidos").
- Como funciona: o app VPN Hotspot (be.mygod.vpnhotspot 3.0.8, código aberto, do GitHub, com root do Magisk) vigia o
  `swlan0`; ao ligar o hotspot, quem conecta sai pelo túnel da Tailscale. Com `saida ligar` (no Termux), sai pelo PC de casa:
  sem filtro da rede da escola e sem a operadora ver que é hotspot. Com a saída desligada, sai pela rede normal do celular.
- Velocidade = o upload da internet de casa (o PC). Lento com a saída ligada: `saida desligar` (sai direto, com o filtro de lá).
- Telemetria: a versão do GitHub traz Firebase; o módulo `a12-firewall` corta a internet PRÓPRIA do app (a cadeia a12emb;
  o que ele encaminha continua). Lista: `/data/adb/a12-firewall/apps.txt`; ver: `sh /data/adb/modules/a12-firewall/firewall.sh estado`.
- Opção de desenvolvedor: `tether_offload_disabled=1` (03/12; o A12 não tem offload de hardware, mas o eBPF do Android 12
  poderia encaminhar sem passar pela VPN). Desfazer: `settings delete global tether_offload_disabled`.
- Prova de verdade: num aparelho de professor no hotspot, com `saida ligar`, abrir um site de "qual é meu IP": tem de
  mostrar a operadora de casa, não a do celular nem a da escola.
- Conferir com o hotspot ligado (root, só o Claude local): `ip rule | grep swlan0` e `iptables -t nat -S | grep -i vpnhotspot`.
- O Univo NÃO mexe nisso (root é do Claude local); pedido do Rafael vai para a caixa de recados.
- Desfazer: desinstalar o VPN Hotspot; Magisk > Módulos > a12-firewall > remover e reiniciar.

## Termux: fonte pixel e teclas com maiúsculas e minúsculas (03/12/2026)
- Pedido do Rafael: texto que distinga maiúscula de minúscula e a mesma fonte pixel do resto do celular.
- `~/.termux/font.ttf` = PxPlus IBM VGA 8x16 (a mesma do módulo a12-retro; CC BY-SA 4.0, VileR/int10h.org).
- `~/.termux/termux.properties`: `extra-keys` com `display` (Esc, Home, End, PgUp, PgDn, Ctrl, Alt) e `extra-keys-text-all-caps = false`
  (sem isso o Termux força CAIXA ALTA nos botões).
- Aplicar: `termux-reload-settings` COM A TELA DO TERMUX ABERTA (em segundo plano ele ignora).
- Desfazer: copiar de volta `~/.termux/antes-20261203/termux.properties`, apagar `~/.termux/font.ttf` e recarregar.

## Depuração ADB automática e máximo de brilho/som (08/12/2026)
- `adb-auto` (serviço do usuário no PC, `parise-linux/systemd/adb-auto.service` -> `scripts/adb-auto.py`): a cada 30 s
  `adb-remoto.py garantir --manter-viva` (cabo > DMZ > rede local > gateway > Tailscale; só o A12 de verdade; conexão viva
  NUNCA é trocada; o cabo sempre manda). Provado: derrubada às 18:40:13, de volta às 18:40:41. Pausar: `touch
  ~/.cache/adb-auto.pausa`. Registro: `~/.local/state/adb-auto.log`. O `adb forward` da 8022 cai junto quando o adb
  reconecta: refazer antes do ssh do Termux.
- Módulo `a12-maximo` (`scripts/root/modulo-maximo`): barra de brilho no máximo (255) = painel 306 ("modo sol", potência
  254 contra 211); bateria >= 44 °C corta, volta abaixo de 42 °C. Alto-falante: amplificador SMA1303, "Speaker Volume"
  118 (-1 dB) -> 130 (+5 dB) com o "Comp/Limiter" ligado ANTES; teto do módulo 150 (+15 dB). Ajuste/desliga:
  `/data/adb/a12-maximo/brilho` e `/som` (número ou off). O amixer vem do Termux (`alsa-utils`). Volume seguro do Android
  já estava desligado; o ganho digital da MediaTek termina em 0 dB (subir só distorce) e o analógico não é usado
  (SPK_PATH_NO_ANA).
- 08/12 ~19:00: som em 150 (+15 dB, pedido do Rafael). Tela de bloqueio na horizontal: o One UI IGNORA
  `lockscreen.rot_override` (testado e desfeito). A trava de toque sai da frente quando a cortina abre na tela de bloqueio.

## Todo app na tela principal e com ícone próprio (regra do Rafael, 08/12/2026)
## Todo app na tela principal e com ícone próprio (regra do Rafael, 08/12/2026)
- Regra: NENHUM app oculto; todo app da gaveta fica nas páginas da tela principal (Lawnchair) com ícone do pacote Univo.
- Conferir: lista da gaveta (`cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER`)
  contra o banco do Lawnchair (`launcher_*.db`, tabela favorites; root, copiar com o -wal). 08/12: 88 de 88.
- O Ordem-A-Z (módulo a12-alfabetico) só REORDENA e tira o desinstalado: app novo NÃO entra sozinho. Para pôr: inserir a
  linha em favorites numa célula livre de tela SEM widget (widget cobre células: o Lawnchair apaga um dos dois), com o
  Lawnchair parado no instante de devolver o banco, e depois o Ordem-A-Z.
- 08/12 conserto do ordenar.sh: o Android reabre a tela inicial logo após o force-stop; o Lawnchair aberto regravava a
  posição antiga de item novo ("Item position overlap" no logcat e o item sumia). Agora force-stop antes E depois de
  gravar. Prova: reiniciar o Lawnchair e recontar (87/87).
- Ícone de app novo: desenho em `scripts/icones_desenho.py` (ICONES) -> `icones-univo.py exportar`, `gerar`, `pacote` ->
  `adb install -r diagnostico/icones-Univo/icones-Univo.apk` -> apagar `app_icons.db*` do Lawnchair (root) e reabrir.
  08/12: OpenDocument Reader, Collabora, KeePassDX, Bitwarden, Shelter, Chip SIM e GPSTest desenhados (88 em vetor).

## Ícones do pacote em vetor (03/12/2026)
- `scripts/icones_desenho.py` desenha cada ícone por código; `vetor()` gera o VectorDrawable (nítido no tamanho do launcher;
  o PNG de 192 px borrava). `python3 scripts/icones-univo.py exportar && ... gerar && ... pacote` e `adb install -r`.
- O Lawnchair guarda ícones em cache: depois de instalar, tirar `/data/data/app.lawnchair/databases/app_icons.db` (root) e reabrir o launcher.
- App novo sem desenho aparece em "Sem desenho por codigo" no `gerar`: desenhar em `ICONES` (teste: `test_icones_desenho.py`).

## Teclado: HeliBoard + teclado físico ABNT2 sem o da Samsung (03/12/2026, root)
- Teclado de tela: HeliBoard (`helium314.keyboard`, F-Droid). O Samsung Keyboard está DESATIVADO (lote FOSS-teclado; telemetria).
- Teclado físico (Dell no hub, PC pelo scrcpy): o módulo Magisk `a12-teclado` põe o layout Brasileiro do próprio Android no
  `/system/usr/keychars/Generic.kcm` (`python3 scripts/root/teclado-abnt2.py gerar|testar|instalar|desfazer`, só o Claude local).
- ç saindo ; depois de reiniciar: conferir `ls /data/adb/modules/a12-teclado` (root) e reconectar o teclado.
- Voltar ao Samsung: `lote-pacotes.py FOSS-teclado --restaurar` e escolher o teclado em Configurações > Gerenciamento geral.

## Fonte do celular inteira por código (03/12/2026)
- Sistema: Univo 5x7 (`scripts/root/fonte_univo.py`), em todas as fontes latinas, números da Samsung inclusive (módulo a12-retro,
  `post-fs-data.sh`); largura fixa (DroidSansMono, CutiveMono e o Termux): Univo 5x7 Mono (`fonte_univo.py saida.ttf --mono`).
- Muda no próximo boot. Texto pequeno demais: Configurações > Tela > Tamanho e estilo da fonte (a fonte é a mesma; muda o tamanho).
- Desfazer: `FONTE=0` em `/data/adb/a12-retro/retro.conf` e reiniciar, ou voltar a `retro-vga.ttf` (fica ao lado da `retro.ttf`).

## Sem acessibilidade nem biometria da Samsung (lote S-UI, 03/12/2026)
- Desativados: `com.samsung.accessibility` (visibilidade, audição, menu assistente, interruptor) e `com.samsung.android.biometrics.app.setting`
  (rosto e digital; nada estava cadastrado). Desbloqueio e Magisk: só o PIN. Desfazer: `lote-pacotes.py S-UI --restaurar`.
- Configurações > Acessibilidade agora FECHA o app Configurações (ele chama a tela da Samsung, que saiu). Sem dano.
- Ligar/desligar um serviço de acessibilidade (ex.: KDE Connect) passa a ser pelo adb (só o Claude local):
  `settings put secure enabled_accessibility_services org.kde.kdeconnect_tp/org.kde.kdeconnect.KdeConnectAccessibilityService:br.kit.botoes/br.kit.botoes.Servico`
  e `settings put secure accessibility_enabled 1`. Os dois em uso (KDE Connect e Botões) continuam ligados.

## App do Univo: chat com foto, vídeo, áudio e arquivos (03/12/2026)
- O que é: app `br.embeeded.univo` (ícone = balão azul com U, desenhado por código) que mostra o servidor `univo-chat` do Termux
  (127.0.0.1:20150, SÓ o celular alcança; a 20140 é da prova da ponte). Histórico em `~/univo-chat/conversas.db`, anexos em
  `~/univo-chat/arquivos/` (nada sai do celular além do pedido ao provedor).
- Cérebro: OmniRoute do PC pela Tailscale (combo `codigo`; com foto ou áudio, `gemini/gemini-3.8-flash`). PC fora: reserva do celular
  (mesmos 3 provedores e combos), que o servidor começa a ligar assim que o app abre e desliga depois de 10 min sem uso.
- Personalidade: as seções "Quem você é", "A persona do Univo", "Professor e dúvidas" e "Privacidade" do `~/.qwen/QWEN.md`
  (mudou lá, muda no app). Anexos: imagem e áudio vão ao modelo; código e texto entram inteiros até 60 KB; vídeo e PDF ficam
  guardados (fase 2).
- Comandos: `univo-chat ligar|parar|estado` (o app liga sozinho pelo RUN_COMMAND do Termux; permissão dada por `pm grant`).
- Montar o app: `pwsh scripts/celular-kit/univo-chat/app/compilar.ps1` (APK em `diagnostico/univo.apk`); servidor:
  `scripts/celular-kit/univo-chat/servidor.py` + `index.html` (+ `univo.ttf` de `fonte_univo.py`) em `~/kit/univo-chat/`. 12 testes em `test_univo_chat.py`.
- **Anexos como o Claude chat (05/12/2026):** botão de clipe pixel abre o menu Foto/imagem, Vídeo, Documento (PDF, Word, Excel,
  PowerPoint, LibreOffice, txt, csv, md), Áudio, Código/qualquer arquivo, Tirar foto agora, Gravar vídeo agora (câmera grava na galeria
  pelo MediaStore). O app aparece em **Compartilhar → Univo** de qualquer app (arquivos e texto/links; até 25 MB por envio).
  O que vai ao modelo: imagem e áudio inteiros; VÍDEO = 8 quadros espalhados + até 10 min de áudio (ffmpeg); PDF = texto
  (`pdftotext`, pacote `poppler` do Termux) ou, se escaneado, as 4 primeiras páginas como imagem; docx/xlsx/pptx/odt/ods/odp =
  texto lido do XML. Provado no A12: vídeo de teste descrito pelo Univo (barras, contador e o tom).
- Segurança: toda chamada exige o cabeçalho `X-Univo: 1` e Host 127.0.0.1 (site aberto no navegador não usa o servidor).
- **Rápido como o Gemini (05/12/2026):** a resposta aparece enquanto o Univo escreve (`POST /api/enviar-fluxo`, uma linha JSON
  por pedaço). Modelo pelo pedido: conversa comum = `rapido` (`UC_MODELO_DIA`), código/erro/arquivo de programação = `codigo`,
  foto/vídeo = visão. PC sem responder ao /health em 4 s = reserva do celular na hora. Atualizar no celular: copiar
  `servidor.py` e `index.html` para `~/kit/univo-chat/` e `univo-chat parar; univo-chat ligar`.

## Botão falhou: qual foi a mensagem? (05/12/2026)
- Cada toque nos botões do painel (app Botões) fica em `/sdcard/Android/data/br.kit.botoes/files/historico.log`:
  hora, botão, código (0 = ok) e a frase que apareceu na tela; as falhas dos botões que não usam o Termux também.
- Ver: `cel botoes historico [N]` ou `cel botoes falhas [N]`; no log do Android: `logcat -s Botoes` (a frase vai junto).
- A telemetria do PC (univo-sync, `telemetria.py`) lê o histórico a cada coleta e põe as falhas no RESUMO e nos alertas.
- Botão Cabo: sem o adaptador plugado ele fica cinza ("sem cabo") e o toque só guarda a escolha (vale ao plugar), em 1 s.

## Mesma estética nos apps (05/12/2026) — lista completa em `memoria/ESTETICA-APPS.md`
- Fossify (9 apps): `python3 scripts/fossify-cores.py -s 10.0.10.50:5555 --aplicar` (root; desfazer `--desfazer`; cópia em
  `/data/adb/fossify-cores-antes/`). Nunca mexer em `app_icon_color` (troca o atalho do app e o pacote de ícones perde o app).
- Teclado HeliBoard (root): parar o app; em `/data/user_de/0/helium314.keyboard/shared_prefs/helium314.keyboard_preferences.xml`
  `theme_colors` e `theme_colors_night` = `black`; fonte = copiar `univo.ttf` para `.../files/custom_font`, dono do app e
  `chcon` com o contexto da pasta (o `restorecon` deixa sem categorias). Cópia de antes: `/data/adb/heliboard-antes/`.
- Ícone de app novo: desenho em `scripts/icones_desenho.py` (ICONES), depois `icones-univo.py exportar`, `gerar`, `pacote` e
  `adb install -r diagnostico/icones-Univo/icones-Univo.apk`. O `gerar` lista quem ainda está sem desenho por código.

## Telemetria de PC com Linux pelo celular (05/12/2026)
- No Termux: `telemetria coletar pc-rede` (mesma rede) ou `pc-cabo` (Ancoragem USB). Aparecem DUAS linhas: Windows (Win+R) e
  Linux (`curl -fsS http://IP:8765/CHAVE/l | python3 -` no terminal). O PC mede e devolve; o celular grava e manda à ponte.
- Linux manda: CPU (AVX), RAM, disco, GPU (lspci), kernel, horas ligado, sistema imutável?, processos, serviços rodando,
  quantos flatpak/rpm/deb (só números). Chave sorteada de uso único; 10 min de prazo.

## Apps novos na tela inicial (Lawnchair, 05/12/2026)
- O Lawnchair não põe app recém-instalado nas páginas (a gaveta mostra). Com root: Lawnchair parado, uma linha em `favorites`
  por app (container -100, casa LIVRE: sobreposto ele apaga), devolver o banco (dono do app, 660, restorecon) e `: > ~/.cache/ordenar-az`.

## Google Maps e OneDrive com o mínimo de coleta (05/12/2026)
- Conferir: `cmd appops get com.google.android.apps.maps RUN_ANY_IN_BACKGROUND` e o mesmo para `com.microsoft.skydrive` (esperado `ignore`);
  `ping -c1 mobile.events.data.microsoft.com` deve dar 127.0.0.1 (também `self.`, `eu-mobile.`, `us-mobile.`, `browser.events...`).
- Bloquear outro endereço: AdAway > card "Bloqueado" > "+" > digitar > "✓" do teclado > ADICIONAR > APLICAR. Antes, conferir
  que o endereço é só de telemetria (o app precisa seguir abrindo: `api.onedrive.com`, `login.live.com`, `maps.googleapis.com` livres).
- Google: Configurações > Google > Todos os serviços > Privacidade e segurança: "Uso e diagnósticos" desligado, "Anúncios" sem ID,
  "Personalizar usando dados compartilhados" tudo desligado. Pela automação: `uiautomator dump` funciona nessas telas do GMS.
- Desfazer: `cmd appops set <pacote> RUN_ANY_IN_BACKGROUND allow`; tirar o endereço da lista do AdAway; "Criar novo ID de publicidade".

## Cores dos botões do painel rápido (05/12/2026)
- Regra: azul = botão de liga/desliga LIGADO; cinza = desligado OU botão de ação (sem chave). Botão novo no app Botões:
  ação → `Tile.STATE_INACTIVE` sempre; chave → `ligado ? STATE_ACTIVE : STATE_INACTIVE`. Confere `test_botoes_cores.py`.
- Montar e instalar: `python apps/botoes/construir.py` e `adb install -r ~/.local/share/kit-botoes/Botoes.apk` (o
  `--instalar` completo só para aparelho novo). Ícones novos: `python scripts/icones-univo.py tudo` e depois `pacote`
  (precisa do `br.embeeded.papel` instalado: `pwsh scripts/celular-kit/papel/compilar.ps1` + `adb install -r diagnostico/papel.apk`).

## Celular cheio, bateria e cabo (06/12/2026)
- `cel espaco`: memória interna x cartão; acusa vídeos do Open Camera em DCIM/OpenCamera (o lugar é Cartão SD > Dashcam).
  O Termux:Boot avisa "Celular quase cheio" abaixo de 3 GB (no boot e de hora em hora). Com 0 bytes o Android fecha apps e
  recusa instalar (aconteceu em 06/12: 18 GB de vídeo). Mover arquivo do Rafael = Claude, com md5 a frio nas cópias.
- `cel viagem iniciar` agora percebe gravação indo para a memória interna: para e ensina trocar a pasta no Open Camera.
- `cel bateria status|economia|normal|auto`: economia de energia da Samsung (`cmd power set-mode`). O `auto` roda a cada
  10 min: < 20% fora da tomada liga (marca `~/.cache/cel-bateria-ligou`) e pausa o painel; carregando ou ≥ 50% desliga só
  a que ele ligou; com a viagem gravando só avisa. Desfazer: `cel bateria normal`.
- `cel cabo ligar|desligar|status` também pelo `cel faz` ("liga o cabo", "internet pelo cabo").
- "Feche o app Botões" no Mercado Pago: módulo modo banco (root) desde 06/12 pega a abertura mais cedo
  (wm_create_activity), ignora telas de passagem (Play, biometria, teclado) e religa o Botões se o Play o matou (`curar`).

## Telemetria: o que o Univo vê (06/12/2026)
- Tópico `tel-a12.md` (vem do PC no `memoria atualizar`): começa por "Alertas e o que aconteceu (24 h)"; depois métricas
  (bateria, calor, RAM, rede, armazenamento), apps em primeiro plano e eventos. Pergunta "como está o celular?" = leia os
  alertas primeiro e responda com os números.
- Os scripts gravam o que aconteceu em `/sdcard/Android/media/com.termux/univo-tel/spool/AAAAMMDD.jsonl` (só palavras fixas
  e números); o PC busca pelo adb. Frase que o `cel faz` não entendeu conta como "ENSINAR" para o Claude.

## E-mail de professor (.gov) e MFA no celular (06/12/2026) — para o Univo saber responder
Fatos (o Rafael pode perguntar "meu e-mail/.gov parou", "como logo o .gov"):
- A conta de professor (.gov da SEDUC) NUNCA fica bloqueada: o que a SEDUC barra são APPS de 3ª parte (Thunderbird, rclone =
  `AADSTS7000112: Application ... is disabled`). Apps oficiais da Microsoft (Outlook, Teams, OneDrive) e o navegador
  (outlook.office.com) entram normal — INCLUSIVE no A12 com root.
- E-mail no A12: está no **Outlook oficial** (recebendo, conferido 06/12). Se a lista aparecer vazia, é só sincronização.
- MFA: o Microsoft Authenticator NÃO ABRE no A12 por causa do ROOT ("dispositivo desbloqueado por rooting"). O único método
  do Rafael estava no Android antigo e morreu no root → bloqueio total (sem SMS/ligação de reserva). Esconder o root NÃO
  resolve (cadastrar método novo exige um 2º fator válido) e não se faz à toa.
- SAÍDA: a TI da SEDUC reseta o MFA (chamado pronto em DECISOES.md 06/12). Depois, cadastrar o Authenticator num aparelho
  SEM root — ex.: o Redmi 9i da esposa (um app do Authenticator guarda as duas contas, sem precisar de perfil separado).
  O QR code só aparece DEPOIS do reset, no 1º login pelo navegador ("Mais informações são necessárias"); antes disso não
  há QR (o mysecurityinfo pede o código antigo). O Authenticator foi desinstalado do A12 em 06/12 a pedido do Rafael.
  Chamado pronto: `memoria/CHAMADO-TI-MFA.md`.
- O que o Univo responde se perguntado: "O .gov não está bloqueado — só o Thunderbird. Seu e-mail funciona no Outlook do
  celular, no notebook e no PC. O código do Authenticator não gera aqui por causa do root; para voltar a ter código, a TI da
  SEDUC precisa resetar o seu MFA, e aí você cadastra num celular sem root." NUNCA sugerir contornar a segurança da SEDUC.

## Banco que fecha sozinho (07/12/2026)
- Conferir SEMPRE pela foto da tela (app na frente), nunca pelo processo: app que cai em sequência sempre tem um processo novo.
- Next e Vivo se encerram pelo antifraude mesmo na DenyList e sem ADB [Certo: fotos de 07/12]; Sabesp e Neoenergia abrem
  com a DenyList. O modo banco tem o `sem-adb.txt` (desliga o ADB enquanto o app abre), DESLIGADO por não resolver o Next.

## WhatsApp da escola pelo Univo (07/12/2026)
- O que é: o WhatsApp Web do PC (Navegador do Claude, sessão do Rafael) lido com "acesso humano"; só leitura.
- Como pedir no celular: `acao_pc` com `pc-whatsapp-canal` (o que saiu no canal Educação de São Paulo: pode resumir),
  `pc-whatsapp-turmas` (quantas mensagens e arquivos por turma) e `pc-whatsapp-grupos` (avisos e datas das escolas).
- Turmas e grupos: você recebe SÓ números; o resumo e a lista de quem mandou vão para a pasta Download do celular pelo
  KDE Connect. NÃO abra esses arquivos nem leia nomes de aluno: diga ao Rafael que chegaram.
- Não funciona? O PC precisa estar no Linux com o Navegador do Claude aberto no WhatsApp Web
  (`~/Projetos/parise-linux/scripts/navegador-claude.sh abrir https://web.whatsapp.com/`).
- Enviar mensagem: ainda NÃO existe (fica para depois, com prévia e o "sim" do Rafael por lote).

## Univo Chat e univo-core juntos (07/12/2026)
- No app Univo: comece com `termux:` (ou só peça um arquivo: "gere um PDF...", "crie uma planilha...") e o univo-core do
  Termux faz na pasta `~/univo-chat/trabalho/ID_DA_CONVERSA`; os arquivos voltam como anexo para baixar.
- No Termux: `univo-chat entregar ARQUIVO "texto"` põe o arquivo na conversa "Do Termux" do app.
- **Um só (08/12/2026, provado no A12):** a conversa do app que foi ao Termux vira a sessão `chat-ID` do univo-core e
  continua lá: as mensagens seguintes dela vão direto ao univo-core, com a memória da conversa. No Termux,
  `univo --retomar chat-13` continua a mesma conversa. O caminho contrário também vale: toda sessão do `univo`/`ia` do
  Termux aparece no app como "Terminal: <primeira frase>" (só falas, sem o rastro das ferramentas) e cresce quando a
  sessão cresce; escrever nela pelo app continua a sessão. Sessões: `~/.local/share/univo-core/sessoes/`.
- Terminal: o atalho Univo-Core abre o terminal; `ia`, `univo` ou `univo-core` entram na IA; sair volta ao terminal.
- Cofre de senhas: `cofre estado|ligar|desligar|endereco|copia` (memoria/COFRE-SENHAS.md). Nunca ler senha.

## Vídeos e músicas: a IA "vê" vídeos (07/12/2026)
- SÓ NO CELULAR (sem o PC) é o padrão desde 08/12: siga "Músicas e textos de vídeos/áudios NO PRÓPRIO CELULAR"
  (songrec + tesseract + python-docx no Termux). A ação do PC abaixo é a reserva, só se o Rafael pedir o PC.
- Pedido no celular: ação `pc-midia-seal` (ponte) -> o PC traz os vídeos novos de Download/Seal, reconhece as músicas
  (SongRec), lê o texto da tela e manda `musicas-seal.txt` ao app Univo e ao Download. Leva alguns minutos.
- No PC: `python3 scripts/midia/midia.py analisar PASTA [--fala]` -> relatorio.txt, relatorio.json, musicas.txt.
  `--fala` transcreve local (faster-whisper, sem internet). Vídeo com aluno: NÃO.

## PC: sensores e RGB (07/12/2026)
- Ações da ponte: `pc-sensores` (temperaturas, uso de cada núcleo, GPU, NVMe, memória, rede), `pc-rgb-univo` (azul),
  `pc-rgb-jogo` (arco-íris), `pc-rgb-noite` (apagado). O RGB é o OpenRGB (no Linux, no lugar do Armoury Crate/Aura).
- Widget "Painel Univo PC" na área de trabalho do PC (o Rafael adiciona pelo menu). Nunca pôr widget por script do Plasma.
- Som do PC no JBL sem a barra de tarefas: `python3 scripts/som-pc.py saida jbl` (ação `pc-som-jbl`). Nunca reiniciar o PipeWire.

## Cofre: arquivos de senha em texto (07/12/2026)
- Arquivo com senha/códigos em texto (txt, json, códigos de recuperação) vai ao cofre como NOTA SEGURA:
  `bash scripts/cofre/importar-arquivos.sh [ARQ...]` numa janela do Konsole; o RAFAEL digita e-mail e senha mestra.
  Cópias iguais viram uma nota; cada nota é conferida no cofre e só com APAGAR digitado as cópias somem (shred).
  Senhas do Edge: `--edge ARQ.csv` (ele exporta). Cofre recusou o login? Olhar `~/cofre/logs/vaultwarden.log` no A12
  (07/12: era um PONTO no fim do e-mail). O Univo nunca lê nem digita a senha mestra.

## Documentos, e-mail, WhatsApp isolado e bancos (08/12/2026)
- DOCUMENTOS (código aberto): abrir qualquer um = OpenDocument Reader (`at.tomtasche.reader`, F-Droid, leve: docx, xlsx,
  pptx, odt, ods, odp, pdf, rtf, csv); editar Word/Excel/PowerPoint = Collabora Office (`com.collabora.libreoffice`,
  LibreOffice para Android, repositório F-Droid próprio da Collabora já adicionado no app F-Droid, atualiza sozinho).
  PDF também no MJ PDF Reader. Na 1ª vez que abrir um arquivo, escolha o app e "Sempre". O Word não está instalado.
- E-MAIL: Thunderbird (`net.thunderbird.android`) com o Gmail ("Entrar com Google", login do Rafael). A conta SEDUC
  BLOQUEIA apps de fora (AADSTS7000112; não contornar): fica no Outlook Web pelo Fennec (ícone na tela inicial). Depois
  que ele confirmar os dois: `lote-pacotes.py FOSS-email` (desativa Gmail e Outlook; hoje "não aplicável").
- PERFIL DE TRABALHO IMPOSSÍVEL NESTE A12 (08/12 17:22, provado): com o Knox queimado (bootloader aberto) o sistema da
  Samsung RECUSA criar perfil: o Shelter dá "A configuração falhou" e o log mostra `DevicePolicyManager: Failed in device
  integrity check` (precondição 20); `pm create-user --profileOf 0 --managed` também falha ("couldn't create User").
  Não há conserto sem travar o bootloader. Logo: Shelter, Island, Insular e Pasta Segura NÃO servem; o plano abaixo
  (WhatsApp isolado e Vivo no perfil) está SUSPENSO. Não tentar de novo.
- WHATSAPP ISOLADO (escolha do Rafael 08/12): Shelter 1.9.1 instalado (perfil separado, F-Droid). Passos COM ele (conta):
  backup no app (Configurações > Conversas > Backup) -> Shelter: criar o perfil -> clonar o WhatsApp Business para o
  perfil -> abrir a cópia, registrar o número (código SMS que ELE digita) e restaurar o backup -> conferir as conversas
  e religar o WhatsApp Web do PC -> só então tirar o do perfil principal. Último backup local: 08/12 02:00.
- BANCOS (escolha: o que é livre), feito em 08/12: (1) impressão do Play Integrity Fork trocada (Pixel 9 Canary,
  `autopif4.sh`; a antiga em `custom.pif.prop.antes-0812`); (2) NeoZygisk v2.4 no lugar do Zygisk do Magisk (zygisk=0,
  DenyList aplicada; confere: `pidof zygiskd64`; volta: apagar /data/adb/modules/zygisksu e zygisk=1, reiniciar);
  (3) APP DO MAGISK DESINSTALADO: o Magisk 31.1 TIROU a função "ocultar o app" (notas oficiais da v31.1) e recomenda
  desinstalar o app depois de configurar; o root segue (permissões dadas antes, sem pergunta). Para mexer no Magisk ou
  instalar o liberar-root-60min.zip: `adb install ~/Backups/A12-magisk/Magisk-v31.1-app.apk` (sem root), usar, e
  `adb shell pm uninstall com.topjohnwu.magisk`. Fora (recusado no plano do root): TrickyStore, keybox, Shamiko.
  Vivo pelo navegador se o app seguir recusando.

## Músicas e textos de vídeos/áudios NO PRÓPRIO CELULAR (univo-core sozinho, 08/12/2026)
Pedido do Rafael: analisar os vídeos de `/storage/1A2B-3C4D/Download/Seal` (músicas no áudio e nomes escritos na tela) e
entregar a lista para baixar em Word no Univo Chat. Em 07/12 o univo-core respondeu "não consigo" por falta de ferramenta;
desde 08/12 o Termux TEM tudo (testado pelo Claude no A12):
- `ffmpeg`/`ffprobe`; `tesseract` 5.5.5 com `eng` e `por` (OCR); `songrec` 0.8.4 (reconhece música como o Shazam, livre,
  precisa de internet); `python-docx` (Word). Faltou algo? `pkg install NOME` / `pip install NOME` e anote aqui.
Método, por vídeo (testado):
1. ÁUDIO em trechos: `ffprobe -v error -show_entries format=duration -of csv=p=0 VIDEO`; para cada início 0, 15, 30...
   (no máximo 12 trechos): `ffmpeg -v error -ss INICIO -t 12 -i VIDEO -vn -ac 1 -ar 16000 /tmp/t.wav` e
   `songrec audio-file-to-recognized-song /tmp/t.wav` -> JSON: `track.subtitle` = artista, `track.title` = música. Sem
   `track` (ou linha "ERROR ... Received response") = esse trecho não casou (normal em mix de DJ): siga para o próximo.
   Espere ~1 s entre chamadas (o Shazam limita). Ex. real: "Turn Up the Speakers (Radio Edit)".
2. TEXTO na tela: `ffmpeg -v error -i VIDEO -vf fps=1/3 /tmp/q%03d.png` e `tesseract QUADRO - -l eng+por`; guarde linhas
   com " - ", "–", "feat", "song", "música". OCR erra: marque como "conferir".
3. JUNTAR: "Artista - Música", sem repetir (compare em minúsculas e sem acento), com o vídeo de origem e a fonte
   (áudio = certo; tela = conferir). Vídeo sem nada: liste no fim.
4. WORD com python-docx: título, data, tabela (nº, artista, música, vídeo, fonte) e a lista dos vídeos sem acerto.
TRABALHO LONGO (45 vídeos ~ 30 min; o pedido do chat corta em 15 min): escreva UM script .py na pasta de trabalho, rode
`nohup python3 script.py > log.txt 2>&1 &`, responda logo ao Rafael que começou e quanto deve levar, e no fim o PRÓPRIO
script entrega: `~/bin/univo-chat entregar ARQUIVO.docx "Músicas dos vídeos do Seal: N encontradas"` (conversa "Do Termux").
Gabarito: o PC achou 71 músicas em 45 vídeos em 07/12 (`/storage/emulated/0/Download/musicas-seal.txt`, memória INTERNA; os vídeos estão no CARTÃO): compare e diga a diferença.
NÃO: dizer "não consigo" sem rodar os comandos acima; escrever pacote de instruções para o Claude em vez de fazer.
TERMUX NÃO TEM /tmp: arquivo temporário vai em `$TMPDIR` (= `$PREFIX/tmp`) ou na pasta de trabalho. Teste o script em 1
vídeo antes de rodar os 45; conte as falhas (nunca `except: pass` mudo) e, com 0 resultados, PARE e diga o erro em vez de
entregar documento vazio.
Gabarito: uma música por linha, 'Artista - Título' (sem TAB); compare pelo título (depois do último ' - '), normalizado.
Segundo plano: `nohup python -u script.py > log.txt 2>&1 &`, PID por `pgrep -af script`, e `tail log.txt` 1 min depois.

## TV Philco sem fio e gerente do cartão: consertos de 08/12/2026
- TV travando ~0,2 s a cada segundo: o vigia do `tv-sem-fio.py` consultava o KWin (`kscreen-doctor`) a cada segundo.
  Agora só até ajustar; depois olha o app e o link Wi-Fi Direct no /sys. Medir: sonda de envio (tx_bytes do p2p-wlp4s0-N a
  cada 0,2 s; queda = <30% da média). O `desligar` só mata o vigia de verdade (argv em /proc), não qualquer texto.
- Gerente do cartão parado em "câmera aberta" com o Open Camera só vivo no fundo: agora vale a lista "Active Camera
  Clients" do `dumpsys media.camera` (`[]` = livre). Instalado no A12 em 08/12 ~10:05.

## ARENA: jogos do celular no PC (07-08/12/2026)
- A biblioteca está no cartão do A12: `/storage/1A2B-3C4D/ARENA-jogos` (255 GB: PS2 142, PS3 50, PSP 15, XBOX360 15...).
- Levar ao PC: `bash scripts/arena-copiar-do-celular.sh` (sistemas leves) ou `... "PSP" "Wii"`; arquivo a arquivo com
  reserva em outro disco: `ARENA_RESERVA=/var/mnt/hdd1tb/ARENA-jogos ARENA_PULAR="nome" ... --por-arquivo PS2`.
  Só copia, nunca apaga; para antes de o NVMe ficar com menos de 15 GB.
- ISO de PS2 -> CHD (sem perda, menor): `systemd-run --user -p MemoryMax=3G bash scripts/arena-iso-para-chd.sh PASTA`
  (apaga a ISO do PC só depois do `chdman verify`; a do celular fica). 08/12: grava em `.chd.parcial` e só renomeia depois
  do verify (o OOM killer matava o chdman de 12 threads com 5,9 GB e deixava CHD pela metade); `CHD_NUCLEOS` = 1 (3 núcleos = 2,6 GB de RAM; 1 = 1,2 GB); confere
  espaço (ISO + 3 GB) antes de converter. CHD sem checksum ao lado da ISO = pela metade: o script refaz.
  ATENÇÃO (08/12): o chdman 0.289 do brew cresce sem limite de memória (1 núcleo: >4,5 GB em 3 min; >6 GB no
  Champions of Norrath) e o OOM o mata. Champions, Naruto UN4, Black e Star Wars TFU ficaram em ISO (o PCSX2 lê igual).
  Só tentar de novo com outro chdman, sempre com `-p MemoryMax=`.
- No PC o ARENA procura em `~/Jogos/ARENA-jogos` e `/var/mnt/hdd1tb/ARENA-jogos` (dados/config.json, pastas_de_procura).
  Perfil gráfico "automático" (rebaixa sozinho se travar). Lossless/lsfg-vk DESLIGADO para emulador (só soma atraso a
  60 fps); jogo travado em 30: `LSFG_PROCESS=arena-2x`. Saves do RetroArch do celular já juntados aos do PC.

## IA no celular: o que abre (08/12/2026)
- `ia` (ou `univo`) abre SEMPRE o Univo (univo-core): nuvem do PC -> OmniRoute do celular -> PC -> modelo do celular.
  O OpenCode (tela preta) só abre com `ia glm`, de propósito.
- Arquivo para baixar no chat: `univo-chat entregar ARQ "texto"`. Pedido ao Claude do PC: `caixa pedido "titulo"`.

## Apps de governo e da SEDUC no A12 com root (teste de 08/12/2026 ~21:26)
- Bloqueados pelo Play Integrity (bootloader aberto; esconder o root foi recusado no ROOT-PLANO): **Sala do Futuro
  Professor** ("exige a certificação pelo Play Protect") e **gov.br** ("Feche outros apps": vê apps fora da Play Store).
  Os dois foram DESINSTALADOS a pedido do Rafael (voltam pela Play, mas não abrem). 21:36: a Sala do Futuro Professor foi REINSTALADA a pedido dele (o Ordoc precisa dela; segue sem abrir no A12). O gov.br segue fora. A verificação em duas etapas do gov.br
  já tinha sido desligada pelo formulário, então tirar o app não cortou vínculo nenhum.
- Abrem: **Sala do Futuro** (app geral; "Sou Servidor – acesso via gov.br" abre o login oficial sso.acesso.gov.br numa aba
  do navegador: funciona; CONFIRMADO pelo Rafael em 08/12 ~21:35: entrou na área de professor pelo app e pelo navegador), SED, Carteira de Trabalho Digital, CNH do Brasil. SouSP: inconclusivo (carregando).
- Sem o app gov.br, o "Entrar com gov.br" dos outros apps cai no navegador (que não checa integridade).
- Nível ouro do gov.br: só pelo reconhecimento facial NO APP (bases TSE ou CIN) ou certificado digital. Plano: Positivo da
  escola uma vez (Aumentar nível > facial; depois Sair, desinstalar, limpar). Pelo PC: login normal no navegador.
- Meu INSS: pelo navegador (meu.inss.gov.br, login gov.br) no PC ou no celular; o app não foi testado (não instalado).

## Receitas de 08/12/2026 (noite) para o Univo fazer sozinho
### Ícone de app igual ao logo, em pixel e por código
1. Original: `python3 scripts/icones-univo.py exportar` (copia de cada app para `diagnostico/icones-Univo/originais/`).
2. Ver o original grande (PIL, 240 px) e o desenho atual (`icones_desenho.png(pacote, escala=10)`), lado a lado.
3. Rascunho: reduzir o logo a 20x20 e trocar cada cor pela mais próxima da paleta (a azul, b branco, c cinza, p preto).
   O rascunho é só REFERÊNCIA: o ícone final é a matriz/desenho escrito em `ICONES` (regra: nada de imagem).
4. Limpar à mão, renderizar de novo e OLHAR. Se não lê (ex.: aperto de mão em 20 px), simplificar a forma.
5. `icones-univo.py gerar` + `pacote` + `adb install -r diagnostico/icones-Univo/icones-Univo.apk`; com root:
   `am force-stop app.lawnchair; rm -f .../databases/app_icons.db*` (o `find -delete` do celular NÃO apaga); reabrir a
   tela inicial e CONFERIR a acessibilidade aos 3, 5 e 7 s (o force-stop tira o serviço do Lawnchair).
6. Pacote com mais de um app (atalhos do Botões): a chave em ICONES pode ser o COMPONENTE (`pacote/classe`).
### App novo na tela inicial
- `python3 scripts/root/lawnchair-alfabetico.py --incluir-faltando` (simulação) e `--aplicar` (root; copia o banco antes).
  Pacotes em `VARIOS` (br.kit.botoes) contam por componente: cada atalho é um app.
### Site como app (Outlook web, OneDrive web)
- activity-alias no `apps/botoes/gerar_manifesto.py` apontando para `.Web`, com `<meta-data android:name="url">` (só
  https). O Botões segue sem permissão de internet: só entrega o endereço ao navegador (Fennec).
### Trocar app da Google/Microsoft por livre
- Lote em `scripts/lotes-bloatware.json` com `substitutos`; `lote-pacotes.py LOTE` (simulação), `--aplicar` (desativa),
  e `--remover` só depois que o Rafael confirmar o substituto funcionando. 08/12: FOSS-email (Gmail -> Thunderbird,
  Outlook -> Outlook web) e FOSS-nuvem (Drive -> Round Sync, OneDrive -> OneDrive web) DESATIVADOS; remover depois do OK.
- Round Sync (F-Droid `de.felixnuesse.extract`): o F-Droid publica UM APK por processador (versionCode 416 armeabi-v7a,
  417 arm64-v8a, 418 x86, 419 x86_64): no A12 vale o de arm64-v8a (`unzip -l` mostra `lib/<abi>/`). Conferir a
  assinatura com `apksigner verify --print-certs` antes de instalar.
- SEDUC bloqueia cliente de fora (AADSTS7000112): conta @prof/@professor só no Outlook web; não contornar.
### Ordem-A-Z e modo banco (Mercado Pago, apps de governo)
- O módulo não ordena com o modo banco ativo (`/data/adb/a12-modo-banco.acess` existe); com ele ativo, o Lawnchair vai
  para a lista GUARDADA (nunca a viva: o banco veria o serviço); só volta para a tela inicial se ela já estava na frente.
- Trocar `ordenar.sh`/`service.sh` do módulo: o `service.sh` de pé guarda o código velho na memória: parar pelo PID
  (argv conferido: `busybox|sh|.../service.sh`) e subir de novo com `setsid nohup /debug_ramdisk/.magisk/busybox/busybox sh`.
- `Ordenar.java` -> `ordenar.dex`: `javac --release 11 -cp android-31/android.jar` + `d8 --min-api 30`; conferir sha256.
### Achar processo sem achar a si mesmo
- Nunca `grep` no texto do próprio comando: comparar o argv exato (`tr '\0' '|' < /proc/PID/cmdline`) com um padrão que
  o seu próprio comando não contém. 08/12: duas vezes o "achado" era o próprio comando de busca.

## Atalho que abre um site no navegador do Ordoc (08/12/2026)
- Ordoc aceita `am start -a android.intent.action.VIEW -d ordoc://portal/outlook` (também `onedrive` e `drive`); outro
  nome é ignorado. Atalho na tela: activity-alias do Botões (`gerar_manifesto.py`, meta-data `url` = ordoc://portal/X e
  `web` = https de reserva) + ícone com chave de COMPONENTE em `icones_desenho.py` + `lawnchair-alfabetico.py
  --incluir-faltando --aplicar` (root) + limpar `app_icons.db` + conferir a acessibilidade aos 3/5/7 s.
- Portal novo no Ordoc: acrescentar em `ATALHOS_PORTAL` (MainActivity.kt) com os MESMOS endereço e domínios do Rust e
  compilar `ferramentas/compilar-linux.sh apk` (mesma chave d44ed9b3).

## Passar o histórico do Fennec para o Cromite (root, 08/12/2026)
1. Copiar `files/places.sqlite*` do Fennec e `app_chrome/Default/History` do Cromite (Cromite parado: force-stop).
2. Guardar a cópia de antes. Inserir em `urls` e `visits`: tempo do Chrome = microssegundos desde 1601 = tempo do
   Firefox + 11644473600·10^6; `transition` 0x30000000 (link, início e fim de cadeia); só http/https.
3. `pragma integrity_check` = ok; devolver com `cat >` (mantém o arquivo), `chown` do app, `chmod 600`, `restorecon`.
4. Abrir o Cromite e contar de novo (não pode encolher). Senhas do Fennec NÃO saem por arquivo (cifradas pela chave
   do aparelho): o Rafael abre Senhas salvas (digital) e guarda no Bitwarden.

## App Android 100% Rust, sem Java nem Gradle (Univo Injeção, 08/12/2026)
- Manifesto com `android:hasCode="false"` e a atividade `android.app.NativeActivity` (meta-data `android.app.lib_name`).
- Crate `cdylib` com `android-activity` (feature `native-activity`) + `ndk`; `#[no_mangle] fn android_main(app)`.
- Desenho em software: quadro de pixels → `NativeWindow::lock` (RGBA_8888 = u32 0xAABBGGRR) só quando muda; escala pela
  ALTURA da janela (a densidade do A12 veio errada) e só na `content_rect()` (a barra de navegação cobria a tela).
- APK: `aapt2 link` (só o manifesto) + `lib/arm64-v8a/*.so` sem compressão + zipalign + apksigner
  (`~/Projetos/carro-diag/ferramentas/apk.sh instalar`). Testar as telas no PC antes: `cargo run --example foto`.

## Chacoalhar = Open Camera gravando (Botões, 09/12/2026)
- **O que faz:** 3 sacudidas fortes (acima de 2,6 g) em até 1,2 s, com a tela ACESA (vale na tela de bloqueio) abrem o
  Open Camera em modo vídeo e o Botões toca no botão de gravar. Vibra 1 vez ao abrir e 2 quando a gravação começa.
  Depois de disparar, 6 s de descanso. Câmera já em uso = nada acontece.
- **Limites:** tela apagada = o sistema não entrega o acelerômetro (não dispara). O disparador interno do Open Camera
  não é exportado, por isso o toque é pela acessibilidade (o serviço agora pode ler janelas, mas o código só olha a do
  Open Camera e só o id `take_photo`).
- **Conferir:** `adb shell dumpsys sensorservice | grep botoes.Servico` (samplingPeriod=40000us); log `adb logcat -s Botoes`
  mostra "chacoalhar: gravar true".
- **Desligar:** não há chave ainda; tirar o Botões da acessibilidade desliga junto (o modo banco já faz isso nos bancos).
- Código: `apps/botoes/src/br/kit/botoes/Chacoalhar.java` (lógica, teste no PC: `scripts/tests/test_botoes_chacoalhar.py`)
  e `Servico.java` (`vigiarChacoalhar`, `cameraGravando`, `apertarGravar`).

## Operar o PC de casa pelo celular SÓ com toques (09/12/2026, conferido de madrugada)
- **Conferido:** KRDP (RDP) e Sunshine (Moonlight) ligados; do celular, pela Tailscale, abrem 3389, 47984/47989 e SSH 22;
  PC sem suspensão automática; login automático no Plasma Login; certificado do KRDP até 2036.
- **aRDP** (com.iiordanov.freeaRDP): conexão "PC de casa" criada (RafaParise@100.64.0.1:3389), certificado conferido
  (51:FF:54…6F:03) e aceito. Teste chegou ao PAM do PC: só a senha (em branco) foi recusada. O Rafael digita a senha no
  1º acesso (marcar "Manter" se quiser salvar). JÁ AJUSTADO por root no banco do app (VncDatabase, cópia antes em
  diagnostico/): INPUTMODE=TOUCHPAD_MODE (touchpad simulado: o KRDP só move o cursor no MOVE e o toque direto clicava no
  lugar antigo), PREFERSENDINGUNICODE=0 (teclas por código: o Unicode era o que não digitava no aFreeRDP),
  LAYOUTMAP=Portuguese (Brazil) (igual ao ABNT2 do PC), FOLLOWMOUSE=1. O aFreeRDP perdeu o perfil no reset.
- **Moonlight** 12.2 (F-Droid, hash conferido) instalado; PC "bazzite" cadastrado pelo IP da Tailscale. FALTA o
  pareamento: tocar no PC no Moonlight → aparece um PIN → no PC, página do Sunshine (https://localhost:47990, senha dele)
  > PIN. Toques (modo trackpad, o padrão): arrastar move o cursor, toque = clique, toque longo = botão direito,
  2 dedos = rolar, **3 dedos = teclado do celular** (digita no PC, inclusive a senha da tela de bloqueio).
  Ajustado por root: 30 fps e 3 Mbps (~1,3 GB/h), conferido na tela de ajustes.
  **09/12, 1ª tentativa (na escola) deu erro:** o PIN que o Moonlight mostra só vale digitado NO PC (painel do Sunshine);
  de fora de casa: entrar pelo aFreeRDP, abrir https://localhost:47990 no Chromium do PC e digitar o PIN ali, com o
  Moonlight esperando (ele desiste em 1-2 min). O painel não abre pelo navegador do celular fora de casa
  (`origin_web_ui_allowed = lan`, de propósito: o PC está na DMZ). A rede não era o problema: do 4G, 47984/47989/48010
  respondem pela Tailscale. Desde 09/12 o Sunshine grava em `min_log_level = debug` e a telemetria (fonte `pc.remoto`)
  diz no resumo: pareamento pedido/concluído/NÃO concluído com o motivo (PIN não digitado no PC; PIN errado), erros do
  Sunshine e se ele/KRDP estão no ar. Desfazer o debug: apagar a linha no `~/.config/sunshine/sunshine.conf`.
- **Tela de bloqueio do PC:** o KDE bloqueia em 5 min. Destravar = digitar a senha: pelo Moonlight (3 dedos) ou pelo
  teclado do aRDP. Último recurso: `~/Projetos/parise-linux/scripts/rdp-linux.sh --aplicar --sem-bloqueio` (desfaz com
  `--desfazer`); decisão do Rafael (o PC fica sem bloqueio em casa).
- **Dados móveis:** Moonlight já em 30 fps/3 Mbps; o aRDP gasta pouco com a tela parada.
- Moonlight e aRDP na tela inicial (ícones pixel); cache de ícones do Lawnchair limpo (Mercado Pago diagonal aparece).
- **Câmera do sistema (09/12 05:31, depois do reinício):** `IMAGE_CAPTURE` e `VIDEO_CAPTURE` → Open Camera (módulo
  a12-opencamera; o pacote ficou SYSTEM + UPDATED_SYSTEM_APP). Logo depois do boot o shell não resolve NENHUM intent
  (nem link): esperar ~30 s antes de concluir que falhou.
- **Se não conectar:** `pc` no Termux (terminal do PC) e `systemctl --user restart app-org.kde.krdpserver`.
- **Correção 09/12 ~05:45 (teste do Rafael):** o que ele usou foi o **aFreeRDP** (perfil recriado por ele): "/" saía ";",
  toque caía acima, acentos e ç não iam. O KRDP 6.8.4 TEM rotina de teclado Unicode (`unicodeKeyboardEvent` +
  `xkb_utf32_to_keysym`: acha a tecla no ABNT2 do PC); código de tecla com mapa americano dá ";" no lugar de "/".
  aRDP "PC de casa" refeito: toque DIRETO (TOUCH_ZOOM_MODE), Unicode ligado (PREFERSENDINGUNICODE=1) e resolução
  personalizada 1280x720 = a do PC (RDPRESTYPE=2), para o ponto do dedo bater 1:1 com a imagem (antes pedia a
  resolução do celular e o servidor escalava diferente). Cópia antes: scratchpad a2-antes.db. FALTA o teste dele no aRDP
  ("/", "ç", "á", toque na barra de tarefas). Se acento ainda falhar: o teclado na tela do PC (atalho "Teclado na tela").
- **Medição de 09/12 ~05:50 (usuário de teste temporário no KRDP, depois removido do krdpserverrc e da carteira):**
  TOQUE do aRDP com resolução personalizada 1280x720 = EXATO (varredura vertical e horizontal: o cursor cai sempre no
  mesmo deslocamento fixo de (-4,-9), que é só a margem do desenho da seta; método: foto do PC com e sem cursor e a
  diferença). TECLADO (defeitos do KRDP 6.8.4): mapa Brasil = letras/números/ç certos, mas o que usa AltGr sai sem ele
  ("/" = AltGr+Q no mapa → "q"); mapa EUA = "/" vira ";"; caminho Unicode = "/" certo, mas letras saem no nível do
  AltGr ("x"→"»"). Ficou: mapa Brasil + Unicode ligado. Símbolos com AltGr (/ ? ° etc.): teclado na tela do PC (ícone de
  teclado na barra de tarefas ou atalho "Teclado na tela"). Conexão "teste-claude" ainda no aRDP (senha já inválida):
  apagar quando o celular estiver livre.
- **ERRO MEU 09/12 ~06:00 (corrigido):** deixei a "PC de casa" com Unicode ligado (PREFERSENDINGUNICODE=1) sem testar as
  letras nessa combinação; o Rafael ficou sem digitar no PC. Conserto: Unicode DESLIGADO (mapa Brasil: letras, números
  e ç certos; só símbolos com AltGr falham) e todos os modificadores soltos no PC (ydotoold temporário + `ydotool key`
  aperta/solta 100,56,42,54,29,97,125,126). Prova: caixa do kdialog recebeu "xyzabc" certo. Conexão de teste apagada.
  Regra: teste de teclado remoto só em combinação TESTADA de ponta a ponta antes de deixar para o Rafael.

## Trabalhar no celular a distância, em qualquer rede (conferido 09/12/2026 ~06:15)
- **PC → celular (Claude Code e Univo do PC):** serviço `adb-auto` (systemd do usuário) troca sozinho cabo > DMZ > rede
  local > gateway > **Tailscale** (`galaxy-a12` = 100.64.0.2:5555), só aceita o A12 pelo ro.serialno. Provado agora:
  `adb connect 100.64.0.2:5555` respondeu; depois do reinício de 05:30 o ADB voltou sozinho às 05:32
  (`/data/adb/service.d/50-adb-wifi.sh` reabre a 5555). Nos dados móveis é o mesmo caminho (Tailscale).
- **Celular → PC:** no Termux, `pc` (terminal do PC) e `pc-claude` (Claude Code em ~/Projetos), pela chave
  `id_ed25519_pc` e `Host pc` = 100.64.0.1. Provado: `ssh pc` → bazzite; `claude` no PATH do login.
- Os Univo do celular falam com o PC pela ponte (20130) pela Tailscale; o OmniRoute do PC idem.
- Gasto de dados: ADB parado é quase nada; cada foto de tela ~150-250 KB.

## Rastro do GPS (Botões, 08-09/12/2026)
- Ligar/desligar: painel rápido > botão "GPS rastro" (azul = gravando). Prova de que grava: a notificação
  "GPS rastro (offline)" fica no painel. Tocar de novo DESLIGA (09/12: o toque para "religar" desligou o rastro).
- Grava a cada segundo, sem internet, em `Android/data/br.kit.botoes/files/gps/AAAAMMDD-HHMMSS.csv`; para sozinho em 2 h.
  A posição não sai do celular. Coluna `fonte`: `gps` (precisa) ou `rede` (torres/Wi-Fi, aproximada, ~50-500 m).
- Provado 09/12 08:45 (com root, `su -c am start-foreground-service -n br.kit.botoes/.GpsService`; parar: `am startservice
  -n br.kit.botoes/.GpsService -a br.kit.botoes.GPS_PARAR`): 1ª posição da rede em ~80 s, depois a cada ~5 s, precisão 18-24 m.
  Precisa de Configurações > Local > Serviços > Precisão de Local do Google LIGADA (está).
- O GPS do A12 está com DEFEITO DE HARDWARE (sinal 0 dB-Hz, nenhuma posição em 46 min dirigindo): até o conserto o
  rastro sai só pela rede, e o aviso diz "sem satélite há X min; pela rede: N posições aproximadas".
- Resumo sem coordenadas: `python3 scripts/gps-analisar.py` (no PC; `pct_com_posicao` = GPS, `pct_pela_rede` = rede).
- Eventos `gps` (ligou/parou, porque, posicoes, posicoes_rede) em `Android/media/br.kit.botoes/botoes.jsonl`.

## Univo Chat no PC (09/12/2026)
- Abrir: menu do Linux > "Univo Chat" (ou `~/Projetos/univo-core/bin/univo chat`); no Windows, `bin\univo-chat.cmd`.
  Abre uma janela do Chromium em 127.0.0.1:20150 (só o próprio PC). Abrir SEMPRE pelo atalho: a chave vai só no endereço
  de abertura (depois do #) e em `~/.local/share/univo-core/chat.token` (só o dono lê); o endereço sozinho não funciona.
- Mesmas sessões do terminal e do chat do celular (`chat-N`): a lista da esquerda mostra data e a 1ª fala. Ferramenta que
  precisa de autorização aparece com Sim/Não (5 min sem resposta = Não). O servidor segue aberto ao fechar a janela;
  abrir de novo só mostra a janela. Parar: `kill` do PID dono da porta 20150 (nunca `pkill -f` com o texto do comando).

## WhatsApp com o mínimo de coleta da Meta (09/12/2026)
- Script: `python3 scripts/whatsapp-privacidade.py` (simula) / `--aplicar` / `--desfazer` (estado original em
  `diagnostico/whatsapp-privacidade-antes.json`). Fora de casa: `ANDROID_SERIAL=100.64.0.2:5555`.
- Aplicado em 09/12 no WA Business (com.whatsapp.w4b 2.26.47): sem localização (fina e aproximada; a varredura de Wi-Fi e
  a localização contínua caem junto), sem estado do telefone, sem lista de contas do Google (GET_ACCOUNTS uid ignore),
  sem instalar apps. Conferido: o app abre e lista as conversas normalmente.
- No app: Configurações > Privacidade > Avançado: "Proteger endereço IP nas ligações" e "Desativar prévia de links"
  LIGADOS. Instagram e Facebook: nenhuma conta ligada (Ferramentas > Instagram e Facebook só mostra "Conecte").
- Lição: no Android 12 `appops set PACOTE GET_ACCOUNTS ignore` responde rc 0 e NÃO muda; vale `appops set --uid`.
  WIFI_SCAN e MONITOR_LOCATION não têm modo próprio: seguem a COARSE_LOCATION.
- O que NÃO dá [Certo: faq.whatsapp.com]: usar sem o app oficial (aparelho principal obrigatório, ligados saem em 14 dias).
  Meta AI: sem chave geral no app; ela só lê o que for mandado a ela (não marcar @Meta AI; "Privacidade avançada da
  conversa" por conversa bloqueia o uso dela ali). Telemetria do app vai pela conexão das mensagens [Provável]: hosts não
  corta sem quebrar.
- Escolhas do Rafael ainda abertas: tirar os CONTATOS (`--sem-contatos`: a Meta deixa de receber a agenda; nomes viram
  números); "Backup criptografado de ponta a ponta" (pede senha ou chave de 64 dígitos, guardar no cofre); "Configurações
  rigorosas da conta" (reduz qualidade de ligação). O Instagram saiu em 09/12 (receita abaixo).
- Os serviços da Meta que a Samsung traz (com.facebook.appmanager/.services/.system) estão desinstalados para o usuário.

## Testar uma página no próprio celular (Cromite, 09/12/2026)
- `python3 scripts/navegador-cromite.py abrir <url> [--texto arq.txt] [--foto arq.png]`: abre numa aba NOVA, mostra título,
  endereço final, tempo e tamanho do texto, e fecha a aba no fim (as abas do Rafael ficam). `status` = versão e abas.
- Como: protocolo DevTools pela porta abstrata `chrome_devtools_remote` (existe com a depuração USB ligada; só o shell
  conecta) e o túnel `adb forward tcp:9333`, aberto só durante o comando. No Android o `/json/new` dá HTTP 500: a aba
  nasce por `Target.createTarget`. A foto exige o Cromite na tela (aba escondida não é desenhada): com `--foto` ele vem
  para a frente e no fim volta a tela inicial; se o Cromite já estiver na frente, recusa sem `--forcar`.

## Apps padrão para mapa e imagem (09/12/2026)
- Mapa (geo:) = Google Maps (escolha do Rafael em 05/12: "vou manter apenas o Maps"); imagem = Galeria Fossify. Feito pela
  janela "Abrir com" > app > "Sempre". Cuidado: se o app já vem marcado, o 1º toque nele abre "só uma vez"; tocar direto
  em "Sempre". Conferir: `cmd package resolve-activity --brief -a android.intent.action.VIEW -d geo:0,0`. Desfazer:
  Configurações > Apps > (app) > Definir como padrão > Limpar padrões.
- Teste de fumaça (`scripts/teste-fumaca.py`) em 09/12: tudo ok; a Sala do Futuro Professor abre a Play (Play Integrity
  com root) e conta como bloqueio conhecido.

## Instagram só pelo navegador (09/12/2026)
- Pedido do Rafael: "pode restringir e remover o instagram, crie o atalho para a versão de navegador".
- App removido para o usuário pelo lote `META-instagram` de `scripts/lotes-bloatware.json` (substituto `br.kit.botoes`,
  `remocao_autorizada` do dia): `python3 scripts/lote-pacotes.py META-instagram` (simulação), `--aplicar` (desativa),
  `--remover` (`pm uninstall -k --user 0`). Desfazer: `python3 scripts/lote-pacotes.py META-instagram --restaurar`.
- Atalho: alias `.WebInstagram` dos Botões (`apps/botoes/gerar_manifesto.py`, meta-data `url` = instagram.com), abre no
  Cromite, sem as permissões e a coleta do app (câmera, contatos, localização em segundo plano). Ícone pixel em
  `scripts/icones_desenho.py` (mesmo desenho do app); depois de mudar ícone: `icones-univo.py exportar/gerar/pacote`,
  instalar `diagnostico/icones-Univo/icones-Univo.apk`, `lawnchair-alfabetico.py --incluir-faltando --so-incluir --aplicar`.
- Conferir: `am start -n br.kit.botoes/.WebInstagram` deixa o Cromite na frente com instagram.com; o ícone fica na
  página 2 da tela inicial, em ordem alfabética.

## Trabalho a distância, auditoria e consertos de 10/12/2026 [testado no A12] (detalhe: `memoria/AUDITORIA-10-12.md`)
- **Conferir se dá para trabalhar longe (dados móveis):** no PC `python3 scripts/remoto-prontidao.py` (só lê; Hermes:
  `projetos.py rodar android-casa remoto-prontidao`). Duas vias: adb pela Tailscale do app (o `adb-auto` troca sozinho em
  até 30 s) e, se o adb cair, `ssh a12` (Termux pela Tailscale do cofre, só chave; de lá `cel ...`). A 5555 volta no boot
  pelo `/data/adb/service.d/50-adb-wifi.sh` (root).
- **Modo banco** só entra com a TELA de um app sensível (serviço/broadcast/provider não contam: o e-Título sobe serviço a
  cada boot). Log: `/data/adb/a12-modo-banco.log` (root); telemetria: eventos `modo_banco`. Teste: `test_modo_banco.py`.
- **Widget Painel Univo:** arrastar para cima/baixo troca a página (sem toque; os dois toques apagam fora do widget). Só
  atualiza com a tela inicial na frente.
- **Servidor do celular na DMZ:** `cel rede local` diz "sim" no cabo da DMZ quando o aval do PC (`/data/local/tmp/univo-servidor.aval`)
  tem até 300 s; o PC manda a DMZ como `vizinhas` em `/v1/rede-local` da ponte. Religar à mão: `cel servidor ligar` (~2,5 min).
- **univo-core no Termux** tenta `codigo`/`rapido`/`auditoria` em 127.0.0.1:20128 (o `ia` abre) e, sem ele, o mesmo combo
  direto no PC pela Tailscale (`codigo-pc`...). Testar: `univo -m rapido --sem-mcp -p "Responda apenas OK"`.
- **Termux:Boot:** roda TODO arquivo de `~/.termux/boot`, até oculto: reserva de script vai para `~/.termux/boot-reservas`.
  O `iniciar-a12` tem trava `flock` (`~/.cache/saida/boot.trava`). Conferir: `grep "boot: inicio" ~/.cache/saida/boot.log | tail`
  (uma linha por boot).
- **Lanterna com a câmera aberta (dashcam):** o volume + é da câmera (grava/para); luz = flash "Lanterna" do Open Camera.
