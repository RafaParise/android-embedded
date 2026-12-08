"""Testes do servidor do app do Univo (scripts/celular-kit/univo-chat/servidor.py) com um OmniRoute FALSO em 127.0.0.1.
Nada vai a provedor de verdade nem ao celular."""
import base64
import http.client
import importlib.util
import json
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "celular-kit" / "univo-chat" / "servidor.py"

QWEN = """# UNIVO CORE
## FRASE → COMANDO
rode cel faz
## Quem você é (personalidade)
Sou o Univo, direto e honesto.
### A persona do Univo (fonte unica)
Fala como colega de oficina.
## Catálogo
lista enorme que NAO deve ir ao chat
## Privacidade
Nunca dado de aluno.
## Ambiente
Termux
"""


class FalsoOmni(BaseHTTPRequestHandler):
    pedidos = []
    resposta = "Oi, Rafael!"
    fluxo = True
    recusa = set()

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FalsoOmni.pedidos.append({"corpo": corpo, "auth": self.headers.get("Authorization")})
        if corpo.get("model") in FalsoOmni.recusa:       # 05/12: limite do provedor (429) naquele combo
            self.send_response(429)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if corpo.get("stream") and getattr(FalsoOmni, "erro_no_fluxo", False):  # 05/12: 429 DENTRO do fluxo (status 200)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b'data: {"error": {"message": "rate limit: cooling down", "code": 429}}\n\n')
            self.wfile.write(b"data: [DONE]\n\n")
            return
        if corpo.get("stream") and FalsoOmni.fluxo:   # 05/12: o OmniRoute de verdade manda SSE em pedacos
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for pedaco in (FalsoOmni.resposta[:3], FalsoOmni.resposta[3:]):
                self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": pedaco}}]}).encode() + b"\n\n")
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            return
        dado = json.dumps({"choices": [{"message": {"content": FalsoOmni.resposta}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(dado)))
        self.end_headers()
        self.wfile.write(dado)


@pytest.fixture
def uc(tmp_path, monkeypatch):
    falso = ThreadingHTTPServer(("127.0.0.1", 0), FalsoOmni)
    threading.Thread(target=falso.serve_forever, daemon=True).start()
    FalsoOmni.pedidos = []
    FalsoOmni.fluxo = True
    FalsoOmni.recusa = set()
    FalsoOmni.erro_no_fluxo = False
    FalsoOmni.resposta = "Oi, Rafael!"
    (tmp_path / ".qwen").mkdir()
    (tmp_path / ".qwen" / ".env").write_text("OMNIROUTE_API_KEY=chave-de-teste\n")
    (tmp_path / ".qwen" / "QWEN.md").write_text(QWEN, encoding="utf-8")
    env = {"HOME": str(tmp_path), "UC_DADOS": str(tmp_path / "univo-chat"), "UC_PC": f"127.0.0.1:{falso.server_port}",
           "UC_LOCAL": "127.0.0.1:9", "UC_PRONTO": str(tmp_path / "nao-existe"), "UC_PORTA": "0"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    # o conftest bloqueia rede; aqui so o 127.0.0.1 (o OmniRoute falso) passa, sem proxy
    abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    def so_local(req, *a, **k):
        url = req.full_url if hasattr(req, "full_url") else req
        if urllib.parse.urlsplit(url).hostname != "127.0.0.1":
            pytest.fail(f"rede de verdade bloqueada: {url}")
        return abrir(req, *a, **k)
    monkeypatch.setattr(urllib.request, "urlopen", so_local)
    spec = importlib.util.spec_from_file_location("univo_servidor", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), m.Pedido)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def pedir(metodo, caminho, corpo=None, cab=None):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=30)
        h = {"X-Univo": "1"} if cab is None else cab
        dado = json.dumps(corpo).encode() if corpo is not None else None
        if dado:
            h = {**h, "Content-Type": "application/json"}
        c.request(metodo, caminho, body=dado, headers=h)
        r = c.getresponse()
        bruto = r.read()
        try:
            return r.status, json.loads(bruto)
        except ValueError:
            return r.status, bruto

    pedir.porta = srv.server_port
    yield m, pedir, tmp_path
    srv.shutdown()
    falso.shutdown()


def test_personalidade_so_com_as_secoes_de_jeito_de_ser(uc):
    m, _, tmp = uc
    p = m.personalidade(tmp / ".qwen" / "QWEN.md")
    assert "direto e honesto" in p and "colega de oficina" in p and "Nunca dado de aluno" in p
    assert "lista enorme" not in p and "cel faz" not in p and "Termux" not in p


def test_conversa_guarda_historico_e_manda_a_personalidade(uc):
    m, pedir, _ = uc
    cod, r = pedir("POST", "/api/enviar", {"texto": "ola univo"})
    assert cod == 200 and r["resposta"]["texto"] == "Oi, Rafael!" and r["resposta"]["cerebro"] == "PC"
    p = FalsoOmni.pedidos[-1]
    assert p["auth"] == "Bearer chave-de-teste" and p["corpo"]["model"] == m.MODELO_DIA   # conversa comum: o rapido
    assert "direto e honesto" in p["corpo"]["messages"][0]["content"]
    cod, r2 = pedir("POST", "/api/enviar", {"conversa": r["conversa"], "texto": "e agora?"})
    msgs = FalsoOmni.pedidos[-1]["corpo"]["messages"]
    assert [x["content"] for x in msgs[1:]] == ["ola univo", "Oi, Rafael!", "e agora?"]
    cod, lista = pedir("GET", "/api/conversas")
    assert lista[0]["id"] == r["conversa"] and lista[0]["titulo"] == "ola univo"
    cod, conv = pedir("GET", f"/api/conversa?id={r['conversa']}")
    assert [x["papel"] for x in conv["mensagens"]] == ["rafael", "univo", "rafael", "univo"]


def test_foto_vai_ao_modelo_de_visao_e_fica_guardada(uc):
    m, pedir, tmp = uc
    png = base64.b64encode(b"\x89PNG\r\n\x1a\nfalso").decode()
    cod, r = pedir("POST", "/api/enviar", {"texto": "o que e isso?", "arquivos": [{"nome": "foto.png", "tipo": "image/png", "dados": png}]})
    corpo = FalsoOmni.pedidos[-1]["corpo"]
    assert corpo["model"] == m.MODELO_VISAO
    partes = corpo["messages"][-1]["content"]
    assert partes[1]["type"] == "image_url" and partes[1]["image_url"]["url"].startswith("data:image/png;base64,")
    cod, bruto = pedir("GET", f"/api/arquivo?m={r['mensagem']}&n=foto.png")
    assert cod == 200 and bruto.startswith(b"\x89PNG")


def test_codigo_anexado_vai_inteiro_como_texto(uc):
    m, pedir, _ = uc
    codigo = base64.b64encode(b"def soma(a, b):\n    return a + b\n").decode()
    pedir("POST", "/api/enviar", {"texto": "revise", "arquivos": [{"nome": "soma.py", "tipo": "", "dados": codigo}]})
    corpo = FalsoOmni.pedidos[-1]["corpo"]
    assert corpo["model"] == m.MODELO
    assert "return a + b" in corpo["messages"][-1]["content"][1]["text"]


def test_nome_de_arquivo_nao_sai_da_pasta(uc):
    m, pedir, tmp = uc
    dado = base64.b64encode(b"x").decode()
    cod, r = pedir("POST", "/api/enviar", {"texto": "t", "arquivos": [{"nome": "../../../.qwen/.env", "tipo": "", "dados": dado}]})
    assert (tmp / ".qwen" / ".env").read_text() == "OMNIROUTE_API_KEY=chave-de-teste\n"
    guardados = list((tmp / "univo-chat" / "arquivos").rglob("*"))
    assert all(str(g).startswith(str(tmp / "univo-chat" / "arquivos")) for g in guardados)
    assert m.nome_seguro("../../x/../y.txt") == "y.txt"


def test_pc_fora_sem_reserva_diz_o_que_conferir(uc, monkeypatch):
    m, pedir, _ = uc
    monkeypatch.setattr(m, "PC", "127.0.0.1:9")
    cod, r = pedir("POST", "/api/enviar", {"texto": "oi"})
    assert cod == 200 and r["resposta"]["cerebro"] == "fora" and "ia status" in r["resposta"]["texto"]


def test_sem_cabecalho_ou_host_estranho_e_recusado(uc):
    _, pedir, _ = uc
    assert pedir("GET", "/api/conversas", cab={})[0] == 403
    assert pedir("POST", "/api/enviar", {"texto": "x"}, cab={})[0] == 403
    assert pedir("GET", "/api/conversas", cab={"X-Univo": "1", "Host": "site-malicioso.com"})[0] == 403
    assert pedir("GET", "/", cab={"Host": "site-malicioso.com"})[0] == 403
    assert FalsoOmni.pedidos == []


def test_apagar_tira_mensagens_e_arquivos(uc):
    _, pedir, tmp = uc
    dado = base64.b64encode(b"conteudo").decode()
    cod, r = pedir("POST", "/api/enviar", {"texto": "t", "arquivos": [{"nome": "a.txt", "tipo": "text/plain", "dados": dado}]})
    assert pedir("POST", "/api/apagar", {"id": r["conversa"]})[0] == 200
    assert pedir("GET", "/api/conversas")[1] == []
    assert not (tmp / "univo-chat" / "arquivos" / str(r["conversa"])).exists()


# ---------- fase 2 (05/12/2026): video, PDF e documentos de escritorio ----------
def _zip(caminho, arquivos):
    import zipfile
    with zipfile.ZipFile(caminho, "w") as z:
        for n, t in arquivos.items():
            z.writestr(n, t)
    return caminho


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def test_docx_pptx_xlsx_e_odt_viram_texto(uc, tmp_path):
    m, _, _ = uc
    d = _zip(tmp_path / "a.docx", {"word/document.xml": f'<w:document {W}><w:body><w:p><w:r><w:t>Plano de </w:t></w:r>'
                                   '<w:r><w:t>aula</w:t></w:r></w:p><w:p><w:r><w:t>Objetivo</w:t></w:r></w:p></w:body></w:document>'})
    assert m.texto_de_escritorio(d, ".docx") == "Plano de aula\nObjetivo"
    p = _zip(tmp_path / "a.pptx", {f"ppt/slides/slide{i}.xml": f'<p:sld xmlns:p="x" {A}><a:p><a:r><a:t>S{i}</a:t></a:r></a:p></p:sld>'
                                   for i in (2, 1, 10)})
    assert m.texto_de_escritorio(p, ".pptx").split("\n\n") == ["--- slide 1 ---\nS1", "--- slide 2 ---\nS2", "--- slide 3 ---\nS10"]
    x = _zip(tmp_path / "a.xlsx", {"xl/sharedStrings.xml": f'<sst {S}><si><t>Nome</t></si><si><t>Nota</t></si></sst>',
                                   "xl/worksheets/sheet1.xml": f'<worksheet {S}><sheetData><row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
                                   '<row><c><v>7</v></c><c><v>8.5</v></c></row></sheetData></worksheet>'})
    assert m.texto_de_escritorio(x, ".xlsx") == "--- sheet1 ---\nNome\tNota\n7\t8.5"
    o = _zip(tmp_path / "a.odt", {"content.xml": '<o:doc xmlns:o="o" xmlns:text="t"><text:h>Titulo</text:h><text:p>Corpo <text:span>x</text:span></text:p></o:doc>'})
    assert m.texto_de_escritorio(o, ".odt") == "Titulo\nCorpo x"
    assert m.texto_de_escritorio(tmp_path / "a.docx", ".odt") == ""  # sem content.xml
    lixo = tmp_path / "ruim.docx"
    lixo.write_bytes(b"nao e zip")
    assert m.texto_de_escritorio(lixo, ".docx") == ""


def test_pdf_com_texto_vai_como_texto_e_escaneado_como_imagem(uc, tmp_path, monkeypatch):
    m, _, _ = uc
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 falso")
    monkeypatch.setattr(m, "rodar", lambda cmd, limite=0: (0, "Texto da apostila de redes, com mais de quarenta caracteres aqui."))
    partes, visao = m.partes_do_anexo(pdf, "a.pdf", "application/pdf")
    assert not visao and "apostila de redes" in partes[0]["text"]

    def escaneado(cmd, limite=0):
        if cmd[0] == "pdftoppm":
            for i in (1, 2):
                (Path(cmd[-1] + f"-{i}.jpg")).write_bytes(b"\xff\xd8jpg")
        return 0, ""
    monkeypatch.setattr(m, "rodar", escaneado)
    partes, visao = m.partes_do_anexo(pdf, "a.pdf", "application/pdf")
    assert visao and [p["type"] for p in partes] == ["text", "image_url", "image_url"]
    assert not list((m.DADOS / "tmp").glob("*/*"))  # pasta temporaria limpa


def test_video_vira_quadros_e_audio_e_vai_ao_modelo_de_visao(uc, monkeypatch):
    m, pedir, _ = uc
    feitos = []

    def ffmpeg(cmd, limite=0):
        feitos.append(cmd[0])
        if cmd[0] == "ffprobe":
            return 0, "64.0\n"
        saida = Path(cmd[-1])
        if saida.name == "audio.mp3":
            saida.write_bytes(b"ID3" + b"\0" * 2000)
        else:
            for i in range(1, 4):
                (saida.parent / f"q{i:02d}.jpg").write_bytes(b"\xff\xd8jpg")
        return 0, ""
    monkeypatch.setattr(m, "rodar", ffmpeg)
    video = base64.b64encode(b"\0\0\0\x18ftypmp42falso").decode()
    cod, r = pedir("POST", "/api/enviar", {"texto": "resuma o video", "arquivos": [{"nome": "aula.mp4", "tipo": "video/mp4", "dados": video}]})
    corpo = FalsoOmni.pedidos[-1]["corpo"]
    assert cod == 200 and corpo["model"] == m.MODELO_VISAO and feitos == ["ffprobe", "ffmpeg", "ffmpeg"]
    tipos = [p["type"] for p in corpo["messages"][-1]["content"]]
    assert tipos == ["text", "text", "image_url", "image_url", "image_url", "input_audio"]
    assert "64 s" in corpo["messages"][-1]["content"][1]["text"]


def test_video_sem_ffmpeg_avisa_em_vez_de_quebrar(uc, tmp_path, monkeypatch):
    m, _, _ = uc
    v = tmp_path / "a.mp4"
    v.write_bytes(b"x")
    monkeypatch.setattr(m, "rodar", lambda cmd, limite=0: (1, "ffprobe: not found"))
    partes, visao = m.partes_do_anexo(v, "a.mp4", "video/mp4")
    assert not visao and "nao consegui ler" in partes[0]["text"]


def test_documento_com_entidade_ou_quebrado_nao_e_lido(uc, tmp_path):
    m, _, _ = uc
    bomba = '<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><w:document xmlns:w="w"><w:p><w:t>&b;</w:t></w:p></w:document>'
    assert m.texto_de_escritorio(_zip(tmp_path / "b.docx", {"word/document.xml": bomba}), ".docx") == ""
    assert m.texto_de_escritorio(_zip(tmp_path / "c.docx", {"word/document.xml": "<w:document><nao fecha"}), ".docx") == ""
    assert m.texto_de_escritorio(_zip(tmp_path / "d.docx", {"outro.xml": "<x/>"}), ".docx") == ""


# --- 05/12/2026: "eficiente como o Gemini": resposta aos pedacos e PC fora sem esperar 3 minutos ---
def _porta(pedir):
    return pedir.porta


def _ler_fluxo(porta, corpo):
    c = http.client.HTTPConnection("127.0.0.1", porta, timeout=30)
    c.request("POST", "/api/enviar-fluxo", body=json.dumps(corpo).encode(),
              headers={"X-Univo": "1", "Content-Type": "application/json"})
    r = c.getresponse()
    eventos = [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]
    return r.status, r.getheader("Content-Type"), eventos


def test_fluxo_manda_pedacos_e_grava_a_resposta_inteira(uc):
    m, pedir, _ = uc
    porta = _porta(pedir)
    cod, tipo, ev = _ler_fluxo(porta, {"texto": "oi"})
    assert cod == 200 and tipo.startswith("application/x-ndjson")
    assert [e["p"] for e in ev if "p" in e] == ["Oi,", " Rafael!"]
    fim = ev[-1]["fim"]
    assert fim["resposta"]["texto"] == "Oi, Rafael!" and fim["resposta"]["cerebro"] == "PC"
    assert FalsoOmni.pedidos[-1]["corpo"]["stream"] is True
    _, conv = pedir("GET", f"/api/conversa?id={fim['conversa']}")
    assert [x["texto"] for x in conv["mensagens"]] == ["oi", "Oi, Rafael!"]


def test_fluxo_com_provedor_que_ignora_o_stream(uc):
    m, pedir, _ = uc
    FalsoOmni.fluxo = False
    _, _, ev = _ler_fluxo(_porta(pedir), {"texto": "oi"})
    assert [e["p"] for e in ev if "p" in e] == ["Oi, Rafael!"] and ev[-1]["fim"]["resposta"]["texto"] == "Oi, Rafael!"


def test_pc_fora_do_health_nem_tenta_a_conversa(uc, monkeypatch):
    m, pedir, _ = uc
    monkeypatch.setattr(m, "no_ar", lambda base: False)
    cod, r = pedir("POST", "/api/enviar", {"texto": "oi"})
    assert r["resposta"]["cerebro"] == "fora" and "PC: fora do ar" in r["resposta"]["texto"]
    assert FalsoOmni.pedidos == []          # nao esperou o prazo de 3 min de uma conversa que nao ia responder


def test_modelo_do_dia_a_dia_e_o_rapido_e_codigo_vai_ao_de_codigo(uc):
    m, _, _ = uc
    assert m.modelo_para("qual a capital da Australia?", [], False) == m.MODELO_DIA
    assert m.modelo_para("esse script python da erro", [], False) == m.MODELO
    assert m.modelo_para("olha isso", [(None, "app.kt", "")], False) == m.MODELO
    assert m.modelo_para("resume", [(None, "notas.txt", "")], False) == m.MODELO_DIA
    assert m.modelo_para("e agora?", [], False, [("rafael", "x"), ("univo", "use ```ls```")]) == m.MODELO
    assert m.modelo_para("o que e isso?", [], True) == m.MODELO_VISAO


# --- 05/12/2026: o chat sabe a data, o que o app faz e le a memoria local (humor e licoes) ---
def test_neste_app_traz_a_data_de_hoje(uc):
    m, _, _ = uc
    import time as _t
    texto = m.neste_app(_t.mktime((2026, 12, 5, 13, 50, 0, 0, 0, -1)))
    assert "sabado, 05/12/2026, 13:50" in texto and "aluno" in texto


def test_memoria_local_entra_com_teto_e_a_licao_do_claude(uc, tmp_path):
    m, _, _ = uc
    pasta = tmp_path / "mem"
    pasta.mkdir()
    (pasta / "personalidade.md").write_text("humor: 99%", encoding="utf-8")
    (pasta / "pc-licoes-Univo.md").write_text("x" * 5000 + "FIM-DA-LICAO", encoding="utf-8")
    texto = m.memoria_do_univo(pasta)
    assert "humor: 99%" in texto and texto.endswith("FIM-DA-LICAO") and len(texto) < 3500
    assert m.memoria_do_univo(tmp_path / "nao-existe") == ""


def test_persona_completa_chega_ao_chat(uc, tmp_path):
    """A persona de verdade (QWEN.md do kit) leva as regras de resposta e a fronteira com o Ordoc."""
    m, _, _ = uc
    qwen = Path(__file__).resolve().parents[1] / "celular-kit" / "QWEN.md"
    p = m.personalidade(qwen)
    assert "Como responder bem" in p and "Quem executa nos portais é o Ordoc" in p and "[ALUNO]" in p
    assert "## FRASE → COMANDO" not in p and "## Catálogo" not in p     # o catalogo de comandos nao vai ao chat


def test_aula_e_texto_vao_ao_combo_de_aulas_e_codigo_colado_ao_de_codigo(uc):
    m, _, _ = uc
    assert m.modelo_para("faz um plano de aula sobre laco for em Python", [], False) == m.MODELO_AULAS
    assert m.modelo_para("e-mail para a coordenacao sobre a reuniao", [], False) == m.MODELO_AULAS
    assert m.modelo_para("explica pros alunos o erro: TypeError", [], False) == m.MODELO       # erro colado vence
    assert m.modelo_para("```print(1)``` nao roda", [], False) == m.MODELO


def test_429_num_combo_tenta_o_proximo_combo_do_pc(uc):
    m, pedir, _ = uc
    FalsoOmni.recusa = {m.MODELO_DIA}
    cod, r = pedir("POST", "/api/enviar", {"texto": "qual a capital da Australia?"})
    assert r["resposta"]["cerebro"] == "PC" and r["resposta"]["texto"] == "Oi, Rafael!"
    assert [p["corpo"]["model"] for p in FalsoOmni.pedidos] == [m.MODELO_DIA, "aulas"]


def test_todos_os_combos_no_limite_diz_que_e_o_provedor_e_nao_o_pc(uc):
    m, pedir, _ = uc
    FalsoOmni.recusa = {"rapido", "aulas", "codigo"}
    _, r = pedir("POST", "/api/enviar", {"texto": "qual a capital da Australia?"})
    assert r["resposta"]["cerebro"] == "fora" and "limite" in r["resposta"]["texto"] and "Tailscale" not in r["resposta"]["texto"]


def test_nome_de_aluno_nao_sai_para_a_ia_externa_e_fica_no_historico_local(uc):
    m, pedir, _ = uc
    st, r = pedir("POST", "/api/enviar", {"texto": "E-mail para a mãe do aluno Fulano de Tal da Silva: faltou 5 aulas."})
    assert st == 200
    enviado = json.dumps(FalsoOmni.pedidos[-1]["corpo"]["messages"], ensure_ascii=False)
    assert "Fulano" not in enviado and "Silva" not in enviado and "aluno [ALUNO]" in enviado
    st, conv = pedir("GET", f"/api/conversa?id={r['conversa']}")
    assert "Fulano de Tal da Silva" in json.dumps(conv, ensure_ascii=False)  # o original fica so no aparelho


def test_codigo_de_habilidade_inventado_vira_conferir(uc, monkeypatch):
    m, pedir, _ = uc
    monkeypatch.setattr(FalsoOmni, "resposta", "Habilidade EF15LP08 e a sua EF69LP01.")
    st, r = pedir("POST", "/api/enviar", {"texto": "Plano com a habilidade EF69LP01."})
    assert st == 200
    t = r["resposta"]["texto"]
    assert "EF15LP08" not in t and "[CONFERIR: código da habilidade]" in t and "EF69LP01" in t


def test_mascara_nao_pega_frase_sem_nome():
    import importlib.util as iu
    spec = iu.spec_from_file_location("univo_servidor_m", SCRIPT)
    m = iu.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.mascarar_alunos("Os alunos do 1º ano e a aluna faltou.") == "Os alunos do 1º ano e a aluna faltou."
    assert m.mascarar_alunos("A aluna Maria Souza e o aluno João.") == "A aluna [ALUNO] e o aluno [ALUNO]."


def test_reserva_do_celular_pula_combo_que_ela_nao_tem(uc, monkeypatch):
    """05/12/2026: a reserva do celular so tem rapido e codigo; 'aulas' dava 400 e o Univo desistia."""
    import urllib.error
    m, _, tmp = uc
    pronto, chave = tmp / "pronto", tmp / "cliente-local.key"
    pronto.write_text("1")
    chave.write_text("chave-local")
    monkeypatch.setattr(m, "PRONTO", pronto)
    monkeypatch.setattr(m, "CHAVE_LOCAL", chave)
    monkeypatch.setattr(m, "chave_pc", lambda: "")
    monkeypatch.setattr(m, "ligar_reserva", lambda: True)
    vistos = []

    def falso(base, k, modelo, msgs, limite=180):
        vistos.append(modelo)
        if modelo == "aulas":
            raise urllib.error.HTTPError("http://x", 400, "combo inexistente", {}, None)
        return "ok " + modelo
    monkeypatch.setattr(m, "chamar", falso)
    assert m.pensar([{"role": "user", "content": "oi"}], False, None, "aulas") == ("ok rapido", "celular")
    assert vistos == ["aulas", "rapido"]


def test_preco_sem_pesquisa_nunca_sai_como_certo_ou_provavel():
    import importlib.util as iu
    spec = iu.spec_from_file_location("univo_servidor_p", SCRIPT)
    m = iu.module_from_spec(spec)
    spec.loader.exec_module(m)
    r = m.rebaixar_sem_pesquisa("Entre R$ 950 e R$ 1.350.\n\n[Provável] – Fonte: consulta em lojas em 05/12/2026.",
                                "Quanto custa um Raspberry Pi 5?")
    assert "[Provável]" not in r and "Fonte:" not in r and "[Palpite]" in r and "não consulta lojas" in r
    assert m.rebaixar_sem_pesquisa("[Certo] A LDB é de 1996.", "Qual o ano da LDB?") == "[Certo] A LDB é de 1996."
    assert m.proteger_codigos("[CONFERIR: “EF15LP08 – Aplicar”]", "").startswith("[CONFERIR: código da habilidade] –")


def test_erro_dentro_do_fluxo_ou_resposta_vazia_nao_vira_resposta_em_branco(uc):
    """05/12/2026: o OmniRoute abriu o fluxo (200) e mandou o 429 dentro; o app gravou 'Univo (PC)' vazio."""
    m, pedir, _ = uc
    FalsoOmni.erro_no_fluxo = True
    st, r = pedir("POST", "/api/enviar-fluxo", {"texto": "oi"})
    assert st == 200
    fim = [json.loads(l)["fim"] for l in r.decode().splitlines() if '"fim"' in l][0] if isinstance(r, bytes) else r["fim"]
    texto = fim["resposta"]["texto"]
    assert texto.strip() and "limite" in texto and fim["resposta"]["cerebro"] == "fora"
    FalsoOmni.erro_no_fluxo = False
    FalsoOmni.resposta = ""
    st, r = pedir("POST", "/api/enviar", {"texto": "oi"})
    assert r["resposta"]["texto"].strip() and r["resposta"]["cerebro"] == "fora"


def test_pedido_de_imagem_gera_e_guarda_a_imagem_na_resposta(uc, monkeypatch):
    m, pedir, _ = uc
    pedidos = []

    def falsa(desc, limite=150):
        pedidos.append(desc)
        return b"\xff\xd8\xff" + b"0" * 2000
    monkeypatch.setattr(m, "baixar_imagem", falsa)
    antes = len(FalsoOmni.pedidos)
    st, r = pedir("POST", "/api/enviar", {"texto": "desenhe o aluno Fulano de Tal programando"})
    assert st == 200 and r["resposta"]["cerebro"] == "imagem" and r["resposta"]["anexos"][0]["nome"] == "imagem.jpg"
    assert pedidos == ["o aluno [ALUNO] programando"]          # nome de aluno nao sai do celular
    assert len(FalsoOmni.pedidos) == antes                       # imagem nao passa pelo modelo de texto
    st, img = pedir("GET", f"/api/arquivo?m={r['resposta']['id']}&n=imagem.jpg")
    assert st == 200 and img.startswith(b"\xff\xd8\xff")
    assert m.pedido_de_imagem("faça um plano de aula") is None


def test_falha_ao_gerar_imagem_avisa_sem_quebrar(uc, monkeypatch):
    m, pedir, _ = uc

    def falha(desc, limite=150):
        raise TimeoutError("demorou")
    monkeypatch.setattr(m, "baixar_imagem", falha)
    st, r = pedir("POST", "/api/enviar", {"texto": "imagem: um robô azul"})
    assert st == 200 and "Nao consegui gerar a imagem" in r["resposta"]["texto"] and r["resposta"]["anexos"] == []


def test_fotos_mais_faca_um_video_monta_mp4_no_celular(uc, monkeypatch):
    m, pedir, _ = uc
    chamadas = []

    def falso_rodar(cmd, limite=180):
        chamadas.append(cmd)
        Path(cmd[-1]).write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 4000)
        return 0, ""
    monkeypatch.setattr(m, "rodar", falso_rodar)
    foto = base64.b64encode(b"\xff\xd8\xff" + b"1" * 100).decode()
    antes = len(FalsoOmni.pedidos)
    st, r = pedir("POST", "/api/enviar", {"texto": "faça um vídeo de 5 segundos cada",
                                          "arquivos": [{"nome": "a.jpg", "tipo": "image/jpeg", "dados": foto},
                                                       {"nome": "b.jpg", "tipo": "image/jpeg", "dados": foto}]})
    assert st == 200 and r["resposta"]["anexos"][0]["tipo"] == "video/mp4"
    assert "2 foto(s), 5 s cada" in r["resposta"]["texto"] and "nada saiu do aparelho" in r["resposta"]["texto"]
    assert len(FalsoOmni.pedidos) == antes                       # nao passou por IA externa
    cmd = chamadas[0]
    assert cmd[0] == "ffmpeg" and cmd.count("-i") == 2 and "libx264" in cmd
    st, v = pedir("GET", f"/api/arquivo?m={r['resposta']['id']}&n=video.mp4")
    assert st == 200 and v[4:8] == b"ftyp"
    assert m.pedido_de_video("o vídeo da aula ficou bom?") is None


