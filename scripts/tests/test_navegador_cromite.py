"""navegador-cromite.py (09/12/2026): quadro WebSocket mascarado, leitura de quadros (curto, 126 e fragmentado),
resposta casada pelo id e URL só http/https. Sem celular nem rede."""
import importlib.util
import json
import pathlib
import socket
import struct

import pytest

spec = importlib.util.spec_from_file_location("nc", pathlib.Path(__file__).resolve().parents[1] / "navegador-cromite.py")
nc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nc)


def desmascara(q):
    assert q[0] == 0x81 and q[1] & 0x80
    n, i = q[1] & 0x7F, 2
    if n == 126:
        n, i = struct.unpack(">H", q[2:4])[0], 4
    m = q[i:i + 4]
    return bytes(b ^ m[k % 4] for k, b in enumerate(q[i + 4:i + 4 + n])).decode()


def quadro_servidor(texto, fin=True, op=1):
    d = texto.encode()
    cab = bytes([(0x80 if fin else 0) | op])
    cab += bytes([len(d)]) if len(d) < 126 else bytes([126]) + struct.pack(">H", len(d))
    return cab + d


def test_quadro_do_cliente_e_mascarado_e_volta():
    for t in ("oi", "x" * 300):
        assert desmascara(nc.ws_quadro(t)) == t


def test_le_quadros_e_casa_resposta_pelo_id():
    a, b = socket.socketpair()
    ws = nc.WS.__new__(nc.WS)
    ws.s, ws.buf, ws.n = a, b"", 0
    grande = json.dumps({"id": 1, "result": {"v": "y" * 200}})
    # evento antes da resposta, resposta grande (126) e uma mensagem fragmentada
    b.sendall(quadro_servidor(json.dumps({"method": "Page.loadEventFired"})) + quadro_servidor(grande)
              + quadro_servidor('{"id": 2, "res', fin=False) + quadro_servidor('ult": {}}', op=0))
    eventos = []
    assert ws.chamar("Page.enable", eventos=eventos) == {"v": "y" * 200}
    assert eventos == ["Page.loadEventFired"]
    assert desmascara(b.recv(4096)).startswith('{"id": 1, "method": "Page.enable"')
    assert ws.chamar("Runtime.evaluate") == {}
    a.close()
    b.close()


@pytest.mark.parametrize("u", ["file:///etc/passwd", "javascript:alert(1)", "", "ftp://x"])
def test_url_so_http(u):
    with pytest.raises(nc.Falha):
        nc.url_valida(u)
