# Builds newsroom.html (the editor's standalone app, pass it as argv[2]) and the public index.html/reader.html from the shared page source (shuhud.html).
import re,sys,time,json
src=open(sys.argv[1],encoding='utf8').read()
import re as _re
# the /_blob/ font copies exist only in the Claude version; on the site they were three 404s on every visit before /fonts/ (17 Dec 2026)
src=_re.sub(r'url\("/_blob/[0-9a-f]+"\) format\("woff2"\),','',src)
src=re.sub(r'<link rel="apple-touch-icon"[^>]*>\n?','',src); src=re.sub(r'<link rel="icon"[^>]*>\n?','',src)
head='''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="شهود"><meta name="theme-color" content="#0b1712">
<link rel="manifest" href="manifest.webmanifest"><link rel="apple-touch-icon" sizes="180x180" href="/icon-180.png"><link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" type="image/png" sizes="96x96" href="/icon-96.png"><link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">
<script>/* the pieces start downloading with the page itself, not after it; the home page first draws from pieces-lite.json (cards only, ~50 KB instead of ~530 KB), then the full file replaces it (19 Dec 2026: the slow route to Istanbul left "gathering around the fire" for a while) */window.__pf={};var __g=function(f){return fetch("/"+f+"?t="+Date.now(),{cache:"no-store"}).then(function(r){return r.ok?r.json():null}).catch(function(){return null})};try{var __en=false;try{__en=localStorage.getItem("shuhud-lang")==="en"}catch(e){}var __lite=!/[?&](p|r|x|mg|lang)=/.test(location.search)&&!/^#p/.test(location.hash)&&!__en;window.__pf["data/pieces-gh.json"]=__g("data/pieces-gh.json");if(__lite)window.__pfLite=__g("data/pieces-lite.json");else window.__pf["data/pieces.json"]=__g("data/pieces.json")}catch(e){}</script>
<script>/* phones: the radar strip and the install button keep their place while the page loads, so nothing jumps (2 Jan 2027) */(function(){var c=document.documentElement.classList;c.add("w-rd");setTimeout(function(){c.remove("w-rd")},10000);if(!(matchMedia("(display-mode: standalone)").matches||navigator.standalone))c.add("w-in");try{var q=/[?&]lang=([a-z]+)/.exec(location.search);if((q?q[1]:localStorage.getItem("shuhud-lang"))==="en")c.add("w-en")}catch(e){}if(document.fonts&&document.fonts.addEventListener){c.add("w-ft");var f=function(){c.remove("w-ft")};document.fonts.addEventListener("loadingdone",function(){var y=0,n=0;document.fonts.forEach(function(x){if(/Plex Sans/.test(x.family)){if(x.status==="loaded")y++;if(x.status==="loading")n++}});if(y&&!n)f()});setTimeout(f,10000)}})()</script>
<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>
</head><body>
'''
BUILD=str(int(time.time()))
open('version.txt','w').write(BUILD)
# the Wikimedia copies list and the first photo's early start are written by scripts/pages.py: a new build keeps the last ones (2 Jan 2027)
def _keep(tag):
  try:m=re.search(f'<!--{tag}-->.*?<!--/{tag}-->',open('index.html',encoding='utf8').read(),re.S);return m.group(0) if m else f'<!--{tag}--><!--/{tag}-->'
  except OSError:return f'<!--{tag}--><!--/{tag}-->'
