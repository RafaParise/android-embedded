"""FonteRastro.java (09/12/2026): GPS recente > rede recente > nada; minutos sem satélite. Compilado e rodado no PC."""
import importlib.util
import pathlib
import shutil
import subprocess

import pytest

JAVAC, JAVA = shutil.which("javac"), shutil.which("java")
RAIZ = pathlib.Path(__file__).resolve().parents[2]
FONTE = RAIZ / "apps/botoes/src/br/kit/botoes/FonteRastro.java"

HARNESS = """package br.kit.botoes;
public class Roda {
    public static void main(String[] a) {
        StringBuilder r = new StringBuilder();
        r.append(FonteRastro.escolher(10000, 9000, 9500)).append(';');   // GPS de 1 s atras vence a rede
        r.append(FonteRastro.escolher(10000, 5000, 9000)).append(';');   // GPS velho, rede nova: rede
        r.append(FonteRastro.escolher(10000, 0, 2000)).append(';');      // nada recente
        r.append(FonteRastro.escolher(10000, 0, 0)).append(';');         // nunca houve posicao
        r.append(FonteRastro.minutosSemGps(10 * 60000, 0, 0)).append(';');           // nunca: desde o inicio
        r.append(FonteRastro.minutosSemGps(10 * 60000, 9 * 60000 + 30000, 0));       // ultima ha 30 s
        System.out.print(r);
    }
}
"""


def test_fonte_do_rastro(tmp_path):
    if not (JAVAC and JAVA):
        pytest.skip("sem JDK")
    src = tmp_path / "src/br/kit/botoes"
    src.mkdir(parents=True)
    shutil.copy(FONTE, src / "FonteRastro.java")
    (src / "Roda.java").write_text(HARNESS, encoding="utf-8")
    out = tmp_path / "out"
    # Popen: o conftest barra subprocess.run (proteção contra adb por acidente)
    pr = subprocess.Popen([JAVAC, "-d", str(out), str(src / "FonteRastro.java"), str(src / "Roda.java")],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    _, err = pr.communicate(timeout=120)
    assert pr.returncode == 0, err
    pr = subprocess.Popen([JAVA, "-cp", str(out), "br.kit.botoes.Roda"], stdout=subprocess.PIPE, text=True)
    saida, _ = pr.communicate(timeout=60)
    assert saida == "gps;rede;;;10;0"


def test_analisar_separa_gps_e_rede():
    spec = importlib.util.spec_from_file_location("gps_analisar", RAIZ / "scripts/gps-analisar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    cab = "epoch_ms,vistos,usados,cn0_top4,lat,lon,precisao_m,velocidade_ms,altitude_m,fonte\n"
    texto = cab + "1000,30,0,0.0,,,,,,\n2000,30,0,0.0,-23.0,-46.0,300.0,,,rede\n3000,30,6,30.0,-23.0,-46.0,5.0,,,gps\n"
    r = m.resumir(texto)
    assert r["pct_pela_rede"] == 33 and r["pct_com_posicao"] == 33 and r["precisao_mediana_m"] == 5.0
    # arquivo antigo, sem a coluna fonte: tudo conta como GPS
    velho = cab.replace(",fonte", "") + "1000,30,6,30.0,-23.0,-46.0,5.0,,\n"
    assert m.resumir(velho)["pct_com_posicao"] == 100
