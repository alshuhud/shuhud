# Topic tags for the static pages (5 Dec 2026, the editor): every piece gets its tags from what it already holds,
# with no Claude and no new field: its category, the countries and regions in its place, and its narrator's group.
# A tag gets a page (tag/<slug>.html and en/tag/<slug>.html) only when MIN pieces share it, so Google sees no thin pages.
import re

MIN = 3

CATS = {
    "المناخ": ("climate", "Climate"), "البحار والمحيطات": ("oceans", "Seas and oceans"), "التلوث": ("pollution", "Pollution"),
    "الحروب والبيئة": ("war", "War and the environment"), "الانقراض": ("extinction", "Extinction"),
    "الطبيعة تتعافى": ("nature-recovers", "Nature recovers"), "الغابات": ("forests", "Forests"), "المياه": ("water", "Water"),
    "كوارث طبيعية": ("natural-disasters", "Natural disasters"), "التقنية والذكاء الاصطناعي": ("tech-ai", "Technology and AI"),
    "الميكروبات والأوبئة": ("microbes", "Microbes and epidemics"), "الطاقة": ("energy", "Energy"),
    "الغذاء والزراعة": ("food-farming", "Food and farming"), "الهجرة والنزوح": ("migration", "Migration and displacement"),
    "المدن": ("cities", "Cities"), "كوارث بشرية": ("human-disasters", "Man-made disasters"),
}