def test_faz_dois_pontos_roda_so_a_tabela_do_cel_faz(uc, monkeypatch):
    m, pedir, _ = uc
    chamadas = []

    def falso_rodar(cmd, limite=180):
        chamadas.append(cmd)
        return (0, "Entendi: cel lanterna ligar\nLanterna acesa.") if cmd[-1] != "--lista" else (0, "liga/apaga a lanterna")
    monkeypatch.setattr(m, "rodar", falso_rodar)
    antes = len(FalsoOmni.pedidos)
    st, r = pedir("POST", "/api/enviar", {"texto": "faz: liga a lanterna; rm -rf ~"})
    assert st == 200 and r["resposta"]["texto"].startswith("Feito.")
    assert chamadas[0][-2:] == ["faz", "liga a lanterna; rm -rf ~"]   # um argumento so, sem shell: o cel faz decide
    assert chamadas[0][0] == "bash" and len(FalsoOmni.pedidos) == antes
    # sem o prefixo: conversa normal, nada roda
    chamadas.clear()
    st, r = pedir("POST", "/api/enviar", {"texto": "liga a lanterna"})
    assert chamadas == [] and len(FalsoOmni.pedidos) == antes + 1


def test_faz_desconhecido_mostra_a_lista(uc, monkeypatch):
    m, pedir, _ = uc
    monkeypatch.setattr(m, "rodar", lambda cmd, limite=180: (4, "Nao reconheci") if cmd[-1] != "--lista" else (0, "LISTA-AQUI"))
    st, r = pedir("POST", "/api/enviar", {"texto": "faz: voar"})
    assert "Não conheço essa ação" in r["resposta"]["texto"] and "LISTA-AQUI" in r["resposta"]["texto"]


