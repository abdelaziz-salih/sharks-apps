#!/usr/bin/env python3
"""Build today's Azizimo AI importance ranking and publish it to the Drive file
the app reads, through the token-guarded Apps Script bridge.

Runs in GitHub Actions on a cron. The Gemini key and the publish token are repo
secrets; neither is printed. Nothing is published unless the ranking validates.
"""
import datetime, json, os, subprocess, sys, urllib.error, urllib.request

FEED = "https://prod-cdn-public-api.livescore.com/v1/api/app/date/soccer/%s/2?locale=en"
PUBLIC = "https://drive.usercontent.google.com/download?export=download&confirm=t&id=" + "1KYbmjCjRb8-JzVZFkd8SG-6BIbkOJZ8W"
OUT = "azizimo/ai-rank.json"
PICKS = 12
MAX_ITEMS = 120
MIN_VALID = 3
UA = {"User-Agent": "Azizimo-rank/2.0"}

PROMPT = ("Football fixtures for today, one per item. Rank them for a general football fan: continental cups, "
          "big clubs, derbies, title deciders and knockout ties outrank minor leagues. Score the importance of "
          "each match 0-100 and give a reason of at most 8 words.")


def log(*a):
    print(*a, flush=True)


def http(url, data=None, timeout=90, headers=None):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cairo_day():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
    return now.strftime("%Y%m%d")


def fixtures(day):
    feed = json.loads(http(FEED % day, timeout=40).decode("utf-8", "replace"))
    rows, seen = [], set()
    for st in feed.get("Stages", []) or []:
        for ev in st.get("Events", []) or []:
            eid = str(ev.get("Eid") or "")
            t1 = ev.get("T1") or [{}]
            t2 = ev.get("T2") or [{}]
            home = (t1[0].get("Nm") or "") if t1 else ""
            away = (t2[0].get("Nm") or "") if t2 else ""
            if not eid or not home or not away or eid in seen:
                continue
            seen.add(eid)
            comp = " ".join(x for x in [st.get("Cnm") or "", st.get("Snm") or ""] if x).strip()
            rows.append({"id": eid, "comp": comp[:44], "home": home[:26], "away": away[:26]})
    return rows


def tier(comp):
    import re
    if re.search(r"(Champions League|Europa|Conference League|World Cup|Euro\b|Nations League|Libertadores|Sudamericana|Copa|FA Cup|Cup)", comp, re.I) \
            and not re.search(r"Women|U1\d|U2\d", comp, re.I):
        return 1 if re.search(r"(Champions League|Europa|Libertadores|FA Cup|World Cup|Euro\b)", comp, re.I) else 2
    top5 = ("England", "Spain", "Italy", "Germany", "France")
    top_other = ("Portugal", "Netherlands", "Belgium", "Turkiye", "Turkey", "Scotland", "Saudi Arabia", "Egypt")
    top_league = re.compile(r"(Premier League|LaLiga|Serie A|Bundesliga|Ligue 1|Primeira Liga|Eredivisie|Belgian|Pro League|Super Lig|Premiership|Saudi Professional|Egypt)", re.I)
    minor = re.compile(r"(U1\d|U2\d|Women|Youth|Primavera|Oberliga|Regionalliga|Isthmian|Southern League|Northern Premier|National League|National 1|Ligue 3|Serie [CD]\b|RFEF|Tweede|League 2|League 1\b|Division 1 |Friendlies|Liga 3)", re.I)
    if comp.startswith(top5 + top_other) and top_league.search(comp) and not minor.search(comp):
        return 0
    if minor.search(comp):
        return 5
    if comp.startswith(top5 + top_other):
        return 3
    return 4


def pick_rows(rows):
    ordered = sorted(rows, key=lambda r: tier(r["comp"]))
    kept = []
    for r in ordered:
        if len(kept) >= MAX_ITEMS:
            break
        if len(json.dumps(kept + [r])) > 180000:
            break
        kept.append(r)
    return kept


