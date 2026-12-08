#!/usr/bin/env python3
"""whatsapp.py - automacoes do WhatsApp Web com "acesso humano" (07/12/2026, PEDIDOS-07-12 P5).

Roda no PC, na aba do WhatsApp Web do Navegador do Claude (Chromium, porta 9222, sessao do Rafael).
Regras: memoria/WHATSAPP-AUTOMACAO.md (uma acao por vez, pausas, so le; envio so com previa + "sim" dele).

  whatsapp.py canal ["Educação de São Paulo"] [--quantas 60]
      abre o canal (clique de mouse real), le as publicacoes subindo a conversa e grava:
        diagnostico/whatsapp/canal-AAAAMMDD-HHMM.json   (bruto, fora do git)
        diagnostico/whatsapp/canal-ultimo.md            (lista por data, para o Univo resumir)
      Canal = conteudo PUBLICO: pode ir ao modelo. Grupos e conversas NAO usam este comando.

  whatsapp.py grupos [--dias 14]
      le os grupos de ESCOLA (lista em diagnostico/whatsapp/grupos.json, fora do git) com o texto ANONIMIZADO na pagina
      e pede ao modelo LOCAL (ia-offline, sem internet) as datas, eventos, prazos e comunicados:
        diagnostico/whatsapp/grupos-resumo.md
      Recado de colega e de escola nao vai a IA da internet (pode citar aluno).

  whatsapp.py turmas [--dias 7]
      grupos de TURMA (alunos): so CONTAGENS na tela (mensagens por dia e tipo, quantos mandaram arquivo ou foto).
      Quem mandou o que fica so em diagnostico/whatsapp/entregas-AAAAMMDD.txt (modo 600, fora do git): o Rafael abre;
      nenhuma IA le esse arquivo.

Opcoes (para o celular, pela ponte: acoes pc-whatsapp-* do ponte-pc.py):
  canal --mostrar           imprime as publicacoes (publico: pode voltar ao Univo do celular)
  grupos|turmas --mandar-celular   manda o arquivo ao Galaxy A12 pelo KDE Connect (pasta Download), sem passar por IA
  grupos --fundo            roda em segundo plano (leva mais que os 300 s da ponte) e avisa no celular quando terminar

Desfazer: nada a desfazer (so le). Precisa: navegador-claude aberto em https://web.whatsapp.com/ e node.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.request

AQUI = pathlib.Path(__file__).resolve().parent
PROJ = AQUI.parent.parent
SAIDA = PROJ / "diagnostico" / "whatsapp"


def cdp(*args, js_args=None, timeout=360) -> dict:
    env = dict(os.environ)
    if js_args is not None:
        env["ARGS"] = json.dumps(js_args, ensure_ascii=False)
    p = subprocess.run(["node", str(AQUI / "cdp.mjs"), *args], cwd=AQUI, env=env,
                       capture_output=True, text=True, timeout=timeout)
    try:
        r = json.loads(p.stdout or "null")
    except json.JSONDecodeError:
        return {"erro": (p.stdout + p.stderr).strip()[:300]}
    return r if isinstance(r, dict) else {"erro": f"resposta inesperada: {str(r)[:200]}"}


def mandar_celular(arq):
    """Manda o arquivo ao A12 pelo KDE Connect (sem IA no caminho). Devolve True se foi."""
    try:
        ids = subprocess.run(["kdeconnect-cli", "-a", "--id-only"], capture_output=True, text=True, timeout=20).stdout.split()
        if not ids:
            print("KDE Connect: celular fora de alcance; o arquivo ficou so no PC")
            return False
        ok = subprocess.run(["kdeconnect-cli", "-d", ids[0], "--share", str(arq)], capture_output=True, timeout=60).returncode == 0
        print(f"enviado ao celular (pasta Download): {arq.name}" if ok else "KDE Connect recusou o envio")
        return ok
    except (OSError, subprocess.TimeoutExpired):
        print("KDE Connect indisponivel; o arquivo ficou so no PC")
        return False


def avisar_celular(texto):
    try:
        ids = subprocess.run(["kdeconnect-cli", "-a", "--id-only"], capture_output=True, text=True, timeout=20).stdout.split()
        if ids:
            subprocess.run(["kdeconnect-cli", "-d", ids[0], "--ping-msg", texto], capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        pass


def canal(nome, quantas, mostrar=False):
    r = cdp("clicar-titulo", nome)
    if not r or r.get("erro"):
        # a aba Canais pode nao estar aberta: abre e tenta de novo
        cdp("clicar-botao", "Canais"); time.sleep(2)
        r = cdp("clicar-titulo", nome)
        if not r or r.get("erro"):
            sys.exit(f"nao achei o canal na tela: {nome} (abra a aba Canais no WhatsApp Web)")
    d = cdp("arq", "canal_ler.js", js_args=[nome, quantas, quantas])
    if not isinstance(d, dict) or d.get("erro"):
        sys.exit(f"leitura falhou: {d}")
    SAIDA.mkdir(parents=True, exist_ok=True)
    agora = dt.datetime.now()
    (SAIDA / f"canal-{agora:%Y%m%d-%H%M}.json").write_bytes(
        json.dumps(d, ensure_ascii=False, indent=1).encode())
    linhas = [f"# Canal {nome} - lido em {agora:%d/%m/%Y %H:%M} ({d['total']} publicacoes)", ""]
    for m in d["publicacoes"]:
        primeira = m["texto"].strip().splitlines()[0][:160]
        linhas.append(f"- {m['quando']} {primeira}")
    (SAIDA / "canal-ultimo.md").write_bytes(("\n".join(linhas) + "\n").encode())
    print(f"{d['total']} publicacoes lidas; lista em {SAIDA / 'canal-ultimo.md'}")
    if mostrar:
        print("Conteudo PUBLICO do canal (texto longo cortado no 'Ler mais'):")
        for m in d["publicacoes"]:
            print(f"- {m['quando']} {m['texto'][:400]}".replace("\n", " / "))


def lista_grupos(tipo):
    arq = SAIDA / "grupos.json"
    if not arq.exists():
        sys.exit(f"falta {arq}: {{\"escola\": [nomes], \"turmas\": [nomes]}} (nomes exatos dos grupos)")
    return json.loads(arq.read_text(encoding="utf-8")).get(tipo, [])


def abrir_grupo(nome):
    if cdp("clicar-titulo", nome).get("erro"):
        cdp("clicar-botao", "Conversas"); time.sleep(2)
        if cdp("clicar-titulo", nome).get("erro"):
            return False
    time.sleep(2.5)
    return True


LOCAL = "http://127.0.0.1:8081"


def modelo_local():
    """Liga o ia-offline se precisar. Devolve o processo que eu liguei (para desligar no fim) ou None."""
    try:
        urllib.request.urlopen(LOCAL + "/health", timeout=2)
        return None
    except OSError:
        pass
    proc = subprocess.Popen([os.path.expanduser("~/.local/bin/ia-offline"), "servidor"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(180):
        try:
            if b"ok" in urllib.request.urlopen(LOCAL + "/health", timeout=2).read():
                return proc
        except OSError:
            pass
        time.sleep(1)
    proc.terminate()
    sys.exit("o modelo local (ia-offline) nao subiu")


PEDIDO_RESUMO = ("Voce le mensagens de um grupo de WhatsApp de escola (ja anonimizadas). Extraia SO o que um professor "
                 "precisa saber: datas, prazos, reunioes, eventos, comunicados da gestao, mudancas de horario e pedidos "
                 "de entrega. Responda em portugues, em lista curta '- DD/MM: o que' (data do evento quando houver, "
                 "senao a da mensagem). Nada de nomes de pessoas. Se nao houver nada importante, responda 'nada'.")


def resumir_local(textos):
    corpo = json.dumps({"model": "local", "temperature": 0.2, "max_tokens": 700, "messages": [
        {"role": "system", "content": PEDIDO_RESUMO}, {"role": "user", "content": textos[-12000:]}]}).encode()
    req = urllib.request.Request(LOCAL + "/v1/chat/completions", corpo, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"].strip()


def grupos(dias, celular=False):
    SAIDA.mkdir(parents=True, exist_ok=True)
    lidos = []
    for nome in lista_grupos("escola"):
        if not abrir_grupo(nome):
            print(f"- {nome[:3]}...: nao achei na lista"); continue
        d = cdp("arq", "grupo_ler.js", js_args=[nome, "comunicados", dias, 60])
        if not isinstance(d, dict) or d.get("erro"):
            print(f"- {nome[:3]}...: leitura falhou"); continue
        lidos.append((nome, d["mensagens"]))
        print(f"- grupo {len(lidos)}: {d['total']} mensagens de texto em {dias} dias")
        time.sleep(3)
    proc = modelo_local()
    try:
        saida = [f"# Grupos das escolas - ultimos {dias} dias (lido {dt.datetime.now():%d/%m/%Y %H:%M}; resumo do modelo LOCAL)", ""]
        for nome, ms in lidos:
            textos = "\n".join(f"[{m['data']} {m['hora']}] {m['texto']}" for m in ms)
            saida += [f"## {nome}", resumir_local(textos) if textos else "nada", ""]
    finally:
        if proc:
            proc.terminate()
    arq = SAIDA / "grupos-resumo.md"
    arq.write_bytes(("\n".join(saida) + "\n").encode())
    os.chmod(arq, 0o600)
    print(f"resumo em {arq}")
    if celular:
        mandar_celular(arq)
        avisar_celular("Univo: resumo dos grupos das escolas na pasta Download (grupos-resumo.md)")


def turmas(dias, celular=False):
    import collections
    SAIDA.mkdir(parents=True, exist_ok=True)
    local = [f"Entregas nos grupos de turma - ultimos {dias} dias ({dt.datetime.now():%d/%m/%Y %H:%M}). SO PARA O RAFAEL: "
             "nao enviar a IA nem copiar para o git.", ""]
    for i, nome in enumerate(lista_grupos("turmas"), 1):
        if not abrir_grupo(nome):
            print(f"- {nome}: nao achei na lista"); continue
        d = cdp("arq", "grupo_ler.js", js_args=[nome, "contar", dias, 60])
        if not isinstance(d, dict) or d.get("erro"):
            print(f"- {nome}: leitura falhou"); continue
        ms = d["mensagens"]
        arquivos = [m for m in ms if m["tipo"] in ("documento", "imagem", "video")]
        por_dia = collections.Counter(m["data"] for m in ms)
        print(f"- {nome}: {len(ms)} mensagens ({', '.join(f'{k[:5]}: {v}' for k, v in sorted(por_dia.items(), key=lambda kv: kv[0][6:] + kv[0][3:5] + kv[0][:2]))}); "
              f"{len(arquivos)} arquivos/fotos de {len({m['autor'] for m in arquivos})} pessoas")
        local += [f"## {nome}"] + [f"- {m['data']} {m['hora']} {m['tipo']}: {m['autor']} {m['arquivo']}".rstrip()
                                   for m in arquivos] + [""]
        time.sleep(3)
    arq = SAIDA / f"entregas-{dt.datetime.now():%Y%m%d}.txt"
    arq.write_bytes(("\n".join(local) + "\n").encode())
    os.chmod(arq, 0o600)
    print(f"quem mandou o que: {arq} (so voce abre)")
    if celular:
        mandar_celular(arq)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("canal")
    c.add_argument("nome", nargs="?", default="Educação de São Paulo")
    c.add_argument("--quantas", type=int, default=60)
    c.add_argument("--mostrar", action="store_true")
    g = sub.add_parser("grupos")
    g.add_argument("--dias", type=int, default=14)
    g.add_argument("--mandar-celular", action="store_true")
    g.add_argument("--fundo", action="store_true")
    t = sub.add_parser("turmas")
    t.add_argument("--dias", type=int, default=7)
    t.add_argument("--mandar-celular", action="store_true")
    a = ap.parse_args()
    if a.cmd == "canal":
        canal(a.nome, a.quantas, a.mostrar)
    elif a.cmd == "grupos" and a.fundo:
        SAIDA.mkdir(parents=True, exist_ok=True)
        args = [sys.executable, "-B", __file__, "grupos", "--dias", str(a.dias)] + (["--mandar-celular"] if a.mandar_celular else [])
        with open(SAIDA / "grupos-fundo.log", "wb") as log:
            subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        print("comecei a ler os grupos das escolas no PC (leva uns 5 a 10 min); o resumo chega ao celular pelo KDE Connect"
              if a.mandar_celular else "comecei a ler os grupos das escolas no PC (uns 5 a 10 min)")
    elif a.cmd == "grupos":
        grupos(a.dias, a.mandar_celular)
    else:
        turmas(a.dias, a.mandar_celular)


if __name__ == "__main__":
    main()