def test_habilidade_como_certo_sem_fonte_vira_conferir():
    """06/12/2026 (reavaliacao): o plano trouxe '[Certo] Habilidade (Curriculo Paulista/BNCC - Eixo DS): "Desenvolver
    algoritmos..."' sem fonte: texto oficial redigido pelo modelo. [Certo] so com fonte; o resto nao muda."""
    import importlib.util as iu
    spec = iu.spec_from_file_location("univo_servidor_h", SCRIPT)
    m = iu.module_from_spec(spec)
    spec.loader.exec_module(m)
    r = m.rebaixar_habilidade_sem_fonte(
        '[Certo] Habilidade (Currículo Paulista/BNCC - Eixo DS): "Desenvolver algoritmos."\n\n**Plano**\n1. Aquecimento')
    assert r.startswith("[CONFERIR: texto oficial da habilidade] Habilidade") and "**Plano**" in r
    com_fonte = "[Certo] Habilidade do Currículo Paulista (Fonte: documento que o Rafael anexou)."
    assert m.rebaixar_habilidade_sem_fonte(com_fonte) == com_fonte
    assert m.rebaixar_habilidade_sem_fonte("[Certo] A LDB é de 1996.") == "[Certo] A LDB é de 1996."


# ---------- P12 (07/12/2026): chat <-> univo-core do Termux ----------
def test_termux_dois_pontos_manda_ao_univo_core_e_devolve_os_arquivos(uc, monkeypatch):
    m, pedir, _ = uc
    chamadas = []

    def falso_rodar(cmd, limite=180, cwd=None):
        if cmd[-1] == "cerebro":
            return 0, "cerebro: Tailscale"
        chamadas.append((cmd, cwd))
        Path(cwd, "plano.pdf").write_bytes(b"%PDF-1.4 plano")
        return 0, '  > escrever_arquivo {"caminho": "plano.pdf"}  (codigo)\nPronto: gerei o plano.pdf.'
    monkeypatch.setattr(m, "rodar", falso_rodar)
    antes = len(FalsoOmni.pedidos)
    st, r = pedir("POST", "/api/enviar", {"texto": "termux: gere o plano de aula em PDF"})
    assert st == 200 and r["resposta"]["cerebro"] == "univo-core"
    assert r["resposta"]["texto"].startswith("Pronto: gerei o plano.pdf.") and "escrever_arquivo" not in r["resposta"]["texto"]
    assert [a["nome"] for a in r["resposta"]["anexos"]] == ["plano.pdf"]
    cmd, cwd = chamadas[0]
    assert cmd[0] == "bash" and "-p" in cmd and "gere o plano de aula em PDF" in cmd[-1] and str(cwd) in cmd[-1]
    assert len(FalsoOmni.pedidos) == antes                     # o chat nao pensou: quem fez foi o univo-core
    st, v = pedir("GET", f"/api/arquivo?m={r['resposta']['id']}&n=plano.pdf")
    assert st == 200 and v.startswith(b"%PDF")


