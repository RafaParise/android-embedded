import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;

import java.io.BufferedReader;
import java.io.FileReader;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Ordenar (a12-alfabetico, 04/12/2026): poe os icones da tela inicial do Lawnchair em ordem alfabetica, no proprio celular.
 * Mesma regra do scripts/root/lawnchair-alfabetico.py (que roda do PC): sem acento e sem caixa; Univo-Core e Ordem-A-Z
 * primeiro; 1a linha da 1a tela livre (o Resumo do Lawnchair); some atalho de app desativado/desinstalado e app repetido.
 * Roda com app_process (SQLite do proprio Android), chamado pelo ordenar.sh do modulo, sobre uma COPIA do banco.
 *   app_process / Ordenar BANCO COLUNAS LINHAS ARQUIVO_DE_PACOTES_ATIVOS [--simular]
 */
public class Ordenar {
    static final String[] PRIMEIROS = {"Univo-Core", "Ordem-A-Z"};

    static int primeiro(String t) {
        for (int i = 0; i < PRIMEIROS.length; i++) if (PRIMEIROS[i].equals(t)) return i;
        return PRIMEIROS.length;
    }

    static String chave(String t) {
        String s = Normalizer.normalize(t == null ? "" : t, Normalizer.Form.NFKD).replaceAll("[^\\p{ASCII}]", "");
        return s.toLowerCase(Locale.ROOT).trim();
    }

    /** 08/12/2026: no pacote do Botoes cada atalho e um app proprio (Outlook web, OneDrive web): conta o componente. */
    static String chaveApp(String it, String p) {
        if (!"br.kit.botoes".equals(p) || it == null) return p;
        Matcher m = Pattern.compile("component=([^;]+);").matcher(it);
        return m.find() ? m.group(1) : p;
    }

    static String pacote(String it) {
        if (it == null) return null;
        Matcher m = Pattern.compile("component=([^/;]+)/").matcher(it);
        if (m.find()) return m.group(1);
        m = Pattern.compile("package=([^;]+);").matcher(it);
        return m.find() ? m.group(1) : null;
    }

    static boolean especial(String it) {
        return it != null && (it.contains("DEEP_SHORTCUT") || it.contains("com.termux.file:"));
    }

    static class Item {
        long id;
        String titulo, intent;
    }

    public static void main(String[] a) throws Exception {
        String banco = a[0];
        int colunas = Integer.parseInt(a[1]), linhas = Integer.parseInt(a[2]);
        boolean simular = a.length > 4 && a[4].equals("--simular");
        Set<String> ativos = new HashSet<>();
        try (BufferedReader r = new BufferedReader(new FileReader(a[3]))) {
            for (String l; (l = r.readLine()) != null; ) if (l.startsWith("package:")) ativos.add(l.substring(8).trim());
        }
        if (ativos.size() < 10) throw new IllegalStateException("lista de pacotes ativos vazia ou curta: nada feito");
        SQLiteDatabase db = SQLiteDatabase.openDatabase(banco, null, SQLiteDatabase.OPEN_READWRITE);
        List<Item> itens = new ArrayList<>();
        try (Cursor c = db.rawQuery("select _id, title, intent from favorites where container=-100 and itemType in (0,6)"
                + " or (container=-100 and itemType=1 and intent not like 'com.termux.file:%')", null)) {
            while (c.moveToNext()) {
                Item i = new Item();
                i.id = c.getLong(0);
                i.titulo = c.getString(1);
                i.intent = c.getString(2);
                itens.add(i);
            }
        }
        // 05/12/2026 (Rafael): quem esta na barra de baixo (hotseat, container -101) NAO aparece nas paginas laterais
        Set<String> naBarra = new HashSet<>();
        try (Cursor c = db.rawQuery("select intent from favorites where container=-101", null)) {
            while (c.moveToNext()) {
                String p = pacote(c.getString(0));
                if (p != null) naBarra.add(p);
            }
        }
        Collections.sort(itens, (x, y) -> {
            int p = Integer.compare(primeiro(x.titulo), primeiro(y.titulo));
            return p != 0 ? p : chave(x.titulo).compareTo(chave(y.titulo));
        });
        List<Long> fora = new ArrayList<>();
        List<Item> ficam = new ArrayList<>();
        Set<String> vistos = new HashSet<>();
        for (Item i : itens) {
            String p = pacote(i.intent);
            if (!especial(i.intent) && p != null && !ativos.contains(p)) {
                fora.add(i.id);
                continue;
            }
            if (!especial(i.intent) && p != null && naBarra.contains(p)) {
                fora.add(i.id);
                continue;
            }
            String k = especial(i.intent) ? "atalho:" + i.titulo : chaveApp(i.intent, p);
            if (k != null && !vistos.add(k)) {
                fora.add(i.id);
                continue;
            }
            ficam.add(i);
        }
        int porTela = colunas * linhas;
        // 05/12/2026 (Painel Univo): celula com widget (itemType 4/5) fica ocupada; icone nenhum cai em cima dele
        // (o Lawnchair apaga um dos dois quando se sobrepoem)
        Set<Integer> ocupadas = new HashSet<>();
        try (Cursor c = db.rawQuery("select screen, cellX, cellY, spanX, spanY from favorites where container=-100"
                + " and itemType in (4,5)", null)) {
            while (c.moveToNext()) {
                for (int x = c.getInt(1); x < c.getInt(1) + Math.max(1, c.getInt(3)); x++)
                    for (int y = c.getInt(2); y < c.getInt(2) + Math.max(1, c.getInt(4)); y++)
                        ocupadas.add(c.getInt(0) * porTela + y * colunas + x);
            }
        }
        StringBuilder sb = new StringBuilder();
        db.beginTransaction();
        try {
            db.execSQL("delete from favorites where itemType=1 and intent like 'com.termux.file:%'");
            for (long id : fora) db.execSQL("delete from favorites where _id=" + id);
            int k = colunas - 1;  // a 1a linha da 1a tela fica para o Resumo (desde 05/12, o Painel Univo)
            for (int n = 0; n < ficam.size(); n++) {
                do k++; while (ocupadas.contains(k));
                Item i = ficam.get(n);
                db.execSQL("update favorites set screen=?, cellX=?, cellY=?, spanX=1, spanY=1 where _id=?",
                        new Object[] {k / porTela, k % porTela % colunas, k % porTela / colunas, i.id});
                sb.append(k / porTela + 1).append(':').append(i.titulo).append(" | ");
            }
            if (!simular) db.setTransactionSuccessful();
        } finally {
            db.endTransaction();
            db.close();
        }
        System.out.println((simular ? "SIMULACAO " : "") + ficam.size() + " icones, " + fora.size() + " fora, " + ocupadas.size()
                + " celulas de widget: " + sb);
    }
}