US_STATES = r"California|Florida|Virginia|Nevada|Maryland|Alabama|Oregon|Washington State|Washington|New Hampshire|North Carolina|Texas|Louisiana|Alaska|Arizona|New York|Maine|Georgia \(US\)"
# (slug, Arabic, English, pattern on the English place)
COUNTRIES = [
    ("usa", "الولايات المتحدة", "United States", r"United States|\bUSA?\b|" + US_STATES),
    ("india", "الهند", "India", r"\bIndia\b"), ("uae", "الإمارات", "United Arab Emirates", r"United Arab Emirates|\bUAE\b|Abu Dhabi|Dubai|Sharjah|Umm Al Quwain|Ras Al Khaimah"),
    ("indonesia", "إندونيسيا", "Indonesia", r"Indonesia|Kalimantan|Sumatra|Papua"), ("brazil", "البرازيل", "Brazil", r"Brazil"),
    ("uk", "المملكة المتحدة", "United Kingdom", r"United Kingdom|\bUK\b|London|Norfolk|Kent\b"), ("france", "فرنسا", "France", r"France|French|Brittany"),
    ("australia", "أستراليا", "Australia", r"Australia|New South Wales"), ("algeria", "الجزائر", "Algeria", r"Algeria"),
    ("sudan", "السودان", "Sudan", r"(?<!South )\bSudan\b"), ("south-sudan", "جنوب السودان", "South Sudan", r"South Sudan"),
    ("iraq", "العراق", "Iraq", r"Iraq"), ("syria", "سوريا", "Syria", r"Syria"), ("palestine", "فلسطين", "Palestine", r"Gaza|West Bank|Palestin"),
    ("egypt", "مصر", "Egypt", r"Egypt"), ("oman", "عُمان", "Oman", r"\bOman\b|Musandam"), ("qatar", "قطر", "Qatar", r"Qatar"),
    ("iran", "إيران", "Iran", r"\bIran\b"), ("turkey", "تركيا", "Türkiye", r"Turkey|Türkiye"), ("mauritania", "موريتانيا", "Mauritania", r"Mauritania"),
    ("somalia", "الصومال", "Somalia", r"Somalia"), ("yemen", "اليمن", "Yemen", r"Yemen|Socotra(?! cormorant)"),
    ("saudi-arabia", "السعودية", "Saudi Arabia", r"Saudi"), ("morocco", "المغرب", "Morocco", r"Morocco"), ("tunisia", "تونس", "Tunisia", r"Tunisia"),
    ("lebanon", "لبنان", "Lebanon", r"Lebanon"), ("jordan", "الأردن", "Jordan", r"Jordan"), ("libya", "ليبيا", "Libya", r"Libya"),
    ("kuwait", "الكويت", "Kuwait", r"Kuwait"), ("bahrain", "البحرين", "Bahrain", r"Bahrain"),
    ("mexico", "المكسيك", "Mexico", r"Mexico"), ("canada", "كندا", "Canada", r"Canada|British Columbia|Ontario"),
    ("peru", "بيرو", "Peru", r"Peru"), ("ecuador", "الإكوادور", "Ecuador", r"Ecuador|Gal[aá]pagos"), ("bolivia", "بوليفيا", "Bolivia", r"Bolivia"),
    ("honduras", "هندوراس", "Honduras", r"Honduras"), ("spain", "إسبانيا", "Spain", r"Spain|Mallorca|Catalan|Asturias"),
    ("italy", "إيطاليا", "Italy", r"Italy"), ("netherlands", "هولندا", "Netherlands", r"Netherlands"), ("poland", "بولندا", "Poland", r"Poland"),
    ("finland", "فنلندا", "Finland", r"Finland"), ("ukraine", "أوكرانيا", "Ukraine", r"Ukraine"), ("russia", "روسيا", "Russia", r"Russia|Kamchatka"),
    ("armenia", "أرمينيا", "Armenia", r"Armenia"), ("kazakhstan", "كازاخستان", "Kazakhstan", r"Kazakhstan"),
    ("pakistan", "باكستان", "Pakistan", r"Pakistan"), ("nepal", "نيبال", "Nepal", r"Nepal"), ("bhutan", "بوتان", "Bhutan", r"Bhutan"),
    ("sri-lanka", "سريلانكا", "Sri Lanka", r"Sri Lanka"), ("myanmar", "ميانمار", "Myanmar", r"Myanmar"), ("cambodia", "كمبوديا", "Cambodia", r"Cambodia"),
    ("malaysia", "ماليزيا", "Malaysia", r"Malaysia"), ("south-korea", "كوريا الجنوبية", "South Korea", r"South Korea"),
    ("kenya", "كينيا", "Kenya", r"Kenya"), ("zimbabwe", "زيمبابوي", "Zimbabwe", r"Zimbabwe"), ("dr-congo", "الكونغو الديمقراطية", "DR Congo", r"DR Congo|Democratic Republic of (the )?Congo"),
    ("senegal", "السنغال", "Senegal", r"Senegal"), ("sierra-leone", "سيراليون", "Sierra Leone", r"Sierra Leone"),
    ("china", "الصين", "China", r"China|Tibet"), ("japan", "اليابان", "Japan", r"Japan"),
]
MENA = {"uae", "algeria", "sudan", "iraq", "syria", "palestine", "egypt", "oman", "qatar", "iran", "turkey", "mauritania",
        "somalia", "yemen", "saudi-arabia", "morocco", "tunisia", "lebanon", "jordan", "libya", "kuwait", "bahrain"}
