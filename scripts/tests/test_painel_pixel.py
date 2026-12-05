"""Testes do painel-pixel.py: so os desenhos do painel, vetor do Android -> SVG, vetor de quadradinhos valido."""
import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

spec = importlib.util.spec_from_file_location("pp", Path(__file__).resolve().parents[1] / "root" / "painel-pixel.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
NS = "http://schemas.android.com/apk/res/android:"


def test_recursos_so_do_painel():
    t = ("    resource 0x7f08 drawable/quick_panel_icon_wifi\n      () (file) res/a.xml type=XML\n"
         "    resource 0x7f09 drawable/fundo\n      () (file) res/b.png\n    resource 0x7f0a layout/ic_qs_x\n      () (file) res/c.xml\n")
    assert m.recursos(t) == {"quick_panel_icon_wifi": [("", "res/a.xml")]}


def test_vetor_simples_vira_svg_e_lista_de_estados_nao():
    t = (f"E: vector (line=1)\n  A: {NS}height(0x1)=42.000000dp\n  A: {NS}width(0x1)=42.000000dp\n  A: {NS}viewportWidth(0x1)=42\n"
         f"  A: {NS}viewportHeight(0x1)=42\n    E: path (line=6)\n      A: {NS}fillColor(0x1)=#ff000000\n"
         f'      A: {NS}pathData(0x1)="M1,1h2z" (Raw: "M1,1h2z")\n')
    svg, w, h = m.svg_do_vetor(t)
    assert (w, h) == (42, 42) and 'd="M1,1h2z"' in svg and "Raw" not in svg
    assert m.svg_do_vetor("E: selector (line=1)\n  E: item (line=2)\n") is None


def test_vetor_de_quadradinhos():
    v = m.vetor({(0, 0): 1, (1, 0): 1, (3, 2): 0.4}, 4, 4, 24, 24)
    ET.fromstring(v)
    assert "M0,0h2v1h-2z" in v and "M3,2h1v1h-1z" in v and 'fillAlpha="0.4"' in v


def test_desenhos_por_codigo():
    d = m.painel_desenho
    for nome, t in d.M.items():
        linhas = t.split(" ")  # split(" ") e nao split(): pega espaco duplo, que o de_texto real quebraria (03/12/2026)
        assert len(linhas) == 13 and all(len(x) in (12, 13) for x in linhas), nome
        assert set(t) <= set("#+. "), nome
    # 03/12/2026: setas de atividade (Wi-Fi/dados), desligar/reiniciar e X de fechar app
    for nome, alvo in (("stat_sys_data_in", "seta_cima"), ("stat_sys_wifi_signal_out", "seta_baixo"),
                       ("stat_sys_data_inout", "seta_cima_baixo"), ("ic_deviceoption_poweroff", "ligar"),
                       ("ic_deviceoption_restart", "reiniciar"), ("ic_sidecover_btn_restart", "reiniciar"),
                       ("dismiss_button_x_mtrl", "fechar_x"), ("ic_activity_up", "seta_cima")):
        assert d.desenho(nome) == d.de_texto(d.M[alvo]), nome
    assert d.desenho("stat_sys_data_no_inout") is None and d.desenho("stat_sys_data_in_4g_plus_chn") is None
    assert d.wifi(0) != d.wifi(4) and all(v == 1 for v in d.wifi(4).values())
    acesas = [sum(v == 1 for v in d.barras(n).values()) for n in range(5)]
    assert acesas == sorted(acesas) and acesas[0] == 0
    assert d.desenho("stat_sys_signal_5level_3") and d.desenho("quick_panel_icon_wifi_on_004") and d.desenho("quick_panel_icon_xyz") is None
    assert all(0 <= x < 26 and 0 <= y < 26 for x, y in d.no_quadro(d.wifi(4), 26, 26))


def test_fonte_univo_tem_o_que_o_painel_escreve():
    s = importlib.util.spec_from_file_location("fu", Path(__file__).resolve().parents[1] / "root" / "fonte_univo.py")
    f = importlib.util.module_from_spec(s)
    s.loader.exec_module(f)
    ls = f.letras()
    assert set("0123456789:., %Rotação Não conf. Sáb. ÁÉÍÓÚÂÊÔÃÕÇ áéíóúâêôãõç") <= set(ls)
    assert {f.largura(c, ls[c])[1] for c in "0123456789"} == {6}
    assert all(-3 <= y <= 8 and 0 <= x <= 4 for p in ls.values() for x, y in p)


def test_barra_de_status_fica_a_original_da_samsung():
    # 04/12/2026, Rafael: a bateria nao fica azul (desenhada por codigo no SystemUI) -> barra de cima toda no ORIGINAL
    # (branca) e as setas de subida/descida da Samsung; o overlay so troca o painel de botoes e a navegacao.
    for n in ("stat_sys_wifi_signal_3", "stat_sys_signal_5level_3", "stat_sys_data_in", "stat_sys_wifi_signal_inout",
              "sec_stat_sys_wifi_signal_lgt_out", "ic_activity_up", "stat_sys_battery_charge", "stat_sys_alarm", "stat_sys_vpn_ic"):
        assert not m.NOMES.match(n), n
    for n in ("quick_panel_icon_wifi_on_004", "ic_qs_bluetooth_on", "sec_quickpannel_wifi_signal_2", "ic_deviceoption_poweroff"):
        assert m.NOMES.match(n), n


def test_botoes_de_navegacao_e_do_cabecalho():
    for n in ("tw_ic_ab_power_mtrl", "tw_ic_ab_setting_mtrl", "ic_samsung_sysbar_home_dark", "sec_quickpannel_wifi_signal_2"):
        assert m.NOMES.match(n) and m.painel_desenho.desenho(n), n
    assert '#fffafafa' in m.vetor({(0, 0): 1}, 4, 4, 24, 24, "#fffafafa")


def test_barra_sem_tinta_azul():
    # 04/12/2026: o azul da barra vinha do tint light_mode_icon_color_* (o desenho nao manda); a barra volta a branca original
    import cores_univo
    assert not hasattr(cores_univo, "barra_azul")
    assert "light_mode_icon_color" not in Path(m.__file__).read_text(encoding="utf-8")