LEAD,MIRB=_keep('lead'),_keep('mir')
assert src.count('<!--mir--><!--/mir-->')==1
src=src.replace('<!--mir--><!--/mir-->',MIRB)
src=src.replace('\n<script>\n','\n<script>if(/[?&]dbg/.test(location.search))(function(){var L=[];function sh(m){L.push(m);var b=document.getElementById("dbgbox");if(!b){b=document.createElement("pre");b.id="dbgbox";b.style.cssText="position:fixed;left:0;right:0;bottom:0;z-index:99999;max-height:50vh;overflow:auto;margin:0;padding:10px;background:#300;color:#fff;font:12px/1.4 monospace;white-space:pre-wrap;direction:ltr;text-align:left";(document.body||document.documentElement).appendChild(b)}b.textContent=L.join("\\n")}window.addEventListener("error",function(e){sh("ERR: "+e.message+" @"+(e.filename||"").split("/").pop()+":"+e.lineno+":"+e.colno)});window.addEventListener("unhandledrejection",function(e){sh("REJ: "+(e.reason&&(e.reason.stack||e.reason.message)||e.reason))});setTimeout(function(){sh("t+8s status="+((document.getElementById("status")||{}).textContent||"")+" m="+window.__m+" rs="+document.readyState+" local="+!!window.SHUHUD_STANDALONE+" claude="+!!window.claude+" UA="+navigator.userAgent)},8000)})()</script><script>window.SHUHUD_BUILD="'+BUILD+'"</script>\n<script src="local.js?v='+BUILD+'"></script>\n<script>\n',1)
_k=src.find('<script src="local.js');_a,_b=src[:_k],src[_k:].split('\n');_n=0;_last=-999
for _i,_l in enumerate(_b):
  if _i==2:_b[_i]='window.__m="start";'+_l
  elif _l.startswith('function ') and _i-_last>150:_n+=1;_last=_i;_b[_i]='window.__m='+str(_n)+';'+_l
src=_a+'\n'.join(_b)
src=src.replace('\napplyStatic();renderCats();','\nwindow.__m="end";applyStatic();renderCats();',1)
open(sys.argv[2],'w',encoding='utf8').write(head.replace('</head>','<meta name="robots" content="noindex,nofollow"><link rel="canonical" href="https://alshuhud.org/">\n<meta property="og:type" content="website"><meta property="og:site_name" content="شهود · Shuhud"><meta property="og:title" content="شهود · Shuhud | أزمات البشر كما تعيشها الكائنات الأخرى"><meta property="og:url" content="https://alshuhud.org/"><meta property="og:image" content="https://alshuhud.org/og.jpg"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://alshuhud.org/og.jpg">\n</head>')+src+'\n</body></html>\n')
# reader page: the same page with no newsroom and no controls, for the public
BASE="https://alshuhud.org/"
DESC_AR="شهود: منصة صحفية بالعربية والإنجليزية تروي أزمات العالم من زاويتها البيئية بلسان الكائنات التي تعيشها، من الحروب والتلوث إلى الجفاف والزلازل، مع الأرقام ومصادرها."
def _ld(f):
  try: return json.load(open(f,encoding='utf8'))
  except Exception: return []
SAME=json.dumps(list(dict.fromkeys(str(x["url"]).strip() for f in ("data/partners.json","data/partners-gh.json") for x in _ld(f) if isinstance(x,dict) and x.get("type")=="social" and x.get("platform") not in ("email","web","whatsapp") and str(x.get("url","")).startswith("http"))))
DESC_EN="Shuhud: Human crises, as the other species live them. An Arabic-English journalism platform telling the world's crises from their environmental side, in the voices of the species living them."
seo=f'''<title>شهود · Shuhud | أزمات البشر كما تعيشها الكائنات الأخرى</title>
<meta name="description" content="{DESC_AR}"><link rel="canonical" href="{BASE}"><meta name="robots" content="index,follow">
<meta property="og:type" content="website"><meta property="og:site_name" content="شهود · Shuhud"><meta property="og:title" content="شهود · Shuhud | أزمات البشر كما تعيشها الكائنات الأخرى"><meta property="og:description" content="{DESC_AR}"><meta property="og:url" content="{BASE}"><meta property="og:image" content="{BASE}og.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="ar_AR"><meta property="og:locale:alternate" content="en_GB">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="شهود · Shuhud"><meta name="twitter:description" content="{DESC_EN}"><meta name="twitter:image" content="{BASE}og.jpg">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"NewsMediaOrganization","name":"شهود","alternateName":"Shuhud","url":"{BASE}","logo":"{BASE}icon-512.png","description":"{DESC_EN}","inLanguage":["ar","en"],"email":"contact@alshuhud.org","sameAs":{SAME}}}</script>
'''
# Cloudflare Web Analytics (free, no cookies): public pages only, not newsroom.html
CFWA="""<!-- Cloudflare Web Analytics (the editor's own devices skip it after visiting ?me=1 once; ?me=0 undoes it) --><script>(function(){try{var q=location.search;if(/[?&]me=1(&|$)/.test(q))localStorage.setItem("shuhud-me","1");if(/[?&]me=0(&|$)/.test(q))localStorage.removeItem("shuhud-me");if(localStorage.getItem("shuhud-me"))return}catch(e){}var s=document.createElement("script");s.defer=true;s.src="https://static.cloudflareinsights.com/beacon.min.js";s.setAttribute("data-cf-beacon",'{"token": "729a651c282448f48d9b144cfcefabd8"}');document.head.appendChild(s)})();</script><!-- End Cloudflare Web Analytics -->\n"""
rhead=head.replace('href="manifest.webmanifest"','href="reader.webmanifest"').replace('</head>',LEAD+seo+CFWA+'</head>')
rsrc=src.replace('<script>window.SHUHUD_BUILD=','<script>window.SHUHUD_READER=true;window.SHUHUD_BUILD=',1).replace('<title>شهود</title>','',1)
# the public page carries none of the newsroom's tools: their markup is cut out, and lookups of the removed elements get a harmless stand-in
CUT_IDS = set()
def cut(html, tag, attr):
    i = html.find(attr)
    if i < 0: return html
    a = html.rfind('<'+tag, 0, i)
    depth, j = 0, a
    rx = re.compile(r'<(/?)'+tag+r'\b[^>]*>')
    for m in rx.finditer(html, a):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            CUT_IDS.update(re.findall(r'\bid="([\w-]+)"', html[a:m.end()]))
            return html[:a] + html[m.end():]
    return html
