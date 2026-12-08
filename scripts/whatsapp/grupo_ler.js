// SO LEITURA (07/12/2026, PEDIDOS-07-12 P5): le um GRUPO ja aberto (node cdp.mjs clicar-titulo "NOME"), subindo a conversa
// tela a tela com pausas (lista virtual), ate `dias` dias para tras ou `rolagens` passos.
//   modo "comunicados": devolve {data, hora, texto} ANONIMIZADO aqui na pagina (sem autor; telefone, e-mail e @mencao
//                       trocados); o resumo e feito pelo modelo LOCAL (whatsapp.py), nunca pela nuvem.
//   modo "contar":      devolve {data, hora, tipo, autor, arquivo} SEM texto; o whatsapp.py so imprime contagens e grava
//                       autor/arquivo num arquivo local fora do git (nomes de aluno nunca vao a IA, memoria ou commit).
(async (nome, modo, dias, rolagens) => {
  const esp = ms => new Promise(r => setTimeout(r, ms + Math.floor(Math.random() * 500)));
  const limpa = s => (s || '').replace(/[‎‏]/g, '').replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
  const semEmoji = x => x.replace(/[\p{Extended_Pictographic}\uFE0F\u200d]/gu, '').trim();
  if (!semEmoji(document.querySelector('#main header')?.innerText || '').includes(semEmoji(nome))) return { erro: `abra o grupo antes: ${nome}` };
  const rolavel = [...document.querySelectorAll('#main div')]
    .filter(d => d.scrollHeight > d.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(d).overflowY))
    .sort((a, b) => b.querySelectorAll('[role=row]').length - a.querySelectorAll('[role=row]').length)[0]
    // conversa curta (cabe na tela, sem rolagem): leio so o que esta visivel
    || { scrollTop: 0, scrollHeight: 0, clientHeight: 0 };

  const hoje = new Date(); hoje.setHours(12, 0, 0, 0);
  const dd = d => `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
  const SEMANA = ['DOMINGO', 'SEGUNDA-FEIRA', 'TERÇA-FEIRA', 'QUARTA-FEIRA', 'QUINTA-FEIRA', 'SEXTA-FEIRA', 'SÁBADO'];
  const dataDoSeparador = t => {
    const s = t.toUpperCase().trim();
    if (/^\d{2}\/\d{2}\/\d{4}$/.test(s)) return s;
    if (s === 'HOJE') return dd(hoje);
    if (s === 'ONTEM') { const d = new Date(hoje); d.setDate(d.getDate() - 1); return dd(d); }
    const w = SEMANA.indexOf(s);
    if (w >= 0) { const d = new Date(hoje); let k = (hoje.getDay() - w + 7) % 7; if (k === 0) k = 7; d.setDate(d.getDate() - k); return dd(d); }
    return '';
  };
  const anonimiza = s => s
    .replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[e-mail]')
    .replace(/@\S+/g, '@[pessoa]')
    .replace(/\+?\d[\d\s().-]{7,}\d/g, '[telefone]');

  // sequencia global (mais antiga primeiro) de chaves: "S:<data>" (separador) ou id da mensagem
  const G = []; const info = new Map();
  const passo = () => {
    const S = [];
    for (const r of document.querySelectorAll('#main [role=row]')) {
      const txt = limpa(r.innerText);
      const idEl = r.querySelector('[data-id]');
      if (!idEl) {
        const d = dataDoSeparador(txt);
        if (d) S.push('S:' + d);
        continue;
      }
      const id = idEl.getAttribute('data-id');
      S.push(id);
      if (info.has(id)) continue;
      const pre = limpa(r.querySelector('[data-pre-plain-text]')?.getAttribute('data-pre-plain-text'));
      const m = pre.match(/^\[(\d{1,2}:\d{2}), (\d{2}\/\d{2}\/\d{4})\] ([^:]*):/);
      const hora = m ? m[1] : ([...r.querySelectorAll('span')].map(s => s.textContent).find(x => /^\d{1,2}:\d{2}$/.test(x || '')) || '');
      const doc = r.querySelector('[data-icon^="document"], [data-icon*="doc-"], [title$=".pdf" i], [title$=".docx" i], [title$=".doc" i], [title$=".pptx" i], [title$=".xlsx" i], [title$=".zip" i]');
      const tipo = doc ? 'documento'
        : r.querySelector('[data-icon*="audio"], [data-icon*="ptt"], [aria-label*="áudio" i]') ? 'audio'
        : r.querySelector('[data-icon*="video"], [data-icon="media-play"]') ? 'video'
        : [...r.querySelectorAll('img')].some(i => /^blob:|^data:image/.test(i.src) && i.naturalWidth > 80) ? 'imagem'
        : r.querySelector('.copyable-text, span.selectable-text') ? 'texto' : 'outro';
      const autorVisivel = limpa(r.querySelector('[aria-label][role=button] span[dir=auto], span[dir=auto][aria-label]')?.textContent);
      const t = r.querySelector('span.selectable-text');
      info.set(id, {
        data: m ? m[2] : '', hora, tipo, enviada: id.startsWith('true_'),
        autor: m ? m[3] : autorVisivel,
        arquivo: doc ? limpa(doc.getAttribute('title') || doc.closest('[role=row]')?.querySelector('[title]')?.getAttribute('title')) : '',
        texto: t ? limpa(t.innerText) : ''
      });
    }
    // junta S (ordem da tela) em G: o que vem antes do 1o ja conhecido entra no comeco
    let k = S.findIndex(x => G.includes(x));
    if (k < 0) { G.unshift(...S.filter(x => !G.includes(x))); return; }
    G.unshift(...S.slice(0, k).filter(x => !G.includes(x)));
    let pos = G.indexOf(S[k]);
    for (const x of S.slice(k + 1)) { const j = G.indexOf(x); if (j >= 0) pos = j; else { G.splice(pos + 1, 0, x); pos++; } }
  };
  const limite = new Date(hoje); limite.setDate(limite.getDate() - dias);
  const antiga = () => { const s = G.find(x => x.startsWith('S:')); if (!s) return false; const [d, mm, a] = s.slice(2).split('/'); return new Date(+a, +mm - 1, +d, 12) < limite; };

  rolavel.scrollTop = rolavel.scrollHeight; await esp(1500); passo();
  for (let i = 0; i < rolagens && !antiga(); i++) {
    if (rolavel.scrollTop <= 0) { const h = rolavel.scrollHeight; await esp(3000); if (rolavel.scrollHeight <= h) break; passo(); continue; }
    rolavel.scrollTop = Math.max(0, rolavel.scrollTop - Math.floor(rolavel.clientHeight * 0.8));
    await esp(1300); passo();
  }
  // data de cada mensagem = a dela (texto) ou a do separador anterior na sequencia
  let atual = ''; const msgs = [];
  for (const x of G) {
    if (x.startsWith('S:')) { atual = x.slice(2); continue; }
    const m = info.get(x); if (!m) continue;
    const data = m.data || atual;
    const [d, mm, a] = (data || '01/01/1970').split('/');
    if (new Date(+a, +mm - 1, +d, 12) < limite) continue;
    if (modo === 'contar') msgs.push({ data, hora: m.hora, tipo: m.tipo, enviada: m.enviada, autor: m.autor, arquivo: m.arquivo });
    else if (m.texto) msgs.push({ data, hora: m.hora, tipo: m.tipo, texto: anonimiza(m.texto) });
  }
  return { grupo: nome, modo, dias, total: msgs.length, mensagens: msgs };
})
