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
# scheduled publishing (30 Dec 2026): a piece whose publishAt is still ahead gets no page, no list entry and no
# sitemap line until that time (feed.yml checks every 15 minutes and reruns this job); once due, its publish time
# stands in for createdAt, so it is dated and ordered as the moment readers first saw it
def _ts(v):
    try:
        t = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None
_NOW0 = datetime.datetime.now(datetime.timezone.utc)
try:  # pieces readers already see stay public whatever publish time they get later
    _LIVE0 = set(json.load(open("data/published.json", encoding="utf-8")))
except Exception:
    _LIVE0 = set()
try:
    _LIVE0 |= {x.get("id") for x in json.load(open("data/pieces-lite.json", encoding="utf-8"))}
except Exception:
    pass
SCHEDULED = {k for k, v in pieces.items() if k not in _LIVE0 and v.get("publishAt") and _ts(v["publishAt"]) and _ts(v["publishAt"]) > _NOW0}
pieces = {k: ({kk: vv for kk, vv in v.items() if kk != "publishAt"} if k in _LIVE0 and v.get("publishAt") and _ts(v["publishAt"]) and _ts(v["publishAt"]) > _NOW0 else v) for k, v in pieces.items()}
pieces = {k: ({**v, "createdAt": v["publishAt"]} if v.get("publishAt") and _ts(v["publishAt"]) else v) for k, v in pieces.items() if k not in SCHEDULED}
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
    if str(p.get("narrImg") or "").startswith("/_blob/"):  # an uploaded narrator photo, copied to media/ by sync
        f = "media/" + re.sub(r"[^\w-]", "", p["narrImg"][7:].split("?")[0]) + ".jpg"
        if os.path.exists(f): return BASE + f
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
@media (max-width:420px){header.top .wrap{flex-wrap:wrap;row-gap:4px}.top nav a{margin-inline-start:10px;font-size:14px}}.byline{color:var(--mute);font-size:14px;margin:-10px 0 16px}.byline a{color:var(--mute)}.rel{list-style:none;padding:0}.rel li{border-bottom:1px solid var(--line);padding:10px 0}.rel a{text-decoration:none;font-weight:700}.rel small{display:block;color:var(--mute)}.see{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}.see a{border:1px solid var(--line);background:var(--card);border-radius:12px;padding:8px 14px;text-decoration:none;font-weight:600}.fix{border-inline-start:4px solid #c9921f;padding:6px 14px;color:var(--mute);font-size:15px}.sci{font-style:italic;direction:ltr;unicode-bidi:isolate}.aka{color:var(--mute);font-size:15px;margin:6px 0 14px}.faq h3{font-size:18px;color:var(--acc);margin:18px 0 4px}.faq p{margin:0}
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
FOOT_EN = f"""<footer><div class="wrap">{SC}<a href="https://alshuhud.substack.com/" target="_blank" rel="noopener" style="display:block;margin:0 auto 14px;padding:10px 14px;max-width:560px;border:1px solid #c9921f;border-radius:12px;text-decoration:none;color:inherit;text-align:center">📬 The Shuhud weekly: one story in your inbox every week, free · <b>Subscribe</b></a>Shuhud · شهود: Human crises, as the other species live them. <a href="{BASE}?lang=en">alshuhud.org</a> · <a href="{BASE}en/privacy/">Privacy</a> · <a href="{BASE}en/standards/">Editorial standards</a> · <a href="{BASE}en/corrections/">Corrections</a> · <a href="{BASE}en/2026/">2026 in review</a> · <a href="{BASE}en/2027/">Agenda 2027</a></div></footer>
</body></html>
"""
FOOT = f"""<footer><div class="wrap">{SC}<a href="https://alshuhud.substack.com/" target="_blank" rel="noopener" style="display:block;margin:0 auto 14px;padding:10px 14px;max-width:560px;border:1px solid #c9921f;border-radius:12px;text-decoration:none;color:inherit;text-align:center">📬 نشرة شهود الأسبوعية بالإنجليزية: قصة واحدة كل أسبوع في بريدك، مجاناً · <b>اشترك</b></a>شهود · Shuhud — أزمات البشر كما تعيشها الكائنات الأخرى. <a href="{BASE}">alshuhud.org</a> · <a href="{BASE}privacy/">الخصوصية</a> · <a href="{BASE}standards/">معاييرنا التحريرية</a> · <a href="{BASE}corrections/">سياسة التصحيح</a> · <a href="{BASE}2026/">حصاد 2026 البيئي</a> · <a href="{BASE}2027/">أجندة 2027</a></div></footer>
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

# creature pages (27 Dec 2026): one page per narrator with a card or a scientific name, or with two pieces or more,
# from the page's species cards (data/species-cards.json, written by build.py) + data/species.json + the pieces themselves.
# The grouping follows spKey0() in the page, so a page holds the same pieces as the creature's card in the site.
try:
    SPC = json.load(open("data/species-cards.json", encoding="utf8"))
except Exception:
    SPC = {}
ROS, ROS_EN, SPX_, EXTRA_ = (SPC.get(k) or {} for k in ("ROSTER", "ROSTER_EN", "SPX", "EXTRA"))
ST_AR = {"CR": "مهدد بشدة بالانقراض", "EN": "مهدد بالانقراض", "VU": "معرّض للخطر", "NT": "قريب من التهديد", "LC": "غير مهدد", "DD": "بيانات ناقصة", "NE": "غير مُقيَّم", "DOM": "حيوان مستأنس"}
ST_EN = {"CR": "Critically Endangered", "EN": "Endangered", "VU": "Vulnerable", "NT": "Near Threatened", "LC": "Least Concern", "DD": "Data Deficient", "NE": "Not Evaluated", "DOM": "Domesticated"}
def sp_norm(x): return re.sub(r"^ال", "", str(x or "").strip()).lower()
def sp_key(p):
    n = str(p.get("animalName") or "").strip(); a = p.get("animal")
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    if a in ROS:
        ra = sp_norm(ROS[a].get("n")); rn = str((ROS_EN.get(a) or [""])[0]).lower(); na = sp_norm(n); ne = str(en.get("animalName") or "").lower()
        if not n or na == ra or (na.startswith(ra) and (not ne or not rn or ne.endswith(rn))): return a
    for k, x in EXTRA_.items():
        if any(sp_norm(v) == sp_norm(n) for v in (str(x[1]).split(" (")[0], x[2])): return k
    return "n:" + n
def sp_hash(t):
    h = 5381
    for c in t: h = (h * 33 + ord(c)) & 0xFFFFFFFF
    d = "0123456789abcdefghijklmnopqrstuvwxyz"; o = ""
    while True:
        h, r = divmod(h, 36); o = d[r] + o
        if not h: return o
def sp_paren(n):
    m = re.match(r"^(.*?)\s*\((.+)\)\s*$", str(n or "").strip())
    return (m.group(1).strip(), m.group(2).strip()) if m else (str(n or "").strip(), "")
def slugify(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]
_its = sorted([q for q in pieces.values() if SAFE.match(q["id"])], key=lambda q: (date_of(q), str(q.get("createdAt") or "")), reverse=True)
SPG = {}
for q in _its:
    k = sp_key(q)
    if k != "n:": SPG.setdefault(k, []).append(q)
def sp_info(k, ps):
    p0 = ps[0]; e0 = p0.get("en") if isinstance(p0.get("en"), dict) else {}
    doc = species.get(k) or species.get("c_" + sp_hash(k)) or {}
    info = doc.get("info") if isinstance(doc.get("info"), dict) else {}
    ia, ie = info.get("ar") or {}, info.get("en") or {}
    alts_ar = [a for a in dict.fromkeys(sp_paren(q.get("animalName"))[1] for q in ps) if a]
    alts_en = [a for a in dict.fromkeys(sp_paren((q.get("en") or {}).get("animalName"))[1] for q in ps if isinstance(q.get("en"), dict)) if a]
    o = {"k": k, "e": p0.get("animalEmoji") or "🐾", "sci": "", "st": ""}
    if k in ROS:
        o.update(ar=ROS[k].get("n"), en=(ROS_EN.get(k) or [""])[0], hab_ar=ROS[k].get("b"), hab_en=(ROS_EN.get(k) or ["", ""])[1], e=ROS[k].get("e") or o["e"])
        x = SPX_.get(k) or []; o["sci"], o["st"] = (x + ["", ""])[:2]
    elif k in EXTRA_:
        x = EXTRA_[k]; o.update(e=x[0], ar=sp_paren(x[1])[0], en=x[2], hab_ar=x[3], hab_en=x[4], sci=x[5], st=x[6], th_ar=x[8], th_en=x[9])
        if sp_paren(x[1])[1]: alts_ar.insert(0, sp_paren(x[1])[1])
    else:
        o.update(ar=sp_paren(p0.get("animalName"))[0], en=sp_paren(e0.get("animalName"))[0], hab_ar=p0.get("animalHabitat") or "", hab_en=e0.get("animalHabitat") or "")
    if doc.get("sci") and not o["sci"]: o["sci"] = doc["sci"]
    if doc.get("st") and (not o["st"] or (o["st"] == "NE" and k not in ROS)): o["st"] = doc["st"]
    if doc.get("sciEd"): o["sci"] = doc["sciEd"]
    if doc.get("stEd"): o["st"] = doc["stEd"]
    o["about_ar"], o["about_en"] = ia.get("about") or "", ie.get("about") or ""
    o["pop_ar"], o["pop_en"] = ia.get("pop") or "", ie.get("pop") or ""
    o["th_ar"] = ia.get("threatsEd") or ia.get("threats") or o.get("th_ar") or ""
    o["th_en"] = ie.get("threatsEd") or ie.get("threats") or o.get("th_en") or ""
    if ia.get("name"): o["ar"] = ia["name"]
    if ie.get("name"): o["en"] = ie["name"]
    if ia.get("bio"): o["hab_ar"] = ia["bio"]
    if ie.get("bio"): o["hab_en"] = ie["bio"]
    alts_ar = [a for a in alts_ar if sp_norm(a) != sp_norm(o["ar"])]
    alts_en = [a for a in alts_en if a.lower() != str(o["en"]).lower()]
    o["alt_ar"], o["alt_en"] = (alts_ar[0] if alts_ar else ""), (alts_en[0] if alts_en else "")
    o["src"] = [x for x in (doc.get("src") or []) if isinstance(x, list) and len(x) >= 2 and str(x[1]).startswith("http")]
    img, cr = "", ""
    if str(doc.get("extImg") or "").startswith("http"): img, cr = doc["extImg"], doc.get("credit") or ""
    elif str(p0.get("narrImg") or "").startswith("http"): img, cr = p0["narrImg"], p0.get("narrCredit") or ""
    elif o["en"]:
        img = wiki_image(o["en"]); cr = "Wikipedia" if img else ""
    o["img"], o["credit"] = img, cr
    o["ps"] = ps
    return o
SPI_ = {}
for k, ps in SPG.items():
    o = sp_info(k, ps)
    if not o.get("ar"): continue
    if len(ps) >= 2 or o["sci"] or o["about_ar"]:
        SPI_[k] = o
SPSLUG_PATH = "data/species-slugs.json"
try:
    SPSLUG = json.load(open(SPSLUG_PATH, encoding="utf8"))
except Exception:
    SPSLUG = {}
if not isinstance(SPSLUG, dict): SPSLUG = {}
_used = set(SPSLUG.values())
for k, o in SPI_.items():
    if k in SPSLUG: continue
    b = slugify(o["en"]) or slugify(k) or ("c-" + sp_hash(k))
    sl, i = b, 2
    while sl in _used: sl, i = f"{b}-{i}", i + 1
    SPSLUG[k] = sl; _used.add(sl)
def sp_url(k, ar=True): return (f"{BASE}s/{SPSLUG[k]}" if ar else f"{BASE}en/s/{SPSLUG[k]}") if k in SPI_ else ""
# names -> creature, for the reserves' lists of creatures
SP_BY_NAME = {}
for k, o in SPI_.items():
    for n in (o["ar"], o["en"], o["alt_ar"], o["alt_en"]):
        if n: SP_BY_NAME.setdefault(sp_norm(sp_paren(n)[0]), k)
def sp_of_name(n, key=""):
    if key and key in SPI_: return key
    return SP_BY_NAME.get(sp_norm(sp_paren(n)[0]), "")
# the reserves a piece mentions (same matching as the reserve pages' «testimonies from here»)
RS_SLUG = {"ahwar": "iraq-marshes", "wadirum": "wadi-rum", "rasmohammed": "ras-mohammed", "samhan": "jabal-samhan", "gbr": "great-barrier-reef", "jau": "jau-amazon"}
_rs0 = [r for r in load("data/reserves.json") if isinstance(r, dict) and re.match(r"^[a-z]{2,24}$", str(r.get("id") or "")) and isinstance(r.get("ar"), dict)]
def _nrm(t): return re.sub(r"[ً-ْـ]", "", str(t or "")).lower()
def piece_reserves(p):
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    t = _nrm(" ".join(str(x or "") for x in (p.get("place"), p.get("headline"), p.get("angle"), p.get("dispatch"), en.get("place"))))
    return [r for r in _rs0 if any(_nrm(k) in t for k in (r.get("match") or []) if k)]
# search title of a piece: the headline, the narrator's name when the headline lacks it, the brand when it fits (27 Dec 2026)
def piece_title(head_, name, brand):
    core = sp_paren(name)[0]
    b = head_
    w = sp_norm(core).split()[:1]
    if core and w and _nrm(re.sub(r"^ال", "", w[0])) not in _nrm(head_): b = f"{head_} | {core}"
    return b + f" | {brand}" if len(b) + len(brand) + 3 <= 70 else b
# nearby testimonies: same creature first, then shared topics (place, country, theme), then the same category
def related(p, n=4):
    k = sp_key(p); tg = {t for t in P_TAGS.get(p["id"], []) if t in LIVE}; out = []
    for q in _its:
        if q["id"] == p["id"]: continue
        sc = (3 if k != "n:" and sp_key(q) == k else 0) + len(tg & set(P_TAGS.get(q["id"], []))) + (1 if q.get("category") and q.get("category") == p.get("category") else 0)
        if sc: out.append((sc, q))
    out.sort(key=lambda x: -x[0])
    best = [q for sc, q in out if sc >= 2][:n]
    return best if len(best) >= 2 else [q for sc, q in out][:n]
def see_also(p, ar=True):
    links = []
    k = sp_key(p)
    if k in SPI_:
        o = SPI_[k]
        links.append(f'<a href="{sp_url(k, ar)}">🐾 {e(("صفحة " + o["ar"]) if ar else (o["en"] or o["ar"]) + ": creature page")}</a>')
    for r in piece_reserves(p)[:2]:
        nm = r["ar"].get("name") if ar else ((r.get("en") or {}).get("name") or r["ar"].get("name"))
        links.append(f'<a href="{BASE}{"" if ar else "en/"}r/{RS_SLUG.get(r["id"], r["id"])}">🏞️ {e(nm)}</a>')
    rel = related(p)
    o = ""
    if links: o += '<div class="see">' + "".join(links) + "</div>"
    if rel:
        rows = []
        for q in rel:
            qe = q.get("en") if isinstance(q.get("en"), dict) else {}
            if not ar and not qe.get("headline"): continue
            hd = q["headline"] if ar else qe["headline"]
            pl = q.get("place") if ar else qe.get("place")
            rows.append(f'<li><a href="{BASE}{"" if ar else "en/"}p/{short_id(q["id"])}">{e(hd)}</a><small>{e(q.get("animalEmoji",""))} {e(sp_paren(q.get("animalName") if ar else qe.get("animalName") or q.get("animalName"))[0])}{" · " + e(pl) if pl else ""}</small></li>')
        if rows: o += f'<h2>{"شهادات قريبة" if ar else "Related testimonies"}</h2><ul class="rel">' + "".join(rows) + "</ul>"
    return o
BYLINE_AR = f'<p class="byline">إعداد: فريق تحرير شهود · <a href="{BASE}standards/">معاييرنا التحريرية</a></p>'
BYLINE_EN = f'<p class="byline">By the Shuhud editorial team · <a href="{BASE}en/standards/">Editorial standards</a></p>'
AUTHOR_AR = {"@type": "Organization", "name": "فريق تحرير شهود", "alternateName": "Shuhud editorial team", "url": BASE + "standards/"}
AUTHOR_EN = {"@type": "Organization", "name": "Shuhud editorial team", "alternateName": "فريق تحرير شهود", "url": BASE + "en/standards/"}
def fix_note(x, ar=True):
    c = str(x.get("correction") or "").strip()
    return f'<p class="fix"><b>{"تصحيح" if ar else "Correction"}:</b> {e(c)}</p>' if c else ""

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
    title = piece_title(p["headline"], p.get("animalName"), "شهود")
    desc = short(p.get("angle") or p.get("fact") or plain(p.get("dispatch")))
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": short(p["headline"], 110),
          "description": desc, "inLanguage": "ar", "mainEntityOfPage": url,
          "author": AUTHOR_AR, "publisher": ORG}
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
    body.append(f'<h1>{e(p["headline"])}</h1><div class="meta">{nice(d) if d else ""}{" · " if d else ""}{e(p.get("crisis"))}</div>{BYLINE_AR}')
    if img:
        nr = narr_of(p)
        nr = f'<img class="narr" src="{e(nr)}" alt="{e(p.get("animalName"))}">' if nr and nr != img else ""
        body.append(f'<figure><img src="{e(img)}" alt="{e(p.get("crisis") or p.get("animalName"))}" loading="eager">{nr}{f"<figcaption>{e(credit)}</figcaption>" if credit else ""}</figure>')
    body.append(block(p, True))
    body.append(fix_note(p, True))
    # the English text has its own page (en/p/), linked here and by hreflang (27 Dec 2026)
    if en.get("headline"):
        body.append(f'<p class="meta"><a href="{url_en}" lang="en" dir="ltr">Read in English →</a></p>')
    body.append(see_also(p, True))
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
        t_en = piece_title(en["headline"], en.get("animalName"), "Shuhud")
        d_en = short(en.get("angle") or en.get("fact") or plain(en.get("dispatch"))) or desc
        ld_en = {**ld, "headline": short(en["headline"], 110), "description": d_en, "inLanguage": "en", "mainEntityOfPage": url_en, "author": AUTHOR_EN,
                 "publisher": {**ld["publisher"], "name": "Shuhud", "alternateName": "شهود"}}
        ld_en.pop("alternativeHeadline", None)
        x_en = go_script(pid, "en") + '<script type="application/ld+json">' + json.dumps(ld_en, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
        kick_en = " · ".join(x for x in (e(en.get("category") or ""), e(en.get("place"))) if x)
        b = [head(t_en, d_en, url_en, share or img, x_en, "en", alt), '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">']
        b.append(f'<div class="kick">{p.get("animalEmoji","")} {e(en.get("animalName") or p.get("animalName"))}{" · " + kick_en if kick_en else ""}</div>')
        b.append(f'<h1>{e(en["headline"])}</h1><div class="meta">{nice(d, False) if d else ""}{" · " if d else ""}{e(en.get("crisis"))}</div>{BYLINE_EN}')
        if img:
            nr = narr_of(p)
            nr = f'<img class="narr" src="{e(nr)}" alt="{e(en.get("animalName") or p.get("animalName"))}">' if nr and nr != img else ""
            b.append(f'<figure><img src="{e(img)}" alt="{e(en.get("crisis") or en.get("animalName") or "")}" loading="eager">{nr}{f"<figcaption>{e(en.get('imageCredit') or credit.replace('صورة أرشيفية', 'Archive photo'))}</figcaption>" if credit else ""}</figure>')
        b.append(block(en_full, False))
        b.append(fix_note(en, False))
        b.append(see_also(p, False))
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
    sp = [s for s in (x.get("sp") or []) if s]
    def _li(s):
        k = sp_of_name(s[0], s[1] if len(s) > 1 else "")
        return f'<li><a href="{sp_url(k, ar)}">{e(s[0])}</a></li>' if k else f"<li>{e(s[0])}</li>"
    if sp: o.append(f'<h2>{t("أبرز الكائنات","Notable creatures")}</h2><ul>' + "".join(_li(s) for s in sp) + "</ul>")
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
        body.append(f'<p class="meta"><a href="{url_en}" lang="en" dir="ltr">Read in English →</a></p>')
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

# creature pages: s/<name>.html and en/s/<name>.html (27 Dec 2026)
def sp_fem(n):
    w = re.sub(r"^ال", "", sp_paren(n)[0].split(" ")[0])
    return w.endswith(("ة", "ى", "ا"))
def sp_reserves(k):
    out = []
    for r in reserves:
        for lang in ("ar", "en"):
            x = r.get(lang) if isinstance(r.get(lang), dict) else {}
            if any(s_ and sp_of_name(s_[0], s_[1] if len(s_) > 1 else "") == k for s_ in (x.get("sp") or [])):
                out.append(r); break
    return out
def sp_page(k, o, ar):
    t = (lambda a, b: a if ar else b)
    name = o["ar"] if ar else (o["en"] or o["ar"])
    alt = o["alt_ar"] if ar else o["alt_en"]
    full = f"{name} ({alt})" if alt else name
    hab = o["hab_ar"] if ar else o["hab_en"]
    about = o["about_ar"] if ar else o["about_en"]
    th = o["th_ar"] if ar else o["th_en"]
    pop = o["pop_ar"] if ar else o["pop_en"]
    st = o["st"]; stl = (ST_AR if ar else ST_EN).get(st, "")
    fem = sp_fem(o["ar"])
    if ar:
        title = f'{full}: أين {"تعيش" if fem else "يعيش"} وما الذي {"يهددها" if fem else "يهدده"} | شهود' if th else f'{full}: أين {"تعيش" if fem else "يعيش"}، وشهادات من شهود | شهود'
    else:
        title = f"{full}: where it lives and what threatens it | Shuhud" if th else f"{full}: where it lives, and testimonies | Shuhud"
    if len(title) > 75: title = title.rsplit(" | ", 1)[0]
    bits = [full + ((("، " if ar else ", ") + o["sci"]) if o["sci"] else "")]
    if stl and st not in ("NE", "DOM"): bits.append(t(f"في القائمة الحمراء: {stl}", f"Red List: {stl}"))
    lead = (about or hab or "")
    desc = short(f'{" · ".join(bits)}. {lead}' + (t(f" {len(o['ps'])} شهادات في شهود." if len(o["ps"]) > 2 else "", f" {len(o['ps'])} testimonies on Shuhud." if len(o["ps"]) > 1 else "")), 160)
    url = sp_url(k, True); url_en = sp_url(k, False)
    me = url if ar else url_en
    ps = [q for q in o["ps"] if q["id"] in built and (ar or (isinstance(q.get("en"), dict) and q["en"].get("headline")))]
    rs = sp_reserves(k)
    qa = []
    nm = o["ar"] if ar else (o["en"] or o["ar"])
    if hab: qa.append((t(f'أين {"تعيش" if fem else "يعيش"} {nm}؟', f"{nm}: where does it live?"), hab + ("" if hab.endswith(".") else ".")))
    if stl and st not in ("NE", "DOM"): qa.append((t(f"ما وضع {nm} في القائمة الحمراء؟", f"{nm}: what is its Red List status?"), stl + t(" بحسب الاتحاد الدولي لصون الطبيعة (IUCN).", ", according to the IUCN Red List.")))
    if th: qa.append((t(f"ما الذي يهدد {nm}؟", f"{nm}: what threatens it?"), th + ("" if th.endswith(".") else ".")))
    if rs: qa.append((t(f"في أي المحميات {'تعيش' if fem else 'يعيش'} {nm}؟", f"{nm}: which reserves is it found in?"), (t("، ", ", ")).join((r["ar"].get("name") if ar else ((r.get("en") or {}).get("name") or r["ar"].get("name"))) for r in rs) + "."))
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title.rsplit(" | ", 1)[0], "url": me, "inLanguage": "ar" if ar else "en", "description": desc,
          "about": {"@type": "Taxon", "name": o["sci"] or name, "alternateName": [x for x in (o["ar"], o["en"], alt) if x]}, "publisher": ORG}
    if o["img"]: ld["image"] = [o["img"]]
    scripts = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    if len(qa) >= 2:
        fq = {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "ar" if ar else "en", "mainEntity": [{"@type": "Question", "name": q_, "acceptedAnswer": {"@type": "Answer", "text": a_}} for q_, a_ in qa]}
        scripts += '<script type="application/ld+json">' + json.dumps(fq, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"
    goto = ('<script>if(!/bot|crawl|spider|slurp|facebookexternalhit|whatsapp|telegram|twitter|discord|linkedin|skype|preview|lighthouse|headless/i.test(navigator.userAgent)){'
            'document.documentElement.style.background="#0b1712";document.write("<style>body{visibility:hidden}</style>");'
            f'location.replace("/?sp="+encodeURIComponent({json.dumps(k, ensure_ascii=False)})+{json.dumps("" if ar else "&lang=en")})}}</script>\n')
    alt_l = {"ar": url, "en": url_en, "x-default": url} if o["en"] else None
    b = [head(title, desc, me, o["img"], goto + scripts, "ar" if ar else "en", alt_l),
         '<main class="wrap"><article>' if ar else '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">']
    sci_h = f'<span class="sci">{e(o["sci"])}</span>' if o["sci"] else ""
    cap_h = f'<figcaption>{e(o["credit"])}</figcaption>' if o["credit"] else ""
    b.append(f'<div class="kick">{e(o["e"])} {t("الكائنات في شهود", "Creatures on Shuhud")}</div>')
    b.append(f'<h1>{e(full)}</h1><div class="meta">{sci_h}{" · " if o["sci"] and stl else ""}{e(stl)}</div>')
    if o["img"]:
        b.append(f'<figure><img src="{e(o["img"])}" alt="{e(name)}" loading="eager">{cap_h}</figure>')
    if about: b.append(f'<p class="angle">{e(about)}</p>')
    if hab: b.append(f'<h2>{t("أين " + ("تعيش" if fem else "يعيش"), "Where it lives")}</h2><p>{e(hab)}</p>')
    if th: b.append(f'<h2>{t("ما الذي " + ("يهددها" if fem else "يهدده"), "What threatens it")}</h2><p>{e(th)}</p>')
    if pop: b.append(f'<h2>{t("العدد", "Population")}</h2><p>{e(pop)}</p>')
    if ps:
        rows = []
        for q in ps:
            qe = q.get("en") if isinstance(q.get("en"), dict) else {}
            hd, pl = (q["headline"], q.get("place")) if ar else (qe["headline"], qe.get("place"))
            dd = date_of(q)
            rows.append(f'<li><a href="{BASE}{"" if ar else "en/"}p/{short_id(q["id"])}">{e(hd)}</a><small>{e(pl)}{" · " + nice(dd, ar) if dd else ""}</small></li>')
        b.append(f'<h2>{t(("شهاداتها" if fem else "شهاداته") + " في شهود", "Its testimonies on Shuhud")} ({len(ps)})</h2><ul class="rel">' + "".join(rows) + "</ul>")
    if rs:
        b.append(f'<h2>{t("المحميات التي " + ("تعيش" if fem else "يعيش") + " فيها", "Reserves where it lives")}</h2><div class="see">' + "".join(
            f'<a href="{BASE}{"" if ar else "en/"}r/{RS_SLUG.get(r["id"], r["id"])}">🏞️ {e(r["ar"].get("name") if ar else ((r.get("en") or {}).get("name") or r["ar"].get("name")))}</a>' for r in rs) + "</div>")
    if len(qa) >= 2:
        b.append(f'<h2>{t("أسئلة شائعة", "Frequently asked questions")}</h2><div class="faq">' + "".join(f"<h3>{e(q_)}</h3><p>{e(a_)}</p>" for q_, a_ in qa) + "</div>")
    if o["src"]:
        b.append(f'<h2>{t("المصادر", "Sources")}</h2><ul>' + "".join(f'<li><a href="{e(u)}" target="_blank" rel="noopener">{e(n or u)}</a></li>' for n, u, *_ in o["src"]) + "</ul>")
    if ar and o["en"]: b.append(f'<p class="meta"><a href="{url_en}" lang="en" dir="ltr">Read in English →</a></p>')
    if not ar: b.append(f'<p class="meta"><a href="{url}" lang="ar">اقرأ بالعربية ←</a></p>')
    b.append(f'<a class="cta" href="{BASE}{t("s/", "en/s/")}">{t("كل الكائنات في شهود ←", "All creatures on Shuhud →")}</a></article></main>')
    b.append(FOOT if ar else FOOT_EN)
    return "\n".join(b)
sp_files, sp_en_files, sp_rows, sp_rows_en = set(), set(), [], []
os.makedirs("s", exist_ok=True); os.makedirs("en/s", exist_ok=True)
for k, o in sorted(SPI_.items(), key=lambda kv: -len(kv[1]["ps"])):
    if not any(q["id"] in built for q in o["ps"]): continue
    sl = SPSLUG[k]
    with open(f"s/{sl}.html", "w", encoding="utf8") as fh: fh.write(sp_page(k, o, True))
    sp_files.add(sl)
    sp_rows.append(f'<li><a href="{sl}">{e(o["e"])} {e(o["ar"])}</a><small>{e(ST_AR.get(o["st"], ""))}{" · " if o["st"] in ST_AR else ""}{len(o["ps"])} {"شهادة" if len(o["ps"]) != 2 else "شهادتان"}</small></li>')
    if o["en"] and any(isinstance(q.get("en"), dict) and q["en"].get("headline") for q in o["ps"]):
        with open(f"en/s/{sl}.html", "w", encoding="utf8") as fh: fh.write(sp_page(k, o, False))
        sp_en_files.add(sl)
        sp_rows_en.append(f'<li><a href="{sl}">{e(o["e"])} {e(o["en"])}</a><small>{e(ST_EN.get(o["st"], ""))}{" · " if o["st"] in ST_EN else ""}{len(o["ps"])} {"testimony" if len(o["ps"]) == 1 else "testimonies"}</small></li>')
for d_, keep in (("s", sp_files), ("en/s", sp_en_files)):
    for f in glob.glob(f"{d_}/*.html"):
        n = os.path.basename(f)[:-5]
        if n != "index" and n not in keep: os.remove(f)
_salt = {"ar": BASE + "s/", "en": BASE + "en/s/", "x-default": BASE + "s/"}
with open("s/index.html", "w", encoding="utf8") as fh:
    fh.write(head("الكائنات في شهود: من يروي أزمات العالم | شهود", "الكائنات التي تروي شهادات «شهود»: موطن كل منها، ووضعها في القائمة الحمراء، وما يهددها، وشهاداتها.", BASE + "s/", "", "", "ar", _salt)
             + f'<main class="wrap"><article><h1>الكائنات</h1><div class="meta">{len(sp_rows)} كائناً</div><ul class="list">' + "\n".join(sp_rows) + "</ul></article></main>" + FOOT)
with open("en/s/index.html", "w", encoding="utf8") as fh:
    fh.write(head("Creatures on Shuhud: the narrators of the world's crises | Shuhud", "The creatures who narrate Shuhud's testimonies: where each lives, its Red List status, what threatens it, and its testimonies.", BASE + "en/s/", "", "", "en", _salt)
             + f'<main class="wrap"><article lang="en" dir="ltr" style="text-align:left"><h1>Creatures</h1><div class="meta">{len(sp_rows_en)} creatures</div><ul class="list">' + "\n".join(sp_rows_en) + "</ul></article></main>" + FOOT_EN)
with open(SPSLUG_PATH, "w", encoding="utf8") as fh:
    json.dump(SPSLUG, fh, ensure_ascii=False, indent=0)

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

# editorial standards and corrections policy (27 Dec 2026): what the site already does, said plainly
STD_AR = """<h1>معاييرنا التحريرية</h1><p class="meta">آخر تحديث: 28 ديسمبر 2026</p>
<p>«شهود» منصة صحفية مستقلة تقرأ أزمات البشر من زاويتها البيئية. كل شهادة تُروى بصوت كائن يعيش الأزمة، وهذا الصوت أسلوب سردي: الوقائع والأرقام فيها كلها منسوبة إلى مصادر موثّقة، ولا يُنسب إلى الكائن شيء يخالف المعرفة العلمية عنه.</p>
<h2>عملنا الميداني ومصادرنا</h2><p>لا نكتفي بما تنقله وسائل الإعلام. نتعاون مع صحفيين ومصادر في الميدان، ونحصل منهم على معلومات وصور خاصة بـ«شهود»، ونتابع القصة بأنفسنا ونعود إليها حين يستجد فيها شيء.</p><p>ونبدأ من المصدر الأصلي: الدراسة أو التقرير أو البيان نفسه، ونذكره أولاً. ونتحقق من الحدث بمصدرين مستقلين على الأقل، ونقرأ المصادر المحلية بلغة المكان. ونرجع إلى الجهات الرسمية والهيئات العلمية، ولا نعتمد ويكيبيديا مصدراً، بل نعود إلى ما تستند إليه.</p>
<h2>الأرقام</h2><p>نستعمل أحدث رقم متاح، ونذكر تاريخ كل رقم يتغيّر (الضحايا، المساحات، الأعداد) ومصدره. وحين تختلف التقديرات نذكر ذلك.</p>
<h2>الاقتباس</h2><p>لا نضع بين علامتي تنصيص إلا كلاماً قاله صاحبه فعلاً، منقولاً من مصدره، ولا نخترع أقوالاً ولا نعيد صياغتها بين علامتي تنصيص.</p>
<h2>الصور</h2><p>ننشر صوراً خاصة بـ«شهود» يلتقطها متعاونون معنا في الميدان أو يرسلها أصحاب القصة أنفسهم. ونستعمل أيضاً الصور الحرة (الملكية العامة ورخص المشاع الإبداعي التي تسمح بالاستعمال) أو الصور التي أذن أصحابها بنشرها، مع ذكر المصوّر والرخصة، ونكتب «صورة أرشيفية» حين لا تكون الصورة من الحدث نفسه. ولا ننشر صوراً مولّدة أو معدّلة على أنها حقيقية، ولا صور العنف والدماء.</p>
<h2>الاستقلال</h2><p>القرار التحريري لفريق التحرير وحده. لا نتلقى حالياً أي تمويل، وسنعلن أي شراكة أو دعم في صفحة «من نحن». ونستعمل، كأي غرفة أخبار حديثة، أدوات رقمية مساعدة في الرصد والترجمة، منها الذكاء الاصطناعي.</p>
<h2>الأخطاء</h2><p>نصحح أخطاءنا علناً، بحسب <a href="/corrections/">سياسة التصحيح</a>.</p>
<h2>تواصل معنا</h2><p><a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a></p>"""
STD_EN = """<h1>Editorial standards</h1><p class="meta">Last updated: 28 December 2026</p>
<p>Shuhud is an independent journalism platform that reads human crises through their environmental angle. Each testimony is told in the voice of a creature living the crisis. That voice is a narrative device: every fact and figure in it is attributed to documented sources, and nothing is said of the creature that runs against what science knows of it.</p>
<h2>Our field work and sources</h2><p>We do not stop at what the media report. We work with journalists and sources on the ground, who give us information and photos exclusive to Shuhud, and we follow each story ourselves, returning to it when something new happens.</p><p>We start from the original source, the study, report or statement itself, and cite it first. We check each event against at least two independent sources, and read local sources in the local language. We rely on official bodies and scientific institutions. We do not cite Wikipedia; we go back to what it relies on.</p>
<h2>Figures</h2><p>We use the latest figure available, and give the date and source of every figure that changes (casualties, areas, counts). Where estimates differ, we say so.</p>
<h2>Quotations</h2><p>Only words a person actually said, taken from their source, appear in quotation marks. We never invent or paraphrase a quote.</p>
<h2>Images</h2><p>We publish photos exclusive to Shuhud, taken by our contributors in the field or sent by the people in the story. We also use free images (public domain and Creative Commons licences that allow reuse) or images published with their owner's permission, credited with the photographer and licence, and marked "Archive photo" when they do not show the event itself. We never present generated or altered images as real, and we do not publish images of violence or blood.</p>
<h2>Independence</h2><p>Editorial decisions belong to the editorial team alone. We receive no funding at present, and will name any partner or supporter on our About page. Like any modern newsroom, we use digital tools for monitoring and translation, AI among them.</p>
<h2>Mistakes</h2><p>We correct our mistakes openly, under our <a href="/en/corrections/">corrections policy</a>.</p>
<h2>Contact</h2><p><a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a></p>"""
COR_AR = """<h1>سياسة التصحيح</h1><p class="meta">آخر تحديث: 27 ديسمبر 2026</p>
<p>نحرص على الدقة، وحين نخطئ نصحح.</p>
<h2>كيف تبلغنا</h2><p>إن وجدت خطأ في واقعة أو رقم أو اسم أو صورة، راسلنا على <a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a> برابط القطعة وما تراه خطأً، ومصدرك إن وُجد. نقرأ كل رسالة.</p>
<h2>ما نفعله</h2><p>نراجع البلاغ بالعودة إلى المصادر. وإن ثبت الخطأ نصححه في القطعة نفسها بالعربية والإنجليزية في أقرب وقت. وحين يمس التصحيح واقعة أو رقماً جوهرياً نضيف في آخر القطعة ملاحظة «تصحيح» تذكر ما تغيّر وتاريخه. أما الأخطاء اللغوية والإملائية فنصححها بلا ملاحظة.</p>
<h2>المعلومات الأحدث</h2><p>حين يصدر بيان رسمي أو رقم أحدث يغيّر ما نشرناه، نحدّث القطعة وننسب كل رواية إلى صاحبها، ونقول صراحة ما لم يذكره المصدر.</p>
<h2>ما لا نفعله</h2><p>لا نحذف قطعة لنخفي خطأً، ولا نغيّر معنى ما نشرناه بلا إشارة.</p>"""
COR_EN = """<h1>Corrections policy</h1><p class="meta">Last updated: 27 December 2026</p>
<p>We work for accuracy, and when we get something wrong we correct it.</p>
<h2>How to tell us</h2><p>If you find an error in a fact, figure, name or image, write to <a href="mailto:contact@alshuhud.org">contact@alshuhud.org</a> with the link to the piece, what you believe is wrong, and your source if you have one. We read every message.</p>
<h2>What we do</h2><p>We check the report against the sources. If the error is confirmed, we correct the piece itself, in Arabic and English, as soon as we can. When a correction changes a material fact or figure, we add a "Correction" note at the end of the piece saying what changed and when. Spelling and language slips are corrected without a note.</p>
<h2>Newer information</h2><p>When an official statement or a newer figure changes what we published, we update the piece, attribute each account to its source, and say plainly what the source did not state.</p>
<h2>What we do not do</h2><p>We do not delete a piece to hide a mistake, and we do not change the meaning of what we published without saying so.</p>"""
for slug_, t_ar, d_ar, t_en_, d_en_, b_ar, b_en in (
        ("standards", "معاييرنا التحريرية | شهود", "كيف نعمل في «شهود»: المصادر الأصلية، والتحقق من مصدرين، وتاريخ كل رقم، والعمل الميداني والصور الخاصة، والاقتباس الحقيقي، والاستقلال.",
         "Editorial standards | Shuhud", "How Shuhud works: original sources, two-source checks, dated figures, field work and exclusive photos, real quotations and independence.", STD_AR, STD_EN),
        ("corrections", "سياسة التصحيح | شهود", "كيف تبلغ «شهود» بخطأ، وكيف نصححه في القطعة نفسها ونذكر التصحيح وتاريخه.",
         "Corrections policy | Shuhud", "How to report an error to Shuhud, and how we correct it in the piece itself with a dated note.", COR_AR, COR_EN)):
    os.makedirs(slug_, exist_ok=True); os.makedirs("en/" + slug_, exist_ok=True)
    _a = {"ar": BASE + slug_ + "/", "en": BASE + "en/" + slug_ + "/", "x-default": BASE + slug_ + "/"}
    with open(slug_ + "/index.html", "w", encoding="utf8") as fh:
        fh.write(head(t_ar, d_ar, BASE + slug_ + "/", None, _pld(BASE + slug_ + "/"), alt=_a) + '<main class="wrap"><article>' + b_ar + '</article></main>' + FOOT)
    with open("en/" + slug_ + "/index.html", "w", encoding="utf8") as fh:
        fh.write(head(t_en_, d_en_, BASE + "en/" + slug_ + "/", None, _pld(BASE + "en/" + slug_ + "/"), lang="en", alt=_a) + '<main class="wrap"><article lang="en" dir="ltr" style="text-align:left">' + b_en + '</article></main>' + FOOT_EN)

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
if sp_files:
    urls.append(f"  <url><loc>{BASE}s/</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
    urls.append(f"  <url><loc>{BASE}en/s/</loc><lastmod>{today}</lastmod><priority>0.6</priority></url>")
    for sl in sorted(sp_files):
        urls.append(f"  <url><loc>{BASE}s/{sl}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
        if sl in sp_en_files: urls.append(f"  <url><loc>{BASE}en/s/{sl}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>")
for slug_ in ("standards", "corrections"):
    urls.append(f"  <url><loc>{BASE}{slug_}/</loc><lastmod>2026-12-27</lastmod><priority>0.4</priority></url>")
    urls.append(f"  <url><loc>{BASE}en/{slug_}/</loc><lastmod>2026-12-27</lastmod><priority>0.4</priority></url>")
# year in review and agenda (hand-made static pages in 2026/, 2027/ and their en/ copies; this script never writes or deletes them)
for _yp in ("2026/", "en/2026/", "2027/", "en/2027/"):
    if os.path.exists(_yp + "index.html"):
        urls.append(f"  <url><loc>{BASE}{_yp}</loc><lastmod>2027-01-01</lastmod><priority>0.6</priority></url>")
urls.append(f"  <url><loc>{BASE}privacy/</loc><lastmod>2026-12-05</lastmod><priority>0.3</priority></url>")
urls.append(f"  <url><loc>{BASE}en/privacy/</loc><lastmod>2026-12-05</lastmod><priority>0.3</priority></url>")
with open("sitemap.xml", "w", encoding="utf8") as fh:
    fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
# Google News sitemap: pieces of the last 48 hours (27 Dec 2026)
_now = datetime.datetime.now(datetime.timezone.utc)
def _when(p):
    v = str(p.get("createdAt") or "")
    try:
        t = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=datetime.timezone.utc)
    except Exception:
        return None
news = []
for p in items:
    w = _when(p)
    if p["id"] not in built or not w or (_now - w).total_seconds() > 48 * 3600 or w > _now + datetime.timedelta(hours=1): continue
    sid = SHORT[p["id"]]; ts = w.isoformat(timespec="seconds")
    news.append(f"  <url><loc>{BASE}p/{sid}</loc><news:news><news:publication><news:name>شهود</news:name><news:language>ar</news:language></news:publication><news:publication_date>{ts}</news:publication_date><news:title>{e(p['headline'])}</news:title></news:news></url>")
    en_ = p.get("en") if isinstance(p.get("en"), dict) else {}
    if sid in en_files and en_.get("headline"):
        news.append(f"  <url><loc>{BASE}en/p/{sid}</loc><news:news><news:publication><news:name>Shuhud</news:name><news:language>en</news:language></news:publication><news:publication_date>{ts}</news:publication_date><news:title>{e(en_['headline'])}</news:title></news:news></url>")
with open("sitemap-news.xml", "w", encoding="utf8") as fh:
    fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + "\n".join(news) + ("\n" if news else "") + "</urlset>\n")
# the front page: the 20 latest pieces as plain links in the page's own HTML (its cards are drawn by script), between
# <!--latest--> and <!--/latest--> in index.html and reader.html (27 Dec 2026)
_lat = [p for p in items if p["id"] in built][:20]
_la = "".join(f'<li><a href="{BASE}p/{SHORT[p["id"]]}">{e(p["headline"])}</a></li>' for p in _lat)
_le = "".join(f'<li><a href="{BASE}en/p/{SHORT[p["id"]]}">{e((p.get("en") or {}).get("headline"))}</a></li>' for p in _lat if SHORT[p["id"]] in en_files and isinstance(p.get("en"), dict))
_lhtml = (f'<!--latest--><div class="fl-ar" lang="ar"><b>أحدث الشهادات</b><ul>{_la}</ul><a href="{BASE}p/">كل الشهادات ←</a></div>'
          f'<div class="fl-en" lang="en" dir="ltr"><b>Latest testimonies</b><ul>{_le}</ul><a href="{BASE}en/p/">All testimonies →</a></div><!--/latest-->')
# the site's own copies of Wikimedia photos (img/m/ and img/m/s/, made by imgmirror.py): listed in the page so it shows
# them in place of Wikimedia (2 Jan 2027)
try:
    _mir = sorted(f for f in os.listdir("img/m/s") if f.endswith(".jpg") and f[0] != "_" and all(os.path.exists(x) for x in ("img/m/" + f, f"img/m/w/640/{f[:-4]}.webp", f"img/m/w/1080/{f[:-4]}.webp")))
except Exception:
    _mir = []
_mhtml = "<!--mir--><script>window.MIR=new Set(" + json.dumps(_mir, ensure_ascii=False) + ")</script><!--/mir-->"
# the home page's first large photo starts loading with the page itself, in the size that fits the screen (2 Jan 2027). Only on a
# plain home page visit; the sizes are SZ_LEAD and the widths tSet() of the page
_pre = ""
_sec = lambda v: _ts(v).timestamp() if _ts(v) else 0
_new = sorted(items, key=lambda p: (_sec(p.get("createdAt")) or _sec(p.get("eventDate")), _sec(p.get("eventDate"))), reverse=True)
_m = re.fullmatch(r"/_blob/([\w-]+)", str((_new[0] if _new else {}).get("imageUrl") or ""))
if _m and all(os.path.exists(x) for x in (f"media/{_m[1]}.jpg", f"media/t/640/{_m[1]}.webp", f"media/t/1080/{_m[1]}.webp")):
    _pre = ('<script>if(!location.search&&!location.hash&&/^\\/(index\\.html|reader\\.html)?$/.test(location.pathname)){var l=document.createElement("link");l.rel="preload";l.as="image";l.fetchPriority="high";'
            'l.imageSizes="(max-width:520px) 80vw, (max-width:899px) calc(100vw - 34px), 600px";'
            f'l.imageSrcset="/media/t/640/{_m[1]}.webp 640w, /media/t/1080/{_m[1]}.webp 1080w, /media/{_m[1]}.jpg 2000w";document.head.appendChild(l)}}</script>')
_phtml = "<!--lead-->" + _pre + "<!--/lead-->"
for f in ("index.html", "reader.html", "newsroom.html"):
    try:
        t = t0 = open(f, encoding="utf8").read()
        if f != "newsroom.html": t = re.sub(r"<!--lead-->.*?<!--/lead-->", lambda m: _phtml, t, count=1, flags=re.S)
        t2 = t if f == "newsroom.html" else re.sub(r"<!--latest-->.*?<!--/latest-->", lambda m: _lhtml, t, count=1, flags=re.S)
        t2 = re.sub(r"<!--mir-->.*?<!--/mir-->", lambda m: _mhtml, t2, count=1, flags=re.S)
        if t2 != t0:
            open(f, "w", encoding="utf8").write(t2)
    except Exception as _e:
        print("latest list not written in", f, _e)
print(len(sp_files), "creature pages,", len(sp_en_files), "English,", len(news), "news sitemap entries")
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
  _drop={'en','dispatch','figures','sources','impacts','fact','question','cineText','numText'}
  _lite=[{k:v for k,v in p.items() if k not in _drop and not (k=='publishAt' and p.get('id') in _LIVE0)} for p in _all if isinstance(p,dict) and not p.get('_del') and p.get('id') not in SCHEDULED]
  open('data/pieces-lite.json','w',encoding='utf8').write(json.dumps(_lite,ensure_ascii=False,separators=(',',':')))
  # every piece readers have ever seen (never shrinks): such a piece is never hidden again by a publish time
  open('data/published.json','w',encoding='utf8').write(json.dumps(sorted(_LIVE0|{p.get('id') for p in _lite if p.get('id')}),separators=(',',':')))
except Exception as _e:
  print('pieces-lite.json not written:',_e)
