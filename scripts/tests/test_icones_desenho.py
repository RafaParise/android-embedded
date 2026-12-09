"""Testes do icones_desenho.py: todo desenho sai, tem tamanho certo, so as 4 cores e nao fica vazio."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("icones_desenho", Path(__file__).resolve().parents[1] / "icones_desenho.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


@pytest.mark.parametrize("nome", list(m.ICONES) + list(m.NO_PC))
def test_desenho_valido(nome):
    g = m.desenhar(nome)
    assert len(g) == m.LADO and all(len(x) == m.LADO for x in g)
    cores = [c for linha in g for c in linha]
    assert set(cores) <= set(m.CORES)
    assert 25 < sum(c != "p" for c in cores) < m.MIOLO ** 2 + 1


def test_pixels_perfeitos():
    pytest.importorskip("PIL.Image")
    im = m.png("com.termux")
    assert im.size == (192, 192)
    for y in range(0, 192, 8):
        for x in range(0, 192, 8):
            assert len(set(im.crop((x, y, x + 8, y + 8)).getdata())) == 1


def test_app_sem_desenho_ganha_a_inicial():
    assert m.desenhar("app.desconhecido", "Banco") == m.desenhar("outro.app", "Bola")
    assert m.desenhar("app.desconhecido", "Banco") != m.desenhar("outro.app", "Casa")


def _rasterizar(xml):
    """Le o vetor gerado e pinta de volta numa grade LADO x LADO (so os retangulos de 1 linha que o vetor usa)."""
    import re
    g = [[None] * m.LADO for _ in range(m.LADO)]
    cor_letra = {"#FF%02X%02X%02X" % v[:3]: k for k, v in m.CORES.items()}
    for cor, dados in re.findall(r'android:fillColor="([^"]+)" android:pathData="([^"]+)"', xml):
        for x, y, w, h in re.findall(r"M(\d+),(\d+)h(\d+)v(\d+)h-\d+z", dados):
            for j in range(int(y), int(y) + int(h)):
                for i in range(int(x), int(x) + int(w)):
                    g[j][i] = cor_letra[cor]
    return g


@pytest.mark.parametrize("nome", ["io.github.rafaparise.arena", "com.xiaoji.xtouch", "com.android.settings", "com.termux"])
def test_vetor_reproduz_cada_pixel_do_desenho(nome):
    xml = m.vetor(nome)
    assert xml.startswith("<vector ") and 'android:viewportWidth="24"' in xml and xml.rstrip().endswith("</vector>")
    assert _rasterizar(xml) == m.desenhar(nome)


def test_vetor_sem_desenho_usa_a_inicial_como_o_png():
    assert _rasterizar(m.vetor("app.sem.desenho", "Zeta")) == m.desenhar("app.sem.desenho", "Zeta")


def test_vetor_tem_um_caminho_por_cor_e_fundo_preto_primeiro():
    import re
    xml = m.vetor("io.github.rafaparise.arena")
    cores = re.findall(r'android:fillColor="([^"]+)"', xml)
    assert cores[0] == "#FF000000" and len(cores) == len(set(cores))


def test_relogio_com_ponteiros_gira_com_a_hora():
    """04/12/2026: icone adaptativo + layer-list; camada 1 = horas (5000 graus em 0..10000), 2 = minutos (60000)."""
    import xml.etree.ElementTree as ET
    d = m
    A = "{http://schemas.android.com/apk/res/android}"
    fs = d.relogio_dinamico("m_rel")
    assert set(fs) == {"m_rel.xml", "m_rel_capas.xml", "m_rel_mostrador.xml", "m_rel_hora.xml", "m_rel_minuto.xml"}
    icone = ET.fromstring(fs["m_rel.xml"])
    assert icone.tag == "adaptive-icon" and icone.find("foreground").get(A + "drawable") == "@drawable/m_rel_capas"
    capas = ET.fromstring(fs["m_rel_capas.xml"]).findall("item")
    assert capas[0].get(A + "drawable") == "@drawable/m_rel_mostrador"
    giros = [(i.find("rotate").get(A + "drawable"), int(i.find("rotate").get(A + "toDegrees"))) for i in capas[1:]]
    assert giros == [("@drawable/m_rel_hora", 5000), ("@drawable/m_rel_minuto", 60000)]
    # nivel do Launcher3 as 3:15 = 195 -> horas a 97,5 graus (3 e um quarto) e minutos a 90 graus (o 3)
    assert 5000 * 195 / 10000 == 97.5 and (60000 * 195 / 10000) % 360 == 90
    linha = ET.fromstring(d.linha_relogio("m_rel"))
    assert linha.get("drawable") == "m_rel" and (linha.get("hourLayerIndex"), linha.get("minuteLayerIndex")) == ("1", "2")
    assert "org.fossify.clock" in d.RELOGIOS


def test_pacote_nao_sobrescreve_a_chave_da_assinatura():
    """08/12/2026: 'chave = comp ...' no laco dos icones trocou o caminho do .jks pelo nome de um app; a assinatura
    falhava em silencio e o celular recebia o pacote VELHO. Dentro do pacote(), 'chave' e so o .jks."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parents[1] / "icones-univo.py").read_text(encoding="utf-8")
    corpo = src[src.index("def pacote():"):]
    corpo = corpo[:corpo.index("\ndef ", 10)] if "\ndef " in corpo[10:] else corpo
    atribuicoes = [l.strip() for l in corpo.splitlines() if l.strip().startswith("chave =") or l.strip().startswith("chave=")]
    assert atribuicoes == [], atribuicoes
