"""Own copies of the Wikimedia photos the studio draws (8 Dec 2026).
the editor's exports came out with no photo when Wikimedia refused his browser (it limits how often one visitor may ask).
This free GitHub job keeps a copy of every Wikimedia photo named in the pieces, the species cards and the narrator
photo list at img/m/<file name>.jpg (at most 1280 px wide), so the studio on alshuhud.org draws from the site itself.
Only new photos are fetched; nothing here uses Claude."""
import json, os, re, sys, time, io, urllib.request, urllib.parse
from PIL import Image
DST = "img/m"; os.makedirs(DST, exist_ok=True)
UA = "ShuhudImageMirror/1.0 (https://alshuhud.org; contact@alshuhud.org)"
def load(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return []
urls = set()
def walk(o):
    if isinstance(o, str):
        if o.startswith("https://upload.wikimedia.org/"): urls.add(o)
    elif isinstance(o, dict): [walk(v) for v in o.values()]
    elif isinstance(o, list): [walk(v) for v in o]
for f in ["data/pieces.json", "data/pieces-gh.json", "data/species.json", "data/wiki-img.json"]: walk(load(f))
RX = re.compile(r"^https://upload\.wikimedia\.org/wikipedia/([^/]+)/(?:thumb/)?([0-9a-f])/([0-9a-f]{2})/([^/?#]+)")
def key(name, ab):  # the same rule as mirKey() in the page
    k = re.sub(r"[^A-Za-z0-9._-]", "_", urllib.parse.unquote(name))[:150] + ".jpg"
    # GitHub Pages does not serve names that start with "_" (Arabic, Russian, Chinese names): put "w" and the two letters
    # of their Wikimedia folder in front (2 Jan 2027)
    return "w" + ab + k if k[0] == "_" else k
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60)
    return r.read()
done = refused = 0
PATIENCE = int(os.environ.get("MIRROR_PATIENCE", "8"))  # refusals to wait out (a minute each) before leaving the rest to the next run
for u in sorted(urls):
    if refused > PATIENCE: print("Wikimedia keeps refusing; the rest waits for the next run"); break
    m = RX.match(u)
    if not m: continue
    proj, a, ab, name = m.groups()
    tif = name.lower().endswith((".tif", ".tiff")) and "/thumb/" in u  # no browser shows a TIFF: its thumbnail is the photo
    if name.lower().endswith((".svg", ".pdf", ".webm", ".ogv", ".gif")): continue
    out = os.path.join(DST, key(name, ab))
    old = os.path.join(DST, re.sub(r"^w..(?=_)", "", key(name, ab)))
    if old != out and os.path.exists(old) and not os.path.exists(out): os.rename(old, out)  # a copy kept under the old "_" name
    if os.path.exists(out): continue
    base = f"https://upload.wikimedia.org/wikipedia/{proj}/thumb/{a}/{ab}/{name}/"
    data = None
    # the original first (made smaller here): Wikimedia limits how many new 1280 px thumbnails one asker may have made
    for cand in [u] if tif else [f"https://upload.wikimedia.org/wikipedia/{proj}/{a}/{ab}/{name}", base + "960px-" + name]:
        try: data = get(cand); break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                refused += 1
                if refused > PATIENCE: break
                time.sleep(60)
        except Exception: pass
        time.sleep(1)
    if not data: print("skip", name); continue
    try:
        im = Image.open(io.BytesIO(data)); im = im.convert("RGB")
        if im.width > 1280: im = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
        im.save(out, "JPEG", quality=82, optimize=True, progressive=True); done += 1
    except Exception as e: print("bad", name, e)
    time.sleep(1.5)
print("new copies:", done, "of", len(urls))

# small copies for the narrator circles and cards (2 Jan 2027): img/m/s/<same name>, 480 px wide; the public page uses them
# in place of Wikimedia itself (no third-party cookie, no 429 in the browser); pages.py lists them in the page
os.makedirs(DST + "/s", exist_ok=True)
small = 0
for f in sorted(os.listdir(DST)):
    src, out = os.path.join(DST, f), os.path.join(DST, "s", f)
    if not f.endswith(".jpg") or os.path.exists(out): continue
    try:
        im = Image.open(src).convert("RGB")
        if im.width > 480: im = im.resize((480, round(im.height * 480 / im.width)), Image.LANCZOS)
        im.save(out, "JPEG", quality=80, optimize=True, progressive=True); small += 1
    except Exception as e: print("small copy failed", f, e)
print("new small copies:", small)

# phone and screen sizes of the same photos (2 Jan 2027): img/m/w/640/ and img/m/w/1080/<same name>.webp; the page lets each
# device take the one that fits it (tSet in the page)
sized = 0
for W in (640, 1080):
    os.makedirs(f"{DST}/w/{W}", exist_ok=True)
    for f in sorted(os.listdir(DST)):
        out = f"{DST}/w/{W}/{f[:-4]}.webp"
        if not f.endswith(".jpg") or f[0] == "_" or os.path.exists(out): continue
        try:
            im = Image.open(os.path.join(DST, f)).convert("RGB")
            if im.width > W: im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
            im.save(out, "WEBP", quality=78, method=5); sized += 1
        except Exception as e: print("sized copy failed", f, e)
for f in os.listdir(DST + "/s"):
    if f[0] == "_": os.remove(f"{DST}/s/{f}")  # never served; its copy has a new name now
print("new sized copies:", sized)