for tag, attr in (('section','id="v-track"'),('section','id="v-desk"'),('div','id="gh-box"'),('div','id="media-add"'),('div','id="s-form"'),('div','id="p-form"'),('div','id="studio"'),
                  ('button','id="media-add-btn"'),('button','id="gh-link"'),('button','id="gh-unlink"'),('button','id="s-add-btn"'),('button','id="p-add-btn"'),
                  ('div','id="run-live"'),('div','id="dist-live"'),('section','id="v-guide"'),('a','role="tab" href="#guide" data-view="guide"'),('a','role="tab" href="#track" data-view="track"'),('a','role="tab" href="#desk" data-view="desk"')):
    rsrc = cut(rsrc, tag, attr)
NIL = 'const __nil=new Proxy(function(){},{get:(t,k)=>k===Symbol.iterator?()=>[][Symbol.iterator]():k===Symbol.toPrimitive?()=>"":k==="then"?undefined:k==="length"?0:(k==="hidden"||k==="disabled")?true:["value","textContent","innerHTML","innerText","src","href","className"].includes(k)?"":["files","options","children"].includes(k)?[]:__nil,set:()=>true,apply:()=>__nil});\nconst __CUT=new Set(%s);\nconst $=s=>{const e=document.querySelector(s);if(e)return e;const m=/^#([\\w-]+)/.exec(s);return m&&__CUT.has(m[1])?__nil:null};'
assert rsrc.count('const $=s=>document.querySelector(s);')==1
rsrc = rsrc.replace('const $=s=>document.querySelector(s);', NIL.replace('%s', json.dumps(sorted(CUT_IDS))), 1)
# and the wording of the newsroom-only labels (API key, GitHub token, studio, desk) is blanked in its translations
rsrc = re.sub(r'\b((?:key|gh|st|desk|nav(?:Desk|Track|Guide)|run)[A-Z]\w*|keyLbl|ghLbl):"(?:[^"\\]|\\.)*"', r'\1:""', rsrc)
# the atlas land map (~54 KB) is read only when the atlas opens: the public page loads it then from data/atlas-land.json (2 Jan 2027)
_al=re.search(r'\nconst ATLAS_LAND=(\{.*?\});\n',rsrc,re.S)
_ap='Promise.all([atLoadLibs(),atLoadAlerts(),atLoadWatch()])'
if _al and rsrc.count(_ap)==1:
  open('data/atlas-land.json','w',encoding='utf8').write(_al.group(1))
  rsrc=rsrc.replace(_al.group(0),'\nlet ATLAS_LAND=null;\n',1).replace(_ap,'Promise.all([atLoadLibs().then(ok=>!ok||ATLAS_LAND?ok:fetch("/data/atlas-land.json?v="+window.SHUHUD_BUILD).then(r=>r.json()).then(j=>{ATLAS_LAND=j;return ok}).catch(()=>false)),atLoadAlerts(),atLoadWatch()])',1)