def test_anexo_vai_junto_para_a_pasta_do_termux_e_nao_volta_repetido(uc, monkeypatch):
    m, pedir, _ = uc
    vistos = []

    def falso_rodar(cmd, limite=180, cwd=None):
        if cmd[-1] == "cerebro":
            return 0, ""
        vistos.append(sorted(p.name for p in Path(cwd).iterdir()))
        return 0, "Li o arquivo e nao gerei nada novo."
    monkeypatch.setattr(m, "rodar", falso_rodar)
    dados = base64.b64encode(b"a,b\n1,2\n").decode()
    st, r = pedir("POST", "/api/enviar", {"texto": "termux: conte as linhas", "arquivos": [{"nome": "t.csv", "tipo": "text/csv", "dados": dados}]})
    assert st == 200 and vistos == [["t.csv"]] and r["resposta"]["anexos"] == []


def test_so_assunto_de_terminal_vai_ao_termux_sem_prefixo(uc):
    m, _, _ = uc
    assert m.pedido_de_terminal("gere um PDF com o plano de aula de redes") == "gere um PDF com o plano de aula de redes"
    assert m.pedido_de_terminal("crie uma planilha com as notas da prova") is not None
    assert m.pedido_de_terminal("univo-core: mostre a telemetria") == "mostre a telemetria"
    assert m.pedido_de_terminal("o que é um PDF?") is None
    assert m.pedido_de_terminal("bom dia, tudo bem?") is None
    assert m.pedido_de_terminal("faz: liga a lanterna") is None


