// Watches for new wars and crises the atlas does not list yet (22 Dec 2026, the editor's request).
// Free, no Claude: it counts war headlines per country in the raw RSS headlines feed.mjs already fetches,
// and writes data/conf-watch.json. The editor's copy of the atlas shows the result; nothing is added by itself.
import { readFileSync, writeFileSync } from "node:fs";

const WAR = /\bwar\b|fighting|clashes|air ?strikes?|shelling|offensive|militants?|rebels?|insurgen|\bcoup\b|troops|military operation|ceasefire|truce|massacre|\bkilled\b|حرب|الحرب|اشتباك|قصف|غارة|غارات|معارك|مسلح|متمرد|انقلاب|عملية عسكرية|وقف إطلاق النار|هدنة|مجزرة|قتلى|مقتل/i;
const NOT_WAR = /trade war|price war|tariff war|war on (?:drugs|plastic|waste|cancer)|world war|حرب تجارية|الحرب العالمية|حرب الأسعار|حرب الرسوم/i;
// countries already in the atlas list (CONF ids)
const COVERED = [
  ["gaza", /\bgaza|palestin|west bank|غزة|فلسطين|الضفة الغربية/i],
  ["gulf", /\biran\b|iranian|hormuz|إيران|الإيراني|هرمز/i],
  ["yemen", /yemen|houthi|اليمن|الحوثي/i],
  ["ukraine", /ukrain|أوكرانيا|الأوكراني|كييف/i],
  ["sudan", /(?<!south )\bsudan|darfur|السودان|دارفور|الفاشر/i],
  ["drc", /\bdrc\b|\bdr congo|democratic republic of (?:the )?congo|kivu|\bm23\b|الكونغو الديمقراطية|كيفو/i],
  ["sahel", /\bmali\b|burkina|\bniger\b(?!ia)|\bsahel|مالي|بوركينا|النيجر|الساحل الأفريقي/i],
  ["myanmar", /myanmar|burma|ميانمار|بورما/i],
];
// countries watched for a new crisis: [key, Arabic name, English name, pattern]
const WATCH = [
  ["somalia","الصومال","Somalia",/somali|al-shabaab|الصومال|الشباب المجاهدين/i],
  ["ethiopia","إثيوبيا","Ethiopia",/ethiopia|tigray|amhara|إثيوبيا|تيغراي|أمهرة/i],
  ["southsudan","جنوب السودان","South Sudan",/south sudan|جنوب السودان/i],
  ["eritrea","إريتريا","Eritrea",/eritrea|إريتريا/i],
  ["libya","ليبيا","Libya",/libya|ليبيا|طرابلس الليبية/i],
  ["lebanon","لبنان","Lebanon",/lebanon|hezbollah|لبنان|حزب الله/i],
  ["syria","سوريا","Syria",/syria|سوريا|السوري/i],
  ["iraq","العراق","Iraq",/\biraq|العراق/i],
  ["afghanistan","أفغانستان","Afghanistan",/afghan|taliban|أفغانستان|طالبان/i],
  ["pakistan","باكستان","Pakistan",/pakistan|باكستان/i],
  ["india","الهند","India",/\bindia\b|indian army|kashmir|الهند|كشمير/i],
  ["nigeria","نيجيريا","Nigeria",/nigeria|boko haram|نيجيريا|بوكو حرام/i],
  ["cameroon","الكاميرون","Cameroon",/cameroon|الكاميرون/i],
  ["chad","تشاد","Chad",/\bchad\b|تشاد/i],
  ["car","أفريقيا الوسطى","Central African Republic",/central african republic|أفريقيا الوسطى/i],
  ["mozambique","موزمبيق","Mozambique",/mozambique|cabo delgado|موزمبيق/i],
  ["haiti","هايتي","Haiti",/haiti|هايتي/i],
  ["venezuela","فنزويلا","Venezuela",/venezuela|فنزويلا/i],
  ["colombia","كولومبيا","Colombia",/colombia|كولومبيا/i],
  ["armenia","أرمينيا وأذربيجان","Armenia and Azerbaijan",/armenia|azerbaijan|karabakh|أرمينيا|أذربيجان|قره باغ/i],
  ["taiwan","تايوان","Taiwan",/taiwan|تايوان/i],
  ["korea","شبه الجزيرة الكورية","Korean Peninsula",/north korea|pyongyang|كوريا الشمالية/i],
  ["thailand","تايلاند وكمبوديا","Thailand and Cambodia",/thailand|cambodia|تايلاند|كمبوديا/i],
  ["serbia","البلقان","Balkans",/kosovo|serbia|bosnia|كوسوفو|صربيا|البوسنة/i],
  ["mexico","المكسيك","Mexico",/mexico|cartel|المكسيك/i],
];
const NEW_MIN = 6, NEW_SRC = 3, NEW_DAYS = 3, QUIET_DAYS = 30;
const hash = (s) => { let h = 5381; for (const c of s) h = ((h << 5) + h + c.charCodeAt(0)) | 0; return (h >>> 0).toString(36); };

export function confWatch(raw, path = "data/conf-watch.json", now = Date.now()) {
  let old = {}; try { old = JSON.parse(readFileSync(path, "utf8")); } catch {}
  const hits = new Map((old.hits || []).map((h) => [h.id, h]));
  for (const r of raw) {
    const t = r.t || ""; if (!WAR.test(t) || NOT_WAR.test(t)) continue;
    const cov = COVERED.find(([, re]) => re.test(t)), w = cov ? null : WATCH.find((x) => x[3].test(t));
    if (!cov && !w) continue;
    const id = hash(r.src + "|" + t.toLowerCase().slice(0, 90));
    if (!hits.has(id)) hits.set(id, { id, c: cov ? cov[0] : w[0], cov: !!cov, at: r.at, src: r.src, t: t.slice(0, 160) });
  }
  const keep = [...hits.values()].filter((h) => now - Date.parse(h.at) < 31 * 864e5).sort((a, b) => (a.at < b.at ? 1 : -1)).slice(0, 3000);
  const recent = keep.filter((h) => !h.cov && now - Date.parse(h.at) < NEW_DAYS * 864e5);
  const fresh = WATCH.map(([k, ar, en]) => { const hs = recent.filter((h) => h.c === k), srcs = [...new Set(hs.map((h) => h.src))];
    return { c: k, ar, en, n: hs.length, srcs, ex: hs.slice(0, 3).map((h) => ({ t: h.t, src: h.src, at: h.at })) }; })
    .filter((x) => x.n >= NEW_MIN && x.srcs.length >= NEW_SRC).sort((a, b) => b.n - a.n);
  const since = old.since || new Date(now).toISOString();
  const quiet = now - Date.parse(since) >= QUIET_DAYS * 864e5
    ? COVERED.map(([k]) => ({ conf: k, n: keep.filter((h) => h.cov && h.c === k).length })).filter((x) => x.n === 0) : [];
  const out = { at: new Date(now).toISOString(), since, rule: { min: NEW_MIN, sources: NEW_SRC, days: NEW_DAYS, quietDays: QUIET_DAYS }, new: fresh, quiet, hits: keep };
  writeFileSync(path, JSON.stringify(out));
  console.log("conf-watch: new", fresh.map((x) => x.c + ":" + x.n).join(",") || "-", "quiet", quiet.map((x) => x.conf).join(",") || "-", "hits", keep.length);
  return out;
}