else: print('WARNING: atlas land map left inline (pattern not found)')
# code the public page can never reach (studio, newsroom) is replaced by empty stubs: scripts/strip_public.js (2 Jan 2027)
import subprocess as _sp
try:
  _r=_sp.run(['node','scripts/strip_public.js'],input=rsrc,capture_output=True,text=True,timeout=120)
  if _r.returncode==0 and len(_r.stdout)>len(rsrc)//2: rsrc=_r.stdout;print(_r.stderr.strip())
  else: print('WARNING: strip_public failed, public page keeps all code:',_r.stderr[-400:])
except Exception as _e: print('WARNING: strip_public not run:',_e)
# the public page is the site's front page (alshuhud.org/); reader.html stays for old links
# the «latest testimonies» block for search engines is written by scripts/pages.py: a new build keeps the last one too (2 Jan 2027)
if rsrc.count('<!--latest--><!--/latest-->')==1: rsrc=rsrc.replace('<!--latest--><!--/latest-->',_keep('latest'))
for f in ('index.html','reader.html'):open(f,'w',encoding='utf8').write(rhead+rsrc+'\n</body></html>\n')

# reserves: the RESERVES list of the page is saved as data/reserves.json, from which scripts/pages.py
# builds one page per reserve (r/<name>.html) for search engines
import subprocess
_m=re.search(r'const RESERVES=(\[.*?\n\]);',src,re.S)
if _m:
  try:
    _j=subprocess.run(['node','-e','process.stdout.write(JSON.stringify(eval(require("fs").readFileSync(0,"utf8"))))'],input=_m.group(1),capture_output=True,text=True,timeout=30).stdout
    _d=json.loads(_j) if _j else None
    if isinstance(_d,list) and _d:
      _ord=re.search(r'const RS_ORDER=(\[[^\]]*\])',src)
      _o=json.loads(_ord.group(1)) if _ord else []
      _d.sort(key=lambda r:_o.index(r['id']) if r['id'] in _o else 99)
      open('data/reserves.json','w',encoding='utf8').write(json.dumps(_d,ensure_ascii=False,indent=1))
  except Exception as _e: print('reserves.json not written:',_e)

# species cards: ROSTER, ROSTER_EN, SPX (scientific name, Red List status) and EXTRA of the page are saved as
# data/species-cards.json, from which scripts/pages.py builds one page per creature (s/<name>.html) (27 Dec 2026)
try:
  _sc={}
  for _k,_rx in (("ROSTER",r'const ROSTER=(\{.*?\n\});'),("ROSTER_EN",r'const ROSTER_EN=(\{.*?\});\n'),("SPX",r'const SPX=(\{.*?\});\n'),("EXTRA",r'const EXTRA=(\{.*?\n\});')):
    _m=re.search(_rx,src,re.S)
    if not _m: raise ValueError(_k+' not found')
    _j=subprocess.run(['node','-e','process.stdout.write(JSON.stringify(eval("("+require("fs").readFileSync(0,"utf8")+")")))'],input=_m.group(1),capture_output=True,text=True,timeout=30).stdout
    _sc[_k]=json.loads(_j)
  open('data/species-cards.json','w',encoding='utf8').write(json.dumps(_sc,ensure_ascii=False,indent=1))
except Exception as _e: print('species-cards.json not written:',_e)

# extinctions: EXT_MASS / EXT_HUMAN / EXT_SIXTH of the page are saved as data/extinct.json for scripts/pages.py (x/ and en/x/)
try:
  _mm={}
  for _k in ("EXT_MASS","EXT_HUMAN","EXT_SIXTH"):
    _m=re.search(r'const '+_k+r'=(.*?);\n',src,re.S)
    if _m:_mm[_k]=json.loads(_m.group(1))
  if len(_mm)==3:open('data/extinct.json','w',encoding='utf8').write(json.dumps(_mm,ensure_ascii=False,indent=1))
except Exception as _e: print('extinct.json not written:',_e)