def test_entregar_do_termux_poe_o_arquivo_numa_conversa_do_chat(uc, tmp_path):
    m, pedir, _ = uc
    arq = tmp_path / "relatorio.txt"
    arq.write_text("ok", encoding="utf-8")
    cid, rid = m.entregar_do_termux(arq, "Seu relatorio")
    st, conv = pedir("GET", f"/api/conversa?id={cid}")
    ult = conv["mensagens"][-1]
    assert ult["papel"] == "univo" and ult["texto"] == "Seu relatorio" and ult["anexos"][0]["nome"] == "relatorio.txt"
    st, v = pedir("GET", f"/api/arquivo?m={rid}&n=relatorio.txt")
    assert st == 200 and v == b"ok"
    cid2, _ = m.entregar_do_termux(arq)                          # a mesma conversa "Do Termux" junta as entregas
    assert cid2 == cid


# ---- 08/12/2026 (Rafael: "o chat e o univo do Termux devem ser um so e vice-versa"): a MESMA conversa nos dois lados
def test_conversa_do_chat_vira_sessao_do_univo_core_e_continua_nela(uc, monkeypatch):
    m, pedir, tmp = uc
    sess = tmp / "sessoes"
    monkeypatch.setattr(m, "SESSOES", sess)
    chamadas = []

    def falso_rodar(cmd, limite=180, cwd=None):
        if cmd[-1] == "cerebro":
            return 0, ""
        chamadas.append(cmd)
        return 0, "feito"
    monkeypatch.setattr(m, "rodar", falso_rodar)
    st, r = pedir("POST", "/api/enviar", {"texto": "termux: gere o relatorio em PDF"})
    cid = r["conversa"]
    arq = str(sess / f"chat-{cid}.jsonl")
    assert "--retomar" in chamadas[0] and chamadas[0][chamadas[0].index("--retomar") + 1] == arq
    antes = len(FalsoOmni.pedidos)
    st, r2 = pedir("POST", "/api/enviar", {"texto": "e agora resuma em 3 linhas", "conversa": cid})
    assert r2["resposta"]["cerebro"] == "univo-core" and len(FalsoOmni.pedidos) == antes, "conversa ligada fica no univo-core"
    assert chamadas[1][chamadas[1].index("--retomar") + 1] == arq


