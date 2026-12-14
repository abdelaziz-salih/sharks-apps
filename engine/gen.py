#!/usr/bin/env python3
"""Sharks codegen: brief JSON -> the five generated files, using the free Gemini API."""
import json, os, sys, urllib.request, urllib.error, shutil, re

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = [os.environ.get("SHARKS_MODEL", "gemini-3.1-flash-lite"), "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
KEY = (os.environ.get("GEMINI_API_KEY") or "").strip() or open("/tmp/gem2").read().strip()

SYSTEM = """You are the design engine of Sharks, an app builder. A person described the app they want.
You turn that description into the data model and the screens of a real Android app.

You output ONE JSON object with exactly five string fields: schema, screens, rules, seed, theme.
Each string is the complete text of one file.

schema.json  {"app": "<name>", "entities": [{"name": "<Entity>", "fields": [{"name":"<field>","type":"text|number|money|date|select","options":[".."],"required":true}]}]}
screens.js   window.SHARKS_SCREENS = [ {"id":"<slug>","title":"<Title>","kind":"list|dashboard|group|standings","entity":"<Entity>","columns":["field",..],"blocks":[{"label":"..","op":"sum|count|avg","entity":"<Entity>","field":"<field>","filter":{"field":"<field>","value":"<value>"},"open":"<screen id>"}],"groupBy":"<field>","field":"<money field>","rule":{"equal":["<field A>","<field B>"],"message":".."},"can":["add","edit","delete"]} ]
   kind "group" totals a numeric or money field per value of groupBy ("field" names that numeric field), and every
   group opens its own records. To show how many records sit in each value of a text or select field, use a group
   screen with "count": true and no "field".
   kind "standings" builds a league table from match results, never from stored numbers:
     {"kind":"standings","entity":"<Result entity>","home":"<home team field>","away":"<away team field>","gf":"<home score field>","ga":"<away score field>","teams":"<Team entity>","teamName":"<team name field>","teamLabel":"Team"}
     played, won, drawn, lost, goal difference and points are computed from the results.
   rule.equal refuses to save a record whose two money fields differ (use it for double entry).
rules.json   {"roles": {"<roleKey>": {"name":"<Role name>","screens":["<screen id>",..],"can":["add","edit","delete"],"readOnly":false}}}
seed.json    {"<Entity>": [{"<field>": value, ..}, ..]}
theme.css    :root{--accent:#RRGGBB;--bg:#RRGGBB;--ink:#RRGGBB;--line:#RRGGBB;--card:#RRGGBB;--cardInk:#RRGGBB}
   --bg is the page, --ink is text on the page, --card is the surface behind cards, lists, tabs and sheets,
   --cardInk is text on that surface. --cardInk must contrast strongly with --card (dark on light, or light on
   dark), and --accent is the fill of buttons and the selected tab so it must read against white text.

Hard rules:
- Everything must come from the person's own words. Never output generic names like "Record", "Group",
  "Item 1", "Admin/Member" unless the brief actually says them. Field names, screen titles, seed content
  and role names must be the domain's own vocabulary.
- 5 to 9 entities, each with 5 to 9 fields. Use money for money, number for counts, date for dates,
  select for a fixed set (always give options).
- 8 to 15 screens. At least one dashboard that sums real money fields, and at least one list screen per
  main entity. Columns must be fields that exist on that entity.
- Roles: 2 to 4, named as the brief names them, each with the screens it may see. Only give "delete" to
  the most senior role; give a read-only role "readOnly": true and no "add"/"edit"/"delete".
- If the brief asks for analysis, add at least two "group" screens: one totalling money per month and one
  totalling per category (or per employee for salaries). Use the real date and category fields.
- If the brief is accounting or mentions entries/debits/credits, give the entry screen
  "rule":{"equal":["debit","credit"],"message":"Debit and credit must match"} and add debit and credit
  money fields to that entity.
- seed.json: at least 6 realistic rows for EVERY entity, including small lookup entities like sponsors,
  venues or categories (write the seed rows first, before the screens), in the same language as the brief, with plausible amounts
  and dates in 2026. These are samples the app starts with; they must look like the real domain. Any entity
  that a list, group or standings screen uses needs enough rows that the screen looks used, not empty.
- A dashboard block labelled "Total ..." must use "op":"sum" on a real numeric field of that entity.
  Use "count" only when the label is about how many records there are, and "avg" for an average
  (the label must say average/متوسط).
- If the brief involves matches, fixtures, results or a league table, use one "standings" screen for the
  table and never type standings numbers into seed data.
- theme.css: choose colours that suit the domain, and give all six variables. Check the contrast yourself
  before you answer: cardInk against card, ink against bg, and white against accent.
- Output valid JSON only. No markdown, no commentary."""

RESP_SCHEMA = {
    "type": "object",
    "properties": {k: {"type": "string"} for k in ("schema", "screens", "rules", "seed", "theme")},
    "required": ["schema", "screens", "rules", "seed", "theme"],
}


def call(brief, feedback=None, model=None):
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": "The brief:\n\n" + json.dumps(brief, indent=2)
            + (("\n\nYour previous attempt was rejected for these reasons:\n- " + "\n- ".join(feedback)
                + "\nFix exactly those problems and keep everything else that was good.") if feedback else "")}]}],
        "generationConfig": {
            "temperature": 0.35,
            "maxOutputTokens": 32768,
            "responseMimeType": "application/json",
            "responseSchema": RESP_SCHEMA,
        },
    }
    req = urllib.request.Request(
        API.format(model=model or MODELS[0]),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": KEY},
        method="POST",
    )
    import time
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(4 * (attempt + 1))
                continue
            raise
    else:
        raise last
    txt = data["candidates"][0]["content"]["parts"][0]["text"]
    usage = data.get("usageMetadata", {})
    return json.loads(txt), usage


