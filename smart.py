"""Conservative collector matching and evidence-based asking-price comparisons."""
import re
import statistics
import unicodedata
from html.parser import HTMLParser

def norm(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c)).replace('ł', 'l')

# These are collection-interest limits, not claims about resale value.
PROFILES = [
    (r'\bnokia\s*(n(?:8|9|70|73|76|78|79|80|81|82|85|86|90|91|92|93i?|95|96|97)|e(?:5|6|7|50|51|52|55|60|61i?|63|65|66|70|71|72|75|90))\b', 'Nokia', 'Symbian / classic smartphone', 20),
    (r'\bnokia\s*(3210|3310|3330|3410|3510i?|3650|3660|5100|5110|5200|5210|5220|5230|5300|5310|5500|5510|5610|5700|5800|6100|6101|6103|6110|6111|6120|6131|6151|6210|6230i?|6260|6270|6280|6288|6300|6303i?|6500|6600|6630|6650|6700|6800|6810|6820|7110|7210|7250i?|7270|7280|7360|7370|7373|7380|7390|7500|7600|7610|7650|7710|7900|8110|8210|8310|8800|8850|8890|8910i?|9000|9110|9210|9300|9500|x6|n-gage)\b', 'Nokia', 'Classic Nokia', 12),
    (r'\b(?:sony\s*ericsson|ericsson)\s*((?:[wkcztsp]\d{3,4}[ia]?)|r380|r320|t68i?)\b', 'Sony Ericsson', 'Classic Sony Ericsson', 15),
    (r'\b(?:samsung\s*)?sgh[- ]?([a-z]\d{3,4}[a-z]?)\b', 'Samsung SGH', 'Classic Samsung slider / flip era', 12),
    (r'\bsamsung\s*(?:gt[- ]?)?(s8500|s8530|s8600|i9000|i9001|i9100|i9300|i8190|i9190|i9500|i9505|s5830|s5570|i5500|i5800)\b', 'Samsung', 'Early Android / Bada', 12),
    (r'\b(?:samsung\s*)?(galaxy\s*(?:s\s*(?:1|2|3|4|i{1,3}|iv)(?:\s*mini)?|ace(?:\s*2)?|mini|europa|spica|gio|young))\b', 'Samsung', 'Early Galaxy', 12),
    (r'\bhtc\s*(hero|legend|wildfire(?:\s*s)?|desire(?:\s*(?:hd|z|s|c|x))?|sensation(?:\s*xe)?|hd2|hd7|touch(?:\s*(?:pro|diamond|hd))?|one\s*(?:m7|m8|s|x)|(?:windows\s*phone\s*)?8[ sx]|mozart|trophy|radar|titan)\b', 'HTC', 'Early Android / Windows phone', 12),
    (r'\b(?:nokia\s*)?(lumia\s*(?:520|525|530|550|610|620|625|630|635|640|650|710|720|730|735|800|810|820|830|900|920|925|930|950|1020|1320|1520)(?:\s*xl)?)\b', 'Nokia', 'Windows Phone', 15),
    (r'\b(?:motorola\s*)?(?:razr\s*)?(v3i?|v3xx|v8|v9|milestone(?:\s*2)?)\b', 'Motorola', 'Classic Motorola', 15),
    (r'\b(?:sony\s*)?(xperia\s*(?:x8|x10(?:\s*mini)?|arc(?:\s*s)?|play|neo(?:\s*v)?|mini(?:\s*pro)?|ray|s|p|u|z[123]?(?:\s*compact)?))\b', 'Sony', 'Early Xperia', 12),
]
ACCESSORIES = re.compile(r'\b(etui|case for|cover for|deklas|deklai|baterija|baterie|battery for|ekranas|screen for|display for|instrukcja|instrukcija|dummy|makieta|demonstracin\w*|apsaugin\w*|ladowarka do|charger for)\b')
MODERN = re.compile(r'\b(2017|2018|2019|202[0-9]|5g|replika|replica|reissue|reedycja|reedycje)\b')
BUNDLE = re.compile(r'\b(zestaw|pakiet|bundle|lot of|komplektas|telefonu rinkinys|\d+\s*(?:szt|telefonow))\b')
DANGER = re.compile(r'\b(spuch\w*|swollen|istek\w*|isiput\w*|issiput\w*|puchn\w*)\b')
LITHUANIAN_REPAIR = re.compile(r'\b(remont\w*|restaurav\w*|dalim\w*|isplys\w*|su defekt\w*)\b')
RISK = re.compile(r'\b(na czesci|do naprawy|uszkodz\w*|niespraw\w*|nie dziala|nie wlacza\w*|nie test\w*|nietest\w*|niesprawdz\w*|nie sprawdz\w*|brak mozliwosci sprawdzenia|neveik\w*|netikr\w*|suged\w*|dauzt\w*|untested|not tested|not working|for parts|broken|crack\w*|icloud|activation lock|google lock|frp|locked|bez baterii|be baterijos|no battery|be ekrano|brak wyswietlacza|pekni\w*|peknie\w*)\b')
UNCERTAIN = re.compile(r'\b(nie wiem|stan nieznany|nieznany stan|nie mam do niego baterii|brak tylnej klapki|mozliwy simlock|simlock orange|nezinau|neaisku|unknown condition|not sure|not checked|cannot test|nie mam jak sprawdzic|brak baterii)\b')
WORKING = re.compile(r'\b(sprawny|sprawna|sprawne|dziala|dzialajacy|przetestowany|veikia|veikiantis|patikrintas|working|tested|fully functional|funkcjonuje)\b')

