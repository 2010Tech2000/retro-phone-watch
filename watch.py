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
