#!/data/data/com.termux/files/usr/bin/python3
"""univo-chat - o servidor do app do Univo (pedido do Rafael, 03/12/2026: "um aplicativo em pixel art programado muito simples
para eu usar o Univo, enviar fotos, videos e arquivos de programacao, com historico, como um Claude chat com a personalidade do Univo").

  python3 servidor.py            sobe em 127.0.0.1:20150 (so o proprio celular alcanca)
  python3 servidor.py --teste    sobe e sai (confere banco e pastas)

Cerebro: OmniRoute do PC pela Tailscale (UC_PC, chave OMNIROUTE_API_KEY de ~/.qwen/.env); PC fora e reserva pronta
(~/.omniroute/pronto) -> OmniRoute do celular (127.0.0.1:20129, chave ~/.omniroute/cliente-local.key), ligado sob demanda e
desligado depois de 10 min sem uso. Personalidade: as secoes "Quem voce e", "A persona do Univo", "Professor e duvidas" e
"Privacidade" do ~/.qwen/QWEN.md (fonte unica; muda junto). Historico e anexos: ~/univo-chat (fora do git, so no celular).
Seguranca: so 127.0.0.1; toda chamada /api exige o cabecalho X-Univo: 1 e Host 127.0.0.1/localhost (pagina da internet aberta no
navegador do celular nao consegue usar o servidor). Sem dado de aluno: o aviso fica na tela do app.
"""
import base64
import json
import mimetypes
import os
import re
import sqlite3
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
HOME = Path(os.environ.get("HOME", "/data/data/com.termux/files/home"))
PORTA = int(os.environ.get("UC_PORTA", "20150"))
DADOS = Path(os.environ.get("UC_DADOS", str(HOME / "univo-chat")))
PC = os.environ.get("UC_PC", "100.64.0.1:20128")
LOCAL = os.environ.get("UC_LOCAL", "127.0.0.1:20129")
ENV_PC = Path(os.environ.get("UC_CHAVE_PC", str(HOME / ".qwen" / ".env")))
CHAVE_LOCAL = Path(os.environ.get("UC_CHAVE_LOCAL", str(HOME / ".omniroute" / "cliente-local.key")))
PRONTO = Path(os.environ.get("UC_PRONTO", str(HOME / ".omniroute" / "pronto")))
# 08/12/2026 (pedido do Rafael: "o chat e o univo do Termux devem ser um so"): as sessoes do univo-core (o `univo` do Termux)
# aparecem no chat como "Terminal: ..." e a conversa do chat que foi ao Termux vira a sessao chat-<id>.jsonl, que continua
# tanto no app quanto no Termux (`univo --retomar chat-<id>`).
SESSOES = Path(os.environ.get("UC_SESSOES", str(HOME / ".local" / "share" / "univo-core" / "sessoes")))
RE_ENVELOPE = re.compile(r"^\[Pedido do Rafael pelo Univo Chat[^\n]*\]\n\n", re.S)
QWEN_MD = Path(os.environ.get("UC_QWEN", str(HOME / ".qwen" / "QWEN.md")))
MEMORIA = Path(os.environ.get("UC_MEMORIA", str(HOME / "kit" / "memoria" / "topicos")))  # a memoria local do Univo (comando memoria)
# 05/12/2026: o chat le o que o `ia` ja le: o ajuste de humor e as licoes (as do Claude valem mais). Fim de cada topico, com teto.
TOPICOS_CHAT = (("personalidade", "Ajuste de personalidade guardado (vale o ultimo)", 600),
                ("licoes", "Suas licoes (erros ja corrigidos)", 1500),
                ("pc-licoes-Univo", "Licoes do Claude Code (valem mais que a sua opiniao)", 2500))
DIAS = ("segunda-feira", "terca-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sabado", "domingo")
MODELO = os.environ.get("UC_MODELO", "codigo")
MODELO_DIA = os.environ.get("UC_MODELO_DIA", "rapido")   # 05/12: pergunta do dia a dia (medido: rapido 12 s x codigo 20 s)
MODELO_AULAS = os.environ.get("UC_MODELO_AULAS", "aulas")  # 05/12: plano de aula, atividade, texto, e-mail (o combo feito para isso)
RESERVAS_COMBO = ("rapido", "aulas", "codigo")
RESERVAS_CELULAR = ("rapido", "codigo")                    # os combos que a reserva do celular tem (05/12: aulas = 400)            # 429/5xx de um combo: tenta os outros antes da reserva do celular
MODELO_VISAO = os.environ.get("UC_MODELO_VISAO", "gemini/gemini-3.8-flash")
OMNI_LOCAL = os.environ.get("UC_OMNI_LOCAL", str(HOME / "bin" / "omni-local"))
LIMITE_PEDIDO = 40 * 1024 * 1024        # 40 MB por mensagem (base64 inclusive)
LIMITE_TEXTO_ANEXO = 60 * 1024          # arquivo de texto/codigo entra inteiro ate 60 KB
LIMITE_MIDIA_MODELO = 15 * 1024 * 1024  # imagem/audio/video ate 15 MB vai ao modelo
HISTORICO = 20                          # mensagens anteriores mandadas ao modelo
SECOES = ("## Quem você é", "### A persona do Univo", "## Professor e dúvidas", "## Privacidade")
TEXTO = {".py", ".js", ".ts", ".java", ".kt", ".c", ".h", ".cpp", ".rs", ".go", ".sh", ".ps1", ".cmd", ".bat", ".html", ".css",
         ".json", ".xml", ".yml", ".yaml", ".toml", ".ini", ".conf", ".md", ".txt", ".csv", ".sql", ".lua", ".gd", ".php", ".rb",
         ".kcm", ".properties", ".gradle", ".cs", ".swift", ".dart", ".vue", ".svelte", ".tsx", ".jsx", ".log"}
AUDIO = {".mp3": "mp3", ".wav": "wav", ".ogg": "ogg", ".m4a": "m4a", ".aac": "aac", ".flac": "flac", ".opus": "ogg"}

_trava_local = threading.Lock()
_desligar = None


