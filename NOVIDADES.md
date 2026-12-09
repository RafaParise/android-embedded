# Novidades

A versão mais nova fica no topo. O pacote de cada versão está em
[Releases](https://github.com/RafaParise/android-embedded/releases).

## 2026.12.09 — um mês de uso de verdade, tudo SEM root

Tudo abaixo funciona num Galaxy A12 sem root (o root virou um projeto à parte). 391 mudanças desde a primeira versão:

- **Botões** (app próprio, sem Gradle): painel de ações em pixel art, lanterna, trava de toque com chave de arrastar,
  atalhos web que abrem no app certo (Outlook/OneDrive no Ordoc; Google e Teams no navegador), aguarde do tamanho da ação.
- **Tela inicial organizada por script**: Lawnchair em ordem alfabética 4x5, dock fixo, ícones pixel desenhados por código
  (mais de 80) e o ordenador que encaixa app novo sem sobrepor.
- **Navegador**: Cromite como padrão (metade da CPU e 35% menos RAM que o Fennec, medido no aparelho), histórico migrado.
- **Modo banco**: quando um app de banco ou documento abre, a acessibilidade e a depuração saem do caminho e voltam ao
  fechar (provado com Mercado Pago e outros).
- **ADB sozinho** (`adb-auto`): a depuração pula entre cabo, rede local e Tailscale sem derrubar a conexão viva.
- **Segunda tela e TV**: Moonlight pelo cabo ou Tailscale, tela invisível para a IA usar um app em paralelo, TV sem fio
  em 16:9 sem barras.
- **Modo jogo**: pausa telemetria e vigias; jogos do celular visíveis no ARENA do PC por atalhos, sem duplicar.
- **Univo** (IA do celular): painel novo, persona única com o PC, prestação de contas das lições, fotos viram vídeo no
  próprio aparelho, nunca inventa fonte (preço sem pesquisa sai como palpite).
- **Gerente do cartão SD**: leva downloads ao cartão em ciclos leves, nunca com a câmera aberta nem fora da tomada.
- **Rede**: saída pelo PC com autocura (pausa sozinha em rede que bloqueia), receitas do AdGuard DNS, GPS devolvido
  ao aparelho (dois pacotes de localização saíram da lista de limpeza: sem eles o GPS não fixava).
- **Segurança**: cofre de senhas próprio com cópias conferidas por SHA-256, Bitwarden do F-Droid, download do F-Droid
  conferido, revisão de segurança dos scripts.
- **Porte para Linux**: tudo o que rodava no PC Windows roda no PC Linux (Bazzite).
- Lições aprendidas e o que deu errado ficam em `memoria/RECEITAS-ANDROID.md` e nas lições do Univo.

## 2026.11.05 — primeira versão pública

O trabalho de 27/10 a 05/11/2026 num Galaxy A12 de verdade, aberto para todo mundo:

- **Faxina segura** em lotes, com substitutos livres (Fossify, HeliBoard, Fennec, Organic Maps...),
  lista de protegidos e desfazer (`lote-pacotes.py`).
- **Painel de saúde** (`saude.py`) e **auditoria** de mais de 150 itens (`auditoria.py`).
- **Univo, a IA do celular**: Qwen Code no Termux com personalidade, memória local no cartão SD,
  receitas offline e o `cel` para ler a tela e tocar nos botões de qualquer app, com travas para o
  irreversível.
- **Sem cabo, de qualquer lugar**: Tailscale, ADB pela porta 5555, ponte do PC com lista fechada de ações.
- **Segunda tela** nos dois sentidos, **webcam** do celular e **saída de internet pelo PC** com guarda.
- **Papel de parede rolante** (app próprio de 21 KB, com o APK nesta versão) e **tela apagada sem
  bloquear**.
- **Ditado sem nuvem**: WhisperIME no celular, com a tecla de microfone do teclado, e Handy no PC.
- **Antivírus `guarda`** com o ClamAV do PC, quarentena que nunca apaga.
- Mais de 1.600 testes automáticos, que rodam no GitHub a cada envio.
