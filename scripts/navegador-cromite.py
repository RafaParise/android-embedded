#!/usr/bin/env python3
"""navegador-cromite.py - navegador de TESTE no próprio celular pelo Cromite (09/12/2026; o Fennec do navegador-a12.py
saiu do A12). Fala o protocolo DevTools do Chromium pela porta abstrata "chrome_devtools_remote" que o Cromite abre
quando a depuração USB está ligada (só o shell do adb conecta nela). Só biblioteca padrão.

  python3 scripts/navegador-cromite.py abrir <url> [--foto arq.png] [--texto arq.txt] [--esperar 20]
        abre a URL numa ABA NOVA, espera carregar, mostra título, endereço final e tamanho do texto; fecha a aba no fim
  python3 scripts/navegador-cromite.py status    versão do Cromite e quantas abas estão abertas

Não mexe nas abas do Rafael (cria e fecha só a sua). O túnel do adb (tcp:9333) é aberto só durante o comando e fechado
no fim, mesmo com erro. Com --foto o Cromite vem para a tela durante o comando (o Android não desenha aba escondida) e no
fim volta a tela inicial; se o Cromite já estiver na frente (alguém usando), recusa sem --forcar. Fora de casa: ANDROID_SERIAL=100.64.0.2:5555.
Saída: 0 = ok, 1 = falhou, 2 = sem celular ou sem o Cromite aberto.
"""
import argparse
import base64
import http.client
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time

PORTA = 9333
SOCKET = "localabstract:chrome_devtools_remote"
PACOTE = "org.cromite.cromite"


class Falha(Exception):
    pass


