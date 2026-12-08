package br.embeeded.univo;

import android.app.Activity;
import android.content.ClipData;
import android.content.ContentValues;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.MimeTypeMap;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/** App do Univo (Rafael, 03/12/2026): mostra o servidor univo-chat do Termux. Tudo o que importa (historico, cerebro,
 *  personalidade) mora no servidor; aqui so a janela, o seletor de arquivos e o "ligar o servidor" pelo Termux.
 *  05/12/2026 ("como o Claude chat"): o menu de anexar manda o TIPO (foto, video, documento, qualquer arquivo) e a camera
 *  (tirar foto / gravar video, gravando na galeria pelo MediaStore, sem permissao de armazenamento); o app aparece em
 *  "Compartilhar" dos outros apps (galeria, arquivos) e o que chega vira anexo da conversa pela ponte JS "UnivoApp". */
public class Univo extends Activity {
    static final String ENDERECO = "http://127.0.0.1:20150/";
    static final int ESCOLHER = 1, CAMERA = 2;
    static final long LIMITE_COMPARTILHADO = 25L * 1024 * 1024;
    WebView tela;
    ValueCallback<Uri[]> esperando;
    Uri saidaCamera;
    final List<Uri> compartilhados = new ArrayList<>();
    String textoCompartilhado = "";
    int tentativas = 0;
    TextToSpeech voz;          // 05/12/2026: OUVIR a resposta (motor de voz do celular, pt-BR)
    boolean vozPronta;
    String vozEsperando;

