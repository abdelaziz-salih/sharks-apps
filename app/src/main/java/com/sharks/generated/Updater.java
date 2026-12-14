package com.sharks.generated;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Checks a version manifest on launch and hands a newer APK to Android's installer.
 * Every failure path is silent: the app must open normally with no network at all.
 */
public class Updater {

    /** Update manifest. Hosted on the free static host already used for his other apps. */
    public static final String MANIFEST_URL = "https://sharks-APPID.surge.sh/version.json";

    public interface Callback {
        void onUpdate(String versionName);
    }

    public static void check(final Activity act, final Callback cb) {
        new Thread(new Runnable() {
            public void run() {
                try {
                    int installed = act.getPackageManager()
                            .getPackageInfo(act.getPackageName(), 0).versionCode;

                    HttpURLConnection c = (HttpURLConnection) new URL(MANIFEST_URL).openConnection();
                    c.setConnectTimeout(2500);
                    c.setReadTimeout(2500);
                    c.setUseCaches(false);
                    c.setRequestProperty("Accept", "application/json");
                    int code = c.getResponseCode();
                    if (code != 200) { c.disconnect(); return; }

                    BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"));
                    StringBuilder sb = new StringBuilder();
                    String line;
                    while ((line = r.readLine()) != null) sb.append(line);
                    r.close();
                    c.disconnect();

                    JSONObject o = new JSONObject(sb.toString());
                    final int remote = o.optInt("versionCode", 0);
                    final String name = o.optString("versionName", "");
                    final String url = o.optString("url", "");
                    if (remote <= installed || url.length() == 0) return;

                    final String safeUrl = url.startsWith("https://") ? url : "";
                    if (safeUrl.length() == 0) return;

                    act.runOnUiThread(new Runnable() {
                        public void run() {
                            pending = safeUrl;
                            cb.onUpdate(name);
                        }
                    });
                } catch (Throwable t) {
                    // offline, DNS failure, bad JSON, anything: say nothing, carry on.
                }
            }
        }, "sharks-update-check").start();
    }

    private static String pending = null;

    public static void install(final Activity act) {
        final String url = pending;
        if (url == null) return;
        new Thread(new Runnable() {
            public void run() {
                File out = null;
                try {
                    out = new File(act.getCacheDir(), "sharks-update.apk");
                    HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                    c.setConnectTimeout(8000);
                    c.setReadTimeout(30000);
                    c.setInstanceFollowRedirects(true);
                    if (c.getResponseCode() != 200) { c.disconnect(); return; }
                    InputStream in = c.getInputStream();
                    FileOutputStream fo = new FileOutputStream(out);
                    byte[] buf = new byte[16384];
                    int n;
                    while ((n = in.read(buf)) > 0) fo.write(buf, 0, n);
                    fo.flush();
                    fo.close();
                    in.close();
                    c.disconnect();

                    final File apk = out;
                    act.runOnUiThread(new Runnable() {
                        public void run() {
                            try {
                                Uri u = Uri.parse("content://" + act.getPackageName()
                                        + ApkProvider.SUFFIX + "/" + apk.getName());
                                Intent i = new Intent(Intent.ACTION_VIEW);
                                i.setDataAndType(u, "application/vnd.android.package-archive");
                                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                                        | Intent.FLAG_ACTIVITY_NEW_TASK);
                                act.startActivity(i);
                            } catch (Throwable t) {
                                // no installer available: stay silent
                            }
                        }
                    });
                } catch (Throwable t) {
                    if (out != null && out.exists()) out.delete();
                }
            }
        }, "sharks-update-download").start();
    }
}
