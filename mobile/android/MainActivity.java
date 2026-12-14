package cn.freakstudio.matryoshka;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.HttpCookie;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.security.KeyStore;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import javax.net.ssl.HttpsURLConnection;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONArray;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private static final String PAGE = "https://appassets.androidplatform.net/index.html";
    private WebView web;
    private final ExecutorService requests = Executors.newFixedThreadPool(4);
    private final CookieManager cookies = new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
    private final Map<String, Long> cookieExpiry = new java.util.HashMap<>();
    private String savedToken = "";
    private String sessionError = "";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        restoreSavedSession();
        getWindow().setStatusBarColor(Color.rgb(246, 243, 237));
        getWindow().setNavigationBarColor(Color.rgb(246, 243, 237));
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(246, 243, 237));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.addJavascriptInterface(new OfficialApi(), "MatryoshkaAndroid");
        web.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (PAGE.equals(request.getUrl().toString())) {
                    try {
                        return new WebResourceResponse("text/html", "UTF-8", getAssets().open("index.html"));
                    } catch (java.io.IOException error) {
                        return new WebResourceResponse("text/plain", "UTF-8", new ByteArrayInputStream(new byte[0]));
                    }
                }
                return super.shouldInterceptRequest(view, request);
            }

            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (PAGE.equals(uri.toString())) return false;
                if ("https".equals(uri.getScheme()) && request.isForMainFrame()) {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                }
                return true;
            }
        });
        setContentView(web);
        web.loadUrl(PAGE);
    }

    private SecretKey sessionKey() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        String alias = "matryoshka_session";
        if (!store.containsAlias(alias)) {
            KeyGenerator generator = KeyGenerator.getInstance("AES", "AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder(alias,
                    KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
            generator.generateKey();
        }
        return (SecretKey) store.getKey(alias, null);
    }

    private String cookieId(HttpCookie cookie) {
        return cookie.getName() + "|" + cookie.getDomain() + "|" + cookie.getPath();
    }

    private synchronized boolean persistSession() {
        try {
            JSONArray items = new JSONArray();
            for (HttpCookie cookie : cookies.getCookieStore().getCookies()) {
                JSONObject item = new JSONObject();
                item.put("name", cookie.getName()).put("value", cookie.getValue());
                item.put("domain", cookie.getDomain()).put("path", cookie.getPath());
                item.put("secure", cookie.getSecure()).put("httpOnly", cookie.isHttpOnly());
                item.put("version", cookie.getVersion());
                item.put("expires", cookieExpiry.containsKey(cookieId(cookie)) ? cookieExpiry.get(cookieId(cookie)) : -1);
                items.put(item);
            }
            JSONObject state = new JSONObject().put("token", savedToken).put("cookies", items);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, sessionKey());
            JSONObject encrypted = new JSONObject()
                    .put("iv", Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP))
                    .put("data", Base64.encodeToString(cipher.doFinal(state.toString().getBytes(StandardCharsets.UTF_8)), Base64.NO_WRAP));
            return getSharedPreferences("session", MODE_PRIVATE).edit().putString("encrypted", encrypted.toString()).commit();
        } catch (Exception error) {
            return false;
        }
    }

    private void restoreSavedSession() {
        String value = getSharedPreferences("session", MODE_PRIVATE).getString("encrypted", "");
        if (value.isEmpty()) return;
        try {
            JSONObject encrypted = new JSONObject(value);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, sessionKey(), new GCMParameterSpec(128,
                    Base64.decode(encrypted.getString("iv"), Base64.NO_WRAP)));
            JSONObject state = new JSONObject(new String(cipher.doFinal(
                    Base64.decode(encrypted.getString("data"), Base64.NO_WRAP)), StandardCharsets.UTF_8));
            JSONArray items = state.getJSONArray("cookies");
            for (int i = 0; i < items.length(); i++) {
                JSONObject item = items.getJSONObject(i);
                long expires = item.getLong("expires");
                if (expires >= 0 && expires <= System.currentTimeMillis()) continue;
                HttpCookie cookie = new HttpCookie(item.getString("name"), item.getString("value"));
                if (item.has("domain")) cookie.setDomain(item.getString("domain"));
                if (item.has("path")) cookie.setPath(item.getString("path"));
                cookie.setSecure(item.getBoolean("secure"));
                cookie.setHttpOnly(item.getBoolean("httpOnly"));
                cookie.setVersion(item.getInt("version"));
                if (expires >= 0) cookie.setMaxAge(Math.max(1, (expires - System.currentTimeMillis()) / 1000));
                cookieExpiry.put(cookieId(cookie), expires);
                cookies.getCookieStore().add(URI.create("https://xiaozhi.me"), cookie);
            }
            savedToken = state.getString("token");
        } catch (Exception error) {
            savedToken = "";
            cookies.getCookieStore().removeAll();
            cookieExpiry.clear();
            sessionError = "无法读取已保存的登录信息，请重新登录。";
        }
    }

    private synchronized void receiveCookies(URI uri, Map<String, List<String>> headers) throws Exception {
        cookies.put(uri, headers);
        for (Map.Entry<String, List<String>> entry : headers.entrySet()) {
            if (!"Set-Cookie".equalsIgnoreCase(entry.getKey())) continue;
            for (String header : entry.getValue()) {
                for (HttpCookie cookie : HttpCookie.parse(header)) {
                    if (cookie.getDomain() == null) cookie.setDomain(uri.getHost());
                    if (cookie.getPath() == null) cookie.setPath("/api/auth");
                    long maxAge = cookie.getMaxAge();
                    cookieExpiry.put(cookieId(cookie), maxAge < 0 ? -1 : System.currentTimeMillis() + maxAge * 1000);
                }
            }
        }
        if (!savedToken.isEmpty() && !persistSession()) sessionError = "登录信息更新未能保存。";
    }

    public class OfficialApi {
        @JavascriptInterface public String loadSession() {
            synchronized (MainActivity.this) {
                return "{\"token\":" + JSONObject.quote(savedToken) + ",\"error\":" + JSONObject.quote(sessionError) + "}";
            }
        }

        @JavascriptInterface public boolean saveSession(String token) {
            synchronized (MainActivity.this) {
                savedToken = token;
                return persistSession();
            }
        }

        @JavascriptInterface public boolean clearSession() {
            synchronized (MainActivity.this) {
                savedToken = "";
                cookies.getCookieStore().removeAll();
                cookieExpiry.clear();
                sessionError = "";
                return getSharedPreferences("session", MODE_PRIVATE).edit().clear().commit();
            }
        }
        @JavascriptInterface public void request(int id, String path, String body, String token) {
            requests.execute(() -> {
                JSONObject result = new JSONObject();
                HttpsURLConnection connection = null;
                try {
                    String endpoint = path.split("\\?", 2)[0];
                    String allowed = body == null
                        ? "/(?:auth/captcha|agents|user/tts-list|agents/[0-9]+(?:/devices)?)"
                        : "/(?:auth/login|agents/[0-9]+/config)";
                    if (!endpoint.matches(allowed) || path.contains("#")) {
                        throw new java.io.IOException("Unsupported endpoint");
                    }
                    URL url = new URL("https://xiaozhi.me/api" + path);
                    connection = (HttpsURLConnection) url.openConnection();
                    connection.setInstanceFollowRedirects(false);
                    connection.setConnectTimeout(30000);
                    connection.setReadTimeout(30000);
                    connection.setRequestProperty("Accept", "application/json");
                    URI uri = url.toURI();
                    for (Map.Entry<String, List<String>> entry : cookies.get(uri, java.util.Collections.emptyMap()).entrySet()) {
                        connection.setRequestProperty(entry.getKey(), String.join("; ", entry.getValue()));
                    }
                    if (token != null && !token.isEmpty()) connection.setRequestProperty("Authorization", "Bearer " + token);
                    if (body != null) {
                        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
                        connection.setRequestMethod("POST");
                        connection.setRequestProperty("Content-Type", "application/json");
                        connection.setDoOutput(true);
                        connection.setFixedLengthStreamingMode(bytes.length);
                        try (java.io.OutputStream output = connection.getOutputStream()) { output.write(bytes); }
                    }
                    int status = connection.getResponseCode();
                    receiveCookies(uri, connection.getHeaderFields());
                    InputStream stream = status >= 400 ? connection.getErrorStream() : connection.getInputStream();
                    ByteArrayOutputStream output = new ByteArrayOutputStream();
                    if (stream != null) {
                        try (InputStream input = stream) {
                            byte[] buffer = new byte[4096];
                            int count;
                            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
                        }
                    }
                    result.put("status", status);
                    result.put("body", new String(output.toByteArray(), StandardCharsets.UTF_8));
                } catch (Exception error) {
                    try { result.put("error", "无法连接小智官方服务"); } catch (org.json.JSONException ignored) { }
                } finally {
                    if (connection != null) connection.disconnect();
                }
                final String response = result.toString();
                runOnUiThread(() -> {
                    if (!isDestroyed() && PAGE.equals(web.getUrl())) {
                        web.evaluateJavascript("window.matryoshkaResponse(" + id + "," + response + ")", null);
                    }
                });
            });
        }
    }

    @Override protected void onDestroy() {
        requests.shutdownNow();
        cookies.getCookieStore().removeAll();
        web.removeJavascriptInterface("MatryoshkaAndroid");
        web.destroy();
        super.onDestroy();
    }
}
