"""Vero / Džambo: static HTML pages per store, paginated N_1.html, N_2.html, ..."""
import re
import sys

from bs4 import BeautifulSoup

from common import clean, get, num, session, write_store, write_stores, yes

BASE = "https://pricelist.vero.com.mk/"


def stores(s):
    soup = BeautifulSoup(get(s, BASE).text, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=re.compile(r"^\d+_1\.html$")):
        sid = a["href"].split("_")[0]
        if sid in seen:
            continue
        seen.add(sid)
        # Heading text and the address that follows it on the index page.
        block = clean(a.find_parent(["td", "div", "li", "p"]).get_text(" ")) if a.find_parent(["td", "div", "li", "p"]) else clean(a.get_text())
        name = clean(a.get_text()) or block[:40]
        out.append({"id": sid, "name": name, "raw": block[:200]})
    return out


def scrape_store(s, sid, limit_pages=None):
    rows, page, updated = [], 1, None
    while True:
        html = get(s, f"{BASE}{sid}_{page}.html").text
        soup = BeautifulSoup(html, "html.parser")
        if page == 1:
            m = re.search(r"Последно ажурирање:\s*([^<]+)", html)
            updated = clean(m.group(1)) if m else None
        for tr in soup.find_all("tr"):
            td = [clean(x.get_text()) for x in tr.find_all("td")]
            if len(td) != 10:
                continue
            rows.append({
                "product_id": "", "name": td[0], "price": num(td[1]), "unit_price": td[2],
                "available": yes(td[3]), "category": td[4], "regular_price": num(td[5]),
                "discount_price": num(td[6]), "discount_pct": num(td[7]),
                "promo_type": td[8], "promo_period": td[9],
            })
        nxt = soup.find("a", href=f"{sid}_{page + 1}.html")
        if not nxt or (limit_pages and page >= limit_pages):
            break
        page += 1
    return rows, updated, page


def main(limit_stores=None, limit_pages=None):
    s = session()
    st = stores(s)[:limit_stores]
    for x in st:
        try:
            rows, upd, pages = scrape_store(s, x["id"], limit_pages)
            write_store("vero", x["id"], rows)
            x.update(products=len(rows), pages=pages, updated=upd)
        except Exception as e:
            x["error"] = str(e)[:200]
        print("vero", x["id"], x.get("products"), x.get("error", ""), flush=True)
    write_stores("vero", st)


if __name__ == "__main__":
    a = [int(v) for v in sys.argv[1:]]
    main(*a)