def run_ranker(items):
    env = dict(os.environ)
    env["FIXTURES"] = json.dumps(items, ensure_ascii=False)
    env["PROMPT"] = PROMPT
    proc = subprocess.run([sys.executable, "engine/rank.py"], env=env, capture_output=True, text=True)
    log(proc.stdout.strip())
    if proc.returncode != 0:
        log(proc.stderr.strip()[-800:])
        sys.exit("ranker failed")
    with open("ranked.json", encoding="utf-8") as f:
        return json.load(f)


def publish(doc):
    body = json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")
    url = os.environ["RANK_PUBLISH_URL"].strip()
    token = os.environ["RANK_PUBLISH_TOKEN"].strip()
    if not token:
        sys.exit("RANK_PUBLISH_TOKEN is not set")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url + "?t=" + token, data=body, headers={"Content-Type": "text/plain"})
    try:
        opener.open(req, timeout=120)
        sys.exit("publish: unexpected 200 from the bridge")
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location")
    if not loc:
        sys.exit("publish: the bridge did not redirect")
    res = urllib.request.urlopen(loc, timeout=120).read().decode("utf-8", "replace").strip()
    log("bridge:", res[:200])
    if not res.startswith("ok " + doc["date"]):
        sys.exit("publish: the bridge did not confirm the write")
"""Build today's Azizimo AI importance ranking and publish it to the Drive file
the app reads, through the token-guarded Apps Script bridge.

Runs in GitHub Actions on a cron. The Gemini key and the publish token are repo
secrets; neither is printed. Nothing is published unless the ranking validates.
"""
import datetime, json, os, subprocess, sys, urllib.error, urllib.request

FEED = "https://prod-cdn-public-api.livescore.com/v1/api/app/date/soccer/%s/2?locale=en"
PUBLIC = "https://drive.usercontent.google.com/download?export=download&confirm=t&id=" + "1KYbmjCjRb8-JzVZFkd8SG-6BIbkOJZ8W"
OUT = "azizimo/ai-rank.json"
PICKS = 12
MAX_ITEMS = 120
MIN_VALID = 3
UA = {"User-Agent": "Azizimo-rank/2.0"}

PROMPT = ("Football fixtures for today, one per item. Rank them for a general football fan: continental cups, "
          "big clubs, derbies, title deciders and knockout ties outrank minor leagues. Score the importance of "
          "each match 0-100 and give a reason of at most 8 words.")


def log(*a):
    print(*a, flush=True)


def http(url, data=None, timeout=90, headers=None):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cairo_day():
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
    return now.strftime("%Y%m%d")


def fixtures(day):
    feed = json.loads(http(FEED % day, timeout=40).decode("utf-8", "replace"))
    rows, seen = [], set()
    for st in feed.get("Stages", []) or []:
        for ev in st.get("Events", []) or []:
            eid = str(ev.get("Eid") or "")
            t1 = ev.get("T1") or [{}]
            t2 = ev.get("T2") or [{}]
            home = (t1[0].get("Nm") or "") if t1 else ""
            away = (t2[0].get("Nm") or "") if t2 else ""
            if not eid or not home or not away or eid in seen:
                continue
            seen.add(eid)
            comp = " ".join(x for x in [st.get("Cnm") or "", st.get("Snm") or ""] if x).strip()
            rows.append({"id": eid, "comp": comp[:44], "home": home[:26], "away": away[:26]})
    return rows


def tier(comp):
    import re
    if re.search(r"(Champions League|Europa|Conference League|World Cup|Euro\b|Nations League|Libertadores|Sudamericana|Copa|FA Cup|Cup)", comp, re.I) \
            and not re.search(r"Women|U1\d|U2\d", comp, re.I):
        return 1 if re.search(r"(Champions League|Europa|Libertadores|FA Cup|World Cup|Euro\b)", comp, re.I) else 2
    top5 = ("England", "Spain", "Italy", "Germany", "France")
    top_other = ("Portugal", "Netherlands", "Belgium", "Turkiye", "Turkey", "Scotland", "Saudi Arabia", "Egypt")
    top_league = re.compile(r"(Premier League|LaLiga|Serie A|Bundesliga|Ligue 1|Primeira Liga|Eredivisie|Belgian|Pro League|Super Lig|Premiership|Saudi Professional|Egypt)", re.I)
    minor = re.compile(r"(U1\d|U2\d|Women|Youth|Primavera|Oberliga|Regionalliga|Isthmian|Southern League|Northern Premier|National League|National 1|Ligue 3|Serie [CD]\b|RFEF|Tweede|League 2|League 1\b|Division 1 |Friendlies|Liga 3)", re.I)
    if comp.startswith(top5 + top_other) and top_league.search(comp) and not minor.search(comp):
        return 0
    if minor.search(comp):
        return 5
    if comp.startswith(top5 + top_other):
        return 3
    return 4


