"""Chacoalhar.java (09/12/2026): a lógica do chacoalhão compilada e rodada no PC com o JDK (sem Android)."""
import pathlib
import shutil
import subprocess

import pytest

# achados na importação: o conftest esvazia o PATH de cada teste (nada de adb por acidente)
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")
FONTE = pathlib.Path(__file__).resolve().parents[2] / "apps/botoes/src/br/kit/botoes/Chacoalhar.java"

HARNESS = """package br.kit.botoes;
public class Roda {
    public static void main(String[] a) {
        StringBuilder r = new StringBuilder();
        // 1) andar: picos isolados de 1,5 g e um buraco de 3 g -> nada
        Chacoalhar c = new Chacoalhar();
        long t = 0;
        for (int i = 0; i < 50; i++) { t += 100; if (c.leitura(t, 1.5f)) r.append("andar;"); }
        if (c.leitura(t += 100, 3f)) r.append("buraco;");
        // 2) um chacoalhão: 3 picos a cada 250 ms -> dispara no 3o
        Chacoalhar d = new Chacoalhar();
        boolean p1 = d.leitura(10000, 3f), p2 = d.leitura(10250, 3.2f), p3 = d.leitura(10500, 2.9f);
        r.append(p1).append(p2).append(p3).append(";");
        // 3) logo em seguida (descanso de 6 s): nao dispara de novo
        boolean q = d.leitura(11000, 3f) | d.leitura(11250, 3f) | d.leitura(11500, 3f);
        r.append("descanso=").append(q).append(";");
        // 4) o mesmo pico subindo (leituras a 20 ms) conta uma vez so
        Chacoalhar e = new Chacoalhar();
        boolean s = false;
        for (int i = 0; i < 10; i++) s |= e.leitura(20000 + i * 20, 3f);
        r.append("mesmo=").append(s).append(";");
        // 5) picos espalhados (1 por segundo) nao somam
        Chacoalhar f = new Chacoalhar();
        boolean w = f.leitura(30000, 3f) | f.leitura(31000, 3f) | f.leitura(32000, 3f) | f.leitura(33000, 3f);
        r.append("espalhados=").append(w).append(";");
        r.append("g=").append(Math.round(Chacoalhar.forca(0f, 0f, 9.80665f) * 100));
        System.out.print(r);
    }
}
"""


def test_chacoalhao_dispara_so_com_tres_picos_rapidos(tmp_path):
    javac, java = JAVAC, JAVA
    if not (javac and java):
        pytest.skip("sem JDK")
    src = tmp_path / "src/br/kit/botoes"
    src.mkdir(parents=True)
    shutil.copy(FONTE, src / "Chacoalhar.java")
    (src / "Roda.java").write_text(HARNESS, encoding="utf-8")
    out = tmp_path / "out"
    pr = subprocess.Popen([javac, "-d", str(out), str(src / "Chacoalhar.java"), str(src / "Roda.java")],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    _, err = pr.communicate(timeout=120)
    assert pr.returncode == 0, err
    pr = subprocess.Popen([java, "-cp", str(out), "br.kit.botoes.Roda"], stdout=subprocess.PIPE, text=True)
    saida, _ = pr.communicate(timeout=60)
    assert saida == "falsefalsetrue;descanso=false;mesmo=false;espalhados=false;g=100"