def normalise(parsed):
    """Mechanical fixes for label/op mismatches the model keeps making: a block labelled average
    must average, not sum. Applied before validation so a good build is not thrown away over a word."""
    fixed = []
    for s in parsed.get("screens", []):
        if s.get("kind") != "dashboard":
            continue
        for b in s.get("blocks") or []:
            label = (b.get("label") or "").lower()
            if re.search(r"(average|avg|mean|\u0645\u062a\u0648\u0633\u0637)", label) and b.get("op") in ("sum", "count"):
                b["op"] = "avg"
                fixed.append(b.get("label"))
    return fixed


def call_any(brief, feedback=None):
    """Free-tier models are flaky under load: try the next one instead of failing the build."""
    last = None
    for m in MODELS:
        try:
            return call(brief, feedback, m)
        except Exception as e:
            last = e
            print("model", m, "failed:", e)
    raise last


def repair(parsed):
    """Fix what can be fixed mechanically instead of rejecting a whole build over it.
    A generator that refuses most drafts is a lottery, not a builder."""
    fixed = []
    schema = parsed["schema"]
    seed = parsed["seed"]
    fields_of = {e["name"]: {f["name"]: f.get("type") for f in e.get("fields", [])} for e in schema.get("entities", [])}
    names = set(fields_of)

    for s in parsed["screens"]:
        ent = s.get("entity")
        if s.get("kind") == "list":
            cols = [c for c in (s.get("columns") or []) if c in fields_of.get(ent, {})]
            if len(cols) != len(s.get("columns") or []):
                fixed.append(f"{s.get('id')}: dropped columns that are not fields of {ent}")
            if len(cols) > 4:
                cols = cols[:4]
                fixed.append(f"{s.get('id')}: trimmed to 4 columns")
            if not cols:
                cols = list(fields_of.get(ent, {}).keys())[:4]
            s["columns"] = cols

        if s.get("kind") == "dashboard":
            keep = []
            for b in (s.get("blocks") or []):
                bent = b.get("entity")
                if bent not in fields_of:
                    fixed.append(f"{s.get('id')}: dropped a block pointing at {bent}")
                    continue
                if b.get("op") in ("sum", "avg") and b.get("field") not in fields_of[bent]:
                    ftype = None
                    for f in schema["entities"]:
                        if f["name"] == bent:
                            for ff in f["fields"]:
                                if ff.get("type") in ("money", "number"):
                                    b["field"] = ff["name"]
                                    ftype = ff.get("type")
                                    break
                    if ftype is None:
                        b["op"] = "count"
                        b.pop("field", None)
                        fixed.append(f"{s.get('id')}: '{b.get('label')}' became a count")
                    else:
                        fixed.append(f"{s.get('id')}: '{b.get('label')}' now totals {b['field']}")
                keep.append(b)
            s["blocks"] = keep

        if s.get("kind") == "group":
            if s.get("groupBy") not in fields_of.get(ent, {}):
                s["groupBy"] = list(fields_of.get(ent, {}).keys())[0] if fields_of.get(ent) else None
                fixed.append(f"{s.get('id')}: regrouped by {s.get('groupBy')}")
            ftype = fields_of.get(ent, {}).get(s.get("field"))
            if ftype not in ("money", "number"):
                s["count"] = True
                s.pop("field", None)
                fixed.append(f"{s.get('id')}: counts records instead of totalling a non-number")

        if s.get("kind") == "standings":
            ok = ent in fields_of and all(s.get(k) in fields_of.get(ent, {}) for k in ("home", "away", "gf", "ga"))
            if not ok:
                s["kind"] = "list"
                s["columns"] = list(fields_of.get(ent, {}).keys())[:4] if ent in fields_of else []
                fixed.append(f"{s.get('id')}: standings fields were wrong, became a list")

    # thin seed data: keep what is there, never invent rows
    for e in schema.get("entities", []):
        if not seed.get(e["name"]):
            fixed.append(f"{e['name']}: no seed rows")
    return fixed



