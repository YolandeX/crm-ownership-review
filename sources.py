"""Public directory and authenticated CRM reads. No writes in this module."""
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit, quote

import requests
from bs4 import BeautifulSoup

ROOT = "https://analyst-assessment-production.up.railway.app"
API = ROOT + "/api/v1/accounts"


def html(url):
    if urlsplit(url).netloc != urlsplit(ROOT).netloc or not url.startswith(ROOT + "/"):
        raise ValueError("Unexpected site link")
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    return BeautifulSoup(response.content, "html.parser", from_encoding="utf-8")


def community(url):
    page = html(url)
    fields = {dt.get_text(strip=True).lower(): dt.find_next_sibling("dd")
              for dt in page.select("dt")}
    address = list(fields["address"].stripped_strings)
    city, state_zip = address[-1].rsplit(",", 1)
    state, zipcode = state_zip.strip().split()
    care = list(fields["care offerings"].stripped_strings)
    record = dict(name=page.h1.get_text(strip=True), street=" ".join(address[:-1]),
                  city=city.strip(), state=state, zip=zipcode, care=care, source=url)
    if not all(record.values()) or not re.fullmatch(r"\d{5}(-\d{4})?", zipcode):
        raise ValueError("Check source details at " + url)
    return record


def scrape():
    home = html(ROOT + "/")
    count = re.search(r"([\d,]+)\s+communities", home.get_text(" ", strip=True), re.I)
    pages = [ROOT + "/communities"]
    seen, links = set(), set()

    def collect(doc, url):
        for a in doc.select("a[href]"):
            link = urljoin(url, a["href"]).split("#")[0]
            if link.startswith(ROOT + "/communities/") and urlsplit(link).path.strip("/") != "communities":
                links.add(link.split("?")[0].rstrip("/"))
            elif link.startswith(ROOT + "/communities?") and link not in seen:
                pages.append(link)

    collect(home, ROOT + "/")
    while pages:
        page = pages.pop()
        if page in seen:
            continue
        seen.add(page)
        if len(seen) > 100:
            raise ValueError("Directory pagination exceeded safety limit")
        collect(html(page), page)
    if not count or len(links) != int(count[1].replace(",", "")):
        raise ValueError(f"Found {len(links)} links. Check directory against homepage before reviewing.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(community, sorted(links)))


def unwrap(data):
    for key in ("account", "data", "result", "item"):
        if isinstance(data, dict) and isinstance(data.get(key), dict) and not data.get("id"):
            return unwrap(data[key])
    return data


def extract_page(data):
    if isinstance(data, list):
        return data, None
    metadata = data.get("pagination") or data.get("meta") or {}
    total = data.get("total", data.get("total_count", metadata.get("total")))
    for key in ("accounts", "items", "results", "data", "records"):
        value = data.get(key)
        if isinstance(value, list):
            return value, total
        if isinstance(value, dict):
            rows, nested = extract_page(value)
            return rows, total if total is not None else nested
    raise ValueError("Unknown response keys: " + ", ".join(data.keys()))


def request(token, path="", method="GET", **kwargs):
    response = requests.request(method, API + path, timeout=30, allow_redirects=False,
                                headers={"Authorization": "Bearer " + token}, **kwargs)
    if not 200 <= response.status_code < 300:
        raise ValueError(f"{method} accounts{path} returned HTTP {response.status_code}. "
                         "Check the token, account and payload before continuing.")
    return response.json() if response.content.strip() else {}


def account(token, ident):
    return unwrap(request(token, "/" + quote(str(ident), safe="")))


def accounts(token):
    found = {}
    for p in range(1, 101):
        rows, total = extract_page(request(token, params={"page": p, "page_size": 50}))
        for row in rows:
            key = str(row.get("id") or row.get("account_id") or "")
            if not key or key in found:
                raise ValueError("Missing or repeated account ID. Check pagination.")
            found[key] = row
        if total is not None and len(found) == int(total):
            break
        if not rows or (total is None and len(rows) < 50):
            if total is not None:
                raise ValueError("CRM total differs from rows received.")
            break
    else:
        raise ValueError("CRM pagination limit reached")
    if not found:
        raise ValueError("No accounts returned. Creation disabled.")
    sample = next(iter(found.values()))
    if not {"lifetime_revenue", "outstanding_ar", "parent_id", "status"} <= sample.keys():
        with ThreadPoolExecutor(max_workers=3) as pool:
            details = pool.map(lambda k: account(token, k), found)
            return [{**old, **new} for old, new in zip(found.values(), details)]
    return list(found.values())
