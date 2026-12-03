"""Testes das partes puras do ocultar-root-integridade.py (alvos, protegidos, aspas do su). Nada toca o aparelho."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("ori", Path(__file__).resolve().parents[1] / "root" / "ocultar-root-integridade.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_alvos_pega_gov_banco_e_variante_mas_nunca_protegido():
    apps = ["com.santander.app", "br.gov.meugovbr", "com.nubank.app", "com.whatsapp",
            "com.google.android.gms", "com.android.vending", "com.microsoft.teams"]
    alvos = m.alvos_instalados(apps)
    assert "com.santander.app" in alvos and "br.gov.meugovbr" in alvos
    assert "com.nubank.app" in alvos and "com.microsoft.teams" in alvos
    assert "com.whatsapp" not in alvos
    assert "com.google.android.gms" not in alvos and "com.android.vending" not in alvos


def test_gms_e_vending_estao_protegidos():
    assert {"com.google.android.gms", "com.android.vending"} <= m.PROTEGIDOS


def test_so_instalados_entram():
    assert m.alvos_instalados(["com.santander.app"]) == ["com.santander.app"]
    assert m.alvos_instalados(["com.jogo.qualquer"]) == []


def test_aspas_do_su_fecham_aspas_simples():
    assert m.json_arg("echo 'oi'") == "'echo '\\''oi'\\'''"
    assert m.json_arg("magisk --denylist add x") == "'magisk --denylist add x'"