# (slug, Arabic, English, pattern on the English place)
REGIONS = [
    ("gulf", "الخليج", "The Gulf", r"\bthe Gulf\b|Strait of Hormuz|Persian Gulf|Arabian Gulf|Qatar|Abu Dhabi|Umm Al Quwain|Sharjah|Musandam|Qeshm"),
    ("mediterranean", "البحر المتوسط", "The Mediterranean", r"Mediterranean|Alboran"),
    ("antarctica", "القارة القطبية الجنوبية", "Antarctica", r"Antarctic|Southern Ocean"),
    ("arctic", "القطب الشمالي", "The Arctic", r"\bArctic\b"),
    ("amazon", "الأمازون", "The Amazon", r"Amazon|Tap[aá]jos|Par[aá]\b|Rond[oô]nia|Acre\b"),
    ("pacific", "المحيط الهادئ", "The Pacific", r"Pacific"),
]
# narrator groups, matched on the English animal name in this order (first match wins)
GROUPS = [
    ("sharks-fish", "الأسماك والقروش", "Fish and sharks", r"shark|\bray\b|trout|snowtrout|shad|pupfish|sablefish|\beel\b|darter|mahseer|salmon|sturgeon|catfish|tuna|cod\b"),
    ("corals", "المرجان", "Corals", r"coral|acropora"),
    ("felines", "السنوريات", "Big and wild cats", r"cougar|puma|cheetah|tiger|leopard|jaguar|\blion\b|lynx|golden cat|fishing cat|caracal"),
    ("aquatic-mammals", "الثدييات المائية", "Aquatic mammals", r"dolphin|porpoise|whale|dugong|\bseal\b|manatee|otter|desman|walrus"),
    ("bears", "الدببة", "Bears", r"\bbear\b"),
    ("elephants", "الفيلة", "Elephants", r"elephant|tusker"),
    ("primates", "الرئيسيات", "Primates", r"macaque|orangutan|tamarin|gorilla|chimpanzee|monkey|lemur|baboon"),
    ("birds", "الطيور", "Birds", r"stork|shearwater|skylark|nuthatch|cormorant|scaup|sparrow|pitta|robin|swamphen|hoopoe|murre|turnstone|macaw|osprey|bustard|albatross|finch|penguin|\bkite\b|heron|condor|warbler|eagle|falcon|flamingo|owl|vulture|duck|goose|gull|tern|parrot|crane|pelican|ibis"),
    ("reptiles", "الزواحف", "Reptiles", r"turtle|tortoise|iguana|snake|alligator|crocodile|lizard|gecko|viper|cobra"),
    ("amphibians", "البرمائيات", "Amphibians", r"frog|toad|salamander|newt"),
    ("invertebrates", "اللافقاريات", "Invertebrates", r"oyster|earthworm|eisenia|shrimp|prawn|crab|squid|krill|octopus|bee\b|butterfly|insect|jellyfish|mussel|snail|sponge"),
    ("land-mammals", "الثدييات البرية", "Land mammals", r"pika|marten|bison|okapi|\bkob\b|rhino|bilby|koala|squirrel|deer|wolf|\bfox\b|hyena|gazelle|oryx|ibex|giraffe|zebra|hippo|\bbat\b|kangaroo|antelope|pangolin"),
    ("farm-animals", "حيوانات المزارع والبيوت", "Farm animals and pets", r"buffalo|donkey|cattle|\bcow\b|^cat$|\bdog\b|camel|goat|sheep|horse"),
]
KIND_AR = {"cat": "الموضوع", "place": "المكان", "group": "الكائنات"}
KIND_EN = {"cat": "Topic", "place": "Place", "group": "Creatures"}


def tags_of(p):
    """[(kind, slug, ar, en), …] for one piece"""
    en = p.get("en") if isinstance(p.get("en"), dict) else {}
    out = []
    c = CATS.get(str(p.get("category") or "").strip())
    if c:
        out.append(("cat", c[0], str(p["category"]).strip(), c[1]))
    place = str(en.get("place") or "")
    # a place written as "between X and Y" (an ocean patch) is not in X or Y
    place_c = re.sub(r"\bbetween\b.*", "", place) if not re.search(r"United States\s*[–-]\s*Canada", place) else place
    seen = set()
    for slug, ar, en_n, rx in COUNTRIES:
        if re.search(rx, place_c, re.I if slug not in ("usa", "uk") else 0) and slug not in seen:
            seen.add(slug)
            out.append(("place", slug, ar, en_n))
    if seen & MENA:
        out.append(("place", "mena", "الشرق الأوسط وشمال أفريقيا", "Middle East and North Africa"))
    for slug, ar, en_n, rx in REGIONS:
        if re.search(rx, place):
            out.append(("place", slug, ar, en_n))
    name = str(en.get("animalName") or "").strip()
    for slug, ar, en_n, rx in GROUPS:
        if re.search(r"\b(?:" + rx + ")", name, re.I):
            out.append(("group", slug, ar, en_n))
            break
    return out