# ---------- banco ----------
def banco():
    DADOS.mkdir(parents=True, exist_ok=True)
    os.chmod(DADOS, 0o700)
    c = sqlite3.connect(str(DADOS / "conversas.db"), timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript("""
      CREATE TABLE IF NOT EXISTS conversas (id INTEGER PRIMARY KEY, titulo TEXT, criada REAL, atualizada REAL);
      CREATE TABLE IF NOT EXISTS mensagens (id INTEGER PRIMARY KEY, conversa INTEGER, papel TEXT, texto TEXT,
                                            anexos TEXT DEFAULT '[]', quando REAL, cerebro TEXT DEFAULT '');""")
    if "sessao" not in {r[1] for r in c.execute("PRAGMA table_info(conversas)")}:
        c.execute("ALTER TABLE conversas ADD COLUMN sessao TEXT DEFAULT ''")
        c.commit()
    return c


def sessao_da_conversa(c, cid):
    """Arquivo de sessao do univo-core ligado a conversa (cria o nome chat-<id>.jsonl na primeira vez)."""
    r = c.execute("SELECT sessao FROM conversas WHERE id=?", (cid,)).fetchone()
    if r and r["sessao"]:
        return Path(r["sessao"])
    arq = SESSOES / f"chat-{cid}.jsonl"
    c.execute("UPDATE conversas SET sessao=? WHERE id=?", (str(arq), cid))
    return arq


def _mensagens_da_sessao(arq):
    """So o que o Rafael e o Univo disseram (sem ferramentas nem o envelope do app)."""
    saida = []
    try:
        linhas = arq.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return saida
    for l in linhas:
        try:
            d = json.loads(l)
        except ValueError:
            continue
        txt = d.get("content") if isinstance(d, dict) else None
        if not isinstance(txt, str) or not txt.strip():
            continue
        if d.get("role") == "user":
            saida.append(("rafael", RE_ENVELOPE.sub("", txt).strip()))
        elif d.get("role") == "assistant":
            saida.append(("univo", txt.strip()))
    return saida


def importar_sessoes_terminal(c):
    """Espelha as sessoes do Termux (fora as chat-*) como conversas "Terminal: ..."; refaz so a que cresceu."""
    if not SESSOES.is_dir():
        return
    for arq in sorted(SESSOES.glob("*.jsonl"))[-100:]:
        if arq.name.startswith("chat-"):
            continue
        try:
            mtime = arq.stat().st_mtime
        except OSError:
            continue
        r = c.execute("SELECT id, atualizada FROM conversas WHERE sessao=?", (str(arq),)).fetchone()
        if r and (r["atualizada"] or 0) >= mtime:
            continue
        msgs = _mensagens_da_sessao(arq)
        if not msgs:
            continue
        if r:
            cid = r["id"]
            c.execute("DELETE FROM mensagens WHERE conversa=?", (cid,))
        else:
            primeira = next((t for p, t in msgs if p == "rafael"), "sessao")
            cid = c.execute("INSERT INTO conversas (titulo, criada, atualizada, sessao) VALUES (?,?,?,?)",
                            ("Terminal: " + primeira[:50], mtime, mtime, str(arq))).lastrowid
        c.executemany("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro) VALUES (?,?,?,?,?)",
                      [(cid, p, t, mtime, "univo-core") for p, t in msgs])
        c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (mtime, cid))
    c.commit()


def nome_seguro(nome):
    nome = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(nome or "arquivo"))[:80].strip("._") or "arquivo"
    return nome


# ---------- personalidade ----------
def personalidade(caminho=None):
    """So as secoes de jeito de ser do QWEN.md (a fonte unica da persona)."""
    caminho = Path(caminho or QWEN_MD)
    try:
        linhas = caminho.read_text(encoding="utf-8").splitlines()
    except OSError:
        return "Voce e o Univo, o assistente do Rafael (professor da SEDUC-SP). Responda em portugues do Brasil, direto e honesto."
    saida, dentro, nivel = [], False, 0
    for l in linhas:
        m = re.match(r"^(#+) ", l)
        if m:
            if any(l.startswith(s) for s in SECOES):
                dentro, nivel = True, len(m.group(1))
            elif dentro and len(m.group(1)) <= nivel:
                dentro = False
        if dentro:
            saida.append(l)
    base = "\n".join(saida).strip()
    return base + "\n\n" + neste_app() + memoria_do_univo()


def neste_app(agora=None):
    """O que o modelo nao sabe sozinho: a data de hoje e o que este app faz (05/12/2026)."""
    t = time.localtime(agora)
    return ("## Neste app\n"
            f"Hoje e {DIAS[t.tm_wday]}, {t.tm_mday:02d}/{t.tm_mon:02d}/{t.tm_year}, {t.tm_hour:02d}:{t.tm_min:02d} (horario do celular, Brasilia).\n"
            "Voce conversa pelo app do Univo no celular (chat com historico). O Rafael pode anexar foto, print, video (chega como "
            "quadros + audio), audio, PDF, Word/Excel/PowerPoint/LibreOffice e codigo: o conteudo vem no proprio pedido. Aqui voce "
            "NAO roda comandos no celular: o que precisar do aparelho, diga o comando `cel ...` ou mande ele abrir o `ia`. "
            "A resposta aparece enquanto voce escreve: comece pelo que importa. Nunca peca nem guarde nome ou nota de aluno.")


def memoria_do_univo(pasta=None):
    """O fim de cada topico da memoria local (personalidade, licoes); vazio se a memoria nao existir."""
    pasta = Path(pasta or MEMORIA)
    partes = []
    for nome, titulo, teto in TOPICOS_CHAT:
        try:
            texto = (pasta / f"{nome}.md").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if texto:
            partes.append(f"### {titulo}\n" + (texto[-teto:] if len(texto) > teto else texto))
    return ("\n\n## Da sua memoria (local, do celular)\n" + "\n\n".join(partes)) if partes else ""


# ---------- anexos -> conteudo do modelo ----------
def partes_do_anexo(caminho, nome, mime):
    """Lista de partes no formato OpenAI para um anexo guardado."""
    ext = Path(nome).suffix.lower()
    tam = caminho.stat().st_size
    if (mime or "").startswith("image/") and tam <= LIMITE_MIDIA_MODELO:
        dado = base64.b64encode(caminho.read_bytes()).decode()
        return [{"type": "image_url", "image_url": {"url": f"data:{mime};base64,{dado}"}}], True
    if ext in AUDIO and tam <= LIMITE_MIDIA_MODELO:
        dado = base64.b64encode(caminho.read_bytes()).decode()
        return [{"type": "input_audio", "input_audio": {"data": dado, "format": AUDIO[ext]}}], True
    if ext in TEXTO or (mime or "").startswith("text/"):
        bruto = caminho.read_bytes()[:LIMITE_TEXTO_ANEXO]
        corte = "" if tam <= LIMITE_TEXTO_ANEXO else f"\n[... cortado: o arquivo tem {tam} bytes, mandei os primeiros {LIMITE_TEXTO_ANEXO}]"
        return [{"type": "text", "text": f"Arquivo anexado `{nome}`:\n```\n{bruto.decode('utf-8', 'replace')}\n```{corte}"}], False
    # 05/12/2026 (fase 2, "como o Claude chat"): video vira quadros + audio; PDF e documentos de escritorio viram texto
    if (mime or "").startswith("video/") or ext in VIDEO:
        p = partes_do_video(caminho, nome)
        if p:
            return p, True
    if ext == ".pdf" or mime == "application/pdf":
        p = partes_do_pdf(caminho, nome)
        if p:
            return p, any(x["type"] == "image_url" for x in p)
    if ext in ESCRITORIO:
        t = texto_de_escritorio(caminho, ext)
        if t.strip():
            return [{"type": "text", "text": _texto_anexo(nome, t)}], False
    return [{"type": "text", "text": f"[Anexo `{nome}` ({mime or 'tipo desconhecido'}, {tam} bytes) guardado no celular; "
                                     "nao consegui ler o conteudo dele para mandar ao modelo.]"}], False


# ---------- leitura de video, PDF e documentos (fase 2) ----------
VIDEO = {".mp4", ".mkv", ".webm", ".3gp", ".mov", ".avi", ".m4v"}
ESCRITORIO = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
QUADROS_VIDEO = 8           # quadros espalhados pelo video (cada um ate 640 px)
AUDIO_VIDEO_S = 600         # ate 10 min do audio do video vai ao modelo (mp3 mono 32 kbps ~ 2,4 MB)
PAGINAS_PDF_IMAGEM = 4      # PDF escaneado (sem texto): as primeiras paginas vao como imagem


