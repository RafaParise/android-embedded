"""whatsapp-privacidade.py (09/12/2026): simulação não muda nada; aplicar guarda o estado ORIGINAL e confere; desfazer
devolve só o que estava concedido. adb falso (nenhum aparelho é tocado)."""
import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]


def carregar(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("wap", RAIZ / "scripts/whatsapp-privacidade.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "ESTADO", tmp_path / "antes.json")
    estado = {"perms": {p: True for p in m.PERMISSOES + m.CONTATOS}, "ops": {"GET_ACCOUNTS": "allow",
              "REQUEST_INSTALL_PACKAGES": "allow", "COARSE_LOCATION": "allow", "FINE_LOCATION": "allow"}}
    chamadas = []

    def adb(*a):
        chamadas.append(a)
        if a[:2] == ("pm", "path"):
            return 0, "package:/x"
        if a[0] == "dumpsys":
            return 0, "\n".join(f"    {p}: granted={'true' if v else 'false'}" for p, v in estado["perms"].items())
        if a[:2] == ("pm", "revoke"):
            estado["perms"][a[3]] = False
            if "LOCATION" in a[3]:
                estado["ops"]["COARSE_LOCATION"] = estado["ops"]["FINE_LOCATION"] = "ignore"
            return 0, ""
        if a[:2] == ("pm", "grant"):
            estado["perms"][a[3]] = True
            return 0, ""
        if a[:3] == ("appops", "get", "--uid"):
            return 0, f"Uid mode: {a[4]}: {estado['ops'].get(a[4], 'default')}"
        if a[:3] == ("appops", "set", "--uid"):
            estado["ops"][a[4]] = a[5]
            return 0, ""
        return 1, "?"
    monkeypatch.setattr(m, "adb", adb)
    return m, estado, chamadas


def test_simular_nao_muda(tmp_path, monkeypatch):
    m, estado, chamadas = carregar(tmp_path, monkeypatch)
    assert m.main([]) == 0
    assert not any(c[:2] in (("pm", "revoke"), ("appops", "set")) for c in chamadas)
    assert not (tmp_path / "antes.json").exists()


def test_aplicar_confere_e_desfazer_devolve(tmp_path, monkeypatch):
    m, estado, _ = carregar(tmp_path, monkeypatch)
    assert m.main(["--aplicar"]) == 0
    assert not any(estado["perms"][p] for p in m.PERMISSOES) and estado["perms"][m.CONTATOS[0]]  # contatos ficam
    assert estado["ops"]["GET_ACCOUNTS"] == "ignore" and estado["ops"]["REQUEST_INSTALL_PACKAGES"] == "deny"
    assert m.main(["--aplicar"]) == 0  # 2a vez: não apaga o estado original
    assert '"GET_ACCOUNTS": "allow"' in (tmp_path / "antes.json").read_text()
    assert m.main(["--desfazer"]) == 0
    assert all(estado["perms"][p] for p in m.PERMISSOES) and estado["ops"]["GET_ACCOUNTS"] == "allow"