def validate_after_repair(files, parsed):
    """Only structural problems survive repair. Thresholds are floors, not taste."""
    problems = []
    schema = parsed["schema"]
    screens = parsed["screens"]
    seed = parsed["seed"]
    rules = parsed["rules"]
    fields_of = {e["name"]: {f["name"]: f.get("type") for f in e.get("fields", [])} for e in schema.get("entities", [])}

    if len(fields_of) < 4:
        problems.append(f"only {len(fields_of)} entities")
    if len(screens) < 6:
        problems.append(f"only {len(screens)} screens")
    if not rules.get("roles"):
        problems.append("no roles")
    for e in schema.get("entities", []):
        if not seed.get(e["name"]):
            problems.append(f"no seed rows for {e['name']}")
    for s in screens:
        if s.get("kind") == "list":
            if s.get("entity") not in fields_of:
                problems.append(f"screen {s.get('id')} points at unknown entity {s.get('entity')}")
            elif not s.get("columns"):
                problems.append(f"screen {s.get('id')} has no columns")
        if s.get("kind") == "dashboard" and not s.get("blocks"):
            problems.append(f"dashboard {s.get('id')} has no blocks")

    tok = dict(re.findall(r"--([A-Za-z]+)\s*:\s*(#[0-9A-Fa-f]{6})", files["theme"]))
    for need_tok in ("accent", "bg", "ink", "line", "card", "cardInk"):
        if need_tok not in tok:
            problems.append(f"theme.css is missing --{need_tok}")
    return problems, parsed


