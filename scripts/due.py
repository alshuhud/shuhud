#!/usr/bin/env python3
"""Scheduled publishing (30 Dec 2026): exit 0 when a piece's publishAt has passed but the site has not built it yet
(it is missing from data/pieces-lite.json, which scripts/pages.py writes), so feed.yml starts the "Piece pages" job.
Free, no Claude. Exit 1 when nothing is due."""
import json, datetime, sys

def load(f):
    try:
        d = json.load(open(f, encoding="utf8"))
        return d if isinstance(d, list) else []
    except Exception:
        return []

def ts(v):
    try:
        t = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None

pieces = {}
for f in ("data/pieces.json", "data/pieces-gh.json"):
    for p in load(f):
        if isinstance(p, dict) and p.get("id"):
            pieces[p["id"]] = {**pieces.get(p["id"], {}), **p}
lite = {p.get("id") for p in load("data/pieces-lite.json") if isinstance(p, dict)}
now = datetime.datetime.now(datetime.timezone.utc)
due = [k for k, p in pieces.items() if p.get("headline") and not p.get("_del") and k not in lite
       and p.get("publishAt") and ts(p["publishAt"]) and ts(p["publishAt"]) <= now]
if due:
    print("due:", ", ".join(due))
    sys.exit(0)
sys.exit(1)
