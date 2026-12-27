# Builds one public page per piece (p/<id>.html), the archive (p/index.html) and sitemap.xml,
# from data/pieces.json + data/pieces-gh.json, so Google can index each piece on its own.
# Run from the repo root: python3 scripts/pages.py   (the GitHub workflow pages.yml runs it on every data change)
import json, os, re, html, glob, datetime

# Cloudflare Web Analytics (free, no cookies)
CFWA="""<!-- Cloudflare Web Analytics (the editor's own devices skip it after visiting ?me=1 once; ?me=0 undoes it) --><script>(function(){try{var q=location.search;if(/[?&]me=1(&|$)/.test(q))localStorage.setItem("shuhud-me","1");if(/[?&]me=0(&|$)/.test(q))localStorage.removeItem("shuhud-me");if(localStorage.getItem("shuhud-me"))return}catch(e){}var s=document.createElement("script");s.defer=true;s.src="https://static.cloudflareinsights.com/beacon.min.js";s.setAttribute("data-cf-beacon",'{"token": "729a651c282448f48d9b144cfcefabd8"}');document.head.appendChild(s)})();</script><!-- End Cloudflare Web Analytics -->\n"""
BASE = "https://alshuhud.org/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

def load(f):
    try:
        with open(f, encoding="utf8") as fh:
            d = json.load(fh)
        return d if isinstance(d, list) else []
    except Exception:
        return []

pieces = {}
for f in ("data/pieces.json", "data/pieces-gh.json"):
    for p in load(f):
        if isinstance(p, dict) and p.get("id"):
            pieces[p["id"]] = {**pieces.get(p["id"], {}), **p}
# archived pieces (_del) are not listed, but their page files are kept as they are (27 Dec 2026)
ARCHIVED = {k for k, v in pieces.items() if v.get("_del")}
pieces = {k: v for k, v in pieces.items() if v.get("headline") and not v.get("_del")}
species = {}
for s in load("data/species.json"):
    for k in (s.get("id"), s.get("key")):
        if k:
            species[k] = s

ICONS = json.load(open("scripts/social_icons.json", encoding="utf8"))
ORDER = ["x","facebook","instagram","youtube","tiktok","pinterest","telegram","whatsapp","linkedin","threads","bluesky","substack","email","web"]
socials = [x for f in ("data/partners.json", "data/partners-gh.json") for x in load(f) if isinstance(x, dict) and x.get("type") == "social" and x.get("url") and not x.get("_del")]
socials.sort(key=lambda x: (ORDER.index(x.get("platform")) if x.get("platform") in ORDER else 99, str(x.get("createdAt") or "")))
SAME_AS = [href0 for href0 in dict.fromkeys(str(x["url"]).strip() for x in socials if x.get("platform") not in ("email", "web", "whatsapp")) if href0.startswith("http")]
ORG = {"@type": "NewsMediaOrganization", "name": "شهود", "alternateName": "Shuhud", "url": "https://alshuhud.org/", "logo": {"@type": "ImageObject", "url": "https://alshuhud.org/icon-512.png"}, "email": "contact@alshuhud.org", "sameAs": SAME_AS}
def href(x):
    u = str(x["url"]).strip()
    if x.get("platform") == "email" and not u.lower().startswith("mailto:"): return "mailto:" + u
    return u if re.match(r"^(https?:|mailto:)", u, re.I) else "https://" + u

e = lambda s: html.escape(str(s or "").replace("\u064B\u0627", "\u0627\u064B"), quote=True)  # tanween on the alif («صباحاً»), the editor 19 Nov 2026
SAFE = re.compile(r"^[A-Za-z0-9_-]{1,120}$")

def date_of(p):
    for k in ("createdAt", "eventDate"):  # the date shown is the day the piece was published
        v = str(p.get(k) or "")
        if re.match(r"\d{4}-\d{2}-\d{2}", v):
            return v[:10]
    return ""

def image_of(p):
    u = str(p.get("imageUrl") or "")
    if u.startswith("http"):
        return u, p.get("imageCredit") or ""
    if u.startswith("/_blob/"):
        u = "media/" + re.sub(r"[^\w-]", "", u[7:]) + ".jpg"
    if u.startswith("media/") and os.path.exists(u):
        return BASE + u, p.get("imageCredit") or ""
    s = species.get(p.get("animal"))
    if s and str(s.get("extImg") or "").startswith("http"):
        return s["extImg"], s.get("credit") or ""
    # species written for one story (animal "custom") have no card: borrow the photo of its Wikipedia article
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    name = str(en.get("animalName") or "").strip()
    if name:
        img = wiki_image(name)
        if img:
            return img, "Wikipedia"
    return "", ""

def narr_of(p):
    """the narrator's own photo, shown in a small circle when the piece has a photo of the event"""
    if not str(p.get("imageUrl") or ""): return ""
    if str(p.get("narrImg") or "").startswith("http"): return p["narrImg"]  # set on the piece itself (8 Dec 2026)
    s = species.get(p.get("animal"))
    if s and str(s.get("extImg") or "").startswith("http"): return s["extImg"]
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    name = str(en.get("animalName") or "").strip()
    return wiki_image(name) if name else ""

WIKI_PATH = "data/wiki-img.json"
try:
    WIKI = json.load(open(WIKI_PATH, encoding="utf8"))
except Exception:
    WIKI = {}
