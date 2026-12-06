"""Spar: JSON API api.prod.spar.mk/api/pricelists-web/<id>/products."""
import sys
from concurrent.futures import ThreadPoolExecutor

from common import get, num, session, write_store, write_stores

API = "https://api.prod.spar.mk/api/pricelists-web"

# Spar names use the old YUSCII 7-bit encoding for Latin letters.
YUSCII = str.maketrans({"@": "Ž", "[": "Š", "\\": "Đ", "]": "Ć", "^": "Č",
                        "`": "ž", "{": "š", "|": "đ", "}": "ć", "~": "č"})


def stores(s):
    out = []
    try:
        j = get(s, API).json()
        data = j.get("data", j) if isinstance(j, dict) else j
        if isinstance(data, list) and data:
            for d in data:
                out.append({"id": str(d["id"]), "name": (d.get("name") or "").translate(YUSCII),
                            "city": d.get("city"), "products_listed": d.get("products_count"),
                            "updated": d.get("updated_at")})
            return out
    except Exception:
        pass
    misses = 0
    for i in range(1, 120):
        try:
            d = get(s, f"{API}/{i}", tries=2).json()["data"]
            out.append({"id": str(d["id"]), "name": (d.get("name") or "").translate(YUSCII),
                        "city": d.get("city"), "products_listed": d.get("products_count"),
                        "updated": d.get("updated_at")})
            misses = 0
        except Exception:
            misses += 1
            if misses > 8:
                break
    return out


def scrape_store(s, sid, per_page=500, limit_pages=None):
    rows, page, size = [], 1, None
    while True:
        j = get(s, f"{API}/{sid}/products", params={"page": page, "per_page": per_page}).json()
        data = j.get("data") or []
        if page == 1 and sid in ("1", 1):
            print("spar meta keys:", [k for k in j if k != "data"], j.get("meta") or j.get("links"), flush=True)
        size = size or len(data)  # server may cap per_page
        for d in data:
            rows.append({
                "product_id": d.get("id"), "name": (d.get("name") or "").translate(YUSCII).strip(),
                "category": (d.get("category") or "").translate(YUSCII),
                "price": num(d.get("sale")), "regular_price": num(d.get("regular")),
                "discount_price": num(d.get("discount_price")), "discount_pct": num(d.get("discount")),
                "unit_price": d.get("unit"), "available": 1 if str(d.get("available")) == "1" else 0,
                "promo_type": d.get("action") or "", "promo_period": d.get("date") or "",
            })
        meta = j.get("meta") or {}
        last = meta.get("last_page") or j.get("last_page")
        if not data or len(data) < size or (last and page >= int(last)):
            break
        if limit_pages and page >= limit_pages:
            break
        page += 1
    return rows, page


def main(limit_stores=None, limit_pages=None):
    s = session()
    st = stores(s)[:limit_stores]
    def one(x):
        try:
            rows, pages = scrape_store(session(), x["id"], limit_pages=limit_pages)
            # Spar lists its whole catalogue (~75k items) per store; only ~10% is in stock.
            avail = [r for r in rows if r["available"]]
            write_store("spar", x["id"], avail)
            x.update(products=len(avail), listed=len(rows), pages=pages)
        except Exception as e:
            x["error"] = str(e)[:200]
        print("spar", x["id"], x.get("products"), x.get("available"), x.get("error", ""), flush=True)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, st))
    write_stores("spar", st)


if __name__ == "__main__":
    main(*[int(v) for v in sys.argv[1:]])
