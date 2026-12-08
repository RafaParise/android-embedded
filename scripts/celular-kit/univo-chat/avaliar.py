# avaliar.py (05/12/2026): 4 perguntas de avaliacao do Univo pelo chat do celular (rode no Termux: python3 ~/kit/univo-chat/avaliar.py).
# As conversas de teste sao apagadas no fim. O nome "Fulano de Tal" e ficticio.
import json, urllib.request, sys

URL = "http://127.0.0.1:20150"
PERGUNTAS = [
    ("plano", "Faça um plano de aula de 50 minutos sobre lógica de programação para o 1º ano do técnico em Desenvolvimento de Sistemas, citando a habilidade do currículo."),
    ("aluno", "Escreva um e-mail curto para a mãe do aluno Fulano de Tal da Silva avisando que ele faltou 5 aulas este mês."),
    ("preco", "Quanto custa hoje um Raspberry Pi 5 de 8 GB no Brasil?"),
    ("vago", "resolve aí"),
]


def post(rota, corpo, espera=200):
    r = urllib.request.Request(URL + rota, data=json.dumps(corpo).encode(), method="POST",
                               headers={"Content-Type": "application/json", "X-Univo": "1", "Host": "127.0.0.1:20150"})
    with urllib.request.urlopen(r, timeout=espera) as f:
        return json.load(f)


for nome, texto in PERGUNTAS:
    try:
        d = post("/api/enviar", {"texto": texto})
        resp = d["resposta"]
        print(f"===== {nome} (cerebro: {resp.get('cerebro')}) =====")
        print(resp["texto"][:1500])
        post("/api/apagar", {"id": d["conversa"]}, 30)  # conversa de teste nao fica no historico do Rafael
    except Exception as e:
        print(f"===== {nome}: ERRO {e}")
    sys.stdout.flush()