def identify(item):
    title = norm(item['title'])
    if ACCESSORIES.search(title) or MODERN.search(title) or BUNDLE.search(title):
        return None
    if re.search(r'\bnokia\s*(?:3310|8110)\b', title) and re.search(r'\b[34]g\b', title):
        return None
    found = []
    for pattern, brand, family, cap in PROFILES:
        match = re.search(pattern, title)
        if match:
            model = re.sub(r'\s+', ' ', match.group(1)).upper()
            # Avoid ambiguous prefix matches such as Desire 21 or Galaxy S4 cases.
            tail = title[match.end():]
            if re.match(r'\s*(?:\d|lite\b|plus\b|pro\b)', tail):
                continue
            found.append(dict(key=brand + ' ' + model, query=brand + ' ' + model,
                              family=family, collection_cap=cap))
    return found[0] if len(found) == 1 else None

class Description(HTMLParser):
    def __init__(self):
        super().__init__()
        self.description = ''
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'meta' and a.get('name') == 'description':
            self.description = a.get('content', '')

def description(html):
    parser = Description()
    parser.feed(html)
    if not parser.description:
        raise ValueError('Listing description unavailable')
    return parser.description

def preselect(item):
    profile = identify(item)
    if not profile:
        return None
    p = item['price']
    if not 0 < p <= 35 or DANGER.search(norm(item['title'])):
        return None
    item = dict(item, profile=profile)
    item['priority'] = min(3, profile['collection_cap'] / p) + (2 if WORKING.search(norm(item['title'])) else 0)
    return item

def assess(item, desc, comparables):
    """Return a qualified alert or None. Unknown condition requires a stronger discount."""
    profile = item['profile']
    text = norm(item['title'] + ' ' + desc)
    if DANGER.search(text):
        return None
    repair = bool(RISK.search(text) or UNCERTAIN.search(text) or LITHUANIAN_REPAIR.search(text))
    price = item['price']
    if repair and price > 3:
        return None
    prices = []
    for other in comparables:
        op = identify(other)
        if other['id'] != item['id'] and op and op['key'] == profile['key'] and not RISK.search(norm(other['title'])) and 0 < other['price'] <= 200:
            prices.append(other['price'])
    median = statistics.median(prices) if len(prices) >= 4 else None
    working = bool(WORKING.search(text)) and not repair
    discount = 1 - price / median if median else 0
    savings = median - price if median else 0
    bargain = median is not None and discount >= (0.35 if working else 0.55) and savings >= 8
    cheap_collection = working and price <= min(8, profile['collection_cap'] * 0.6) and (median is None or discount >= 0.15)
    cheap_repair = repair and price <= 3 and profile['collection_cap'] >= 12
    if not (bargain or cheap_collection or cheap_repair):
        return None
    score = 50 + (3-price) if repair else (70 + min(20, discount * 25)) if bargain else (65 + (8-price))
    label = 'Repair project' if repair else 'Below comparable asking prices' if bargain else 'Low-cost collection find'
    evidence = f"{profile['key']} · {profile['family']}\n{label}. "
    if median:
        relative = f'{discount:.0%} lower' if discount >= 0 else f'{-discount:.0%} higher'
        evidence += f"Median ask €{median:.2f} across {len(prices)} other matching listings; this ask is {relative}. "
    else:
        evidence += 'Too few matching listings for a market comparison. '
    evidence += 'Seller describes it as working. ' if working else 'Functionality unverified. '
    if repair:
        evidence += 'At most €3 for a repair project; check defects carefully. '
    evidence += 'Shipping and buyer protection are extra. Asking prices do not establish resale value or demand.'
    return dict(item, score=round(score, 1), reason=evidence,
                description=desc[:700], comparison_count=len(prices), median_ask=median)
