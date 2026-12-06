"""Ramstore: one static HTML page per store, ramstore.com.mk/marketi/<slug>/."""
import re
import sys

from bs4 import BeautifulSoup

from common import clean, get, num, session, write_store, write_stores, yes

BASE = "https://ramstore.com.mk/marketi/"


def stores(s):
    html = get(s, BASE).text
    out, seen = [], set()
    for slug in re.findall(r"ramstore\.com\.mk/marketi/([a-z0-9-]+)/", html):
        if slug not in seen:
            seen.add(slug)
            out.append({"id": slug, "name": slug.replace("-", " ").title()})
    return out


def scrape_store(s, slug):
    html = get(s, f"{BASE}{slug}/").text
    m = re.search(r"последно ажурирање на цените[^0-9]*([0-9][^<]{4,30})", html, re.I)
    updated = clean(m.group(1)) if m else None
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for tr in soup.find_all("tr"):
        td = [clean(x.get_text(" ")) for x in tr.find_all("td")]
        if len(td) < 6:
            continue
        td += [""] * (10 - len(td))
        # name, sale, unit, description, availability, regular, discount, points, type, period
        rows.append({
            "product_id": "", "name": td[0], "price": num(td[1]), "unit_price": td[2],
            "category": td[3], "available": yes(td[4]), "regular_price": num(td[5]),
            "discount_price": num(td[6]), "discount_pct": None,
            "promo_type": td[8], "promo_period": td[9],
        })
    return rows, updated


def main(limit_stores=None, limit_pages=None):
    s = session()
    st = stores(s)[:limit_stores]
    for x in st:
        try:
            rows, upd = scrape_store(s, x["id"])
            write_store("ramstore", x["id"], rows)
            x.update(products=len(rows), updated=upd)
        except Exception as e:
            x["error"] = str(e)[:200]
        print("ramstore", x["id"], x.get("products"), x.get("updated"), x.get("error", ""), flush=True)
    write_stores("ramstore", st)


if __name__ == "__main__":
    main(*[int(v) for v in sys.argv[1:]])
