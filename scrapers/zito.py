"""Zito: zito.proverkanaceni.mk/?org=<id>&page=N&perPage=M (server-rendered table)."""
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

from common import clean, get, num, session, write_store, write_stores, yes

BASE = "https://zito.proverkanaceni.mk/"


def stores(s, base=BASE):
    soup = BeautifulSoup(get(s, base).text, "html.parser")
    out, seen = [], set()
    for o in soup.find("select", attrs={"name": "org"}).find_all("option"):
        v = (o.get("value") or "").strip()
        if v and v not in seen:
            seen.add(v)
            out.append({"id": v, "name": clean(o.get_text())})
    return out


def scrape_store(s, sid, per_page=200, limit_pages=None, base=BASE):
    # The pager only shows a window of page links, so page until a short or repeated page.
    rows, page, size, prev_first = [], 1, None, None
    while page <= 1000:
        html = get(s, base, params={"page": page, "perPage": per_page, "search": "", "org": sid}).text
        soup = BeautifulSoup(html, "html.parser")
        tb = soup.find("tbody")
        got = []
        for tr in (tb.find_all("tr") if tb else []):
            td = [clean(x.get_text(" ")) for x in tr.find_all("td")]
            if len(td) < 6:
                continue
            td += [""] * (9 - len(td))  # rows without a promotion have only 6 cells
            got.append({
                "product_id": "", "name": td[0], "price": num(td[1]), "unit_price": td[2],
                "category": td[3], "available": yes(td[4]), "regular_price": num(td[5]),
                "discount_price": num(td[6]), "discount_pct": None,
                "promo_type": td[7], "promo_period": td[8],
            })
        if not got or (prev_first and got[0]["name"] == prev_first and len(got) == size):
            break
        prev_first = got[0]["name"]
        rows += got
        size = size or len(got)
        if len(got) < size or (limit_pages and page >= limit_pages):
            break
        page += 1
    return rows, page


def main(limit_stores=None, limit_pages=None, chain="zito", base=BASE):
    s = session()
    st = stores(s, base)[:limit_stores]
    def one(x):
        try:
            rows, pages = scrape_store(session(), x["id"], limit_pages=limit_pages, base=base)
            write_store(chain, x["id"], rows)
            x.update(products=len(rows), pages=pages)
        except Exception as e:
            x["error"] = str(e)[:200]
        print(chain, x["id"], x["name"], x.get("products"), x.get("error", ""), flush=True)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, st))
    write_stores(chain, st)


if __name__ == "__main__":
    main(*[int(v) for v in sys.argv[1:]])
