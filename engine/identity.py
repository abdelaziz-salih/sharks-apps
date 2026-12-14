"""Give each generated app its own identity: package name, version and launcher label.

Every app used to be built as com.sharks.generated.app with the label "Sharks App",
so installing a second app replaced the first and both looked the same on the phone.
"""
import html
import json
import os
import re


def main() -> None:
    app_id = (os.environ.get("APP_ID") or "app").strip().lower()
    pkg = re.sub(r"[^a-z0-9]", "", app_id) or "app"

    brief = os.environ.get("BRIEF") or "{}"
    try:
        name = (json.loads(brief).get("appName") or "").strip()
    except Exception:
        name = ""
    name = " ".join(name.split())[:40] or "My app"

    vcode = (os.environ.get("VCODE") or "1").strip()
    vname = (os.environ.get("VNAME") or "1.0").strip()

    gradle_path = "app/build.gradle"
    gradle = open(gradle_path).read()
    gradle = re.sub(r"versionCode \d+", "versionCode %s" % vcode, gradle, count=1)
    gradle = re.sub(r'versionName "[^"]*"', 'versionName "%s"' % vname, gradle, count=1)
    gradle = re.sub(
        r'applicationId "[^"]*"',
        'applicationId "com.sharks.generated.%s"' % pkg,
        gradle,
        count=1,
    )
    open(gradle_path, "w").write(gradle)

    strings_path = "app/src/main/res/values/strings.xml"
    strings = open(strings_path).read()
    strings = re.sub(
        r'<string name="app_name">.*?</string>',
        '<string name="app_name">%s</string>' % html.escape(name),
        strings,
        count=1,
    )
    open(strings_path, "w").write(strings)

    print("identity: package=com.sharks.generated.%s label=%s version=%s (%s)" % (pkg, name, vname, vcode))


if __name__ == "__main__":
    main()
