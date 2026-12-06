"""Shared helpers: HTTP session, number parsing, and writing per-store output."""
import csv
import gzip
import json
import os
import re
import time

import requests

DATA = os.environ.get("DATA_DIR", "data")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")

FIELDS = ["product_id", "name", "category", "price", "regular_price", "discount_price",
          "discount_pct", "unit_price", "available", "promo_type", "promo_period"]


def session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Language": "mk,en;q=0.8"})
    return s


def get(s, url, tries=4, **kw):
    for i in range(tries):
        try:
            r = s.get(url, timeout=60, **kw)
            if r.status_code == 200:
                if "charset" not in r.headers.get("content-type", "").lower():
                    r.encoding = "utf-8"
                return r
            if r.status_code in (403, 404):
                r.raise_for_status()
        except requests.HTTPError:
            raise
        except Exception:
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed {url}")


def post(s, url, data, tries=4):
    for i in range(tries):
        try:
            r = s.post(url, data=data, timeout=60)
            if r.status_code == 200:
                return r
        except Exception:
            if i == tries - 1:
                raise
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed POST {url}")


def num(v):
    """'1.299,50 ден.' / '1299.5' / '14 %' -> float or None."""
    if v is None:
        return None
    t = str(v).strip()
    m = re.search(r"-?\d[\d.,\s]*", t)
    if not m:
        return None
    t = m.group(0).replace(" ", "").replace("\xa0", "")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def yes(v):
    t = str(v).strip().lower()
    return 1 if t in ("1", "да", "da", "yes", "true") else 0


def clean(v):
    return re.sub(r"\s+", " ", str(v or "")).strip()


def write_store(chain, store_id, rows):
    d = os.path.join(DATA, chain)
    os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, f"{store_id}.csv.gz"), "wt", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_stores(chain, stores):
    d = os.path.join(DATA, chain)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "stores.json"), "w", encoding="utf-8") as f:
        json.dump(stores, f, ensure_ascii=False, indent=1)