def pick_rows(rows):
    ordered = sorted(rows, key=lambda r: tier(r["comp"]))
    kept = []
    for r in ordered:
        if len(kept) >= MAX_ITEMS:
            break
        if len(json.dumps(kept + [r])) > 180000:
            break
        kept.append(r)
    return kept


def run_ranker(items):
    env = dict(os.environ)
    env["FIXTURES"] = json.dumps(items, ensure_ascii=False)
    env["PROMPT"] = PROMPT
    proc = subprocess.run([sys.executable, "engine/rank.py"], env=env, capture_output=True, text=True)
    log(proc.stdout.strip())
    if proc.returncode != 0:
        log(proc.stderr.strip()[-800:])
        sys.exit("ranker failed")
    with open("ranked.json", encoding="utf-8") as f:
        return json.load(f)


def publish(doc):
    body = json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")
    url = os.environ["RANK_PUBLISH_URL"].strip()
    token = os.environ["RANK_PUBLISH_TOKEN"].strip()
    if not token:
        sys.exit("RANK_PUBLISH_TOKEN is not set")

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url + "?t=" + token, data=body, headers={"Content-Type": "text/plain"})
    try:
        opener.open(req, timeout=120)
        sys.exit("publish: unexpected 200 from the bridge")
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location")
    if not loc:
        sys.exit("publish: the bridge did not redirect")
    res = urllib.request.urlopen(loc, timeout=120).read().decode("utf-8", "replace").strip()
    log("bridge:", res[:200])
    if not res.startswith("ok " + doc["date"]):
        sys.exit("publish: the bridge did not confirm the write")
    live = json.loads(http(PUBLIC, timeout=60).decode("utf-8", "replace"))
    if str(live.get("date")) != doc["date"] or not live.get("ranks"):
        sys.exit("verify: the published file is not today's ranking")
    if len(live.get("ranks") or []) != len(doc["ranks"]):
        sys.exit("verify: rank count differs from what was published")
    log("verified live: date %s, %d ranks, model %s" % (live["date"], len(live["ranks"]), live.get("model")))


def main():
    day = cairo_day()
    rows = fixtures(day)
    if not rows:
        sys.exit("no fixtures in the feed for %s - nothing published" % day)
    kept = pick_rows(rows)
    log("fixtures %d of %d sent to the model" % (len(kept), len(rows)))
    out = run_ranker(kept)
    by_id = {r["id"]: r for r in kept}
    ranked = [r for r in (out.get("results") or []) if str(r.get("id")) in by_id]
    ranked.sort(key=lambda r: r.get("rank", 10 ** 6))
    picks = []
    for r in ranked:
        if len(picks) >= PICKS:
            break
        try:
            score = int(round(float(r.get("score", 0))))
        except Exception:
            continue
        picks.append({"eid": str(r["id"]), "importance": max(0, min(100, score)),
                      "impWhy": " ".join(str(r.get("reason") or "").split())[:60]})
    if len(picks) < MIN_VALID:
        sys.exit("only %d usable picks - nothing published" % len(picks))
    doc = {
        "date": "%s-%s-%s" % (day[:4], day[4:6], day[6:]),
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": out.get("model") or "gemini",
        "tier": "free",
        "usage": {},
        "fixtures": len(kept),
        "fixturesTotal": len(rows),
        "ranks": picks,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    for p in picks:
        f = by_id[p["eid"]]
        log("  %3d  %-30s %s v %s | %s" % (p["importance"], f["comp"][:30], f["home"], f["away"], p["impWhy"]))
    publish(doc)


if __name__ == "__main__":
    main()
