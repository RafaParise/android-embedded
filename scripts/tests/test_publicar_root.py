"""publicar-root.py (09/12/2026): o repositorio publico do root nunca leva os scripts de ocultar root nem o liberar-root."""
import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]


def _modulo():
    spec = importlib.util.spec_from_file_location("publicar_root", RAIZ / "scripts" / "publicar-root.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ocultar_root_e_liberar_root_ficam_fora():
    itens = [str(o) for o, _ in _modulo().lista()]
    assert itens, "lista vazia"
    assert not [i for i in itens if "ocultar-root" in i or "liberar-root" in i]


def test_leva_as_travas_e_os_guias():
    destinos = {d for _, d in _modulo().lista()}
    for d in ("AGENTS.md", "README.md", "scripts/confirmar-irreversivel.sh", "scripts/gravar-a12.sh",
              "docs/01-ANTES-DO-ROOT.md", "docs/06-VOLTAR-ATRAS.md"):
        assert d in destinos, d
