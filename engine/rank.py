#!/usr/bin/env python3
"""Rank a list of fixtures with the same free Gemini models the builder uses.

Input comes from the workflow: FIXTURES is a JSON array, PROMPT is the instruction.
Output is ranked.json in the working directory, which the workflow uploads as an
artifact. The API key is read from GEMINI_API_KEY and is never printed, logged or
written to the output.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = [
    os.environ.get("SHARKS_MODEL", "gemini-3.1-flash-lite"),
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
]
MAX_ITEMS = 200
MAX_BYTES = 200_000

SYSTEM = """You rank a list of items. You are given the items as JSON and an instruction.
Return a ranking of every item, best first, as JSON.

Rules:
- Every item must appear exactly once, identified by its "id" value, copied exactly.
- "rank" is 1 for the best item, 2 for the next, and so on with no gaps and no ties.
- "score" is 0-100, where 100 is the best possible item for the instruction.
- "reason" is one short sentence, at most 140 characters, saying why that item sits there.
- Never invent an item and never drop one.
"""

RESP_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "rank": {"type": "integer"},
            "score": {"type": "integer"},
            "reason": {"type": "string"},
        },
        "required": ["id", "rank", "score", "reason"],
    },
}


def key():
    k = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not k:
        sys.exit("GEMINI_API_KEY is not set")
    return k


def load_items():
    raw = os.environ.get("FIXTURES") or ""
    if not raw.strip():
        sys.exit("FIXTURES is empty")
    if len(raw.encode()) > MAX_BYTES:
        sys.exit("FIXTURES is larger than %d bytes" % MAX_BYTES)
    items = json.loads(raw)
    if isinstance(items, dict):
        items = items.get("items") or []
    if not isinstance(items, list) or not items:
        sys.exit("FIXTURES must be a non-empty JSON array")
    if len(items) > MAX_ITEMS:
        sys.exit("too many items: %d (max %d)" % (len(items), MAX_ITEMS))
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            sys.exit("item %d is not an object" % i)
        it = dict(it)
        it["id"] = str(it.get("id") if it.get("id") is not None else "item-%d" % i)
        out.append(it)
    return out


def call(items, prompt, model):
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text":
            "Instruction:\n" + prompt + "\n\nItems:\n" + json.dumps(items, ensure_ascii=False)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 16384,
            "responseMimeType": "application/json",
            "responseSchema": RESP_SCHEMA,
        },
    }
    req = urllib.request.Request(
        API.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key()},
        method="POST",
    )
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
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
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text), data.get("usageMetadata", {})


def clean(items, rows):
    """Keep the model honest: every input id once, ranks 1..N, sane scores."""
    by_id = {it["id"]: it for it in items}
    seen = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        rid = str(row.get("id", ""))
        if rid not in by_id or rid in seen:
            continue
        try:
            score = int(row.get("score", 0))
        except Exception:
            score = 0
        seen[rid] = {
            "id": rid,
            "score": max(0, min(100, score)),
            "reason": " ".join(str(row.get("reason", "")).split())[:140],
        }
    for it in items:
        if it["id"] not in seen:
            seen[it["id"]] = {"id": it["id"], "score": 0, "reason": "not ranked by the model"}
    ordered = sorted(seen.values(), key=lambda r: (-r["score"], r["id"]))
    for i, row in enumerate(ordered, start=1):
        row["rank"] = i
    return ordered


def main():
    items = load_items()
    prompt = (os.environ.get("PROMPT") or "").strip() or "Rank these items, best first."
    last = None
    for model in MODELS:
        try:
            rows, usage = call(items, prompt, model)
            ranked = clean(items, rows)
            out = {
                "model": model,
                "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "count": len(ranked),
                "results": ranked,
            }
            with open("ranked.json", "w") as f:
                json.dump(out, f, indent=2, ensure_ascii=False)
            print("ranked %d items with %s" % (len(ranked), model))
            print("tokens: prompt=%s output=%s" % (
                usage.get("promptTokenCount", "?"), usage.get("candidatesTokenCount", "?")))
            return
        except Exception as e:
            last = e
            print("model %s failed: %s" % (model, type(e).__name__))
    sys.exit("every model failed: %s" % type(last).__name__)


if __name__ == "__main__":
    main()