def adb(*args, timeout=30):
    cmd = ["adb"] + (["-s", os.environ["ANDROID_SERIAL"]] if os.environ.get("ANDROID_SERIAL") else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def url_valida(u):
    if not re.match(r"^https?://[^\s]+$", u or ""):
        raise Falha(f"URL inválida (só http/https): {u!r}")
    return u


# ---------------------------------------------------------------- WebSocket mínimo (RFC 6455, só o que o CDP usa)
def ws_quadro(texto):
    """Quadro de texto do cliente (sempre mascarado, como manda a RFC)."""
    dados = texto.encode("utf-8")
    cab = bytearray([0x81])
    n = len(dados)
    if n < 126:
        cab.append(0x80 | n)
    elif n < 65536:
        cab += bytes([0x80 | 126]) + struct.pack(">H", n)
    else:
        cab += bytes([0x80 | 127]) + struct.pack(">Q", n)
    mascara = os.urandom(4)
    return bytes(cab) + mascara + bytes(b ^ mascara[i % 4] for i, b in enumerate(dados))


class WS:
    def __init__(self, url, timeout=30):
        m = re.match(r"ws://([^/:]+):(\d+)(/.*)", url)
        if not m:
            raise Falha(f"endereço do DevTools inesperado: {url}")
        self.s = socket.create_connection((m.group(1), int(m.group(2))), timeout=timeout)
        chave = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET {m.group(3)} HTTP/1.1\r\nHost: {m.group(1)}:{m.group(2)}\r\nUpgrade: websocket\r\n"
                        f"Connection: Upgrade\r\nSec-WebSocket-Key: {chave}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            pedaco = self.s.recv(4096)
            if not pedaco:
                raise Falha("o DevTools fechou na abertura")
            resp += pedaco
        if b" 101 " not in resp.split(b"\r\n", 1)[0]:
            raise Falha("o DevTools recusou: " + resp.split(b"\r\n", 1)[0].decode(errors="replace"))
        self.buf = resp.split(b"\r\n\r\n", 1)[1]
        self.n = 0

    def _ler(self, n):
        while len(self.buf) < n:
            pedaco = self.s.recv(65536)
            if not pedaco:
                raise Falha("o DevTools fechou a conexão")
            self.buf += pedaco
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def receber(self):
        partes = []
        while True:
            b1, b2 = self._ler(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._ler(8))[0]
            dados = self._ler(n)
            op = b1 & 0x0F
            if op == 0x8:
                raise Falha("o DevTools encerrou")
            if op in (0x1, 0x0):
                partes.append(dados)
                if b1 & 0x80:
                    return json.loads(b"".join(partes).decode("utf-8"))

    def chamar(self, metodo, params=None, eventos=None):
        self.n += 1
        meu = self.n
        self.s.sendall(ws_quadro(json.dumps({"id": meu, "method": metodo, "params": params or {}})))
        while True:
            m = self.receber()
            if m.get("id") == meu:
                if "error" in m:
                    raise Falha(f"{metodo}: {m['error'].get('message')}")
                return m.get("result", {})
            if eventos is not None and "method" in m:
                eventos.append(m["method"])

    def esperar_evento(self, nome, eventos, limite):
        fim = time.time() + limite
        if nome in eventos:
            return True
        self.s.settimeout(1)
        while time.time() < fim:
            try:
                m = self.receber()
            except (socket.timeout, TimeoutError):
                continue
            if m.get("method") == nome:
                return True
        return False

    def fechar(self):
        try:
            self.s.close()
        except OSError:
            pass


# ---------------------------------------------------------------- HTTP do DevTools
def http_json(metodo, caminho) -> "dict | list":
    c = http.client.HTTPConnection("127.0.0.1", PORTA, timeout=15)
    try:
        c.request(metodo, caminho, headers={"Host": f"127.0.0.1:{PORTA}"})
        r = c.getresponse()
        corpo = r.read().decode("utf-8", errors="replace")
        if r.status >= 400:
            raise Falha(f"DevTools {metodo} {caminho}: HTTP {r.status} {corpo[:120]}")
        if not corpo.strip().startswith(("{", "[")):
            raise Falha(f"DevTools {caminho}: resposta inesperada {corpo[:80]!r}")
        return json.loads(corpo)
    finally:
        c.close()


def com_tunel(trabalho):
    rc, out = adb("shell", "pidof", PACOTE)
    if rc != 0 or not out.strip():
        raise SystemExit(f"o Cromite não está aberto no celular (abra-o uma vez): {out[:80]}") from None
    rc, out = adb("forward", f"tcp:{PORTA}", SOCKET)
    if rc != 0:
        print(f"sem celular no adb: {out[:120]}")
        return 2
    try:
        return trabalho()
    finally:
        adb("forward", "--remove", f"tcp:{PORTA}")
        _, lista = adb("forward", "--list")
        if f"tcp:{PORTA}" in lista:
            print(f"AVISO: o túnel tcp:{PORTA} não fechou; feche com: adb forward --remove tcp:{PORTA}")


def cmd_status():
    def t():
        v = dict(http_json("GET", "/json/version"))
        abas = [x for x in list(http_json("GET", "/json/list")) if x.get("type") == "page"]
        print(f"Cromite: {v.get('Browser')} | protocolo {v.get('Protocol-Version')} | abas abertas: {len(abas)}")
        return 0
    return com_tunel(t)


def cromite_na_frente():
    _, out = adb("shell", "dumpsys window | grep -m1 mCurrentFocus")
    return PACOTE in out


def cmd_abrir(url, foto=None, texto=None, esperar=20, forcar=False):
    url_valida(url)
    if foto and cromite_na_frente() and not forcar:
        print("recusado: o Cromite está aberto na tela (alguém usando). Use --forcar para passar por cima.")
        return 1

    def t():
        # No Android o /json/new responde 500 ("Could not create new page"): a aba nasce pelo Target.createTarget do
        # navegador (conferido no A12 em 09/12) e a conversa segue pelo endereço da própria aba
        nav = WS(str(dict(http_json("GET", "/json/version"))["webSocketDebuggerUrl"]).replace("localhost", "127.0.0.1"))
        alvo_id = nav.chamar("Target.createTarget", {"url": "about:blank"})["targetId"]
        ws = None
        try:
            aba = next((x for x in list(http_json("GET", "/json/list")) if x.get("id") == alvo_id), None)
            if not aba or not aba.get("webSocketDebuggerUrl"):
                raise Falha("a aba nova não apareceu na lista do DevTools")
            ws = WS(str(aba["webSocketDebuggerUrl"]).replace("localhost", "127.0.0.1"))
            eventos = []
            ws.chamar("Page.enable", eventos=eventos)
            t0 = time.time()
            ws.chamar("Page.navigate", {"url": url}, eventos=eventos)
            carregou = ws.esperar_evento("Page.loadEventFired", eventos, esperar)
            ms = int((time.time() - t0) * 1000)
            r = ws.chamar("Runtime.evaluate", {"expression": "JSON.stringify([document.title, location.href, "
                                                              "(document.body ? document.body.innerText : '')])",
                                               "returnByValue": True})
            titulo, final, corpo = json.loads(r.get("result", {}).get("value") or '["","",""]')
            print(f"título: {titulo}\nendereço final: {final}\ncarregou: {'sim' if carregou else 'NÃO (tempo esgotado)'} "
                  f"em {ms} ms | texto: {len(corpo)} caracteres")
            if texto:
                with open(texto, "w", encoding="utf-8") as f:
                    f.write(corpo)
                print(f"texto salvo em {texto}")
            if foto:
                # aba em segundo plano não é desenhada no Android (a foto esgotava o tempo): traz para a frente só agora
                adb("shell", "monkey", "-p", PACOTE, "-c", "android.intent.category.LAUNCHER", "1")
                ws.chamar("Page.bringToFront")
                time.sleep(2)
                ws.s.settimeout(45)
                img = ws.chamar("Page.captureScreenshot", {"format": "png"})
                with open(foto, "wb") as f:
                    f.write(base64.b64decode(img["data"]))
                print(f"foto salva em {foto}")
            return 0 if carregou else 1
        finally:
            if ws is not None:
                ws.fechar()
            if foto:
                adb("shell", "input", "keyevent", "3")
            try:
                nav.chamar("Target.closeTarget", {"targetId": alvo_id})
            except (Falha, OSError):
                print("AVISO: a aba de teste não fechou; feche no Cromite")
            nav.fechar()
    return com_tunel(t)


def main(argv=None):
    ap = argparse.ArgumentParser(description="navegador de teste no Cromite do A12 (DevTools pelo adb)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("abrir")
    a.add_argument("url")
    a.add_argument("--foto")
    a.add_argument("--texto")
    a.add_argument("--esperar", type=int, default=20)
    a.add_argument("--forcar", action="store_true")
    sub.add_parser("status")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "status":
            return cmd_status()
        return cmd_abrir(args.url, args.foto, args.texto, args.esperar, args.forcar)
    except Falha as e:
        print(f"falhou: {e}")
        return 1
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"sem conexão com o celular: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