    @Override
    protected void onCreate(Bundle salvo) {
        super.onCreate(salvo);
        getWindow().setStatusBarColor(Color.BLACK);
        getWindow().setNavigationBarColor(Color.BLACK);
        tela = new WebView(this);
        tela.setBackgroundColor(Color.BLACK);
        WebSettings s = tela.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(true);
        s.setMediaPlaybackRequiresUserGesture(true);
        tela.addJavascriptInterface(new Ponte(), "UnivoApp");
        tela.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                Uri u = r.getUrl();
                if ("127.0.0.1".equals(u.getHost())) return false;
                try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception e) { /* sem navegador */ }
                return true;
            }

            @Override
            public void onReceivedError(final WebView v, WebResourceRequest r, WebResourceError e) {
                if (!r.isForMainFrame()) return;
                if (tentativas++ == 0) ligarServidor();
                if (tentativas > 8) {
                    v.loadData("<body style='background:#000;color:#fff;font:18px monospace;padding:16px'>"
                        + "O servidor do Univo nao subiu.<br><br>No Termux: <b>univo-chat ligar</b></body>", "text/html", "utf-8");
                    return;
                }
                v.postDelayed(new Runnable() { public void run() { v.loadUrl(ENDERECO); } }, 2500);
            }
        });
        tela.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(android.webkit.ConsoleMessage m) { // erro da pagina vai ao logcat (tag Univo)
                if (m.messageLevel() == android.webkit.ConsoleMessage.MessageLevel.ERROR)
                    android.util.Log.w("Univo", m.message() + " (linha " + m.lineNumber() + ")");
                return true;
            }

            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
                if (esperando != null) esperando.onReceiveValue(null);
                esperando = cb;
                String[] tipos = mimes(p.getAcceptTypes());
                try {
                    if (p.isCaptureEnabled()) {
                        boolean video = tipos.length > 0 && tipos[0].startsWith("video/");
                        ContentValues cv = new ContentValues();
                        cv.put(MediaStore.MediaColumns.DISPLAY_NAME, "univo-" + System.currentTimeMillis() + (video ? ".mp4" : ".jpg"));
                        cv.put(MediaStore.MediaColumns.MIME_TYPE, video ? "video/mp4" : "image/jpeg");
                        saidaCamera = getContentResolver().insert(video ? MediaStore.Video.Media.EXTERNAL_CONTENT_URI
                                : MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
                        Intent c = new Intent(video ? MediaStore.ACTION_VIDEO_CAPTURE : MediaStore.ACTION_IMAGE_CAPTURE);
                        c.putExtra(MediaStore.EXTRA_OUTPUT, saidaCamera);
                        c.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
                        startActivityForResult(c, CAMERA);
                        return true;
                    }
                    Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                    i.addCategory(Intent.CATEGORY_OPENABLE);
                    i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.getMode() == FileChooserParams.MODE_OPEN_MULTIPLE);
                    if (tipos.length == 1) {
                        i.setType(tipos[0]);
                    } else {
                        i.setType("*/*");
                        if (tipos.length > 1) i.putExtra(Intent.EXTRA_MIME_TYPES, tipos);
                    }
                    startActivityForResult(Intent.createChooser(i, "Anexar ao Univo"), ESCOLHER);
                } catch (Exception e) {
                    esperando = null;
                    return false;
                }
                return true;
            }
        });
        setContentView(tela);
        guardarCompartilhados(getIntent());
        if (salvo != null) tela.restoreState(salvo); else tela.loadUrl(ENDERECO);
    }

    /** accept do HTML ("image/*", ".pdf,.docx", ...) -> tipos MIME para o seletor do Android. */
    static String[] mimes(String[] aceitos) {
        Set<String> r = new LinkedHashSet<>();
        if (aceitos != null) for (String a : aceitos) for (String t : a.split(",")) {
            t = t.trim().toLowerCase();
            if (t.isEmpty()) continue;
            if (t.startsWith(".")) {
                String m = MimeTypeMap.getSingleton().getMimeTypeFromExtension(t.substring(1));
                if (m != null) r.add(m);
                else if (t.equals(".md") || t.equals(".csv")) r.add("text/*");
            } else {
                r.add(t);
            }
        }
        if (r.contains("*/*")) return new String[] {"*/*"};
        return r.toArray(new String[0]);
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        guardarCompartilhados(i);
        if (!compartilhados.isEmpty() || !textoCompartilhado.isEmpty()) tela.evaluateJavascript("window.receberCompartilhados && receberCompartilhados()", null);
    }

    void guardarCompartilhados(Intent i) {
        if (i == null) return;
        String a = i.getAction();
        if (Intent.ACTION_SEND.equals(a)) {
            Uri u = i.getParcelableExtra(Intent.EXTRA_STREAM);
            if (u != null) compartilhados.add(u);
            CharSequence txt = i.getCharSequenceExtra(Intent.EXTRA_TEXT);
            if (txt != null) textoCompartilhado = txt.toString();
        } else if (Intent.ACTION_SEND_MULTIPLE.equals(a)) {
            ArrayList<Uri> l = i.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (l != null) compartilhados.addAll(l);
        }
    }

    @Override
    protected void onDestroy() {
        if (voz != null) voz.shutdown(); // solta o motor de voz
        voz = null;
        super.onDestroy();
    }

    /** Ponte para a pagina: entrega os arquivos que chegaram pelo "Compartilhar" (uma vez so) e le respostas em voz alta. */
    class Ponte {
        @JavascriptInterface
        public void falar(final String texto) {
            runOnUiThread(() -> {
                if (texto == null || texto.isEmpty()) return;
                String t = texto.length() > 3900 ? texto.substring(0, 3900) : texto; // limite do TextToSpeech
                if (voz == null) {
                    vozEsperando = t;
                    voz = new TextToSpeech(Univo.this, estado -> {
                        vozPronta = estado == TextToSpeech.SUCCESS;
                        if (!vozPronta) return;
                        voz.setLanguage(new java.util.Locale("pt", "BR"));
                        voz.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener() {
                            @Override public void onStart(String id) { }
                            @Override public void onDone(String id) { acabou(); }
                            @Override public void onError(String id) { acabou(); }
                        });
                        if (vozEsperando != null) voz.speak(vozEsperando, TextToSpeech.QUEUE_FLUSH, null, "univo");
                        vozEsperando = null;
                    });
                } else if (vozPronta) {
                    voz.speak(t, TextToSpeech.QUEUE_FLUSH, null, "univo");
                } else {
                    vozEsperando = t;
                }
            });
        }

        /** 05/12/2026: SALVAR imagem/video do chat na Galeria (Pictures/Univo ou Movies/Univo), pelo MediaStore: sem
         *  permissao de armazenamento. Devolve "ok" ou o erro. */
        @JavascriptInterface
        public String salvar(String nome, String tipo, String base64) {
            try {
                byte[] dados = Base64.decode(base64, Base64.DEFAULT);
                boolean video = tipo != null && tipo.startsWith("video/");
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.MediaColumns.DISPLAY_NAME, "univo-" + System.currentTimeMillis() + "-" + nome);
                cv.put(MediaStore.MediaColumns.MIME_TYPE, tipo);
                if (android.os.Build.VERSION.SDK_INT >= 29) {
                    cv.put(MediaStore.MediaColumns.RELATIVE_PATH, (video ? "Movies" : "Pictures") + "/Univo");
                    cv.put(MediaStore.MediaColumns.IS_PENDING, 1);
                }
                Uri u = getContentResolver().insert(video ? MediaStore.Video.Media.EXTERNAL_CONTENT_URI
                        : MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
                if (u == null) return "a Galeria recusou";
                try (java.io.OutputStream o = getContentResolver().openOutputStream(u)) {
                    o.write(dados);
                }
                if (android.os.Build.VERSION.SDK_INT >= 29) {
                    ContentValues fim = new ContentValues();
                    fim.put(MediaStore.MediaColumns.IS_PENDING, 0);
                    getContentResolver().update(u, fim, null, null);
                }
                return "ok";
            } catch (Exception e) {
                return e.getClass().getSimpleName();
            }
        }

        /** A fala terminou: o botao da pagina volta de PARAR para OUVIR. */
        void acabou() {
            runOnUiThread(() -> tela.evaluateJavascript("window.vozAcabou && vozAcabou()", null));
        }

        @JavascriptInterface
        public void calar() {
            runOnUiThread(() -> {
                vozEsperando = null;
                if (voz != null) voz.stop();
            });
        }

        @JavascriptInterface
        public String texto() {
            String t = textoCompartilhado;
            textoCompartilhado = "";
            return t;
        }

        @JavascriptInterface
        public String compartilhados() {
            JSONArray r = new JSONArray();
            long total = 0;
            synchronized (compartilhados) {
                for (Uri u : compartilhados) {
                    try {
                        JSONObject o = new JSONObject();
                        o.put("nome", nome(u));
                        String t = getContentResolver().getType(u);
                        o.put("tipo", t == null ? "" : t);
                        byte[] b = ler(u, LIMITE_COMPARTILHADO - total);
                        if (b == null) { o.put("erro", "grande demais (limite 25 MB por envio)"); r.put(o); continue; }
                        total += b.length;
                        o.put("dados", Base64.encodeToString(b, Base64.NO_WRAP));
                        r.put(o);
                    } catch (Exception e) { /* arquivo ilegivel: pula */ }
                }
                compartilhados.clear();
            }
            return r.toString();
        }
    }

    String nome(Uri u) {
        try (Cursor c = getContentResolver().query(u, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && c.getString(0) != null) return c.getString(0);
        } catch (Exception e) { /* sem nome */ }
        String s = u.getLastPathSegment();
        return s == null ? "arquivo" : s;
    }

    byte[] ler(Uri u, long limite) throws Exception {
        try (InputStream in = getContentResolver().openInputStream(u)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[65536];
            long n = 0;
            for (int k; (k = in.read(buf)) > 0; ) {
                n += k;
                if (n > limite) return null;
                out.write(buf, 0, k);
            }
            return out.toByteArray();
        }
    }

    void ligarServidor() {
        Intent i = new Intent();
        i.setClassName("com.termux", "com.termux.app.RunCommandService");
        i.setAction("com.termux.RUN_COMMAND");
        i.putExtra("com.termux.RUN_COMMAND_PATH", "/data/data/com.termux/files/home/bin/univo-chat");
        i.putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[] {"ligar"});
        i.putExtra("com.termux.RUN_COMMAND_BACKGROUND", true);
        try { startService(i); } catch (Exception e) { /* sem permissao: a tela de erro explica */ }
    }

    @Override
    protected void onActivityResult(int pedido, int resultado, Intent dados) {
        if (esperando == null) return;
        Uri[] lista = null;
        if (pedido == CAMERA) {
            if (resultado == RESULT_OK && saidaCamera != null) lista = new Uri[] {saidaCamera};
            else if (saidaCamera != null) try { getContentResolver().delete(saidaCamera, null, null); } catch (Exception e) { /* nada */ }
            saidaCamera = null;
        } else if (pedido == ESCOLHER && resultado == RESULT_OK && dados != null) {
            ClipData c = dados.getClipData();
            if (c != null) {
                lista = new Uri[c.getItemCount()];
                for (int k = 0; k < c.getItemCount(); k++) lista[k] = c.getItemAt(k).getUri();
            } else if (dados.getData() != null) {
                lista = new Uri[] {dados.getData()};
            }
        }
        esperando.onReceiveValue(lista);
        esperando = null;
    }

    @Override
    protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        tela.saveState(b);
    }

    @Override
    public void onBackPressed() {
        if (tela.canGoBack()) tela.goBack(); else super.onBackPressed();
    }
}