def wiki_image(name):
    if name in WIKI and "/640px-" not in WIKI[name]:
        return WIKI[name].split("?")[0].replace("://thumb.wikimedia.org/", "://upload.wikimedia.org/")
    import urllib.request, urllib.parse
    url = ""
    try:
        req = urllib.request.Request("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(name.replace(" ", "_")),
                                     headers={"user-agent": "ShuhudPages/1.0 (https://alshuhud.org)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            j = json.load(r)
        t = (j.get("thumbnail") or {}).get("source") or ""
        o = j.get("originalimage") or {}
        if t and j.get("type") != "disambiguation":
            url = re.sub(r"/\d+px-", "/960px-", t) if (o.get("width") or 0) > 960 and "/thumb/" in t else (o.get("source") or t)
            url = url.split("?")[0].replace("://thumb.wikimedia.org/", "://upload.wikimedia.org/")
    except Exception:
        return ""  # not cached: try again next build
    WIKI[name] = url
    return url

AR_MONTHS = ["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"]
EN_MONTHS = ["January","February","March","April","May","June","July","August","September","October","November","December"]
def nice(d, ar=True):
    try:
        y, m, dd = d.split("-")
        return f"{int(dd)} {(AR_MONTHS if ar else EN_MONTHS)[int(m)-1]} {y}"
    except Exception:
        return d

def short(s, n=158):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

CSS = """:root{--bg:#0b1712;--card:#12241c;--ink:#e8efe9;--mute:#9fb3a7;--acc:#7fd1a0;--line:#21392d}
@media (prefers-color-scheme:light){:root{--bg:#f4f1ea;--card:#fff;--ink:#17231c;--mute:#5d6d63;--acc:#1f7a4b;--line:#e1ddd2}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.85 "Noto Naskh Arabic","Segoe UI",Tahoma,system-ui,sans-serif}
a{color:var(--acc)}.wrap{max-width:760px;margin:0 auto;padding:0 16px}
header.top{border-bottom:1px solid var(--line);padding:14px 0}header.top .wrap{display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:var(--ink);font-weight:700;font-size:20px}.brand img{width:34px;height:34px;border-radius:8px}
.top nav a{font-size:15px;text-decoration:none;margin-inline-start:14px}
article{padding:26px 0 10px}.kick{color:var(--acc);font-size:14px;font-weight:600}.meta{color:var(--mute);font-size:14px;margin:6px 0 18px}
@font-face{font-family:"Shuhud Camel";font-weight:800;font-display:swap;src:url("/fonts/camel-extrabold.woff2?v=2") format("woff2")}@font-face{font-family:"Shuhud Camel";font-weight:700;font-display:swap;src:url("/fonts/camel-bold.woff2?v=2") format("woff2")}@font-face{font-family:"Shuhud Camel";font-weight:500;font-display:swap;src:url("/fonts/camel-medium.woff2?v=2") format("woff2")}html[lang=ar] .voice,html[lang=ar] .angle{font-family:"Shuhud Camel",Tahoma,sans-serif;font-weight:500}html[lang=ar] .voice{font-size:20px;line-height:2}html[lang=ar] .angle{font-size:20px}html[lang=ar] .en .voice,html[lang=ar] .en .angle{font-family:Georgia,serif;font-size:inherit}
h1{font-family:"Shuhud Camel",Tahoma,sans-serif;font-weight:800;font-size:33px;line-height:1.4;margin:6px 0}h2{font-family:"Shuhud Camel",Tahoma,sans-serif;font-weight:700;font-size:23px;margin:28px 0 8px}html[lang=en] h1,html[lang=en] h2,.en h1,.en h2{font-family:Georgia,serif}
figure{margin:0 0 18px;position:relative}figure .narr{position:absolute;right:12px;bottom:34px;width:20%;max-width:104px;min-width:52px;aspect-ratio:1;border-radius:50%;object-fit:cover;border:3px solid #f4efe2;box-shadow:0 4px 16px rgba(0,0,0,.55)}figure img{display:block;max-width:100%;max-height:520px;margin:0 auto;border-radius:12px}figcaption{color:var(--mute);font-size:12px;text-align:center;margin-top:4px}
.voice{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px}.voice p{margin:0 0 1em}.voice p:last-child{margin:0}.voice h3{font-size:18px;color:var(--acc);margin:1.1em 0 .4em}.voice figure{margin:.6em 0 1em}
.angle{font-size:19px;color:var(--mute)}.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
.fig{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px}.fig b{display:block;font-size:22px;color:var(--acc)}.fig small{color:var(--mute)}
ul{padding-inline-start:22px}.q{border-inline-start:4px solid var(--acc);padding:4px 14px;font-style:italic}
html[lang=en] body{font-family:Georgia,"Segoe UI",system-ui,serif}.en{direction:ltr;text-align:left;font-family:Georgia,"Segoe UI",system-ui,serif;border-top:1px solid var(--line);margin-top:34px}
.cta{display:inline-block;background:var(--acc);color:var(--bg);text-decoration:none;padding:10px 18px;border-radius:999px;font-weight:700;margin:20px 0}
footer{border-top:1px solid var(--line);color:var(--mute);font-size:14px;padding:18px 0 40px;margin-top:30px}
.list{list-style:none;padding:0}.list li{border-bottom:1px solid var(--line);padding:14px 0}.list a{text-decoration:none;color:var(--ink);font-weight:700;font-size:19px}.list small{display:block;color:var(--mute)}
.tags{display:flex;flex-wrap:wrap;gap:8px;margin:26px 0 4px}.tags a{font-size:14px;text-decoration:none;border:1px solid var(--line);background:var(--card);border-radius:999px;padding:4px 12px;color:var(--ink)}.tags a:hover{border-color:var(--acc);color:var(--acc)}.tags b{width:100%;font-size:14px;color:var(--mute);font-weight:600}
@media (max-width:420px){header.top .wrap{flex-wrap:wrap;row-gap:4px}.top nav a{margin-inline-start:10px;font-size:14px}}.aka{color:var(--mute);font-size:15px;margin:6px 0 14px}.faq h3{font-size:18px;color:var(--acc);margin:18px 0 4px}.faq p{margin:0}
.sc{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 12px}.sc a{width:40px;height:40px;border-radius:50%;display:grid;place-items:center;background:var(--card);border:1px solid var(--line);color:var(--ink)}.sc svg{width:19px;height:19px;fill:currentColor}"""

def head(title, desc, url, img, extra="", lang="ar", alt=None):
    img = img or BASE + "og.jpg"
    en = lang == "en"
    hl = "".join(f'<link rel="alternate" hreflang="{k}" href="{e(v)}">' for k, v in (alt or {}).items())
    return f"""<!doctype html><html lang="{lang}" dir="{'ltr' if en else 'rtl'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}"><meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#0b1712"><link rel="icon" href="{BASE}favicon.ico" sizes="48x48"><link rel="icon" type="image/png" sizes="96x96" href="{BASE}icon-96.png"><link rel="icon" type="image/png" sizes="192x192" href="{BASE}icon-192.png"><link rel="apple-touch-icon" href="{BASE}icon-180.png">
<meta property="og:site_name" content="{'Shuhud · شهود' if en else 'شهود · Shuhud'}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:image" content="{e(img)}">{'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">' if '/og/' in img else ''}<meta property="og:locale" content="{'en_GB' if en else 'ar_AR'}"><meta property="og:locale:alternate" content="{'ar_AR' if en else 'en_GB'}">{hl}
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{e(img)}">
{extra}{CFWA}<style>{CSS}</style></head><body>
<header class="top"><div class="wrap">{(f'<a class="brand" href="{BASE}?lang=en"><img src="{BASE}icon-192.png" alt="">Shuhud</a><nav><a href="{BASE}en/p/">All pieces</a><a href="{BASE}en/tag/">Topics</a><a href="{BASE}en/r/">Reserves</a><a href="{BASE}?lang=en#about">About</a></nav>') if en else (f'<a class="brand" href="{BASE}"><img src="{BASE}icon-192.png" alt="">شهود</a><nav><a href="{BASE}p/">كل القطع</a><a href="{BASE}tag/">المواضيع</a><a href="{BASE}r/">المحميات</a><a href="{BASE}#about">من نحن</a></nav>')}</div></header>
"""

SC = ('<div class="sc">' + "".join(f'<a href="{e(href(x))}" target="_blank" rel="noopener me" title="{e(x.get("name") or x.get("platform"))}" aria-label="{e(x.get("name") or x.get("platform"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS.get(x.get("platform"), ICONS["web"])}"/></svg></a>' for x in socials) + "</div>") if socials else ""
FOOT_EN = f"""<footer><div class="wrap">{SC}<a href="https://alshuhud.substack.com/" target="_blank" rel="noopener" style="display:block;margin:0 auto 14px;padding:10px 14px;max-width:560px;border:1px solid #c9921f;border-radius:12px;text-decoration:none;color:inherit;text-align:center">📬 The Shuhud weekly: one story in your inbox every week, free · <b>Subscribe</b></a>Shuhud · شهود: Human crises, as the other species live them. <a href="{BASE}?lang=en">alshuhud.org</a> · <a href="{BASE}en/privacy/">Privacy</a></div></footer>
</body></html>
"""
FOOT = f"""<footer><div class="wrap">{SC}<a href="https://alshuhud.substack.com/" target="_blank" rel="noopener" style="display:block;margin:0 auto 14px;padding:10px 14px;max-width:560px;border:1px solid #c9921f;border-radius:12px;text-decoration:none;color:inherit;text-align:center">📬 نشرة شهود الأسبوعية بالإنجليزية: قصة واحدة كل أسبوع في بريدك، مجاناً · <b>اشترك</b></a>شهود · Shuhud — أزمات البشر كما تعيشها الكائنات الأخرى. <a href="{BASE}">alshuhud.org</a> · <a href="{BASE}privacy/">الخصوصية</a></div></footer>
</body></html>
"""

# light markup in the testimony (same rules as richText() in the page): **bold**, [text](https://…), "## " subheading, "> " quote, ![caption](url)
MD_IMG = re.compile(r"^!\[([^\]\n]*)\]\(((?:https?://|/_blob/|media/)[^\s)]+)\)$")
def md_inline(t):
    t = re.sub(r"\*\*([^*\n]+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener nofollow">\1</a>', t)
def md_img_src(u):
    if u.startswith("/_blob/"): return BASE + "media/" + re.sub(r"[^\w-]", "", u[7:]) + ".jpg"
    if u.startswith("media/"): return BASE + u
    return u
def rich(src):
    out = []
    for par in re.split(r"\n\s*\n", str(src or "")):
        par = par.strip()
        if not par: continue
        m = MD_IMG.match(par)
        if m:
            out.append(f'<figure><img src="{e(md_img_src(m.group(2)))}" alt="{e(m.group(1))}" loading="lazy">' + (f"<figcaption>{e(m.group(1))}</figcaption>" if m.group(1) else "") + "</figure>")
            continue
        if re.match(r"^##\s+", par):
            out.append(f'<h3>{md_inline(e(re.sub(r"^##\s+", "", par)))}</h3>'); continue
        lines = par.split("\n")
        if all(re.match(r"^>\s?", l) for l in lines):
            out.append('<blockquote class="q">' + "<br>".join(md_inline(e(re.sub(r"^>\s?", "", l))) for l in lines) + "</blockquote>"); continue
        out.append("<p>" + "<br>".join(md_inline(e(l)) for l in lines) + "</p>")
    return "".join(out)
def plain(src):
    t = "\n\n".join(x for x in re.split(r"\n\s*\n", str(src or "")) if not MD_IMG.match(x.strip()))
    t = re.sub(r"(?m)^(##\s+|>\s?)", "", t)
    t = re.sub(r"\*\*([^*\n]+?)\*\*", r"\1", t)
    return re.sub(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)", r"\1", t)

def block(p, ar=True):
    t = (lambda a, b: a if ar else b)
    out = []
    if p.get("angle"): out.append(f'<p class="angle">{e(p["angle"])}</p>')
    if p.get("dispatch"):
        out.append(f'<h2>{t("شهادة " + e(p.get("animalName")), "Testimony of the " + e(p.get("animalName")))}</h2><div class="voice">{rich(p["dispatch"])}</div>')
    if p.get("fact"): out.append(f'<h2>{t("ما حدث","What happened")}</h2><p>{e(p["fact"])}</p>')
    figs = [f for f in (p.get("figures") or []) if isinstance(f, dict) and f.get("value")]
    if figs:
        out.append(f'<h2>{t("بالأرقام","In numbers")}</h2><div class="figs">' + "".join(
            f'<div class="fig"><b>{e(f.get("value"))}</b>{e(f.get("label"))}<br><small>{e(f.get("source"))}</small></div>' for f in figs) + "</div>")
    imps = [i for i in (p.get("impacts") or []) if isinstance(i, str) and i.strip()]
    if imps: out.append(f'<h2>{t("سلسلة الأثر","Chain of impact")}</h2><ul>' + "".join(f"<li>{e(i)}</li>" for i in imps) + "</ul>")
    if p.get("question"): out.append(f'<h2>{t("سؤال مفتوح","Open question")}</h2><p class="q">{e(p["question"])}</p>')
    srcs = [s for s in (p.get("sources") or []) if isinstance(s, dict) and s.get("name")]
    if srcs:
        out.append(f'<h2>{t("المصادر","Sources")}</h2><ul>' + "".join(
            (f'<li><a href="{e(s["url"])}" rel="nofollow noopener" target="_blank">{e(s["name"])}</a></li>' if str(s.get("url") or "").startswith("http") else f'<li>{e(s["name"])}</li>') for s in srcs) + "</ul>")
    return "\n".join(out)

# share images: Facebook, WhatsApp and X read og:image. A ready 1200x630 picture served from alshuhud.org itself
# always shows large (remote Wikipedia photos are often refused or shown small). The narrator sits in a circle when
# the piece has its own event photo. Made once per piece and kept in og/<short>.jpg.
OG_PATH = "data/og-img.json"
try:
    OG = json.load(open(OG_PATH, encoding="utf8"))
except Exception:
    OG = {}
def _fetch(src):
    import urllib.request, time
    if src.startswith(BASE) and os.path.exists(src[len(BASE):]):
        return open(src[len(BASE):], "rb").read()
    if src.startswith("media/") and os.path.exists(src):
        return open(src, "rb").read()
    for k in range(3):
        try:
            req = urllib.request.Request(src, headers={"user-agent": "ShuhudPages/1.0 (https://alshuhud.org)"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read()
        except Exception:
            time.sleep(3 * (k + 1))
    return None
def og_image(sid, src, narr=""):
    key = src + "|" + (narr or "") + ("|fit2" if narr else "")
    path = f"og/{sid}.jpg"
    if not src:
        return ""
    if OG.get(sid) == key and os.path.exists(path):
        return BASE + path
    try:
        from io import BytesIO
        from PIL import Image, ImageOps, ImageDraw
        raw = _fetch(src)
        if not raw:
            return src
        im = ImageOps.fit(Image.open(BytesIO(raw)).convert("RGB"), (1200, 630), Image.LANCZOS, centering=(0.5, 0.42))
        if narr:
            nb = _fetch(narr)
            if nb:
                d = 190
                ni = Image.open(BytesIO(nb)).convert("RGB")
                ar = ni.width / max(1, ni.height)
                # a long or tall creature (a fish, a snake) is shown whole on a parchment ground, not cropped
                if ar > 1.55 or ar < 0.66:
                    inner = int(d * 0.94)
                    c = Image.new("RGB", (d, d), (244, 239, 226))
                    ni.thumbnail((inner, inner), Image.LANCZOS)
                    c.paste(ni, ((d - ni.width) // 2, (d - ni.height) // 2))
                else:
                    c = ImageOps.fit(ni, (d, d), Image.LANCZOS, centering=(0.5, 0.4))
                m = Image.new("L", (d, d), 0); ImageDraw.Draw(m).ellipse((0, 0, d - 1, d - 1), fill=255)
                x, y = 1200 - d - 40, 630 - d - 40
                ImageDraw.Draw(im).ellipse((x - 7, y - 7, x + d + 6, y + d + 6), fill=(244, 239, 226))
                im.paste(c, (x, y), m)
        os.makedirs("og", exist_ok=True)
        im.save(path, "JPEG", quality=84, optimize=True, progressive=True)
        OG[sid] = key
        return BASE + path
    except Exception:
        return src

SHORT_PATH = "data/short-ids.json"
SHORT = json.load(open(SHORT_PATH, encoding="utf8")) if os.path.exists(SHORT_PATH) else {}
if not isinstance(SHORT, dict): SHORT = {}
def short_id(pid):
    if pid in SHORT: return SHORT[pid]
    taken = set(SHORT.values()) | {"index"} | set(pieces)
    m = re.match(r"^env-\d{8}-(?:custom-)?(.+)$", pid)
    toks = m.group(1).split("-") if m else [pid[:8]]
    cand = [ "-".join(toks[:n]) for n in range(2 if len(toks) > 1 else 1, len(toks) + 1)]
    cand += [cand[-1] + "-" + str(k) for k in range(2, 99)]
    for c in cand:
        if c not in taken and SAFE.match(c):
            SHORT[pid] = c
            return c
    SHORT[pid] = pid
    return pid

# a person who opens a piece page is taken to the same piece inside the site itself (same look, photos, sound);
# search engines and link previews read this page as it is
def go_script(pid, lang="ar"):
    return ('<script>if(!/bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegram|twitter|discord|linkedin|skype|preview|lighthouse|headless/i.test(navigator.userAgent)){'
            'document.documentElement.style.background="#0b1712";document.write("<style>body{visibility:hidden}</style>");'
            f'location.replace("/?p={pid}{"&lang=en" if lang == "en" else ""}"+location.hash)}}</script>\n')

# topic tags (scripts/tags.py): only tags that MIN pieces share get a page and a link
from tags import tags_of, KIND_AR, KIND_EN, MIN as TAG_MIN
TAGS = {}
P_TAGS = {}
for p in pieces.values():
    if not SAFE.match(p["id"]): continue
    P_TAGS[p["id"]] = []
    for kind, slug, ar, en_n in tags_of(p):
        t = TAGS.setdefault(slug, {"kind": kind, "ar": ar, "en": en_n, "ids": []})
        if p["id"] not in t["ids"]:
            t["ids"].append(p["id"]); P_TAGS[p["id"]].append(slug)
LIVE = {k for k, v in TAGS.items() if len(v["ids"]) >= TAG_MIN}
def tag_links(pid, ar=True):
    ts = [k for k in P_TAGS.get(pid, []) if k in LIVE]
    if not ts: return ""
    pre = BASE + ("tag/" if ar else "en/tag/")
    return f'<nav class="tags"><b>{"اقرأ أيضاً عن" if ar else "More on"}</b>' + "".join(f'<a href="{pre}{k}">{e(TAGS[k]["ar" if ar else "en"])}</a>' for k in ts) + "</nav>"

os.makedirs("p", exist_ok=True)
built = set()
en_files = set()
files = set()
items = sorted(pieces.values(), key=lambda p: (date_of(p), str(p.get("createdAt") or "")), reverse=True)
for p in items:
    pid = p["id"]
    if not SAFE.match(pid):
        continue
    sid = short_id(pid)
    url = f"{BASE}p/{sid}"
    d = date_of(p)
    img, credit = image_of(p)
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    title = f'{p["headline"]} | شهود'
    desc = short(p.get("angle") or p.get("fact") or plain(p.get("dispatch")))
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": short(p["headline"], 110),
          "description": desc, "inLanguage": ["ar", "en"] if en else "ar", "mainEntityOfPage": url,
          "author": {"@type": "Organization", "name": "Shuhud", "alternateName": "شهود", "url": BASE},
          "publisher": ORG}
    if d: ld["datePublished"] = str(p.get("createdAt") or d)[:25]
    if img: ld["image"] = [img]
    if en.get("headline"): ld["alternativeHeadline"] = short(en["headline"], 110)
    url_en = f"{BASE}en/p/{sid}"
    alt = {"ar": url, "en": url_en, "x-default": url} if en.get("headline") else None
    extra = go_script(pid) + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    kick = " · ".join(x for x in (e(p.get("category")), e(p.get("place"))) if x)
    share = og_image(sid, img, narr_of(p) if str(p.get("imageUrl") or "") else "")
    body = [head(title, desc, url, share or img, extra, "ar", alt), '<main class="wrap"><article>']
    body.append(f'<div class="kick">{p.get("animalEmoji","")} {e(p.get("animalName"))}{" · " + kick if kick else ""}</div>')
    body.append(f'<h1>{e(p["headline"])}</h1><div class="meta">{nice(d) if d else ""}{" · " if d else ""}{e(p.get("crisis"))}</div>')
    if img:
        nr = narr_of(p)
        nr = f'<img class="narr" src="{e(nr)}" alt="{e(p.get("animalName"))}">' if nr and nr != img else ""
        body.append(f'<figure><img src="{e(img)}" alt="{e(p.get("crisis") or p.get("animalName"))}" loading="eager">{nr}{f"<figcaption>{e(credit)}</figcaption>" if credit else ""}</figure>')
    body.append(block(p, True))
    if en.get("headline"):
        en_full = {**en, "figures": en.get("figures") or [], "sources": en.get("sources") or p.get("sources")}
        body.append(f'<section class="en" lang="en" dir="ltr"><h1>{e(en["headline"])}</h1><div class="meta">{nice(d, False) if d else ""}{" · " if d else ""}{e(en.get("crisis"))}</div>{block(en_full, False)}</section>')
    body.append(tag_links(pid, True))
    body.append(f'<a class="cta" href="{BASE}">اقرأ المزيد في شهود ←</a></article></main>')
    body.append(FOOT)
    # the short address is the page; the old long address stays for links already shared
    for name in {sid, pid}:
        with open(f"p/{name}.html", "w", encoding="utf8") as fh:
            fh.write("\n".join(body))
        files.add(name)
    built.add(pid)
    # English page (17 Nov 2026, the editor): its own address, title, description and language, linked to the Arabic one
    if en.get("headline"):
        en_full = {**en, "figures": en.get("figures") or [], "sources": en.get("sources") or p.get("sources")}
        t_en = f'{en["headline"]} | Shuhud'
        d_en = short(en.get("angle") or en.get("fact") or plain(en.get("dispatch"))) or desc
        ld_en = {**ld, "headline": short(en["headline"], 110), "description": d_en, "inLanguage": "en", "mainEntityOfPage": url_en,
                 "publisher": {**ld["publisher"], "name": "Shuhud", "alternateName": "شهود"}}
        ld_en.pop("alternativeHeadline", None)
        x_en = go_script(pid, "en") + '<script type="application/ld+json">' + json.dumps(ld_en, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
        kick_en = " · ".join(x for x in (e(en.get("category") or ""), e(en.get("place"))) if x)
        b = [head(t_en, d_en, url_en, share or img, x_en, "en", alt), '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">']
        b.append(f'<div class="kick">{p.get("animalEmoji","")} {e(en.get("animalName") or p.get("animalName"))}{" · " + kick_en if kick_en else ""}</div>')
        b.append(f'<h1>{e(en["headline"])}</h1><div class="meta">{nice(d, False) if d else ""}{" · " if d else ""}{e(en.get("crisis"))}</div>')
        if img:
            nr = narr_of(p)
            nr = f'<img class="narr" src="{e(nr)}" alt="{e(en.get("animalName") or p.get("animalName"))}">' if nr and nr != img else ""
            b.append(f'<figure><img src="{e(img)}" alt="{e(en.get("crisis") or en.get("animalName") or "")}" loading="eager">{nr}{f"<figcaption>{e(en.get('imageCredit') or credit.replace('صورة أرشيفية', 'Archive photo'))}</figcaption>" if credit else ""}</figure>')
        b.append(block(en_full, False))
        b.append(tag_links(pid, False))
        b.append(f'<p class="meta"><a href="{url}" lang="ar">اقرأ بالعربية ←</a></p>')
        b.append(f'<a class="cta" href="{BASE}?lang=en">More on Shuhud →</a></article></main>')
        b.append(FOOT_EN)
        os.makedirs("en/p", exist_ok=True)
        with open(f"en/p/{sid}.html", "w", encoding="utf8") as fh:
            fh.write("\n".join(b))
        en_files.add(sid)

# pages of pieces that were deleted are removed (an archived piece keeps its page)
KEEP = {SHORT.get(k, k) for k in ARCHIVED} | ARCHIVED
for f in glob.glob("p/*.html"):
    n = os.path.basename(f)[:-5]
    if n != "index" and n not in files and n not in KEEP:
        os.remove(f)

for f in glob.glob("en/p/*.html"):
    n = os.path.basename(f)[:-5]
    if n != "index" and n not in en_files and n not in KEEP:
        os.remove(f)

# archive
rows = []
for p in items:
    if p["id"] not in built: continue
    d = date_of(p)
    rows.append(f'<li><a href="{SHORT[p["id"]]}">{e(p["headline"])}</a><small>{p.get("animalEmoji","")} {e(p.get("animalName"))} · {nice(d) if d else ""}</small></li>')
arch = head("كل القطع | شهود — أزمات البشر كما تعيشها الكائنات الأخرى",
            "أرشيف قطع شهود: أزمات العالم من زاويتها البيئية بلسان الكائنات التي تعيشها، بالعربية والإنجليزية.", BASE + "p/", "", "", "ar", {"ar": BASE + "p/", "en": BASE + "en/p/", "x-default": BASE + "p/"})
with open("p/index.html", "w", encoding="utf8") as fh:
    fh.write(arch + f'<main class="wrap"><article><h1>كل القطع</h1><div class="meta">{len(rows)} قطعة</div><ul class="list">' + "\n".join(rows) + "</ul></article></main>" + FOOT)

# reserves: one page per reserve (r/<name>.html) from data/reserves.json (written by build.py from the page's RESERVES list)
RS_SLUG = {"ahwar": "iraq-marshes", "wadirum": "wadi-rum", "rasmohammed": "ras-mohammed", "samhan": "jabal-samhan", "gbr": "great-barrier-reef", "jau": "jau-amazon"}
reserves = [r for r in load("data/reserves.json") if isinstance(r, dict) and re.match(r"^[a-z]{2,24}$", str(r.get("id") or "")) and isinstance(r.get("ar"), dict)]
# the editor's edits from the Claude copy (synced into data/reserves-db.json) are laid over the page's text
for d in load("data/reserves-db.json"):
    for r in reserves:
        if isinstance(d, dict) and d.get("id") == r["id"]:
            r["ar"] = {**r.get("ar", {}), **(d.get("ar") or {})}
            r["en"] = {**(r.get("en") or {}), **(d.get("en") or {})}
            if isinstance(d.get("src"), list): r["src"] = d["src"]
            if d.get("img"): r["img"], r["credit"] = d["img"], d.get("credit") or ""
# search titles, descriptions, other spellings and FAQ answers for each reserve (data/reserves-seo.json); a reserve without one keeps the old wording
RS_SEO = {x["id"]: x for x in load("data/reserves-seo.json") if isinstance(x, dict) and x.get("id")}
def rs_seo(r, lang): return (RS_SEO.get(r["id"]) or {}).get(lang) or {}
def rs_faq(r, x, lang):
    """visible FAQ block and FAQPage data, built only from the reserve's own fields"""
    ar, s = lang == "ar", rs_seo(r, lang)
    n = s.get("qn") or x.get("name") or ""
    qa = []
    if s.get("where"): qa.append((f"أين تقع {n}؟" if ar else f"Where {'are' if s.get('pl') else 'is'} {n}?", s["where"]))
    if s.get("area"): qa.append((f"كم مساحة {n}؟" if ar else f"How big {'are' if s.get('pl') else 'is'} {n}?", s["area"]))
    sp = [str(v[0]) for v in (x.get("sp") or []) if v]
    if sp: qa.append((f"ما أبرز الكائنات في {n}؟" if ar else f"What wildlife lives in {n}?", ("، ".join(sp) if ar else ", ".join(sp)) + "."))
    if x.get("th"): qa.append((f"ما الذي يهدد {n}؟" if ar else f"What threatens {n}?", str(x["th"])))
    if x.get("st"): qa.append((f"ما وضع {n}؟" if ar else f"What is the status of {n}?", str(x["st"]) + ("" if str(x["st"]).endswith(".") else ".")))
    if len(qa) < 2: return "", ""
    html = f'<h2>{"أسئلة شائعة" if ar else "Frequently asked questions"}</h2><div class="faq">' + "".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in qa) + "</div>"
    ld = {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": lang,
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}
    return html, '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
def rs_slug(r): return RS_SLUG.get(r["id"], r["id"])
def rs_norm(t): return re.sub(r"[ً-ْـ]", "", str(t or "")).lower()
def rs_pieces(r):
    keys = [rs_norm(k) for k in (r.get("match") or []) if k]
    out = []
    for p in items:
        if p["id"] not in built: continue
        en = p.get("en") if isinstance(p.get("en"), dict) else {}
        t = rs_norm(" ".join(str(x or "") for x in (p.get("place"), p.get("headline"), p.get("angle"), p.get("dispatch"), en.get("place"))))
        if any(k in t for k in keys): out.append(p)
    return out
def rs_block(x, ar, r, ps):
    t = (lambda a, b: a if ar else b)
    o = [f'<div class="angle">{rich(x.get("about"))}</div>']
    aka = rs_seo(r, "ar" if ar else "en").get("aka")
    if aka: o.append(f'<p class="aka">{e(aka)}</p>')
    figs = [f for f in (x.get("figs") or []) if isinstance(f, list) and len(f) >= 2]
    if figs:
        o.append('<div class="figs">' + "".join(f'<div class="fig"><b>{e(v)}</b><small>{e(l)}</small></div>' for v, l, *_ in figs) + "</div>")
    if x.get("more"): o.append(f'<div class="voice">{rich(x["more"])}</div>')
    sp = [s[0] for s in (x.get("sp") or []) if s]
    if sp: o.append(f'<h2>{t("أبرز الكائنات","Notable creatures")}</h2><ul>' + "".join(f"<li>{e(n)}</li>" for n in sp) + "</ul>")
    if x.get("pl"): o.append(f'<h2>{t("أبرز النباتات","Notable plants")}</h2><ul>' + "".join(f"<li>{e(n)}</li>" for n in x["pl"]) + "</ul>")
    if x.get("th"): o.append(f'<h2>{t("ما يهددها","Threats")}</h2><p>{e(x["th"])}</p>')
    if ps:
        o.append(f'<h2>{t("شهادات من هنا","Testimonies from here")}</h2><ul>' + "".join(
            f'<li><a href="{BASE}p/{SHORT[p["id"]]}">{e(p["headline"] if ar else ((p.get("en") or {}).get("headline") or p["headline"]))}</a></li>' for p in ps) + "</ul>")
    ll = r.get("ll") or []
    if len(ll) == 2:
        o.append(f'<p><a href="https://www.openstreetmap.org/?mlat={ll[0]}&amp;mlon={ll[1]}#map=8/{ll[0]}/{ll[1]}" target="_blank" rel="noopener">{t("🗺️ على الخريطة","🗺️ On the map")} ↗</a></p>')
    return "\n".join(o)
os.makedirs("r", exist_ok=True)
rs_files = set()
rs_en_files = set()
rs_rows_en = []
rs_rows = []
for r in reserves:
    ar, en = r["ar"], (r.get("en") if isinstance(r.get("en"), dict) else {})
    slug = rs_slug(r)
    url = f"{BASE}r/{slug}"
    img = str(r.get("img") or "")
    title = rs_seo(r, "ar").get("t") or f'{ar.get("name")}{" | " + en["name"] if en.get("name") else ""} — محمية في {ar.get("cty")} | شهود'
    desc = rs_seo(r, "ar").get("d") or short(plain(ar.get("about")))
    faq_ar, faq_ld = rs_faq(r, ar, "ar")
    share = og_image("r-" + slug, img) if img.startswith("http") else ""
    ps = rs_pieces(r)
    ld = {"@context": "https://schema.org", "@type": "Place", "name": ar.get("name"), "alternateName": en.get("name"),
          "description": desc, "url": url, "containedInPlace": {"@type": "Country", "name": en.get("cty") or ar.get("cty")}}
    ll = r.get("ll") or []
    if len(ll) == 2: ld["geo"] = {"@type": "GeoCoordinates", "latitude": ll[0], "longitude": ll[1]}
    if img: ld["image"] = [share or img]
    goto = ('<script>if(!/bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegram|twitter|discord|linkedin|skype|preview|lighthouse|headless/i.test(navigator.userAgent)){'
            'document.documentElement.style.background="#0b1712";document.write("<style>body{visibility:hidden}</style>");'
            f'location.replace("/?r={r["id"]}")}}</script>\n')
    extra = goto + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n" + faq_ld
    url_en = f"{BASE}en/r/{slug}"
    alt = {"ar": url, "en": url_en, "x-default": url} if en.get("name") else None
    body = [head(title, desc, url, share or img, extra, "ar", alt), '<main class="wrap"><article>']
    body.append(f'<div class="kick"><svg width="18" height="18" style="vertical-align:-3px" aria-hidden="true" viewBox="0 0 24 24"><path d="M2.6 10.2L10.6 16.6h2.8l8-6.4z" fill="#a4855a"/><path d="M12 16.4L3.6 10.4M12 16.4L6.4 10.4M12 16.4L9.2 10.4M12 16.4V10.4M12 16.4l2.8-6M12 16.4l5.6-6M12 16.4l8.4-6" stroke="#6e5333" stroke-width=".9" stroke-linecap="round"/><path d="M.7 10.6C1.4 2.6 22.6 2.6 23.3 10.6C21.6 11.4 2.4 11.4.7 10.6Z" fill="#7cbf4e"/><path d="M2.6 8.2C6 5.6 18 5.6 21.4 8.2" stroke="#a8dc6f" stroke-width=".7" fill="none" stroke-linecap="round" opacity=".8"/><path d="M10.7 16.2h2.6l.4 6.4h-3.4z" fill="#7a5a36"/><path d="M8.8 22.8h6.4" stroke="#7a5a36" stroke-width="1.2" stroke-linecap="round"/></svg> {r.get("cc","")} {e(ar.get("cty"))} · المحميات</div><h1>{e(ar.get("name"))}</h1><div class="meta">{e(ar.get("st"))}</div>')
    if img:
        body.append(f'<figure><img src="{e(img)}" alt="{e(ar.get("name"))}" loading="eager">{f"<figcaption>{e(r.get("credit"))}</figcaption>" if r.get("credit") else ""}</figure>')
    body.append(rs_block(ar, True, r, ps))
    if faq_ar: body.append(faq_ar)
    if en.get("name"):
        body.append(f'<section class="en" lang="en" dir="ltr"><h1>{e(en["name"])}</h1><div class="meta">{e(en.get("cty"))} · {e(en.get("st"))}</div>{rs_block(en, False, r, ps)}</section>')
    srcs = [x for x in (r.get("src") or []) if isinstance(x, list) and len(x) >= 2 and str(x[1]).startswith("http")]
    if srcs:
        body.append('<h2>المصادر · Sources</h2><ul>' + "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a></li>' for n, u, *_ in srcs) + "</ul>")
    body.append(f'<a class="cta" href="{BASE}?r={r["id"]}">كل المحميات في شهود ←</a></article></main>')
    body.append(FOOT)
    with open(f"r/{slug}.html", "w", encoding="utf8") as fh:
        fh.write("\n".join(body))
    rs_files.add(slug)
    if en.get("name"):
        t_en = rs_seo(r, "en").get("t") or f'{en["name"]}, a nature reserve in {en.get("cty")} | Shuhud'
        d_en = rs_seo(r, "en").get("d") or short(plain(en.get("about"))) or desc
        faq_en, faq_ld_en = rs_faq(r, en, "en")
        ld_en = {**ld, "name": en["name"], "alternateName": ar.get("name"), "description": d_en, "url": url_en}
        go_en = goto.replace(f'/?r={r["id"]}', f'/?r={r["id"]}&lang=en')
        x_en = go_en + '<script type="application/ld+json">' + json.dumps(ld_en, ensure_ascii=False).replace("</", "<\\/") + "</script>\n" + faq_ld_en
        b = [head(t_en, d_en, url_en, share or img, x_en, "en", alt), '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">']
        b.append(f'<div class="kick"><svg width="18" height="18" style="vertical-align:-3px" aria-hidden="true" viewBox="0 0 24 24"><path d="M2.6 10.2L10.6 16.6h2.8l8-6.4z" fill="#a4855a"/><path d="M12 16.4L3.6 10.4M12 16.4L6.4 10.4M12 16.4L9.2 10.4M12 16.4V10.4M12 16.4l2.8-6M12 16.4l5.6-6M12 16.4l8.4-6" stroke="#6e5333" stroke-width=".9" stroke-linecap="round"/><path d="M.7 10.6C1.4 2.6 22.6 2.6 23.3 10.6C21.6 11.4 2.4 11.4.7 10.6Z" fill="#7cbf4e"/><path d="M2.6 8.2C6 5.6 18 5.6 21.4 8.2" stroke="#a8dc6f" stroke-width=".7" fill="none" stroke-linecap="round" opacity=".8"/><path d="M10.7 16.2h2.6l.4 6.4h-3.4z" fill="#7a5a36"/><path d="M8.8 22.8h6.4" stroke="#7a5a36" stroke-width="1.2" stroke-linecap="round"/></svg> {r.get("cc","")} {e(en.get("cty"))} · Reserves</div><h1>{e(en["name"])}</h1><div class="meta">{e(en.get("st"))}</div>')
        if img:
            b.append(f'<figure><img src="{e(img)}" alt="{e(en["name"])}" loading="eager">{f"<figcaption>{e(r.get("credit"))}</figcaption>" if r.get("credit") else ""}</figure>')
        b.append(rs_block(en, False, r, ps).replace(f'{BASE}p/', f'{BASE}en/p/'))
        if faq_en: b.append(faq_en)
        if srcs:
            b.append('<h2>Sources</h2><ul>' + "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a></li>' for n, u, *_ in srcs) + "</ul>")
        b.append(f'<p class="meta"><a href="{url}" lang="ar">اقرأ بالعربية ←</a></p>')
        b.append(f'<a class="cta" href="{BASE}?r={r["id"]}&amp;lang=en">All reserves on Shuhud →</a></article></main>')
        b.append(FOOT_EN)
        os.makedirs("en/r", exist_ok=True)
        with open(f"en/r/{slug}.html", "w", encoding="utf8") as fh:
            fh.write("\n".join(b))
        rs_en_files.add(slug)
        rs_rows_en.append(f'<li><a href="{slug}">{e(en["name"])}</a><small>{r.get("cc","")} {e(en.get("cty"))} · {e(en.get("st"))}</small></li>')
    rs_rows.append(f'<li><a href="{slug}">{e(ar.get("name"))}</a><small>{r.get("cc","")} {e(ar.get("cty"))} · {e(ar.get("st"))}</small></li>')
for f in glob.glob("en/r/*.html"):
    n = os.path.basename(f)[:-5]
    if n != "index" and n not in rs_en_files:
        os.remove(f)
if rs_rows_en:
    rh_en = head("Nature reserves | Shuhud: a selection of the Arab world's and the world's great reserves",
                 "Selected nature reserves in the Arab world and beyond: their creatures, plants and threats, with testimonies from there, in English and Arabic.",
                 BASE + "en/r/", "", "", "en", {"ar": BASE + "r/", "en": BASE + "en/r/", "x-default": BASE + "r/"})
    with open("en/r/index.html", "w", encoding="utf8") as fh:
        fh.write(rh_en + f'<main class="wrap"><article lang="en" dir="ltr" style="text-align:left"><h1>Nature reserves</h1><div class="meta">{len(rs_rows_en)} reserves</div><ul class="list">' + "\n".join(rs_rows_en) + "</ul></article></main>" + FOOT_EN)
for f in glob.glob("r/*.html"):
    n = os.path.basename(f)[:-5]
    if n != "index" and n not in rs_files:
        os.remove(f)
if reserves:
    rh = head("المحميات | شهود — مختارات من أهم المحميات الطبيعية في العالم العربي والعالم",
              "محميات طبيعية مختارة من العالم العربي والعالم: كائناتها ونباتاتها وما يهددها، وشهادات من هناك، بالعربية والإنجليزية.", BASE + "r/", "", "", "ar", {"ar": BASE + "r/", "en": BASE + "en/r/", "x-default": BASE + "r/"})
    with open("r/index.html", "w", encoding="utf8") as fh:
        fh.write(rh + f'<main class="wrap"><article><h1>المحميات</h1><div class="meta">{len(rs_rows)} محمية · Nature reserves</div><ul class="list">' + "\n".join(rs_rows) + "</ul></article></main>" + FOOT)

# topic pages: tag/<slug>.html (Arabic) and en/tag/<slug>.html (English), and an index of all topics
os.makedirs("tag", exist_ok=True)
tag_files, tag_en_files = set(), set()
order = {"cat": 0, "place": 1, "group": 2}
live_sorted = sorted(LIVE, key=lambda k: (order[TAGS[k]["kind"]], -len(TAGS[k]["ids"]), TAGS[k]["ar"]))
for k in live_sorted:
    t = TAGS[k]
    ps = [p for p in items if p["id"] in t["ids"] and p["id"] in built]
    if len(ps) < TAG_MIN: continue
    alt = {"ar": f"{BASE}tag/{k}", "en": f"{BASE}en/tag/{k}", "x-default": f"{BASE}tag/{k}"}
    rows = [f'<li><a href="{BASE}p/{SHORT[p["id"]]}">{e(p["headline"])}</a><small>{p.get("animalEmoji","")} {e(p.get("animalName"))} · {nice(date_of(p)) if date_of(p) else ""}</small></li>' for p in ps]
    narr = "، ".join(dict.fromkeys(str(p.get("animalName") or "") for p in ps[:4] if p.get("animalName")))
    desc = short(f'{len(ps)} شهادة من شهود عن {t["ar"]}، بلسان الكائنات التي تعيشها: {narr} وغيرها.')
    others = "".join(f'<a href="{BASE}tag/{o}">{e(TAGS[o]["ar"])}</a>' for o in live_sorted if o != k and TAGS[o]["kind"] == t["kind"])
    with open(f"tag/{k}.html", "w", encoding="utf8") as fh:
        fh.write(head(f'{t["ar"]} | شهود', desc, f"{BASE}tag/{k}", "", "", "ar", alt)
                 + f'<main class="wrap"><article><div class="kick">{KIND_AR[t["kind"]]}</div><h1>{e(t["ar"])}</h1><div class="meta">{len(ps)} شهادة</div><ul class="list">' + "\n".join(rows)
                 + f'</ul><nav class="tags"><b>{KIND_AR[t["kind"]]}: مواضيع أخرى</b>{others}</nav><a class="cta" href="{BASE}tag/">كل المواضيع ←</a></article></main>' + FOOT)
    tag_files.add(k)
    pe = [p for p in ps if SHORT[p["id"]] in en_files]
    if len(pe) >= TAG_MIN:
        rows = [f'<li><a href="{BASE}en/p/{SHORT[p["id"]]}">{e(p["en"]["headline"])}</a><small>{p.get("animalEmoji","")} {e(p["en"].get("animalName") or "")} · {nice(date_of(p), False) if date_of(p) else ""}</small></li>' for p in pe]
        narr = ", ".join(dict.fromkeys(str(p["en"].get("animalName") or "") for p in pe[:4] if p["en"].get("animalName")))
        d_en = short(f'{len(pe)} Shuhud testimonies on {t["en"]}, told by the creatures who live them: {narr} and more.')
        others = "".join(f'<a href="{BASE}en/tag/{o}">{e(TAGS[o]["en"])}</a>' for o in live_sorted if o != k and TAGS[o]["kind"] == t["kind"])
        os.makedirs("en/tag", exist_ok=True)
        with open(f"en/tag/{k}.html", "w", encoding="utf8") as fh:
            fh.write(head(f'{t["en"]} | Shuhud', d_en, f"{BASE}en/tag/{k}", "", "", "en", alt)
                     + f'<main class="wrap"><article lang="en" dir="ltr" style="text-align:left"><div class="kick">{KIND_EN[t["kind"]]}</div><h1>{e(t["en"])}</h1><div class="meta">{len(pe)} testimonies</div><ul class="list">' + "\n".join(rows)
                     + f'</ul><nav class="tags"><b>More topics: {KIND_EN[t["kind"]].lower()}</b>{others}</nav><a class="cta" href="{BASE}en/tag/">All topics →</a></article></main>' + FOOT_EN)
        tag_en_files.add(k)
for d_, keep in (("tag", tag_files), ("en/tag", tag_en_files)):
    for f in glob.glob(f"{d_}/*.html"):
        n = os.path.basename(f)[:-5]
        if n != "index" and n not in keep:
            os.remove(f)
def tag_index(ar):
    keep = tag_files if ar else tag_en_files
    out = []
    for kind in ("cat", "place", "group"):
        ks = [k for k in live_sorted if k in keep and TAGS[k]["kind"] == kind]
        if ks:
            out.append(f'<h2>{(KIND_AR if ar else KIND_EN)[kind]}</h2><nav class="tags">' + "".join(
                f'<a href="{BASE}{"" if ar else "en/"}tag/{k}">{e(TAGS[k]["ar" if ar else "en"])} ({len(TAGS[k]["ids"])})</a>' for k in ks) + "</nav>")
    return "".join(out)
alt_t = {"ar": BASE + "tag/", "en": BASE + "en/tag/", "x-default": BASE + "tag/"}
with open("tag/index.html", "w", encoding="utf8") as fh:
    fh.write(head("المواضيع | شهود — الشهادات بحسب الموضوع والمكان والكائن", "شهادات شهود مصنّفة بحسب الموضوع (المناخ، البحار، الحروب والبيئة…) والمكان والكائنات التي ترويها.", BASE + "tag/", "", "", "ar", alt_t)
             + f'<main class="wrap"><article><h1>المواضيع</h1><div class="meta">الشهادات بحسب الموضوع والمكان والكائن</div>{tag_index(True)}</article></main>' + FOOT)
if tag_en_files:
    os.makedirs("en/tag", exist_ok=True)
    with open("en/tag/index.html", "w", encoding="utf8") as fh:
        fh.write(head("Topics | Shuhud: testimonies by topic, place and creature", "Shuhud testimonies grouped by topic (climate, oceans, war and the environment…), by place and by the creatures who tell them.", BASE + "en/tag/", "", "", "en", alt_t)
                 + f'<main class="wrap"><article lang="en" dir="ltr" style="text-align:left"><h1>Topics</h1><div class="meta">Testimonies by topic, place and creature</div>{tag_index(False)}</article></main>' + FOOT_EN)
# the same tags for the site itself (piece id -> topic slugs, and the names), for a later use in the reader
with open("data/tags.json", "w", encoding="utf8") as fh:
    json.dump({"tags": {k: {"kind": TAGS[k]["kind"], "ar": TAGS[k]["ar"], "en": TAGS[k]["en"], "n": len(TAGS[k]["ids"])} for k in live_sorted if k in tag_files},
               "pieces": {pid: [k for k in ts if k in tag_files] for pid, ts in P_TAGS.items() if any(k in tag_files for k in ts)}}, fh, ensure_ascii=False, separators=(",", ":"))

# English archive
if en_files:
    rows_en = []
    for p in items:
        if p["id"] not in built or SHORT[p["id"]] not in en_files: continue
        en = p.get("en") or {}
        d = date_of(p)
        rows_en.append(f'<li><a href="{SHORT[p["id"]]}">{e(en["headline"])}</a><small>{p.get("animalEmoji","")} {e(en.get("animalName") or "")} · {nice(d, False) if d else ""}</small></li>')
    arch_en = head("All pieces | Shuhud: Human crises, as the other species live them",
                   "The Shuhud archive: the world's crises seen through their environmental impact, told in the first person by the creatures who live them, in English and Arabic.",
                   BASE + "en/p/", "", "", "en", {"ar": BASE + "p/", "en": BASE + "en/p/", "x-default": BASE + "p/"})
    with open("en/p/index.html", "w", encoding="utf8") as fh:
        fh.write(arch_en + f'<main class="wrap"><article lang="en" dir="ltr" style="text-align:left"><h1>All pieces</h1><div class="meta">{len(rows_en)} pieces</div><ul class="list">' + "\n".join(rows_en) + "</ul></article></main>" + FOOT_EN)

# extinctions: one Arabic page x/ and one English page en/x/ from data/extinct.json (+ the editor's edits in data/extinct-db.json)
EXT = {}
try:
    with open("data/extinct.json", encoding="utf8") as fh: EXT = json.load(fh)
except Exception: EXT = {}
ext_edits = {d.get("id"): d for d in load("data/extinct-db.json") if isinstance(d, dict)}
def ext_get(x):
    d = ext_edits.get(x["id"])
    if not d: return x
    return {**x, "src": d.get("src") if isinstance(d.get("src"), list) else x.get("src"), "ar": {**x["ar"], **(d.get("ar") or {})}, "en": {**x["en"], **(d.get("en") or {})}}
def ext_page(lang):
    ar = lang == "ar"; t = (lambda a, b: a if ar else b)
    mass = [ext_get(x) for x in EXT.get("EXT_MASS", [])]; human = [ext_get(x) for x in EXT.get("EXT_HUMAN", [])]; six = EXT.get("EXT_SIXTH", {})
    srcs = lambda x: ('<p class="meta">' + t("المصادر", "Sources") + ": " + " · ".join(f'<a href="{e(u)}" target="_blank" rel="noopener">{e(n)}</a>' for n, u, *_ in (x.get("src") or [])) + "</p>") if x.get("src") else ""
    o = [f'<h1>{t("الانقراضات الكبرى في تاريخ الأرض", "The great extinctions in Earth’s history")}</h1>',
         f'<p class="angle">{t("خمس مرات كادت الحياة على الأرض تنطفئ، ثم عادت: الانقراضات الخمسة الكبرى بالترتيب وموقع كلٍّ منها على «يوم الأرض»، ثم كائنات اختفت في زمن الإنسان، وسؤال الانقراض السادس.", "Five times life on Earth nearly went out, and came back: the Big Five in order, each placed on “Earth’s day”, then species that vanished in human times, and the question of a sixth extinction.")}</p>',
         f'<h2>{t("الانقراضات الخمسة الكبرى", "The Big Five mass extinctions")}</h2>']
    for x in mass:
        y = x[lang]
        if x.get("img"): o.append(f'<figure style="margin:16px 0 0"><img src="{e(x["img"])}" alt="{e(y.get("name"))}" loading="lazy"><figcaption>{e(y.get("credit"))}</figcaption></figure>')
        o.append(f'<div class="fig" style="margin:12px 0"><small>{e(y.get("when"))} · 🕰️ {e(x.get("clock"))}</small><h3 style="margin:6px 0">{x.get("emoji","")} {e(y.get("name"))}</h3><b>{e(y.get("lost"))}</b>'
                 f'<p><strong>{t("السبب", "Cause")}:</strong> {e(y.get("cause"))}</p>{rich(y.get("about"))}'
                 + (f'<p><strong>{t("من اختفى", "Lost")}:</strong> {e("، ".join(y.get("gone") or []) if ar else ", ".join(y.get("gone") or []))}</p>' if y.get("gone") else "")
                 + (f'<p>🌱 {e(y.get("survived"))}</p>' if y.get("survived") else "") + (rich(y.get("more")) if y.get("more") else "") + srcs(x) + "</div>")
    o.append(f'<h2>{t("اختفت في زمن الإنسان", "Gone in human times")}</h2>')
    for x in human:
        y = x[lang]
        if x.get("img"): o.append(f'<figure style="margin:16px 0 0"><img src="{e(x["img"])}" alt="{e(y.get("name"))}" loading="lazy"><figcaption>{e(y.get("credit"))}</figcaption></figure>')
        o.append(f'<div class="fig" style="margin:12px 0"><b>{x.get("emoji","")} {e(x.get("year"))}</b><h3 style="margin:6px 0">{e(y.get("name"))}</h3><small>📍 {e(y.get("where"))}</small>'
                 f'<p>{e(y.get("when"))}</p>{rich(y.get("about"))}<p><strong>{t("السبب", "Cause")}:</strong> {e(y.get("cause"))}</p>' + (rich(y.get("more")) if y.get("more") else "") + srcs(x) + "</div>")
    if six: o.append(f'<div class="voice">{rich(six.get(lang))}</div>' + srcs(six))
    return "\n".join(o)
if EXT.get("EXT_MASS"):
    alt_x = {"ar": BASE + "x/", "en": BASE + "en/x/", "x-default": BASE + "x/"}
    os.makedirs("x", exist_ok=True); os.makedirs("en/x", exist_ok=True)
    go_x = lambda q: ('<script>if(!/bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegram|twitter|discord|linkedin|skype|preview|lighthouse|headless/i.test(navigator.userAgent)){'
                      'document.documentElement.style.background="#0b1712";document.write("<style>body{visibility:hidden}</style>");' f'location.replace("/{q}")}}</script>\n')
    with open("x/index.html", "w", encoding="utf8") as fh:
        fh.write(head("الانقراضات الكبرى في تاريخ الأرض | شهود", "الانقراضات الخمسة الكبرى بالترتيب وأسبابها وحجم خسائرها، وكائنات انقرضت في زمن الإنسان من الدودو إلى دلفين اليانغتسي، وهل نعيش الانقراض السادس؟", BASE + "x/", "", go_x("?x=1"), "ar", alt_x)
                 + '<main class="wrap"><article>' + ext_page("ar") + f'<a class="cta" href="{BASE}?x=1">اقرأ في شهود ←</a></article></main>' + FOOT)
    with open("en/x/index.html", "w", encoding="utf8") as fh:
        fh.write(head("The great extinctions in Earth's history | Shuhud", "The Big Five mass extinctions in order, their causes and losses, species lost in human times from the dodo to the Yangtze river dolphin, and whether we are living through a sixth extinction.", BASE + "en/x/", "", go_x("?x=1&lang=en"), "en", alt_x)
                 + '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">' + ext_page("en") + f'<a class="cta" href="{BASE}?x=1&amp;lang=en">Read on Shuhud →</a></article></main>' + FOOT_EN)

# privacy pages (static, honest: no accounts, no ads, no tracking cookies)
PRIV_AR = """<h1>سياسة الخصوصية</h1><p class="meta">آخر تحديث: 5 ديسمبر 2026</p>
<p>«شهود» منصة صحفية مستقلة للقراءة. لا نطلب منك إنشاء حساب، ولا نجمع اسمك أو بريدك أو أي بيانات شخصية عنك، ولا نعرض إعلانات، ولا نبيع أي بيانات أو نشاركها.</p>
<h2>الإحصاءات</h2><p>نستعمل Cloudflare Web Analytics لمعرفة أعداد الزيارات إجمالاً (كم زائراً، وأي الصفحات تُقرأ). هذه الخدمة لا تضع ملفات تعريف ارتباط (cookies) ولا تتتبع الزائر بين المواقع أو تحدد هويته.</p>
<h2>ما يُحفظ في متصفحك</h2><p>يحفظ الموقع في متصفحك وحده تفضيلات بسيطة، مثل لغة العرض وإعدادات القراءة الصوتية، حتى لا تختارها كل مرة. لا تصل إلينا، ويمكنك مسحها من إعدادات المتصفح.</p>
<h2>خدمات خارجية</h2><p>يحمّل الموقع الخطوط من Google Fonts وبعض المكتبات والصور من خدمات عامة (مثل jsDelivr وويكيميديا)، وتستقبل هذه الخدمات، كأي طلب على الإنترنت، عنوان جهازك التقني. والروابط إلى المصادر والمنصات الأخرى (يوتيوب، فيسبوك، إكس، Substack…) تخضع لسياسات تلك المواقع.</p>
<h2>النشرة البريدية</h2><p>الاشتراك في نشرتنا الأسبوعية يتم على منصة Substack وتخضع بياناته لسياستها، ويمكنك إلغاؤه في أي وقت من رابط أسفل كل رسالة. والبريد الذي تكتبه في مربع الاشتراك يصل مباشرة إلى Substack، ولا يحفظه موقع «شهود».</p>
<h2>تواصل معنا</h2><p>لأي سؤال عن الخصوصية: <a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a></p>"""
PRIV_EN = """<h1>Privacy policy</h1><p class="meta">Last updated: 5 December 2026</p>
<p>Shuhud is an independent journalism platform for reading. We do not ask you to create an account, we do not collect your name, email or any personal data, we show no ads, and we never sell or share data.</p>
<h2>Statistics</h2><p>We use Cloudflare Web Analytics to count visits in aggregate (how many visitors, which pages are read). It sets no cookies and does not track or identify visitors across sites.</p>
<h2>What is kept in your browser</h2><p>The site keeps simple preferences, such as the display language and read-aloud settings, in your browser only, so you need not choose them each time. They never reach us, and you can clear them in your browser settings.</p>
<h2>Outside services</h2><p>The site loads fonts from Google Fonts and some libraries and images from public services (such as jsDelivr and Wikimedia); like any web request, these services receive your device's network address. Links to sources and other platforms (YouTube, Facebook, X, Substack…) are subject to those sites' policies.</p>
<h2>Newsletter</h2><p>Our weekly newsletter runs on Substack and its subscriber data follows Substack's policy; you can unsubscribe at any time from the link in every email. The email you type in the subscribe box goes straight to Substack; the Shuhud site does not store it.</p>
<h2>Contact</h2><p>For any privacy question: <a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a></p>"""
os.makedirs("privacy", exist_ok=True); os.makedirs("en/privacy", exist_ok=True)
_palt = {"ar": BASE + "privacy/", "en": BASE + "en/privacy/", "x-default": BASE + "privacy/"}
_pld = lambda u: '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "WebPage", "url": u, "publisher": ORG}, ensure_ascii=False) + '</script>'
with open("privacy/index.html", "w", encoding="utf8") as fh:
    fh.write(head("سياسة الخصوصية | شهود", "شهود لا تجمع بيانات شخصية عن القرّاء: لا حسابات ولا إعلانات ولا ملفات تعريف ارتباط للتتبع.", BASE + "privacy/", None, _pld(BASE + "privacy/"), alt=_palt)
             + '<main class="wrap"><article>' + PRIV_AR + '</article></main>' + FOOT)
with open("en/privacy/index.html", "w", encoding="utf8") as fh:
    fh.write(head("Privacy policy | Shuhud", "Shuhud collects no personal data from readers: no accounts, no ads, no tracking cookies.", BASE + "en/privacy/", None, _pld(BASE + "en/privacy/"), lang="en", alt=_palt)
             + '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">' + PRIV_EN + '</article></main>' + FOOT_EN)

# sitemap
today = datetime.date.today().isoformat()
urls = [f"  <url><loc>{BASE}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>",
        f"  <url><loc>{BASE}p/</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>0.8</priority></url>"]
for p in items:
    if p["id"] in built:
        d = date_of(p) or today
        urls.append(f"  <url><loc>{BASE}p/{SHORT[p['id']]}</loc><lastmod>{d}</lastmod><priority>0.7</priority></url>")
        if SHORT[p["id"]] in en_files:
            urls.append(f"  <url><loc>{BASE}en/p/{SHORT[p['id']]}</loc><lastmod>{d}</lastmod><priority>0.7</priority></url>")
if en_files:
    urls.append(f"  <url><loc>{BASE}en/p/</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq><priority>0.7</priority></url>")
if reserves:
    urls.append(f"  <url><loc>{BASE}r/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
    for r in reserves:
        urls.append(f"  <url><loc>{BASE}r/{rs_slug(r)}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
        if rs_slug(r) in rs_en_files:
            urls.append(f"  <url><loc>{BASE}en/r/{rs_slug(r)}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
    if rs_en_files:
        urls.append(f"  <url><loc>{BASE}en/r/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
urls.append(f"  <url><loc>{BASE}tag/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
for k in live_sorted:
    if k in tag_files: urls.append(f"  <url><loc>{BASE}tag/{k}</loc><lastmod>{today}</lastmod><priority>0.6</priority></url>")
    if k in tag_en_files: urls.append(f"  <url><loc>{BASE}en/tag/{k}</loc><lastmod>{today}</lastmod><priority>0.6</priority></url>")
if tag_en_files:
    urls.append(f"  <url><loc>{BASE}en/tag/</loc><lastmod>{today}</lastmod><priority>0.6</priority></url>")
if EXT.get("EXT_MASS"):
    urls.append(f"  <url><loc>{BASE}x/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
    urls.append(f"  <url><loc>{BASE}en/x/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
urls.append(f"  <url><loc>{BASE}privacy/</loc><lastmod>2026-12-05</lastmod><priority>0.3</priority></url>")
urls.append(f"  <url><loc>{BASE}en/privacy/</loc><lastmod>2026-12-05</lastmod><priority>0.3</priority></url>")
with open("sitemap.xml", "w", encoding="utf8") as fh:
    fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
print(len(built), "piece pages,", len(en_files), "English,", len(reserves), "reserve pages,", len(rs_en_files), "English")
with open(SHORT_PATH, "w", encoding="utf8") as fh:
    json.dump(SHORT, fh, ensure_ascii=False, indent=0)
with open(OG_PATH, "w", encoding="utf8") as fh:
    json.dump(OG, fh, ensure_ascii=False, indent=0)
with open(WIKI_PATH, "w", encoding="utf8") as fh:
    json.dump(WIKI, fh, ensure_ascii=False, indent=0)

# pieces-lite.json: the home page's first draw (cards only: no full texts, no English), so the site shows its pieces
# after ~50 KB instead of ~530 KB; local.js swaps in the full pieces.json as soon as it arrives (19 Dec 2026)
try:
  _all=json.load(open('data/pieces.json',encoding='utf8'))
  _drop={'en','dispatch','figures','sources','impacts','fact','question','cineText'}
  _lite=[{k:v for k,v in p.items() if k not in _drop} for p in _all if isinstance(p,dict) and not p.get('_del')]
  open('data/pieces-lite.json','w',encoding='utf8').write(json.dumps(_lite,ensure_ascii=False,separators=(',',':')))
except Exception as _e:
  print('pieces-lite.json not written:',_e)
