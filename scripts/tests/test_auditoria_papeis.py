"""auditoria.donos_papel (09/12/2026): le o dumpsys role no formato antigo e no novo (com fallback_enabled no meio),
sem confundir com o papel seguinte."""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("auditoria", pathlib.Path(__file__).resolve().parents[1] / "auditoria.py")
aud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aud)

NOVO = """      {
        name=android.app.role.SMS
        fallback_enabled=false
        holders=org.fossify.messages
      }
      {
        name=android.app.role.BROWSER
        fallback_enabled=true
        holders=org.cromite.cromite
      }
      {
        name=android.app.role.HOME
        fallback_enabled=true
      }
      {
        name=android.app.role.DIALER
        holders=org.fossify.phone
      }
"""


def test_formato_novo_e_antigo():
    sh = lambda _c: NOVO  # noqa: E731
    assert aud.donos_papel("android.app.role.SMS", sh) == ["org.fossify.messages"]
    assert aud.donos_papel("android.app.role.BROWSER", sh) == ["org.cromite.cromite"]
    assert aud.donos_papel("android.app.role.DIALER", sh) == ["org.fossify.phone"]


def test_papel_sem_dono_nao_pega_o_do_vizinho():
    assert aud.donos_papel("android.app.role.HOME", lambda _c: NOVO) == []
