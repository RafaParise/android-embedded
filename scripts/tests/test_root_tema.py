"""root/tema-retro/baixar-fonte.py: simulacao nao grava nem usa rede, escolha da fonte no zip, extracao sem
zip-slip, recusa de nao-fonte e de MD5 errado, e o zip do modulo. Sem rede: o download e sempre falso."""
import io
import zipfile

import pytest

TTF = b"\x00\x01\x00\x00" + b"fonte-falsa" * 10


@pytest.fixture
def bf(importa_script, tmp_path, monkeypatch):
    m = importa_script("root/tema-retro/baixar-fonte.py")
    monkeypatch.setattr(m, "RAIZ", tmp_path)
    return m


def zip_com(caminho, membros):
    with zipfile.ZipFile(caminho, "w") as z:
        for nome, dados in membros.items():
            z.writestr(nome, dados)
    return caminho


def test_simulacao_nao_grava_nem_baixa(bf, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bf, "baixar", lambda *a: pytest.fail("simulacao nao pode baixar"))
    assert bf.main([]) == 0
    assert "SIMULACAO" in capsys.readouterr().out
    assert not (tmp_path / "diagnostico").exists()


def test_escolher_membro(bf):
    assert bf.escolher_membro(["a/Px437_IBM_VGA_8x16.ttf", "b/PxPlus_IBM_VGA_8x16.ttf"]) == "b/PxPlus_IBM_VGA_8x16.ttf"
    assert bf.escolher_membro(["a/Px437_IBM_VGA_8x16.ttf"]) == "a/Px437_IBM_VGA_8x16.ttf"
    assert bf.escolher_membro(["a/", "a/Outra.ttf"]) is None


def test_extrai_com_nome_fixo_sem_zip_slip(bf, tmp_path):
    z = zip_com(tmp_path / "p.zip", {"../../fora/PxPlus_IBM_VGA_8x16.ttf": TTF, "x/LEIAME.txt": b"oi"})
    destino = tmp_path / "saida"
    membro, sha = bf.extrair_fonte(z, destino)
    assert membro.endswith("PxPlus_IBM_VGA_8x16.ttf") and len(sha) == 64
    assert (destino / "retro.ttf").read_bytes() == TTF
    assert b"CC BY-SA 4.0" in (destino / "LICENCA.txt").read_bytes()
    assert not (tmp_path / "fora").exists() and not (tmp_path.parent / "fora").exists()


def test_recusa_arquivo_que_nao_e_fonte(bf, tmp_path):
    z = zip_com(tmp_path / "p.zip", {"PxPlus_IBM_VGA_8x16.ttf": b"<html>nao e fonte</html>"})
    with pytest.raises(ValueError):
        bf.extrair_fonte(z, tmp_path / "saida")
    assert not (tmp_path / "saida" / "retro.ttf").exists()


def test_recusa_pacote_sem_a_fonte(bf, tmp_path):
    z = zip_com(tmp_path / "p.zip", {"Outra.ttf": TTF})
    with pytest.raises(LookupError):
        bf.extrair_fonte(z, tmp_path / "saida")


def test_md5_errado_recusa_e_nao_extrai(bf, tmp_path, monkeypatch, capsys):
    def baixar_falso(url, destino):
        zip_com(destino, {"PxPlus_IBM_VGA_8x16.ttf": TTF})
        return destino
    monkeypatch.setattr(bf, "baixar", baixar_falso)
    assert bf.main(["--aplicar"]) == 1
    base = tmp_path / "diagnostico" / "tema-retro"
    assert list(base.glob("*.recusado")) and not (base / "fonte").exists()
    assert "MD5 diferente" in capsys.readouterr().out


def test_md5_certo_extrai_e_registra(bf, tmp_path, monkeypatch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ttf - Px (pixel outline)/PxPlus_IBM_VGA_8x16.ttf", TTF)
    import hashlib
    monkeypatch.setattr(bf, "MD5_PUBLICADO", hashlib.md5(buf.getvalue()).hexdigest())
    monkeypatch.setattr(bf, "baixar", lambda url, destino: destino.write_bytes(buf.getvalue()) and destino)
    assert bf.main(["--aplicar"]) == 0
    fonte = tmp_path / "diagnostico" / "tema-retro" / "fonte"
    assert (fonte / "retro.ttf").read_bytes() == TTF
    assert '"sha256_ttf"' in (fonte / "fonte.json").read_text()


def test_montar_zip_sem_fonte_sai_inerte(bf, tmp_path):
    assert bf.main(["montar"]) == 0
    zips = list((tmp_path / "diagnostico" / "tema-retro").glob("a12-retro-*.zip"))
    nomes = zipfile.ZipFile(zips[0]).namelist()
    assert {"module.prop", "customize.sh", "post-fs-data.sh", "uninstall.sh", "retro.conf"} <= set(nomes)
    assert "META-INF/com/google/android/update-binary" in nomes
    assert not any(n.startswith("fonte/") for n in nomes)
    conf = zipfile.ZipFile(zips[0]).read("retro.conf").decode()
    assert "\nFONTE=0\n" in conf
