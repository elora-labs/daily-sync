"""Zur: ceni.zur.mk WordPress admin-ajax returning HTML table rows."""
import sys

from bs4 import BeautifulSoup

from common import clean, get, num, post, session, write_store, write_stores, yes

BASE = "https://ceni.zur.mk/"
AJAX = BASE + "wp-admin/admin-ajax.php"


def stores(s):
    soup = BeautifulSoup(get(s, BASE).text, "html.parser")
    sel = soup.find("select", id="org-list") or soup.find("select")
    out, seen = [], set()
    for o in sel.find_all("option"):
        v = (o.get("value") or "").strip()
        if v and v not in seen:
            seen.add(v)
            out.append({"id": v, "name": clean(o.get_text())})
    return out


def scrape_store(s, sid, limit=500, limit_pages=None):
    rows, page = [], 1
    while True:
        j = post(s, AJAX, {"action": "load_prices_data", "org": sid, "page": page,
                           "search": "", "limit": limit}).json()
        html = (j.get("data") or {}).get("html", "")
        trs = BeautifulSoup(html, "html.parser").find_all("tr")
        n = 0
        for tr in trs:
            td = [clean(x.get_text(" ")) for x in tr.find_all("td")]
            if len(td) < 10:
                continue
            n += 1
            disc = tr.find_all("td")[7]
            strong = disc.find("strong")
            tag = disc.find(class_="discount-tag")
            rows.append({
                "product_id": td[0], "name": td[1].replace("}", "Ќ").replace("{", "ќ"), "price": num(td[2]), "unit_price": td[3],
                "category": "" if td[4] == "/" else td[4], "available": yes(td[5]),
                "regular_price": num(td[6]),
                "discount_price": num(strong.get_text()) if strong else num(td[7]),
                "discount_pct": num(tag.get_text()) if tag else None,
                "promo_type": td[8], "promo_period": td[9].replace("Важи до:", "до").strip(),
            })
        if n < limit or (limit_pages and page >= limit_pages):
            break
        page += 1
    return rows, page


def main(limit_stores=None, limit_pages=None):
    s = session()
    st = stores(s)[:limit_stores]
    for x in st:
        try:
            rows, pages = scrape_store(s, x["id"], limit_pages=limit_pages)
            write_store("zur", x["id"], rows)
            x.update(products=len(rows), pages=pages)
        except Exception as e:
            x["error"] = str(e)[:200]
        print("zur", x["id"], x["name"], x.get("products"), x.get("error", ""), flush=True)
    write_stores("zur", st)


if __name__ == "__main__":
    main(*[int(v) for v in sys.argv[1:]])
