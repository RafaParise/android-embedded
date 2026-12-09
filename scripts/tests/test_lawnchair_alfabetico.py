"""Testes do lawnchair-alfabetico.py: ordem, grade, Univo-Core primeiro, apps removidos e repetidos."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lawnchair_alfabetico", RAIZ / "root" / "lawnchair-alfabetico.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def it(pkg):
    return f"#Intent;action=android.intent.action.MAIN;component={pkg}/.Main;end"


ATALHO = "#Intent;category=com.android.launcher3.DEEP_SHORTCUT;package=com.termux.widget;end"


def test_ordem_sem_acento_univo_primeiro_e_grade():
    linhas = [(1, "Zap", it("a.z")), (2, "Úteis", it("a.u")), (3, "abc", it("a.a")),
              (4, "Univo-Core", ATALHO), (5, "190 SP", it("a.n")), (6, "Banco", it("a.b"))]
    pos, fora = m.organizar(linhas, 2, 2, topo_livre=False)
    assert fora == []
    assert [i for i, *_ in pos] == [4, 5, 3, 6, 2, 1]
    assert pos[0][1:] == (0, 0, 0) and pos[3][1:] == (0, 1, 1) and pos[4][1:] == (1, 0, 0)


def test_tira_desinstalado_e_repetido_mas_nao_o_atalho():
    linhas = [(1, "A", it("a.a")), (2, "B", it("a.b")), (3, "A", it("a.a")), (4, "Univo-Core", ATALHO)]
    pos, fora = m.organizar(linhas, 4, 5, ativos={"a.a"})
    assert sorted(fora) == [2, 3]
    assert [i for i, *_ in pos] == [4, 1]


def test_primeira_linha_da_primeira_tela_fica_livre():
    linhas = [(i, f"App{i}", it(f"a.{i}")) for i in range(1, 6)]
    pos, _ = m.organizar(linhas, 2, 2)
    assert pos[0][1:] == (0, 0, 1) and pos[1][1:] == (0, 1, 1) and pos[2][1:] == (1, 0, 0)


def test_tira_atalho_comum_do_univo_e_mantem_o_fixado():
    import sqlite3
    db = sqlite3.connect(":memory:")
    db.execute("create table favorites (_id integer primary key, title text, intent text, container int, itemType int)")
    db.execute("insert into favorites values (5,'Univo-Core','com.termux.file:/x#Intent;end',-100,1)")
    db.execute("insert into favorites values (6,'Univo-Core',?,-100,6)", (ATALHO,))
    m.limpar_univo(db)
    assert [r[0] for r in db.execute("select _id from favorites")] == [6]


def test_faltando_so_app_ativo_fora_da_tela():
    indice = ("a.a/a.a.Main\ta.png\tA\nb.b/b.b.X\tb.png\tBe\nc.c/c.c.Y\tc.png\tCe\n"
              "app.lawnchair/app.lawnchair.L\tl.png\tLawnchair\nb.b/b.b.Z\tb2.png\tBe2\n")
    novos = m.faltando(indice, [it("a.a")], ativos={"a.a", "b.b", "app.lawnchair"})
    assert [t for t, _ in novos] == ["Be"]
    assert "component=b.b/b.b.X;" in novos[0][1]


def test_atalhos_do_botoes_contam_como_apps_diferentes():
    """08/12: Outlook web e OneDrive web sao do mesmo pacote (br.kit.botoes) e os dois ficam na tela."""
    ow = "#Intent;component=br.kit.botoes/br.kit.botoes.WebOutlook;end"
    od = "#Intent;component=br.kit.botoes/br.kit.botoes.WebOneDrive;end"
    pos, fora = m.organizar([(1, "Outlook web", ow), (2, "OneDrive web", od), (3, "Outlook web", ow)], 4, 5)
    assert fora == [3] and {p[0] for p in pos} == {1, 2}, "o repetido de verdade ainda sai"
    indice = ("br.kit.botoes/br.kit.botoes.WebOutlook\to.png\tOutlook web\n"
              "br.kit.botoes/br.kit.botoes.WebOneDrive\td.png\tOneDrive web\n")
    novos = m.faltando(indice, [ow], ativos={"br.kit.botoes"})
    assert [t for t, _ in novos] == ["OneDrive web"]
    # outro pacote com dois atalhos de abertura continua com um so
    dois = "a.a/a.a.Main\ta.png\tA\na.a/a.a.Config\tb.png\tA config\n"
    assert [t for t, _ in m.faltando(dois, [], ativos={"a.a"})] == ["A"]


def test_faltando_casa_componente_curto_do_lawnchair():
    # 08/12/2026: o Lawnchair grava component=br.kit.botoes/.WebOutlook e o indice traz o nome longo; antes o atalho
    # entrava DUAS vezes na tela
    na_tela = ["#Intent;action=android.intent.action.MAIN;package=br.kit.botoes;component=br.kit.botoes/.WebOutlook;end"]
    indice = ("br.kit.botoes/br.kit.botoes.WebOutlook\to.png\tOutlook web\n"
              "br.kit.botoes/br.kit.botoes.WebDrive\td.png\tGoogle Drive web\n")
    novos = m.faltando(indice, na_tela, {"br.kit.botoes"})
    assert [t for t, _ in novos] == ["Google Drive web"]
