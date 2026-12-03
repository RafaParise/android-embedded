#!/usr/bin/env python3
"""relogio-pixel.py - data e hora do painel do PC desenhadas por CODIGO, em pixel e pequenas (pedido do Rafael, 02/12/2026).

  python3 scripts/relogio-pixel.py             SIMULACAO
  python3 scripts/relogio-pixel.py --aplicar   gera o widget br.univo.relogio e poe no lugar do relogio do KDE
  python3 scripts/relogio-pixel.py --desfazer  devolve o relogio do KDE
Cada digito e uma matriz 3x5 (a mesma fonte de icones_desenho.py), pintada como quadradinhos de 2 px: nao ha fonte nem imagem.
Clique no relogio: calendario do mes, tambem em pixel. Sem sudo.
"""
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from icones_desenho import F35  # noqa: E402

ID = "br.univo.relogio"
DESTINO = pathlib.Path.home() / ".local/share/plasma/plasmoids" / ID
KDE = "org.kde.plasma.digitalclock"

PIXEL = """import QtQuick
Item {
    id: raiz
    property string texto: ""
    property int lado: 2
    property color cor: "#FFFFFF"
    readonly property var fonte: (%s)
    readonly property var acesos: {
        var s = []
        for (var i = 0; i < texto.length; i++) {
            var g = fonte[texto[i]]
            if (!g) continue
            for (var y = 0; y < 5; y++) for (var x = 0; x < 3; x++) if ((parseInt(g[y]) >> (2 - x)) & 1) s.push([i * 4 + x, y])
        }
        return s
    }
    implicitWidth: Math.max(0, texto.length * 4 - 1) * lado
    implicitHeight: 5 * lado
    Repeater {
        model: raiz.acesos
        Rectangle { required property var modelData; x: modelData[0] * raiz.lado; y: modelData[1] * raiz.lado
                    width: raiz.lado; height: raiz.lado; color: raiz.cor; antialiasing: false }
    }
}
"""

PRINCIPAL = """import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: raiz
    property date agora: new Date()
    readonly property var dias: ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SAB"]
    readonly property var meses: ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
    function dois(n) { return (n < 10 ? "0" : "") + n }
    preferredRepresentation: compactRepresentation
    toolTipMainText: Qt.formatTime(agora, "HH:mm")
    toolTipSubText: agora.toLocaleDateString(Qt.locale("pt_BR"), Locale.LongFormat)
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true
            onTriggered: { var d = new Date(); if (d.getMinutes() !== raiz.agora.getMinutes() || d - raiz.agora > 59000 || d < raiz.agora) raiz.agora = d } }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: data.implicitWidth + 12
        Layout.preferredWidth: data.implicitWidth + 12
        Layout.maximumWidth: data.implicitWidth + 12
        onClicked: raiz.expanded = !raiz.expanded
        Pixel { id: hora; cor: "#FFFFFF"; x: Math.round(parent.width - 6 - implicitWidth); y: Math.round(parent.height / 2) - 13
                texto: raiz.dois(raiz.agora.getHours()) + ":" + raiz.dois(raiz.agora.getMinutes()) }
        Pixel { id: data; cor: "#0078D4"; x: Math.round(parent.width - 6 - implicitWidth); y: Math.round(parent.height / 2) + 3
                texto: raiz.dias[raiz.agora.getDay()] + " " + raiz.dois(raiz.agora.getDate()) + "/" + raiz.dois(raiz.agora.getMonth() + 1) }
    }

    fullRepresentation: Rectangle {
        id: cal
        color: "#000000"
        property int desvio: 0
        readonly property date base: new Date(raiz.agora.getFullYear(), raiz.agora.getMonth() + desvio, 1)
        readonly property int total: new Date(base.getFullYear(), base.getMonth() + 1, 0).getDate()
        Layout.preferredWidth: 7 * 34 + 20; Layout.preferredHeight: 8 * 26 + 20
        Layout.minimumWidth: Layout.preferredWidth; Layout.minimumHeight: Layout.preferredHeight
        Layout.maximumWidth: Layout.preferredWidth; Layout.maximumHeight: Layout.preferredHeight
        Pixel { x: 10; y: 12; lado: 3; cor: "#0078D4"; texto: "-"; MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: cal.desvio-- } }
        Pixel { anchors.horizontalCenter: parent.horizontalCenter; y: 12; lado: 3
                texto: raiz.meses[cal.base.getMonth()] + " " + cal.base.getFullYear()
                MouseArea { anchors.fill: parent; onClicked: cal.desvio = 0 } }
        Pixel { x: parent.width - 19; y: 12; lado: 3; cor: "#0078D4"; texto: "+"; MouseArea { anchors.fill: parent; anchors.margins: -10; onClicked: cal.desvio++ } }
        Repeater { model: raiz.dias
            Pixel { required property int index; required property string modelData; x: 10 + index * 34 + 6; y: 42; cor: "#909090"; texto: modelData } }
        Repeater { model: cal.total
            Rectangle {
                required property int index
                readonly property int casa: index + cal.base.getDay()
                readonly property bool hoje: cal.desvio === 0 && index + 1 === raiz.agora.getDate()
                x: 10 + (casa %% 7) * 34; y: 60 + Math.floor(casa / 7) * 26; width: 32; height: 22; color: hoje ? "#0078D4" : "#000000"
                Pixel { anchors.centerIn: parent; texto: "" + (parent.index + 1); cor: parent.casa %% 7 === 0 && !parent.hoje ? "#0078D4" : "#FFFFFF" }
            } }
    }
}
""".replace("%%", "%")


def arquivos():
    meta = {"KPackageStructure": "Plasma/Applet", "X-Plasma-API-Minimum-Version": "6.0", "X-Plasma-Provides": ["org.kde.plasma.time", "org.kde.plasma.date"],
            "KPlugin": {"Id": ID, "Name": "Relogio Univo (pixel)", "Icon": "preferences-system-time", "Category": "Date and Time", "Version": "1.0", "License": "GPL-2.0+"}}
    fonte = "{" + ", ".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in F35.items()) + "}"
    return {"metadata.json": json.dumps(meta, indent=2), "contents/ui/Pixel.qml": PIXEL % fonte, "contents/ui/main.qml": PRINCIPAL}


def gravar(destino=DESTINO):
    for nome, texto in arquivos().items():
        p = destino / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")


def trocar(sai, entra):
    js = ("panels().forEach(function(p){ p.widgets('%s').forEach(function(w){ var i = w.index; w.remove(); var n = p.addWidget('%s'); n.index = i; print('trocado ') }) })" % (sai, entra))
    r = subprocess.run(["busctl", "--user", "call", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell", "evaluateScript", "s", js],
                       capture_output=True, text=True, timeout=30)
    return (r.stdout + r.stderr).strip()


def main(args):
    if args == ["--aplicar"]:
        gravar()
        print(trocar(KDE, ID) or "sem resposta do Plasma")
        return 0
    if args == ["--desfazer"]:
        print(trocar(ID, KDE))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
