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
    payload = {'allowed_mentions': {'parse': []}, 'content': 'Retro phone finds · listing prices exclude fees and shipping',
               'embeds': [{'title': i['title'][:256], 'url': i['url'],
                           'description': (f"€{i['price']:.2f}\n" + reason(i) + '\n' + i['details'])[:1200],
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
    state = json.loads(state_path.read_text()) if state_path.exists() else {'seen': [], 'pending': {}}
    seen = set(state['seen'])
    pending = state['pending']
    errors = []
    for index, query in enumerate(config['queries']):
        if index:
            time.sleep(3)
        params = urlencode({'search_text': query, 'price_to': config['price_max'], 'currency': 'EUR', 'order': 'newest_first'})
        try:
            items = parse(retrieve(BASE + '/catalog/3661?' + params))
            print(f'{query}: {len(items)} readable listings')
            for item in items:
                if eligible(item, config) and item['id'] not in seen:
                    pending[item['id']] = item
        except Exception as exc:
            errors.append(query)
            print(f'Search failed: {query} ({type(exc).__name__})')
            break
    findings = sorted(pending.values(), key=lambda i: int(i['id']), reverse=True)
    findings = findings[:2000]
    pending = {item['id']: item for item in findings}
    if dry_run:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    else:
        webhook = os.environ.get('DISCORD_WEBHOOK_URL', '')
        if not webhook:
            raise RuntimeError('DISCORD_WEBHOOK_URL secret is missing.')
        try:
            selected = findings[:config['max_alerts_per_run']]
            for start in range(0, len(selected), 5):
                batch = selected[start:start+5]
                send(webhook, batch)
                print(f'Discord accepted {len(batch)} listing alerts')
                for item in batch:
                    seen.add(item['id'])
                    pending.pop(item['id'], None)
                time.sleep(2)
        finally:
            state_path.parent.mkdir(exist_ok=True)
            temp = state_path.with_suffix('.tmp')
            temp.write_text(json.dumps({'seen': sorted(seen)[-20000:], 'pending': pending}), encoding='utf-8')
            temp.replace(state_path)
    if errors:
        raise RuntimeError('Search failed; check the workflow log. This is not a no-deals result.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    run(json.loads(Path('config.json').read_text(encoding='utf-8')), args.dry_run)
