"""Public Vinted catalogue watcher. Python standard library only."""
import argparse
import json
import os
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import smart

BASE = 'https://www.vinted.lt'

class Catalogue(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images, self.links = {}, {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        match = re.fullmatch(r'product-item-id-(\d+)--image--img', a.get('data-testid', ''))
        if tag == 'img' and match:
            self.images[match[1]] = a.get('alt', '')
        href = a.get('href', '')
        match = re.match(r'/items/(\d+)', href)
        if tag == 'a' and match:
            self.links[match[1]] = urljoin(BASE, href.split('?')[0])

def parse(html):
    page = Catalogue()
    page.feed(html)
    result = []
    for ident, alt in page.images.items():
        amounts = re.findall(r'(\d+(?:[.,]\d{1,2})?)\s*€', alt)
        if ident not in page.links or not amounts:
            continue
        title = re.split(r', (?:prekių ženklas|būklė|modelis):', alt)[0]
        result.append(dict(id=ident, title=title, price=float(amounts[0].replace(',', '.')),
                           details=alt, url=page.links[ident]))
    if not result and not any(s in html.lower() for s in ['neradome', 'no results', 'nieko nerasta']):
        raise RuntimeError('Catalogue did not contain readable listings; access or page layout may have changed.')
    return result

def retrieve(url):
    req = Request(url, headers={'User-Agent': 'RetroPhoneWatch/1.0', 'Accept-Language': 'lt-LT'})
    # HTTP errors, challenges and rate limits fail the run; no bypass attempts.
    with urlopen(req, timeout=40) as response:
        return response.read(12_000_000).decode('utf-8')

def reason(item):
    if item.get('reason'):
        return item['reason']
    title = item['title'].lower()
    risks = [s for s in ['na części', 'uszkodz', 'neveik', 'untested', 'broken', 'simlock', 'icloud', 'locked'] if s in title]
    text = 'Collection candidate under your €35 listing cap.'
    if item['price'] <= 10:
        text += ' Low entry price; fees and shipping may be a large part of the total.'
    if risks:
        text += ' Check condition/locks: ' + ', '.join(risks) + '.'
    return text + ' Resale margin and demand are unverified.'

def eligible(item, config):
    if not 0 < item['price'] <= config['price_max']:
        return False
    title = item['title'].lower()
    return not any(word in title for word in config['exclude_title'])

def send(webhook, items):
    parsed = urlsplit(webhook)
    if parsed.scheme != 'https' or parsed.hostname != 'discord.com' or not parsed.path.startswith('/api/webhooks/'):
        raise ValueError('Expected an HTTPS Discord channel webhook.')
    payload = {'allowed_mentions': {'parse': []}, 'content': 'Selected retro phone finds · ranked for collection interest and price',
               'embeds': [{'title': i['title'][:256], 'url': i['url'],
                           'description': (f"€{i['price']:.2f}\n" + reason(i) + '\nSeller text: ' + i.get('description', i['details'])[:300])[:1200],
                           'color': 0x008B83} for i in items]}
    req = Request(webhook, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'RetroPhoneWatch/1.0 (Discord webhook notifications)'}, method='POST')
    try:
        with urlopen(req, timeout=30) as response:
            response.read()
    except HTTPError as exc:
        code = None
        try:
            data = json.loads(exc.read(4096))
            code = data.get('code') if isinstance(data, dict) else None
        except Exception:
            pass
        raise RuntimeError(f'Discord HTTP {exc.code}, API code {code if isinstance(code, int) else 0}; findings remain pending.') from None
    except Exception:
        # Never print exception URLs: they may contain the webhook secret.
        raise RuntimeError('Discord delivery failed; findings remain pending.') from None

def run(config, dry_run=False):
    state_path = Path('data/state.json')
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    seen = set(state.get('seen', []))
    # Old unranked backlog is deliberately discarded. Only current results are assessed.
    market = state.get('market', {})
    descriptions = state.get('descriptions', {})
    reviewed = state.get('reviewed', {})
    now = time.time()
    all_items = {}
    request_count = 0

    def fetch(url):
        nonlocal request_count
        if request_count:
            time.sleep(3)
        request_count += 1
        return retrieve(url)

    def search(query, capped=True):
        params = {'search_text': query, 'currency': 'EUR', 'order': 'newest_first'}
        if capped:
            params['price_to'] = config['price_max']
        return parse(fetch(BASE + '/catalog/3661?' + urlencode(params)))

    for query in config['queries']:
        items = search(query)
        print(f'{query}: {len(items)} readable listings')
        for item in items:
            previous = reviewed.get(item['id'], {})
            recently_rejected = previous.get('price') == item['price'] and now - previous.get('time', 0) < 43200
            if eligible(item, config) and item['id'] not in seen and not recently_rejected:
                all_items[item['id']] = item
    candidates = [matched for item in all_items.values() if (matched := smart.preselect(item))]
    candidates.sort(key=lambda i: (i['priority'], int(i['id'])), reverse=True)
    # Spread the inspection budget across families rather than letting cheap parts
    # for a single brand consume every description check.
    groups = {}
    for candidate in candidates:
        groups.setdefault(candidate['profile']['family'], []).append(candidate)
    diversified = []
    while any(groups.values()):
        for group in groups.values():
            if group:
                diversified.append(group.pop(0))
    selected = []
    comparison_requests = 0
    for item in diversified[:config.get('max_descriptions_per_run', 16)]:
        ident = item['id']
        cached = descriptions.get(ident)
        if cached and now - cached['time'] < 21600:
            desc = cached['text']
        else:
            try:
                desc = smart.description(fetch(item['url']))
            except HTTPError as exc:
                if exc.code not in (404, 410):
                    raise
                reviewed[ident] = {'time': now, 'price': item['price']}
                continue
            except ValueError:
                reviewed[ident] = {'time': now, 'price': item['price']}
                continue
            descriptions[ident] = {'time': now, 'text': desc}
        # Avoid spending a comparison request on obvious defects above the repair limit.
        text = smart.norm(item['title'] + ' ' + desc)
        if smart.DANGER.search(text) or ((smart.RISK.search(text) or smart.UNCERTAIN.search(text) or smart.LITHUANIAN_REPAIR.search(text)) and item['price'] > 3):
            reviewed[ident] = {'time': now, 'price': item['price']}
            continue
        key = item['profile']['key']
        cached = market.get(key)
        comparables = []
        if cached and now - cached['time'] < 43200:
            comparables = cached['items']
        elif comparison_requests < config.get('max_comparisons_per_run', 6):
            comparables = search(item['profile']['query'], capped=False)
            market[key] = {'time': now, 'items': comparables}
            comparison_requests += 1
        assessed = smart.assess(item, desc, comparables)
        if assessed:
            selected.append(assessed)
        else:
            reviewed[ident] = {'time': now, 'price': item['price']}
    selected.sort(key=lambda i: (i['score'], int(i['id'])), reverse=True)
    # At most one repair project, after higher-confidence working-phone finds.
    repair_count = 0
    findings = []
    for item in selected:
        if item['reason'].find('Repair project') >= 0:
            repair_count += 1
            if repair_count > 1:
                continue
        findings.append(item)
        if len(findings) >= config.get('max_alerts_per_run', 3):
            break
    print(f"Screened {len(all_items)} unseen listings; {len(candidates)} collectible model matches; {len(findings)} selected alerts")
    if dry_run:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
        return
    webhook = os.environ.get('DISCORD_WEBHOOK_URL', '')
    if not webhook:
        raise RuntimeError('DISCORD_WEBHOOK_URL secret is missing.')
    try:
        for item in findings:
            send(webhook, [item])
            seen.add(item['id'])
            print(f"Discord accepted selected find: {item['profile']['key']} (score {item['score']})")
            time.sleep(2)
    finally:
        state_path.parent.mkdir(exist_ok=True)
        temp = state_path.with_suffix('.tmp')
        descriptions = {k:v for k,v in descriptions.items() if now - v['time'] < 21600}
        market = {k:v for k,v in market.items() if now - v['time'] < 43200}
        reviewed = {k:v for k,v in reviewed.items() if now - v['time'] < 43200}
        temp.write_text(json.dumps({'seen': sorted(seen)[-20000:], 'pending': {},
                                   'market': market, 'descriptions': descriptions, 'reviewed': reviewed}), encoding='utf-8')
        temp.replace(state_path)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    run(json.loads(Path('config.json').read_text(encoding='utf-8')), args.dry_run)