def rodar(cmd, limite=180, cwd=None):
    """Roda um programa do Termux e devolve (codigo, saida). Popen: o conftest dos testes bloqueia subprocess.run."""
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             cwd=str(cwd) if cwd else None)
    except OSError as e:
        return 1, str(e)
    try:
        saida, _ = p.communicate(timeout=limite)
        return p.returncode, saida.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as e:
        p.kill()
        return 1, str(e)


def _texto_anexo(nome, t):
    t = t.strip()
    corte = "" if len(t) <= LIMITE_TEXTO_ANEXO else f"\n[... cortado: {len(t)} caracteres, mandei os primeiros {LIMITE_TEXTO_ANEXO}]"
    return f"Conteudo do arquivo anexado `{nome}`:\n```\n{t[:LIMITE_TEXTO_ANEXO]}\n```{corte}"


def _imagem(arquivo, mime="image/jpeg"):
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(arquivo.read_bytes()).decode()}"}}


def _tmp():
    d = DADOS / "tmp" / f"{os.getpid()}-{time.time_ns()}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _limpar(d):
    for f in sorted(d.glob("**/*"), reverse=True):
        f.unlink() if f.is_file() else f.rmdir()
    d.rmdir()


def partes_do_video(caminho, nome):
    """QUADROS_VIDEO quadros espalhados + o audio (mp3) para o modelo de visao; None sem ffmpeg ou se falhar."""
    cod, s = rodar(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(caminho)], 60)
    try:
        dur = float(s.strip().splitlines()[0])
    except (ValueError, IndexError):
        return None
    d = _tmp()
    try:
        passo = max(dur / QUADROS_VIDEO, 0.5)
        rodar(["ffmpeg", "-v", "error", "-i", str(caminho), "-vf", f"fps=1/{passo:.3f},scale='min(640,iw)':-2",
               "-frames:v", str(QUADROS_VIDEO), "-q:v", "5", str(d / "q%02d.jpg")], 300)
        quadros = sorted(d.glob("q*.jpg"))
        cod_a, _ = rodar(["ffmpeg", "-v", "error", "-i", str(caminho), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k",
                          "-t", str(AUDIO_VIDEO_S), str(d / "audio.mp3")], 300)
        audio = d / "audio.mp3"
        if not quadros and not (cod_a == 0 and audio.exists()):
            return None
        partes = [{"type": "text", "text": f"Video anexado `{nome}` ({dur:.0f} s): seguem {len(quadros)} quadros em ordem"
                                           f" (um a cada {passo:.1f} s)" + (" e o audio." if audio.exists() and audio.stat().st_size > 1000 else ", sem audio.")}]
        partes += [_imagem(q) for q in quadros]
        if audio.exists() and audio.stat().st_size > 1000:
            partes.append({"type": "input_audio", "input_audio": {"data": base64.b64encode(audio.read_bytes()).decode(), "format": "mp3"}})
        return partes
    finally:
        _limpar(d)


def partes_do_pdf(caminho, nome):
    """Texto do PDF (pdftotext, do poppler); PDF escaneado (sem texto) vai como imagem das primeiras paginas."""
    cod, texto = rodar(["pdftotext", "-layout", "-enc", "UTF-8", str(caminho), "-"], 120)
    if cod == 0 and len(texto.strip()) > 40:
        return [{"type": "text", "text": _texto_anexo(nome, texto)}]
    d = _tmp()
    try:
        rodar(["pdftoppm", "-jpeg", "-r", "90", "-l", str(PAGINAS_PDF_IMAGEM), str(caminho), str(d / "p")], 180)
        paginas = sorted(d.glob("p*.jpg"))
        if not paginas:
            return None
        return ([{"type": "text", "text": f"PDF anexado `{nome}` sem texto (escaneado): seguem as {len(paginas)} primeiras paginas."}]
                + [_imagem(p) for p in paginas])
    finally:
        _limpar(d)


def texto_de_escritorio(caminho, ext):
    """Texto de .docx/.xlsx/.pptx e .odt/.ods/.odp (sao ZIP com XML) sem programa externo."""
    import xml.etree.ElementTree as ET
    import zipfile
    try:
        z = zipfile.ZipFile(caminho)
    except (zipfile.BadZipFile, OSError):
        return ""
    local = lambda tag: tag.rsplit("}", 1)[-1]

    def ler(nome):
        # seguranca (05/12/2026): parte grande demais (bomba de zip) ou com DTD/entidade (XXE, "billion laughs") e recusada
        if z.getinfo(nome).file_size > 20 * 1024 * 1024:
            raise ValueError("parte grande demais")
        bruto = z.read(nome)
        if b"<!DOCTYPE" in bruto or b"<!ENTITY" in bruto:
            raise ValueError("XML com DTD")
        return ET.fromstring(bruto)

    def paragrafos(nome, para, txt):
        out = []
        for el in ler(nome).iter():
            if local(el.tag) == para:
                out.append("".join(t.text or "" for t in el.iter() if local(t.tag) == txt))
        return out
    with z:
        try:
            nomes = z.namelist()
            if ext == ".docx":
                return "\n".join(paragrafos("word/document.xml", "p", "t"))
            if ext == ".pptx":
                sl = sorted((n for n in nomes if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[0]))
                return "\n\n".join(f"--- slide {i + 1} ---\n" + "\n".join(x for x in paragrafos(n, "p", "t") if x)
                                   for i, n in enumerate(sl))
            if ext == ".xlsx":
                comp = []
                if "xl/sharedStrings.xml" in nomes:
                    for si in ler("xl/sharedStrings.xml"):
                        comp.append("".join(t.text or "" for t in si.iter() if local(t.tag) == "t"))
                saida = []
                for n in sorted(n for n in nomes if re.match(r"xl/worksheets/sheet\d+\.xml$", n)):
                    saida.append(f"--- {n.rsplit('/', 1)[-1][:-4]} ---")
                    for linha in ler(n).iter():
                        if local(linha.tag) != "row":
                            continue
                        cels = []
                        for c in linha:
                            v = next((x.text for x in c.iter() if local(x.tag) in ("v", "t")), "") or ""
                            cels.append(comp[int(v)] if c.get("t") == "s" and v.isdigit() and int(v) < len(comp) else v)
                        saida.append("\t".join(cels))
                return "\n".join(saida)
            if "content.xml" in nomes:  # ODF (LibreOffice): paragrafos e titulos
                raiz = ler("content.xml")
                return "\n".join("".join(el.itertext()) for el in raiz.iter() if local(el.tag) in ("p", "h"))
        except (KeyError, ValueError, ET.ParseError):
            return ""
    return ""


# 05/12/2026 (avaliacao do Univo): mesmo com a regra na personalidade, o modelo inventou "EF15LP08" (codigo de Lingua
# Portuguesa) num plano de Desenvolvimento de Sistemas e chamou de [Provavel]. As duas travas abaixo nao dependem do modelo.
_NOME = r"[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+(?:(?:d[aeo]s?|e)\s+)?[A-ZÀ-Ý][a-zà-ÿ]+)*"
RE_ALUNO_NOME = re.compile(r"\b((?i:alun[oa]s?|estudantes?|filh[oa]s?))(\s+)(" + _NOME + ")")
RE_CODIGO_HABILIDADE = re.compile(r"\b(?:EF\d{2}[A-Z]{2}\d{2}[A-Z]?|EM\d{2}[A-Z]{3}\d{3}|EI\d{2}[A-Z]{2}\d{2})\b")