def test_sessao_do_termux_aparece_no_chat_e_atualiza_quando_cresce(uc, monkeypatch):
    m, pedir, tmp = uc
    sess = tmp / "sessoes"
    sess.mkdir()
    monkeypatch.setattr(m, "SESSOES", sess)
    f = sess / "20261208-010000.jsonl"
    linhas = [{"role": "user", "content": "liste meus projetos"},
              {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
              {"role": "tool", "content": "saida da ferramenta"},
              {"role": "assistant", "content": "Tem 5 projetos."}]
    f.write_text("\n".join(json.dumps(l) for l in linhas) + "\n", encoding="utf-8")
    st, lista = pedir("GET", "/api/conversas")
    conv = [c for c in lista if c["titulo"].startswith("Terminal: ")]
    assert len(conv) == 1 and conv[0]["titulo"] == "Terminal: liste meus projetos"
    st, c = pedir("GET", f"/api/conversa?id={conv[0]['id']}")
    assert [(x["papel"], x["texto"]) for x in c["mensagens"]] == [("rafael", "liste meus projetos"), ("univo", "Tem 5 projetos.")]
    with f.open("a", encoding="utf-8") as h:
        h.write(json.dumps({"role": "user", "content": "[Pedido do Rafael pelo Univo Chat (o app). Trabalhe na pasta X.]\n\nqual o maior?"}) + "\n")
        h.write(json.dumps({"role": "assistant", "content": "O Ordoc."}) + "\n")
    import os, time as t
    os.utime(f, (t.time() + 5, t.time() + 5))
    st, lista = pedir("GET", "/api/conversas")
    st, c = pedir("GET", f"/api/conversa?id={conv[0]['id']}")
    assert [(x["papel"], x["texto"]) for x in c["mensagens"]][-2:] == [("rafael", "qual o maior?"), ("univo", "O Ordoc.")]
    st, lista = pedir("GET", "/api/conversas")
    assert len([x for x in lista if x["titulo"].startswith("Terminal: ")]) == 1, "nao duplica"
