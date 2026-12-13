"""Offline adapters for a small, single-user demo. No network or credentials."""
import json
from pathlib import Path
from uuid import uuid4
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
STORE = ROOT / 'local' / 'accounts.json'


def scrape():
    doc = BeautifulSoup((ROOT/'directory.html').read_text(), 'html.parser')
    sites = []
    for article in doc.select('article'):
        street, region = article.address.stripped_strings
        city, rest = region.rsplit(',', 1)
        state, zipcode = rest.split()
        sites.append(dict(name=article.h2.get_text(strip=True), street=street,
                          city=city, state=state, zip=zipcode,
                          source='directory.html#'+article['id'],
                          care=[s.get_text(strip=True) for s in article.select('span')]))
    if not sites:
        raise ValueError('Empty directory. Review paused.')
    return sites


def accounts(token):
    return json.loads((STORE if STORE.exists() else ROOT/'seed.json').read_text())


def account(token, ident):
    return next(r for r in accounts(token) if r['id'] == ident)


def unwrap(data):
    return data


def request(token, path='', method='GET', **kwargs):
    rows = accounts(token)
    payload = kwargs['json']
    if method == 'POST':
        row = dict(id=uuid4().hex[:10], account_type='Facility',
                   lifetime_revenue=0, outstanding_ar=0, **payload)
        rows.append(row)
    elif method == 'PATCH':
        row = next(r for r in rows if r['id'] == path.lstrip('/'))
        row.update(payload)
    else:
        raise ValueError('Unsupported operation')
    STORE.parent.mkdir(exist_ok=True)
    temp = STORE.with_suffix('.tmp')
    temp.write_text(json.dumps(rows, indent=2))
    temp.replace(STORE)
    return row