def mascarar_alunos(texto):
    """'aluno Fulano de Tal' -> 'aluno [ALUNO]' ANTES de ir a IA externa (regra do Rafael: nome de aluno nunca sai do
    aparelho). O historico local guarda o original; so a copia que vai ao modelo e mascarada."""
    return RE_ALUNO_NOME.sub(lambda m: m.group(1) + m.group(2) + "[ALUNO]", texto or "")


def proteger_codigos(resposta, contexto):
    """Codigo de habilidade (BNCC/Curriculo) na resposta que o Rafael nao escreveu vira [CONFERIR: codigo da habilidade]."""
    dados = set(RE_CODIGO_HABILIDADE.findall(contexto or ""))
    r = RE_CODIGO_HABILIDADE.sub(lambda m: m.group(0) if m.group(0) in dados else "[CONFERIR: código da habilidade]",
                                 resposta or "")
    # o modelo as vezes ja embrulha o codigo inventado num [CONFERIR: "..."]: tira o colchete repetido
    return re.sub(r"\[CONFERIR:\s*[“\"']?\[CONFERIR: código da habilidade\]", "[CONFERIR: código da habilidade]", r)


RE_LINHA_HABILIDADE = re.compile(r"(?i)habilidade|bncc|curr[ií]culo|compet[eê]ncia espec[ií]fica")
RE_TEM_FONTE = re.compile(r"(?i)fonte|https?://")


def rebaixar_habilidade_sem_fonte(resposta):
    """06/12/2026 (reavaliacao do Univo): '[Certo] Habilidade (Curriculo Paulista/BNCC...): "Desenvolver..."' sem fonte = texto
    oficial redigido pelo modelo. Na linha que fala de habilidade/BNCC/curriculo, [Certo] sem fonte vira [CONFERIR]."""
    linhas = (resposta or "").split("\n")
    for i, l in enumerate(linhas):
        if "[Certo]" in l and RE_LINHA_HABILIDADE.search(l) and not RE_TEM_FONTE.search(l):
            linhas[i] = l.replace("[Certo]", "[CONFERIR: texto oficial da habilidade]")
    return "\n".join(linhas)


RE_PERGUNTA_PRECO = re.compile(r"(?i)\b(quanto (custa|sai|t[aá])|pre[cç]o|valor|R\$|or[cç]amento)")
RE_GRAU_FORTE = re.compile(r"\[(Certo|Prov[aá]vel)\]")
AVISO_SEM_PESQUISA = ("\n\n[Palpite] Este chat não consulta lojas nem a internet: o valor acima é estimativa. "
                      "Confira no site da loja antes de comprar ou repassar.")


def rebaixar_sem_pesquisa(resposta, pergunta):
    """05/12/2026: perguntado o preco, o modelo escreveu "[Provavel] - Fonte: consulta em lojas em 05/12" sem ter
    pesquisado (o chat nao navega). Pergunta de preco: [Certo]/[Provavel] viram [Palpite] e o aviso vai no fim."""
    if not RE_PERGUNTA_PRECO.search(pergunta or "") or not re.search(r"R\$\s*\d", resposta or ""):
        return resposta
    sem_fonte = re.sub(r"\s*[–-]?\s*Fonte:[^\n]*", "", RE_GRAU_FORTE.sub("[Palpite]", resposta))  # "fonte" que ele nao consultou
    return sem_fonte + AVISO_SEM_PESQUISA


# 05/12/2026 (fase 2 do app): "imagem: ..." / "desenhe ..." gera a imagem no Pollinations (gratuito, sem conta nem chave).
# O pedido sai do celular para esse servico (como o texto vai aos provedores de IA): nome de aluno ja vai mascarado.
RE_PEDIDO_IMAGEM = re.compile(r"(?i)^\s*(?:imagem\s*:|desenh[ea]\b|(?:gere|gera|crie|cria|fa[cç]a|faz)\s+(?:uma\s+|a\s+)?(?:imagem|figura|ilustra[cç][aã]o|desenho)\b(?:\s+(?:de|do|da|com|sobre))?)\s*(.*)$", re.S)
POLLINATIONS = os.environ.get("UC_IMAGEM_URL", "https://image.pollinations.ai/prompt/")


def pedido_de_imagem(texto):
    """-> a descricao da imagem pedida, ou None se nao for pedido de imagem."""
    m = RE_PEDIDO_IMAGEM.match(texto or "")
    if not m:
        return None
    desc = m.group(1).strip(" :.-")
    return desc or None


# 05/12/2026 (fase 2 do app): fotos anexadas + "faca um video" = MP4 1280x720 montado NO CELULAR (ffmpeg do Termux):
# nada sai do aparelho. "N segundos" no pedido muda o tempo de cada foto (1 a 15; padrao 3).
RE_PEDIDO_VIDEO = re.compile(r"(?i)\b(?:fa[cç]a|faz|crie|cria|gere|gera|monte|monta|transforme|transforma)\b.{0,30}\b(?:v[ií]deo|slideshow|clipe)\b")
MAX_FOTOS_VIDEO = 40


def pedido_de_video(texto):
    """-> segundos por foto se o texto pede um video, senao None."""
    if not RE_PEDIDO_VIDEO.search(texto or ""):
        return None
    m = re.search(r"(\d{1,2})\s*(?:s\b|seg|segundos?)", texto, re.I)
    return max(1, min(15, int(m.group(1)))) if m else 3


