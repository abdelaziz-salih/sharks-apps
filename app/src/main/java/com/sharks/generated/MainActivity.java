package com.sharks.generated;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Shell for a generated Sharks app. The page may only reach hosts listed in
 * assets/net-allow.json, and it never sees a credential of any kind.
 */
public class MainActivity extends Activity {

    private WebView web;
    private final ExecutorService pool = Executors.newFixedThreadPool(2);
    private List<String> allowed = new ArrayList<>();

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        allowed = readAllowList();

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(false);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setDisplayZoomControls(false);
        s.setTextZoom(100);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);

        web.setBackgroundColor(Color.parseColor("#F4F5F7"));
        web.setWebViewClient(new WebViewClient());
        web.setOverScrollMode(WebView.OVER_SCROLL_NEVER);
        web.addJavascriptInterface(new Bridge(), "SharksNative");

        setContentView(web);
        web.loadUrl("file:///android_asset/index.html");

        Updater.check(this, new Updater.Callback() {
            public void onUpdate(final String versionName) {
                if (web == null) return;
                web.evaluateJavascript("window.sharksUpdate && window.sharksUpdate(" + quote(versionName) + ")", null);
            }
        });
    }

    private List<String> readAllowList() {
        List<String> out = new ArrayList<>();
        try {
            InputStream in = getAssets().open("net-allow.json");
            BufferedReader r = new BufferedReader(new InputStreamReader(in, "UTF-8"));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = r.readLine()) != null) sb.append(line);
            r.close();
            JSONArray a = new JSONArray(sb.toString());
            for (int i = 0; i < a.length(); i++) out.add(a.getString(i).toLowerCase());
        } catch (Throwable t) {
            // no allow list means no network at all, which is the safe default
        }
        return out;
    }

    private boolean hostAllowed(String url) {
        try {
            String host = new URL(url).getHost();
            if (host == null) return false;
            host = host.toLowerCase();
            for (String h : allowed) if (host.equals(h) || host.endsWith("." + h)) return true;
        } catch (Throwable t) { }
        return false;
    }

    private static String quote(String v) {
        if (v == null) return "''";
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'";
    }

    private class Bridge {
        /** Called from the page: SharksNative.get(url, requestId). */
        @JavascriptInterface
        public void get(final String url, final String requestId) {
            if (!hostAllowed(url)) { reply(requestId, null, "blocked: host not in this app's allow list"); return; }
            pool.execute(new Runnable() {
                public void run() {
                    HttpURLConnection c = null;
                    try {
                        c = (HttpURLConnection) new URL(url).openConnection();
                        c.setConnectTimeout(6000);
                        c.setReadTimeout(8000);
                        c.setInstanceFollowRedirects(true);
                        int code = c.getResponseCode();
                        if (code != 200) { reply(requestId, null, "http " + code); return; }
                        BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"));
                        StringBuilder sb = new StringBuilder();
                        String line;
                        while ((line = r.readLine()) != null) sb.append(line);
                        r.close();
                        reply(requestId, sb.toString(), null);
                    } catch (Throwable t) {
                        reply(requestId, null, "offline");
                    } finally {
                        if (c != null) c.disconnect();
                    }
                }
            });
        }

        @JavascriptInterface
        public void installUpdate() {
            runOnUiThread(new Runnable() { public void run() { Updater.install(MainActivity.this); } });
        }
    }

    private void reply(final String id, final String body, final String error) {
        final String js;
        try {
            JSONObject o = new JSONObject();
            o.put("id", id);
            if (error != null) o.put("error", error); else o.put("body", body);
            js = "window.__sharksNet && window.__sharksNet(" + o.toString() + ")";
        } catch (Throwable t) { return; }
        runOnUiThread(new Runnable() { public void run() { if (web != null) web.evaluateJavascript(js, null); } });
    }

    @Override
    public void onBackPressed() {
        web.evaluateJavascript("(function(){return window.sharksBack ? window.sharksBack() : false})()",
            new ValueCallback<String>() {
                @Override public void onReceiveValue(String value) {
                    if (!"true".equals(value)) moveTaskToBack(true);
                }
            });
    }

    @Override
    protected void onDestroy() {
        pool.shutdownNow();
        if (web != null) { web.destroy(); web = null; }
        super.onDestroy();
    }
}
