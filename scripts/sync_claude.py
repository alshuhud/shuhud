#!/usr/bin/env python3
"""Copy the Claude version's collections into data/*.json (used by the "sync" scheduled task).

Input: the JSON-lines files that the artifact tool db_list writes with as_file=true
(one {"id","data",...} object per line). Usage:
  python3 scripts/sync_claude.py dispatches=/path/a.txt media=/path/b.txt partners=... monitor=... reserves=... extinct=...
Any collection left out is not touched. Never touches *-gh.json files.
Prints what changed, then the /_blob/ images that still have no file in media/ (MISSING lines).
"""
import json, os, sys

OUT = {"dispatches": "data/pieces.json", "media": "data/media.json", "partners": "data/partners.json",
       "monitor": "data/monitor.json", "reserves": "data/reserves-db.json", "extinct": "data/extinct-db.json"}
SORT = {"dispatches": ("createdAt", True), "media": ("createdAt", True), "partners": ("createdAt", False),
        "monitor": ("at", True), "reserves": (None, False), "extinct": (None, False)}

def load(path):
    docs = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        o = json.loads(line)
        d = {k: o["data"][k] for k in sorted(o["data"]) if k != "id"}
        d["id"] = o["id"]
        docs.append(d)
    return docs

def main(args):
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    for a in args:
        name, _, path = a.partition("=")
        if name not in OUT:
            sys.exit("unknown collection: " + name)
        docs = load(path)
        old = json.load(open(OUT[name], encoding="utf-8")) if os.path.exists(OUT[name]) else []
        pos = {d.get("id"): i for i, d in enumerate(old)}
        docs.sort(key=lambda d: pos.get(d["id"], -1))  # ties keep the site's current order
        key, desc = SORT[name]
        if key:
            docs.sort(key=lambda d: str(d.get(key) or d.get("date") or ""), reverse=desc)
        else:
            docs.sort(key=lambda d: d["id"])
        if name == "dispatches" and len(docs) < 10:
            sys.exit("refusing: only %d pieces read, the export looks incomplete" % len(docs))
        if name == "dispatches" and os.path.exists("data/pieces-lite.json"):
            # a piece readers already see is never hidden again by a publish time (30 Dec 2026: two published pieces
            # were given times by mistake and vanished from the site until then)
            live = set()
            for f in ("data/pieces-lite.json", "data/published.json"):
                try:
                    live |= {x.get("id") if isinstance(x, dict) else x for x in json.load(open(f, encoding="utf-8"))}
                except Exception:
                    pass
            import datetime
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            for d in docs:
                pa = d.get("publishAt")
                if pa and d["id"] in live and str(pa).replace("Z", "+00:00") > now:
                    d.pop("publishAt")
                    print("KEPT PUBLIC %s (already on the site; its publish time was ignored)" % d["id"])
        oi = {d.get("id") for d in old}
        ni = {d["id"] for d in docs}
        txt = json.dumps(docs, ensure_ascii=False, separators=(",", ":"))
        if old == docs:
            print("%s: unchanged (%d)" % (name, len(docs)))
            continue
        open(OUT[name], "w", encoding="utf-8").write(txt)
        changed = sum(1 for d in docs for o in old if o.get("id") == d["id"] and o != d)
        print("%s: %d docs, +%d new, -%d removed, %d edited" % (name, len(docs), len(ni - oi), len(oi - ni), changed))
    # /_blob/ images the site still lacks
    need = {}
    for p in json.load(open(OUT["dispatches"], encoding="utf-8")):
        for u in (p.get("imageUrl") or "", p.get("narrImg") or ""):
            if u.startswith("/_blob/"):
                need[u[7:].split("?")[0]] = ".jpg"
    if os.path.exists(OUT["media"]):
        for m in json.load(open(OUT["media"], encoding="utf-8")):
            for f in m.get("files") or []:
                u = f.get("url") or ""
                if u.startswith("/_blob/"):
                    need[u[7:].split("?")[0]] = f.get("ext") or ".jpg"
    for bid, ext in sorted(need.items()):
        if not os.path.exists("media/" + bid + ext):
            print("MISSING media/%s%s" % (bid, ext))

if __name__ == "__main__":
    main(sys.argv[1:])