def comando_video(fotos, saida, segundos):
    """O comando do ffmpeg: cada foto 'segundos' na tela, encaixada em 1280x720 com fundo preto e transicao suave."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for f in fotos:
        cmd += ["-loop", "1", "-t", str(segundos), "-i", str(f)]
    fade = min(0.5, segundos / 4)
    filtros = [f"[{i}:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,"
               f"setsar=1,fps=30,format=yuv420p,fade=t=in:st=0:d={fade},fade=t=out:st={segundos - fade}:d={fade}[v{i}]"
               for i in range(len(fotos))]
    filtros.append("".join(f"[v{i}]" for i in range(len(fotos))) + f"concat=n={len(fotos)}:v=1:a=0[saida]")
    return cmd + ["-filter_complex", ";".join(filtros), "-map", "[saida]", "-c:v", "libx264", "-preset", "veryfast",
                  "-crf", "26", "-movflags", "+faststart", str(saida)]


def responder_com_video(c, cid, mid, meta, fotos, segundos):
    agora = time.time()
    fotos = fotos[:MAX_FOTOS_VIDEO]
    d = _tmp()
    saida = d / "video.mp4"
    cod, log = rodar(comando_video(fotos, saida, segundos), limite=600)
    dados = saida.read_bytes() if cod == 0 and saida.is_file() and saida.stat().st_size > 1000 else None
    _limpar(d)
    if dados:
        texto = (f"Vídeo pronto: {len(fotos)} foto(s), {segundos} s cada ({len(fotos) * segundos} s), 1280x720. Feito no "
                 f"próprio celular (ffmpeg): nada saiu do aparelho. Toque em SALVAR para pôr na Galeria (pasta Univo).")
        anexos_resp = [{"nome": "video.mp4", "tipo": "video/mp4", "tamanho": len(dados)}]
    else:
        texto = f"Não consegui montar o vídeo (ffmpeg: {log.strip()[-160:] or 'sem saída'})."
        anexos_resp = []
    rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro, anexos) VALUES (?,?,?,?,?,?)",
                    (cid, "univo", texto, agora, "celular" if dados else "fora", json.dumps(anexos_resp))).lastrowid
    if dados:
        pasta = DADOS / "arquivos" / str(cid)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / f"{rid}-video.mp4").write_bytes(dados)
    c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (agora, cid))
    c.commit()
    return {"conversa": cid, "mensagem": mid, "anexos": meta,
            "resposta": {"id": rid, "texto": texto, "cerebro": "celular" if dados else "fora", "anexos": anexos_resp}}


# 05/12/2026 (fase 2: modo agente): "faz: liga a lanterna" roda o `cel faz`, que so conhece uma TABELA FIXA de acoes
# (lanterna, VPN, Wi-Fi, modo jogo, otimizar...). O texto vai como UM argumento (sem shell) e nunca vira comando; sem o
# prefixo "faz:" o chat so conversa (pergunta solta nao liga nem desliga nada).
RE_PEDIDO_ACAO = re.compile(r"(?i)^\s*(?:faz|fa[cç]a|executa|celular)\s*:\s*(.+)$", re.S)
CEL = os.environ.get("UC_CEL", str(HOME / "bin" / "cel"))


def pedido_de_acao(texto):
    m = RE_PEDIDO_ACAO.match(texto or "")
    return m.group(1).strip() if m else None


# ---------- P12 (07/12/2026): o chat e o univo-core do Termux juntos ----------
# Pedido do Rafael: "pedir para gerar um documento no Termux e ele ser gerado e baixado pelo chat ... o Univo Chat so usa o
# univo do Termux se o comando ou assunto couber a ele". Prefixo explicito (termux:, terminal:, univo-core:) ou assunto de
# ARQUIVO/terminal (gerar PDF, planilha, script, zip..., meus projetos, bancada, telemetria). O univo-core trabalha numa pasta
# da conversa (~/univo-chat/trabalho/ID), com a politica dele (sem ninguem para dizer "sim", o arriscado e recusado); o que
# ele criar ou mudar ali volta como anexo baixavel. O caminho contrario e o `univo-chat entregar ARQUIVO [texto]`.
IA = os.environ.get("UC_IA", str(HOME / "bin" / "ia"))
UNIVO = os.environ.get("UC_UNIVO", str(HOME / "projetos" / "univo-core" / "bin" / "univo"))
RE_PEDIDO_TERMINAL = re.compile(r"(?i)^\s*(?:termux|terminal|univo[- ]?core)\s*:\s*(.+)$", re.S)
RE_ASSUNTO_TERMINAL = re.compile(
    r"(?i)\b(ger[ae]r?|cri[ae]r?|fa[cç]a|fazer|monte|montar|converta|converter|compacte|exporte|salve|escreva)\b.{0,80}?"
    r"\b(pdf|docx?|odt|xlsx|ods|planilha|pptx|slides?|zip|script|arquivo|csv|html|apk|epub)\b"
    r"|\b(no|pelo|pro|para o) termux\b|\bmeus projetos\b|\bbancada\b|\btelemetrias?\b", re.S)
MAX_ENTREGA = 50 * 1024 * 1024


def pedido_de_terminal(texto):
    t = (texto or "").strip()
    m = RE_PEDIDO_TERMINAL.match(t)
    if m:
        return m.group(1).strip()
    if RE_PEDIDO_ACAO.match(t) or t.endswith("?") and not RE_ASSUNTO_TERMINAL.search(t.split("?")[0]):
        return None
    return t if RE_ASSUNTO_TERMINAL.search(t) and not t.endswith("?") else None


def _guardar_anexos(c, cid, rid, arquivos):
    """Copia arquivos para a pasta de anexos da conversa como respostas do Univo; devolve o meta para o app."""
    pasta = DADOS / "arquivos" / str(cid)
    pasta.mkdir(parents=True, exist_ok=True)
    meta = []
    for f in arquivos[:10]:
        if not f.is_file() or f.stat().st_size > MAX_ENTREGA:
            continue
        nome = nome_seguro(f.name)
        shutil.copy2(f, pasta / f"{rid}-{nome}")
        meta.append({"nome": nome, "tipo": mimetypes.guess_type(nome)[0] or "application/octet-stream", "tamanho": f.stat().st_size})
    c.execute("UPDATE mensagens SET anexos=? WHERE id=?", (json.dumps(meta, ensure_ascii=False), rid))
    return meta


def responder_com_terminal(c, cid, mid, meta, pedido, anexos):
    agora = time.time()
    pasta = DADOS / "trabalho" / str(cid)
    pasta.mkdir(parents=True, exist_ok=True)
    for f, nome, _ in anexos:
        shutil.copy2(f, pasta / nome)
    antes = {p: p.stat().st_mtime for p in pasta.rglob("*") if p.is_file()}
    instr = (f"[Pedido do Rafael pelo Univo Chat (o app). Trabalhe na pasta {pasta}: salve AQUI todo arquivo que ele pedir "
             f"(documento, planilha, script...), que eu entrego no chat para ele baixar. Os anexos dele ja estao nela. "
             f"Responda curto, dizendo o que fez e o nome dos arquivos.]\n\n{pedido}")
    arq = sessao_da_conversa(c, cid)
    c.commit()
    rodar(["bash", IA, "cerebro"], limite=120)          # PC pela Tailscale ou a reserva em 127.0.0.1:20128 (o univo-core usa)
    cod, saida = rodar(["bash", UNIVO, "--retomar", str(arq), "-p", instr], limite=900, cwd=pasta)
    linhas = [l for l in saida.splitlines() if not l.startswith("  > ")]   # o rastro das ferramentas fica so no Termux
    texto = "\n".join(linhas).strip()[-6000:] or "(o univo-core terminou sem texto)"
    if cod != 0:
        texto = f"O univo-core do Termux nao terminou bem (codigo {cod}).\n\n{texto}"
    novos = sorted(p for p in pasta.rglob("*") if p.is_file() and antes.get(p) != p.stat().st_mtime)
    rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro) VALUES (?,?,?,?,?)",
                    (cid, "univo", texto, agora, "univo-core")).lastrowid
    resp_meta = _guardar_anexos(c, cid, rid, novos)
    c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (time.time(), cid))
    c.commit()
    return {"conversa": cid, "mensagem": mid, "anexos": meta,
            "resposta": {"id": rid, "texto": texto, "cerebro": "univo-core", "anexos": resp_meta}}


def entregar_do_termux(arquivo, texto=""):
    """`univo-chat entregar`: poe ARQUIVO numa conversa "Do Termux" do chat, para baixar/abrir pelo app. Devolve (conversa, mensagem)."""
    arq = Path(arquivo).expanduser().resolve()
    if not arq.is_file():
        raise FileNotFoundError(str(arq))
    if arq.stat().st_size > MAX_ENTREGA:
        raise ValueError("arquivo maior que 50 MB")
    c = banco()
    try:
        agora = time.time()
        r = c.execute("SELECT id FROM conversas WHERE titulo=? ORDER BY id DESC LIMIT 1", ("Do Termux",)).fetchone()
        cid = r["id"] if r else c.execute("INSERT INTO conversas (titulo, criada, atualizada) VALUES (?,?,?)",
                                          ("Do Termux", agora, agora)).lastrowid
        rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro) VALUES (?,?,?,?,?)",
                        (cid, "univo", texto or f"Arquivo do Termux: {arq.name}", agora, "univo-core")).lastrowid
        _guardar_anexos(c, cid, rid, [arq])
        c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (agora, cid))
        c.commit()
        return cid, rid
    finally:
        c.close()


def responder_com_acao(c, cid, mid, meta, frase):
    agora = time.time()
    cod, saida = rodar(["bash", CEL, "faz", frase], limite=180)
    saida = saida.strip()[-1500:] or "(sem saída)"
    if cod == 4:
        texto = (f"Não conheço essa ação ainda. O que eu sei fazer no celular (escreva \"faz:\" antes):\n\n"
                 + rodar(["bash", CEL, "faz", "--lista"], limite=30)[1].strip())
    else:
        texto = ("Feito." if cod == 0 else f"Não deu certo (código {cod}).") + "\n\n```\n" + saida + "\n```"
    rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro) VALUES (?,?,?,?,?)",
                    (cid, "univo", texto, agora, "celular")).lastrowid
    c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (agora, cid))
    c.commit()
    return {"conversa": cid, "mensagem": mid, "anexos": meta,
            "resposta": {"id": rid, "texto": texto, "cerebro": "celular", "anexos": []}}


def baixar_imagem(descricao, limite=150):
    """Bytes JPEG da imagem gerada (levanta excecao se o servico falhar ou nao devolver imagem)."""
    url = POLLINATIONS + urllib.parse.quote(descricao[:500]) + "?width=1024&height=768&nologo=true&enhance=true"  # enhance: o servico reescreve (e traduz) o pedido; medido 05/12: segue bem melhor
    req = urllib.request.Request(url, headers={"User-Agent": "univo-chat/1"})
    try:
        with urllib.request.urlopen(req, timeout=limite) as r:
            tipo = r.headers.get("Content-Type") or ""
            dados = r.read(12 * 1024 * 1024)
    except urllib.error.HTTPError as e:
        if e.code in (402, 429):  # medido 05/12: gratis = 1 imagem a cada 45 s por IP (o PC e o celular dividem o IP)
            raise ValueError("limite gratuito do Pollinations: 1 imagem a cada 45 s; espere um minuto e peca de novo") from e
        raise
    if not tipo.startswith("image/") or len(dados) < 1000:
        raise ValueError(f"o servico nao devolveu imagem ({tipo or 'sem tipo'})")
    return dados


def montar_mensagens(historico, texto, anexos, sistema):
    """historico: [(papel, texto)]; anexos: [(caminho, nome, mime)] -> (mensagens, precisa_visao)."""
    msgs = [{"role": "system", "content": sistema}]
    for papel, t in historico[-HISTORICO:]:
        msgs.append({"role": "assistant" if papel == "univo" else "user", "content": t if papel == "univo" else mascarar_alunos(t)})
    partes, visao = [{"type": "text", "text": mascarar_alunos(texto) or "(sem texto: veja os anexos)"}], False
    for caminho, nome, mime in anexos:
        p, v = partes_do_anexo(caminho, nome, mime)
        partes += p
        visao = visao or v
    msgs.append({"role": "user", "content": partes if len(partes) > 1 else partes[0]["text"]})
    return msgs, visao


SINAL_AULA = re.compile(r"\b(plano de aula|planos? de aula|aula|atividade|exerc[ií]cios?|lista de exerc|rubrica|avalia[cç][aã]o|"
                        r"prova|gabarito|sequ[eê]ncia did[aá]tica|e-?mail|of[ií]cio|mensagem para|carta|texto|reda[cç][aã]o|"
                        r"resum[oa]|explique para|explicar (para|pros?|aos?)|alunos?)\b", re.I)
SINAL_CODIGO_FORTE = re.compile(r"```|traceback|exception|erro:|error:|stack ?trace|\bdef |\bclass |\bimport ", re.I)
SINAL_CODIGO = re.compile(r"```|\b(c[oó]digos?|script|python|java|javascript|kotlin|rust|html|css|sql|bash|shell|powershell|"
                          r"fun[cç][aã]o|vari[aá]vel|erro|bug|compila\w*|traceback|exception|termux|adb|git|regex|api|json|"
                          r"programa\w*|depura\w*)\b", re.I)


def modelo_para(texto, anexos, visao, historico=()):
    """05/12/2026 (Rafael: "eficiente no dia a dia como o Gemini"): foto/video -> visao; codigo, erro ou arquivo de programacao
    (ou conversa que ja e de codigo) -> 'codigo'; o resto -> 'rapido' (metade do tempo de espera)."""
    if visao:
        return MODELO_VISAO
    if any(Path(nome).suffix.lower() in TEXTO - {".txt", ".md", ".csv", ".log"} for _, nome, _ in anexos):
        return MODELO
    if SINAL_CODIGO_FORTE.search(texto or ""):          # codigo ou erro colado: o de codigo, mesmo se for para a aula
        return MODELO
    if SINAL_AULA.search(texto or ""):                  # aula, atividade, texto: o combo de aulas (mesmo falando de Python)
        return MODELO_AULAS
    if SINAL_CODIGO.search(texto or ""):
        return MODELO
    ultima = next((t for papel, t in reversed(list(historico)) if papel == "univo"), "")
    return MODELO if "```" in (ultima or "") else MODELO_DIA


# ---------- cerebro ----------
def chave_pc():
    try:
        for l in ENV_PC.read_text(encoding="utf-8").splitlines():
            if l.startswith("OMNIROUTE_API_KEY="):
                return l.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def chamar(base, chave, modelo, msgs, limite=180):
    corpo = json.dumps({"model": modelo, "messages": msgs, "stream": False}).encode()
    req = urllib.request.Request(f"http://{base}/v1/chat/completions", data=corpo, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {chave}"})
    with urllib.request.urlopen(req, timeout=limite) as r:
        d = json.load(r)
    texto = d["choices"][0]["message"]["content"] or ""
    if not texto.strip():
        raise _sem_resposta(base, "resposta vazia")
    return texto


def _sem_resposta(base, motivo, codigo=502):
    """05/12/2026: o OmniRoute as vezes abre o fluxo (200) e manda o 429 DENTRO dele, ou devolve texto vazio; o chat
    gravava uma resposta em branco. Agora isso vira erro HTTP e o pensar() tenta o proximo combo ou a reserva."""
    return urllib.error.HTTPError(f"http://{base}/v1/chat/completions", codigo, motivo, {}, None)


def chamar_fluxo(base, chave, modelo, msgs, emitir, limite=180):
    """05/12/2026 (Rafael: "eficiente como o Gemini"): a resposta chega aos PEDACOS (stream SSE do OmniRoute) e cada pedaco vai
    logo para a tela (emitir). Devolve o texto inteiro. Erro antes do 1o pedaco sobe (quem chama tenta a reserva)."""
    corpo = json.dumps({"model": modelo, "messages": msgs, "stream": True}).encode()
    req = urllib.request.Request(f"http://{base}/v1/chat/completions", data=corpo, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {chave}",
                                          "Accept": "text/event-stream"})
    partes = []
    with urllib.request.urlopen(req, timeout=limite) as r:
        if "text/event-stream" not in (r.headers.get("Content-Type") or ""):   # provedor que ignora o stream: resposta inteira
            d = json.load(r)
            texto = d["choices"][0]["message"]["content"] or ""
            if not texto.strip():
                raise _sem_resposta(base, "resposta vazia")
            emitir(texto)
            return texto
        for bruta in r:
            linha = bruta.decode("utf-8", "replace").strip()
            if not linha.startswith("data:"):
                continue
            dado = linha[5:].strip()
            if dado == "[DONE]":
                break
            try:
                obj = json.loads(dado)
                erro = obj.get("error") if isinstance(obj, dict) else None
                if erro and not partes:   # o 429 chegou dentro do fluxo
                    texto_erro = json.dumps(erro, ensure_ascii=False)
                    raise _sem_resposta(base, texto_erro[:200], 429 if "rate" in texto_erro.lower() or "429" in texto_erro else 502)
                pedaco = (obj.get("choices") or [{}])[0].get("delta", {}).get("content") or ""
            except (ValueError, AttributeError, IndexError):
                continue
            if pedaco:
                partes.append(pedaco)
                emitir(pedaco)
    if not "".join(partes).strip():
        raise _sem_resposta(base, "fluxo sem texto")
    return "".join(partes)


def no_ar(base):
    try:
        with urllib.request.urlopen(f"http://{base}/api/monitoring/health", timeout=4) as r:
            return r.status == 200
    except (OSError, urllib.error.URLError):
        return False


def ligar_reserva():
    global _desligar
    with _trava_local:
        if not no_ar(LOCAL):
            subprocess.run(["bash", OMNI_LOCAL, "ligar"], capture_output=True, timeout=300)
        if _desligar:
            _desligar.cancel()
        _desligar = threading.Timer(600, lambda: subprocess.run(["bash", OMNI_LOCAL, "desligar"], capture_output=True, timeout=60))
        _desligar.daemon = True
        _desligar.start()
    return no_ar(LOCAL)


def pensar(msgs, visao, emitir=None, modelo=None):
    """-> (resposta, cerebro). Tenta o PC; se falhar e a reserva estiver pronta, o celular. Com emitir, a resposta do PC vem
    aos pedacos. 05/12: o PC so e tentado se responder ao /health em 4 s (antes, PC fora = ate 3 min esperando)."""
    modelo = modelo or (MODELO_VISAO if visao else MODELO)
    erros = []
    k = chave_pc()
    if k and not no_ar(PC):
        erros.append("PC: fora do ar")
        k = ""
    if k:
        enviados = []

        def conta(pedaco):
            enviados.append(pedaco)
            emitir(pedaco)
        for tentativa in (modelo,) + tuple(c for c in RESERVAS_COMBO if c != modelo and modelo != MODELO_VISAO):
            try:
                if emitir:
                    return chamar_fluxo(PC, k, tentativa, msgs, conta), "PC"
                return chamar(PC, k, tentativa, msgs), "PC"
            except urllib.error.HTTPError as e:  # 429 (limite do provedor) ou 5xx: o proximo combo do PC
                erros.append(f"PC/{tentativa}: HTTP {e.code}")
                if enviados or not (e.code == 429 or e.code >= 500):
                    break
            except Exception as e:  # rede, JSON: tenta a reserva (se nada chegou a tela)
                erros.append(f"PC: {type(e).__name__}")
                break
        if enviados:
            return "".join(enviados) + "\n\n[a resposta foi cortada: a conexao com o PC caiu]", "PC"
    if PRONTO.exists() and CHAVE_LOCAL.exists():
        try:
            if ligar_reserva():
                # 05/12/2026: a reserva do celular so tem rapido e codigo ("aulas" da 400 la): combo que nao existe ou
                # esta no limite passa para o proximo
                chave_local = CHAVE_LOCAL.read_text().strip()
                for tentativa in dict.fromkeys((modelo,) + RESERVAS_CELULAR):
                    try:
                        return chamar(LOCAL, chave_local, tentativa, msgs, limite=240), "celular"
                    except urllib.error.HTTPError as e:
                        erros.append(f"celular/{tentativa}: HTTP {e.code}")
                        if e.code not in (400, 404, 429) and e.code < 500:
                            break
            else:
                erros.append("celular: a reserva nao ligou")
        except Exception as e:
            erros.append(f"celular: {type(e).__name__}")
    if erros and all(("HTTP 429" in e or "HTTP 5" in e) for e in erros):   # 05/12: o PC respondeu; os provedores e que recusaram
        return ("Os provedores gratuitos bateram no limite agora (" + "; ".join(erros) + "). O PC e a rede estao ok: "
                "tente de novo em alguns minutos."), "fora"
    return ("Nao consegui pensar agora (" + "; ".join(erros or ["sem cerebro configurado"]) + "). "
            "Confira o PC ligado e a Tailscale, ou rode `ia status` no Termux."), "fora"


# ---------- HTTP ----------
class Pedido(BaseHTTPRequestHandler):
    server_version = "Univo/1"

    def log_message(self, format, *args):  # noqa: A002 (sem log: o historico e privado)
        pass

    def resposta(self, cod, corpo, tipo="application/json; charset=utf-8"):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        elif isinstance(corpo, str):
            corpo = corpo.encode()
        self.send_response(cod)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corpo)

    def fluxo(self, c, d):
        """Uma linha JSON por evento: {"p": pedaco} enquanto o modelo escreve e {"fim": {...}} no fim (o mesmo que /api/enviar)."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def linha(obj):
            try:
                self.wfile.write((json.dumps(obj, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            except OSError:
                pass  # o app fechou: a resposta ainda e gravada no historico
        linha({"fim": enviar(c, d, emitir=lambda pedaco: linha({"p": pedaco}))})

    def host_ok(self):
        h = (self.headers.get("Host") or "").split(":")[0]
        return h in ("127.0.0.1", "localhost")

    def api_ok(self):
        return self.host_ok() and self.headers.get("X-Univo") == "1"

    def do_GET(self):
        if not self.host_ok():
            return self.resposta(403, {"erro": "host"})
        rota, _, q = self.path.partition("?")
        args = dict(x.split("=", 1) for x in q.split("&") if "=" in x)
        if rota in ("/", "/index.html"):
            return self.resposta(200, (AQUI / "index.html").read_bytes(), "text/html; charset=utf-8")
        if rota == "/fonte.ttf":
            f = AQUI / "univo.ttf"
            return self.resposta(200, f.read_bytes(), "font/ttf") if f.exists() else self.resposta(404, {"erro": "sem fonte"})
        if not self.api_ok():
            return self.resposta(403, {"erro": "cabecalho"})
        c = banco()
        try:
            if rota == "/api/conversas":
                try:
                    importar_sessoes_terminal(c)
                except (sqlite3.Error, OSError) as e:          # espelho do Termux nunca derruba a lista do chat
                    print("sessoes do Termux:", e, file=sys.stderr)
                return self.resposta(200, [dict(r) for r in c.execute(
                    "SELECT id, titulo, atualizada FROM conversas ORDER BY atualizada DESC LIMIT 200")])
            if rota == "/api/conversa":
                cid = int(args.get("id", "0"))
                linhas = [dict(r) for r in c.execute("SELECT id, papel, texto, anexos, quando, cerebro FROM mensagens "
                                                     "WHERE conversa=? ORDER BY id", (cid,))]
                for l in linhas:
                    l["anexos"] = json.loads(l["anexos"] or "[]")
                return self.resposta(200, {"id": cid, "mensagens": linhas})
            if rota == "/api/arquivo":
                mid, nome = int(args.get("m", "0")), nome_seguro(urllib.parse.unquote(args.get("n", "")))
                r = c.execute("SELECT conversa FROM mensagens WHERE id=?", (mid,)).fetchone()
                if not r:
                    return self.resposta(404, {"erro": "mensagem"})
                f = DADOS / "arquivos" / str(r["conversa"]) / f"{mid}-{nome}"
                if not f.is_file():
                    return self.resposta(404, {"erro": "arquivo"})
                return self.resposta(200, f.read_bytes(), mimetypes.guess_type(nome)[0] or "application/octet-stream")
            if rota == "/api/estado":
                pc = no_ar(PC)
                if not pc and PRONTO.exists() and CHAVE_LOCAL.exists() and not no_ar(LOCAL):
                    # PC fora: ja comeca a ligar a reserva enquanto o Rafael digita (sobe em ~60 s)
                    threading.Thread(target=ligar_reserva, daemon=True).start()
                return self.resposta(200, {"pc": pc, "reserva": PRONTO.exists(), "local": no_ar(LOCAL)})
            return self.resposta(404, {"erro": "rota"})
        finally:
            c.close()

    def do_POST(self):
        if not self.api_ok():
            return self.resposta(403, {"erro": "cabecalho"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > LIMITE_PEDIDO:
            return self.resposta(413, {"erro": f"mensagem grande demais (limite {LIMITE_PEDIDO // 1048576} MB)"})
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.resposta(400, {"erro": "json"})
        c = banco()
        try:
            if self.path == "/api/apagar":
                cid = int(d.get("id", 0))
                c.execute("DELETE FROM mensagens WHERE conversa=?", (cid,))
                c.execute("DELETE FROM conversas WHERE id=?", (cid,))
                c.commit()
                pasta = DADOS / "arquivos" / str(cid)
                if pasta.is_dir():
                    for f in pasta.iterdir():
                        f.unlink()
                    pasta.rmdir()
                return self.resposta(200, {"ok": True})
            if self.path == "/api/enviar-fluxo":
                return self.fluxo(c, d)
            if self.path != "/api/enviar":
                return self.resposta(404, {"erro": "rota"})
            return self.resposta(200, enviar(c, d))
        finally:
            c.close()


def responder_com_imagem(c, cid, mid, meta, descricao):
    agora = time.time()
    try:
        dados = baixar_imagem(descricao)
        texto, anexos_resp = (f"Imagem: {descricao}\n\n[Gerada no Pollinations, gratuito: o pedido saiu do celular para esse "
                              f"servico. Para outra versao, peca de novo com mais detalhes.]"), [{"nome": "imagem.jpg", "tipo": "image/jpeg",
                                                                                                  "tamanho": len(dados)}]
    except Exception as e:
        dados, anexos_resp = None, []
        texto = f"Nao consegui gerar a imagem agora ({type(e).__name__}: {str(e)[:120]}). Tente de novo em alguns minutos."
    rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro, anexos) VALUES (?,?,?,?,?,?)",
                    (cid, "univo", texto, agora, "imagem" if dados else "fora", json.dumps(anexos_resp))).lastrowid
    if dados:
        pasta = DADOS / "arquivos" / str(cid)
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / f"{rid}-imagem.jpg").write_bytes(dados)
    c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (agora, cid))
    c.commit()
    return {"conversa": cid, "mensagem": mid, "anexos": meta,
            "resposta": {"id": rid, "texto": texto, "cerebro": "imagem" if dados else "fora", "anexos": anexos_resp}}


def enviar(c, d, emitir=None):
    texto = (d.get("texto") or "").strip()
    agora = time.time()
    cid = int(d.get("conversa") or 0)
    if not cid or not c.execute("SELECT 1 FROM conversas WHERE id=?", (cid,)).fetchone():
        titulo = (texto or (d.get("arquivos") or [{}])[0].get("nome", "Conversa"))[:60] or "Conversa"
        cid = c.execute("INSERT INTO conversas (titulo, criada, atualizada) VALUES (?,?,?)", (titulo, agora, agora)).lastrowid
    historico = [(r["papel"], r["texto"]) for r in c.execute("SELECT papel, texto FROM mensagens WHERE conversa=? ORDER BY id", (cid,))]
    mid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando) VALUES (?,?,?,?)", (cid, "rafael", texto, agora)).lastrowid
    pasta = DADOS / "arquivos" / str(cid)
    anexos, meta = [], []
    for a in d.get("arquivos") or []:
        nome = nome_seguro(a.get("nome"))
        try:
            bruto = base64.b64decode(a.get("dados") or "", validate=False)
        except ValueError:
            continue
        pasta.mkdir(parents=True, exist_ok=True)
        f = pasta / f"{mid}-{nome}"
        f.write_bytes(bruto)
        mime = a.get("tipo") or mimetypes.guess_type(nome)[0] or ""
        anexos.append((f, nome, mime))
        meta.append({"nome": nome, "tipo": mime, "tamanho": len(bruto)})
    c.execute("UPDATE mensagens SET anexos=? WHERE id=?", (json.dumps(meta, ensure_ascii=False), mid))
    c.commit()
    acao = None if anexos else pedido_de_acao(texto)
    if acao:
        return responder_com_acao(c, cid, mid, meta, acao)
    terminal = pedido_de_terminal(texto)
    ligada = c.execute("SELECT sessao FROM conversas WHERE id=?", (cid,)).fetchone()["sessao"]
    if ligada and not terminal:
        terminal = texto or "veja o anexo"      # conversa ligada ao Termux continua no univo-core (memoria da sessao)
    if terminal:
        return responder_com_terminal(c, cid, mid, meta, terminal, anexos)
    fotos = [f for f, _, mime in anexos if (mime or "").startswith("image/")]
    seg = pedido_de_video(texto) if fotos else None
    if seg:
        return responder_com_video(c, cid, mid, meta, fotos, seg)
    desc = None if anexos else pedido_de_imagem(texto)
    if desc:
        return responder_com_imagem(c, cid, mid, meta, mascarar_alunos(desc))
    msgs, visao = montar_mensagens(historico, texto, anexos, personalidade())
    modelo = modelo_para(texto, anexos, visao, historico)
    resp, cerebro = pensar(msgs, visao, emitir, modelo)
    resp = proteger_codigos(resp, texto + "\n" + "\n".join(t for papel, t in historico if papel != "univo"))
    resp = rebaixar_sem_pesquisa(resp, texto)
    resp = rebaixar_habilidade_sem_fonte(resp)
    rid = c.execute("INSERT INTO mensagens (conversa, papel, texto, quando, cerebro) VALUES (?,?,?,?,?)",
                    (cid, "univo", resp, time.time(), cerebro)).lastrowid
    c.execute("UPDATE conversas SET atualizada=? WHERE id=?", (time.time(), cid))
    c.commit()
    return {"conversa": cid, "mensagem": mid, "resposta": {"id": rid, "texto": resp, "cerebro": cerebro}, "anexos": meta}


def main():
    if sys.argv[1:2] == ["entregar"] and len(sys.argv) >= 3:
        cid, rid = entregar_do_termux(sys.argv[2], " ".join(sys.argv[3:]))
        print(f"no chat: conversa 'Do Termux' (abra o app Univo para baixar)")
        return
    banco().close()
    if "--teste" in sys.argv:
        print(f"ok: banco em {DADOS}; personalidade {len(personalidade())} caracteres")
        return
    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), Pedido)
    print(f"univo-chat em http://127.0.0.1:{PORTA}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
