"""KAM: daily PDF price list per store, listed by POST /ShopsWeb/LoadShopList."""
import io
import os
import sys

import pdfplumber

from common import clean, get, num, session, write_store, write_stores, yes

BASE = "https://www.kam.com.mk"
LAST_UPDATED = None
DEBUG = os.environ.get("KAM_DEBUG")


def stores(s):
    r = s.post(f"{BASE}/ShopsWeb/LoadShopList", timeout=60,
               headers={"X-Requested-With": "XMLHttpRequest", "Content-Type": "application/json"}, data="{}")
    r.raise_for_status()
    out = []
    for d in r.json():
        f = (d.get("ShopFiles") or [{}])[0]
        out.append({"id": str(d["Id"]), "name": d.get("Name"), "city": d.get("City"),
                    "address": d.get("Address"), "pdf": f.get("RelativePath")})
    return out


HEAD_KEYS = {
    "name": ("назив",), "price": ("продажна",), "unit_price": ("единечна", "единична"),
    "category": ("опис",), "available": ("достапност",), "regular_price": ("редовна",),
    "discount_price": ("попуст", "промотивна"), "promo_type": ("вид",), "promo_period": ("времетраење",),
}


def map_header(row):
    m = {}
    for i, c in enumerate(row):
        t = clean(c).lower()
        for k, keys in HEAD_KEYS.items():
            if k not in m and any(x in t for x in keys):
                m[k] = i
                break
    return m


def parse_pdf(data):
    rows, cols = [], None
    global LAST_UPDATED
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for pi, page in enumerate(pdf.pages):
            for t in page.extract_tables():
                for r in t:
                    if not r or not any(r):
                        continue
                    m = map_header(r)
                    if len(m) >= 4:
                        cols = m
                        # "Промотивна или попустна цена" spans 3 sub-columns: price, type, period
                        if "discount_price" in cols and len(r) >= cols["discount_price"] + 3:
                            cols.setdefault("promo_type", cols["discount_price"] + 1)
                            cols.setdefault("promo_period", cols["discount_price"] + 2)
                        if DEBUG and pi == 0:
                            print("KAM header", r, cols)
                        continue
                    if not cols:
                        if DEBUG and pi == 0:
                            print("KAM pre-header row", r)
                        continue
                    g = lambda k: clean(r[cols[k]]) if k in cols and cols[k] < len(r) else ""
                    if not g("name") or (g("price") == "" and "цена" in g("name").lower()):
                        continue
                    rows.append({
                        "product_id": "", "name": g("name"), "price": num(g("price")),
                        "unit_price": g("unit_price"), "category": g("category"),
                        "available": yes(g("available")) if "available" in cols else 1,
                        "regular_price": num(g("regular_price")), "discount_price": num(g("discount_price")),
                        "discount_pct": None, "promo_type": g("promo_type"), "promo_period": g("promo_period"),
                    })
            if pi == 0:
                import re
                mm = re.search(r"ажурирање на цените:\s*([0-9.]+ [0-9:]+\s*[AP]M)", page.extract_text() or "")
                LAST_UPDATED = mm.group(1) if mm else None
            if DEBUG and pi == 0:
                print("KAM page0 text:", (page.extract_text() or "")[:1500])
    return rows


def main(limit_stores=None, limit_pages=None):
    s = session()
    st = stores(s)[:limit_stores]
    for x in st:
        try:
            if not x["pdf"]:
                raise RuntimeError("no pdf today")
            data = get(s, f"{BASE}/{x['pdf']}").content
            rows = parse_pdf(data)
            write_store("kam", x["id"], rows)
            x.update(products=len(rows), pdf_kb=len(data) // 1024, updated=LAST_UPDATED)
        except Exception as e:
            x["error"] = str(e)[:200]
        print("kam", x["id"], x["name"], x.get("products"), x.get("error", ""), flush=True)
    write_stores("kam", st)


if __name__ == "__main__":
    main(*[int(v) for v in sys.argv[1:]])