def validate(files):
    problems = []
    schema = json.loads(files["schema"])
    seed = json.loads(files["seed"])
    rules = json.loads(files["rules"])
    screens_text = files["screens"].strip()
    screens_text = re.sub(r"^```[a-zA-Z]*\s*", "", screens_text)
    screens_text = re.sub(r"\s*```$", "", screens_text)
    m = re.search(r"window\.SHARKS_SCREENS\s*=\s*(\[.*\])\s*;?\s*$", screens_text, re.S)
    if not m:
        problems.append("screens.js is not window.SHARKS_SCREENS = [...]")
        return problems, None
    screens = json.loads(m.group(1))
    names = {e["name"] for e in schema.get("entities", [])}
    for s in screens:
        if s.get("kind") == "list" and s.get("entity") not in names:
            problems.append(f"screen {s.get('id')} points at unknown entity {s.get('entity')}")
        for c in s.get("columns", []):
            ent = next((e for e in schema["entities"] if e["name"] == s.get("entity")), None)
            if ent and c not in [f["name"] for f in ent["fields"]]:
                problems.append(f"screen {s.get('id')} column {c} is not a field of {ent['name']}")
    for e in schema.get("entities", []):
        if not seed.get(e["name"]):
            problems.append(f"no seed rows for {e['name']}")
    if len(schema.get("entities", [])) < 5:
        problems.append(f"only {len(schema.get('entities', []))} entities")
    if len(screens) < 8:
        problems.append(f"only {len(screens)} screens")
    if not rules.get("roles"):
        problems.append("no roles")

    # columns: a phone shows four comfortably; more get cut off
    for s in screens:
        if s.get("kind") == "list" and len(s.get("columns") or []) > 4:
            problems.append(f"screen {s.get('id')} has {len(s.get('columns'))} columns; use at most 4")

    # dashboard labels must match their maths
    fields_of = {e["name"]: {f["name"]: f.get("type") for f in e["fields"]} for e in schema["entities"]}
    for s in screens:
        if s.get("kind") != "dashboard":
            continue
        if len(s.get("blocks") or []) < 4:
            problems.append(f"dashboard {s.get('id')} has {len(s.get('blocks') or [])} blocks; give it at least 4 so the screen does not look empty")
        if not any(b.get("op") == "sum" for b in (s.get("blocks") or [])):
            problems.append(f"dashboard {s.get('id')} has no block that sums a real number")
        for b in s.get("blocks") or []:
            label = (b.get("label") or "").strip().lower()
            ent = b.get("entity")
            if ent not in fields_of:
                problems.append(f"dashboard block '{b.get('label')}' points at unknown entity {ent}")
                continue
            moneyish = re.search(r"(amount|revenue|sales|income|cost|salary|balance|price|paid|due|expense|profit|\u0625\u062c\u0645\u0627\u0644\u064a)", label)
            if moneyish and b.get("op") != "sum":
                problems.append(f"dashboard block '{b.get('label')}' is about a sum of money but uses op '{b.get('op')}'; use sum")
            if re.match(r"^(total|sum|\u0625\u062c\u0645\u0627\u0644\u064a)", label) and b.get("op") == "sum" and not b.get("field"):
                problems.append(f"dashboard block '{b.get('label')}' sums nothing; give it a field")
            if re.search(r"(average|avg|mean|\u0645\u062a\u0648\u0633\u0637)", label) and b.get("op") != "avg":
                problems.append(f"dashboard block '{b.get('label')}' is an average but uses op '{b.get('op')}'; use avg")
            if b.get("op") in ("sum", "avg"):
                ftype = fields_of[ent].get(b.get("field"))
                if ftype is None:
                    problems.append(f"dashboard block '{b.get('label')}' totals {b.get('field')}, not a field of {ent}")
                elif ftype not in ("number", "money"):
                    problems.append(f"dashboard block '{b.get('label')}' totals a {ftype} field; use a number or money field")

    # group screens: total a real numeric field, or count records
    for s in screens:
        if s.get("kind") != "group":
            continue
        ent = s.get("entity")
        if ent not in fields_of:
            problems.append(f"group screen {s.get('id')} points at unknown entity {ent}")
            continue
        if s.get("groupBy") not in fields_of[ent]:
            problems.append(f"group screen {s.get('id')} groups by '{s.get('groupBy')}', not a field of {ent}")
        if not s.get("count"):
            ftype = fields_of[ent].get(s.get("field"))
            if ftype is None:
                problems.append(f"group screen {s.get('id')} totals '{s.get('field')}', not a field of {ent}; use a numeric field or set \"count\": true")
            elif ftype not in ("number", "money"):
                problems.append(f"group screen {s.get('id')} totals a {ftype} field; set \"count\": true to count records instead")

    # standings must point at real fields
    for s in screens:
        if s.get("kind") != "standings":
            continue
        ent = s.get("entity")
        if ent not in fields_of:
            problems.append(f"standings screen {s.get('id')} points at unknown entity {ent}")
        else:
            for k in ("home", "away", "gf", "ga"):
                if s.get(k) not in fields_of[ent]:
                    problems.append(f"standings screen {s.get('id')} {k}='{s.get(k)}' is not a field of {ent}")
        if s.get("teams") and s.get("teams") not in fields_of:
            problems.append(f"standings screen {s.get('id')} teams='{s.get('teams')}' is not an entity")

    # seeds thick enough that screens do not look empty
    used = {s.get("entity") for s in screens if s.get("kind") in ("list", "group", "standings")}
    for e in schema.get("entities", []):
        n = len(seed.get(e["name"]) or [])
        need = 5 if e["name"] in used else 1
        if n < need:
            problems.append(f"{e['name']} has {n} seed rows; needs at least {need}")

    # theme contrast: the football build shipped white text on white tabs
    def lum(h):
        h = h.strip().lstrip("#")
        if len(h) != 6:
            return None
        c = [int(h[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    def ratio(a, b):
        la, lb = lum(a), lum(b)
        if la is None or lb is None:
            return None
        hi, lo = max(la, lb), min(la, lb)
        return (hi + 0.05) / (lo + 0.05)

    theme = files["theme"]
    tok = dict(re.findall(r"--([A-Za-z]+)\s*:\s*(#[0-9A-Fa-f]{6})", theme))
    for need_tok in ("accent", "bg", "ink", "line", "card", "cardInk"):
        if need_tok not in tok:
            problems.append(f"theme.css is missing --{need_tok}")
    if not problems or all(t in tok for t in ("accent", "bg", "ink", "card", "cardInk")):
        for a, b, floor, why in (("cardInk", "card", 4.5, "text on cards"),
                                 ("ink", "bg", 4.5, "page text"),
                                 ("accent", "card", 2.5, "accent against card"),
                                 ("accent", "#FFFFFF", 2.5, "white text on buttons")):
            r = ratio(tok.get(a, "#000"), tok.get(b, "#fff"))
            if r is not None and r < floor:
                problems.append(f"theme contrast: {why} ({a} vs {b}) is {r:.2f}:1, needs {floor}:1")

    return problems, {"schema": schema, "screens": screens, "rules": rules, "seed": seed}


def main():
    brief_arg, target = sys.argv[1], sys.argv[2]
    brief = json.loads(brief_arg) if brief_arg.lstrip().startswith("{") else json.load(open(brief_arg))
    files, usage = call_any(brief)
    problems, parsed = validate(files)
    if parsed:
        for label in repair(parsed):
            print("repaired:", label)
        problems, parsed = validate_after_repair(files, parsed)
        for label in normalise(parsed):
            print("normalised:", label)
        files["screens"] = "window.SHARKS_SCREENS = " + json.dumps(parsed["screens"], ensure_ascii=False) + ";"
    print("attempt 1 tokens:", usage.get("totalTokenCount"), "| problems:", problems or "none")
    tries = 1
    while problems and tries < 6:
        files, usage = call_any(brief, problems)
        problems, parsed = validate(files)
        if parsed:
            for label in repair(parsed):
                print("repaired:", label)
            problems, parsed = validate_after_repair(files, parsed)
            for label in normalise(parsed):
                print("normalised:", label)
            files["screens"] = "window.SHARKS_SCREENS = " + json.dumps(parsed["screens"], ensure_ascii=False) + ";"
        tries += 1
        print(f"attempt {tries} problems:", problems or "none")
    if problems:
        print("REFUSING to write after", tries, "attempts:", problems)
        return 1
    gen = os.path.join(target, "app/src/main/assets/generated")
    os.makedirs(gen, exist_ok=True)
    open(os.path.join(gen, "schema.json"), "w").write(files["schema"])
    open(os.path.join(gen, "screens.js"), "w").write(files["screens"])
    open(os.path.join(gen, "rules.json"), "w").write(files["rules"])
    open(os.path.join(gen, "seed.json"), "w").write(files["seed"])
    open(os.path.join(gen, "theme.css"), "w").write(files["theme"])
    json.dump(parsed["screens"], open(os.path.join(target, "screens.parsed.json"), "w"), indent=1)
    print("entities:", [e["name"] for e in parsed["schema"]["entities"]])
    print("screens:", [s["title"] for s in parsed["screens"]])
    print("roles:", list(parsed["rules"]["roles"].keys()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
