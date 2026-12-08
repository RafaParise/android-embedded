// cdp.mjs - liga na aba do WhatsApp Web do Navegador do Claude (Chromium, 127.0.0.1:9222) e roda JS na pagina.
// "Acesso humano" (memoria/WHATSAPP-AUTOMACAO.md): uma acao por vez, pausas, nada em paralelo; a sessao e a do Rafael.
//   node cdp.mjs arq ARQUIVO.js   (argumentos JSON em ARGS)      node cdp.mjs eval "js"
import { readFileSync } from 'node:fs';
const PORTA = process.env.CDP_PORTA || 9222;
const lista = await (await fetch(`http://127.0.0.1:${PORTA}/json/list`)).json();
const p = lista.find(t => t.type === 'page' && /web\.whatsapp\.com/.test(t.url));
if (!p) { console.log(JSON.stringify({ erro: 'WhatsApp Web nao esta aberto (navegador-claude abrir https://web.whatsapp.com/)' })); process.exit(2); }
const ws = new WebSocket(p.webSocketDebuggerUrl); await new Promise(r => (ws.onopen = r));
let id = 0; const pend = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
const env = (method, params = {}) => new Promise(ok => { const i = ++id; pend.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
await env('Page.setWebLifecycleState', { state: 'active' });
await env('Emulation.setFocusEmulationEnabled', { enabled: true });
const [cmd, alvo] = process.argv.slice(2);
if (cmd === 'clicar-titulo' || cmd === 'clicar-botao') {  // clique de MOUSE real (o WhatsApp ignora click() de JS)
  // clicar-titulo: item com span[title=alvo] (conversa, canal); clicar-botao: botao/aba cujo rotulo (1a linha ou aria-label) = alvo
  const q = cmd === 'clicar-titulo'
    ? `(()=>{const s=[...document.querySelectorAll('span[title]')].find(x=>x.getAttribute('title')===${JSON.stringify(alvo)});`
    : `(()=>{const s=[...document.querySelectorAll('button,[role=tab],[role=button]')].find(b=>((b.innerText||'').trim().split('\\n')[0]===${JSON.stringify(alvo)})||b.getAttribute('aria-label')===${JSON.stringify(alvo)});`;
  const q2 = q + `
    if(!s) return null; s.scrollIntoView({block:'center'}); const r=s.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2};})()`;
  const pos = (await env('Runtime.evaluate', { expression: q2, returnByValue: true })).result?.result?.value;
  if (!pos) { console.log(JSON.stringify({ erro: 'nao achei: ' + alvo })); process.exit(1); }
  await new Promise(r => setTimeout(r, 400 + Math.random() * 300));
  for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased'])
    await env('Input.dispatchMouseEvent', { type, x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
  console.log(JSON.stringify({ clicado: alvo })); process.exit(0);
}
const src = cmd === 'arq' ? `(${readFileSync(alvo, 'utf8')})(${JSON.parse(process.env.ARGS || '[]').map(a => JSON.stringify(a)).join(', ')})` : alvo;
const r = await env('Runtime.evaluate', { expression: src, awaitPromise: true, returnByValue: true });
console.log(JSON.stringify(r.result?.result?.value ?? r.result?.exceptionDetails?.exception?.description ?? null, null, 1));
process.exit(0);
