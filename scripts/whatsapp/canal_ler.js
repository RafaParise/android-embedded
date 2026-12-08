// SO LEITURA (07/12/2026, PEDIDOS-07-12 P5): le um CANAL (conteudo publico) ja aberto e devolve as publicacoes,
// subindo a conversa em ritmo de pessoa (uma tela por vez, com pausa) ate `quantas` publicacoes ou `rolagens` passos.
// O WhatsApp Web usa lista VIRTUAL: so as linhas na tela tem texto; por isso leio a cada passo e junto tudo.
// Uso: node cdp.mjs clicar-titulo "NOME"  e depois  ARGS='["NOME", 40, 30]' node cdp.mjs arq canal_ler.js
// Devolve {canal, total, publicacoes:[{quando, texto}]} da mais antiga para a mais nova. Canal nao tem dado de aluno;
// grupos e conversas usam outro leitor (so contagens).
(async (nome, quantas, rolagens) => {
  const esp = ms => new Promise(r => setTimeout(r, ms + Math.floor(Math.random() * 400)));
  const limpa = s => (s || '').replace(/‎/g, '').replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
  const semEmoji = x => x.replace(/[\p{Extended_Pictographic}\uFE0F\u200d]/gu, '').trim();
  if (!semEmoji(document.querySelector('#main header')?.innerText || '').includes(semEmoji(nome))) return { erro: `abra o canal antes: ${nome}` };
  const rolavel = [...document.querySelectorAll('#main div')]
    .filter(d => d.scrollHeight > d.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(d).overflowY))
    .sort((a, b) => b.querySelectorAll('[role=row]').length - a.querySelectorAll('[role=row]').length)[0]
    // conversa curta (cabe na tela, sem rolagem): leio so o que esta visivel
    || { scrollTop: 0, scrollHeight: 0, clientHeight: 0 };
  const vistas = new Map();
  const colher = () => {
    for (const r of document.querySelectorAll('#main [role=row]')) {
      const pre = limpa(r.querySelector('[data-pre-plain-text]')?.getAttribute('data-pre-plain-text'));
      const t = r.querySelector('.copyable-text span.selectable-text, span.selectable-text');
      const texto = limpa(t ? t.innerText : '');
      if (!pre || texto.length < 4) continue;
      const chave = pre + '|' + texto.slice(0, 80);
      if (!vistas.has(chave)) vistas.set(chave, { quando: pre.replace(/\].*$/, ']'), texto });
    }
  };
  rolavel.scrollTop = rolavel.scrollHeight;
  await esp(1500);
  colher();
  for (let i = 0; i < rolagens && vistas.size < quantas; i++) {
    if (rolavel.scrollTop <= 0) {
      // no topo o WhatsApp carrega as mais antigas: espero; se nada chegou, acabou o que ha para ler
      const antes = rolavel.scrollHeight;
      await esp(3000);
      if (rolavel.scrollHeight <= antes) break;
      colher();
      continue;
    }
    rolavel.scrollTop = Math.max(0, rolavel.scrollTop - Math.floor(rolavel.clientHeight * 0.8));
    await esp(1200);
    colher();
  }
  const quandoNum = q => { const m = q.match(/(\d{1,2}):(\d{2}), (\d{2})\/(\d{2})\/(\d{4})/); return m ? `${m[5]}${m[4]}${m[3]}${m[1].padStart(2, '0')}${m[2]}` : ''; };
  const pubs = [...vistas.values()].sort((a, b) => quandoNum(a.quando).localeCompare(quandoNum(b.quando)));
  return { canal: nome, total: pubs.length, publicacoes: pubs.slice(-quantas) };
})
