# Sharks generated-app scaffold

A fixed Android shell plus one generated folder. The model writes only inside
`app/src/main/assets/generated/`; it never touches the manifest, the build files or the key.

- `app/src/main/java/com/sharks/generated/` — shell: WebView, native fetch bridge with a host
  allow list (`assets/net-allow.json`), update check, private file provider for the installer.
- `app/src/main/assets/generated/` — what the engine writes: `schema.json`, `screens.js`,
  `rules.json`, `theme.css`, `seed.json`.
- `.github/workflows/build.yml` — compile (no secrets) → sign (keystore only, no repo code) →
  publish (Surge token only, no repo code). Each app publishes to its own
  `sharks-<appid>.surge.sh`, so a generated app can never overwrite the Sharks site.

Local compile check without Gradle (used before CI exists):

    aapt2 compile --dir app/src/main/res -o res.zip
    aapt2 link -I $ANDROID_HOME/platforms/android-34/android.jar --manifest <manifest with package> \
      -A app/src/main/assets res.zip --java gen --auto-add-overlay -o unsigned.apk
    javac -source 8 -target 8 -bootclasspath android.jar -d classes gen/**/R.java app/src/main/java/**/*.java
    d8 --lib android.jar --min-api 23 --output dex classes/**/*.class
