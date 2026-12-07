# Free (no Claude): tells Bing/Yandex via IndexNow about new or changed sitemap URLs.
# Google does not use IndexNow; it is harmless there.
import json, os, re, glob, urllib.request
HOST = "alshuhud.org"
key = next(os.path.basename(f)[:-4] for f in glob.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}\.txt", os.path.basename(f)))
sm = open("sitemap.xml", encoding="utf8").read()
now = dict(re.findall(r"<loc>([^<]+)</loc>(?:<lastmod>([^<]*)</lastmod>)?", sm))
path = "data/indexnow-sent.json"
try: sent = json.load(open(path, encoding="utf8"))
except Exception: sent = {}
todo = [u for u, m in now.items() if sent.get(u) != m]
print(len(todo), "URL(s) to submit")
for i in range(0, len(todo), 1000):
    body = json.dumps({"host": HOST, "key": key, "keyLocation": f"https://{HOST}/{key}.txt", "urlList": todo[i:i+1000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: print("IndexNow:", r.status)
    except urllib.error.HTTPError as e:
        print("IndexNow error:", e.code, e.read()[:200]); raise SystemExit(0)
    except Exception as e:
        print("IndexNow failed:", e); raise SystemExit(0)
for u in todo: sent[u] = now[u]
json.dump(sent, open(path, "w", encoding="utf8"), ensure_ascii=False, indent=0, sort_keys=True)
