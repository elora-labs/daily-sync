"""Keep a price history: one baseline of every price, then only what changed each day.

usage: history.py <prev_data_dir> <new_data_dir> <history_dir> [YYYY-MM-DD]

history_dir/
  baseline/<date>/<chain>.csv.gz   every row on the first day (written once, when no baseline exists)
  days/<YYYY>/<MM>/<date>/<chain>.csv.gz
      rows whose price, regular price, discount price or promotion changed since the previous
      snapshot, plus products that appeared ("new") or disappeared ("gone") in a store that was
      scraped without error on both days.
  index.json   {"baseline": date, "days": {date: {chain: changed_rows}}}

Columns: store, key, name, price, regular_price, discount_price, promo_type, promo_period, status
key = product_id when the chain has one, else the product name.
A chain that was not scraped in this run (its files were copied from yesterday) yields no rows.
"""
import csv
import datetime
import gzip
import io
import json
import os
import sys

COLS = ["store", "key", "name", "price", "regular_price", "discount_price", "promo_type", "promo_period", "status"]
TRACK = ["price", "regular_price", "discount_price", "promo_type", "promo_period"]


def stores(path):
    try:
        return {str(s["id"]): s for s in json.load(open(os.path.join(path, "stores.json"), encoding="utf-8"))}
    except Exception:
        return {}


def read_store(path):
    rows = {}
    try:
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                k = (r.get("product_id") or "").strip() or (r.get("name") or "").strip()
                if k:
                    rows[k] = r
    except (FileNotFoundError, OSError, EOFError):
        return None
    return rows


def write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLS)
    w.writerows(rows)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(buf.getvalue())


def scraped_today(new):
    """Chains scraped in this run: build_index stamps them with this run's time; the rest were copied."""
    try:
        idx = json.load(open(os.path.join(new, "index.json"), encoding="utf-8"))
        return {c for c, v in idx["chains"].items() if v.get("updated_utc") == idx["generated_utc"]}
    except Exception:
        return None  # no index: treat every chain as scraped


def row(store, k, r, status):
    return [store, k, r.get("name", "")] + [r.get(c, "") for c in TRACK] + [status]


def main(prev, new, hist, day):
    os.makedirs(hist, exist_ok=True)
    idx_path = os.path.join(hist, "index.json")
    idx = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {"baseline": None, "days": {}}
    chains = sorted(c for c in os.listdir(new) if os.path.isdir(os.path.join(new, c)))

    if not idx["baseline"]:
        for c in chains:
            out = []
            for sid, s in stores(os.path.join(new, c)).items():
                if "error" in s:
                    continue
                rows = read_store(os.path.join(new, c, f"{sid}.csv.gz")) or {}
                out += [row(sid, k, r, "base") for k, r in rows.items()]
            write(os.path.join(hist, "baseline", day, f"{c}.csv.gz"), out)
            print(f"baseline {c}: {len(out)} rows")
        idx["baseline"] = day
        idx["days"].setdefault(day, {})
        json.dump(idx, open(idx_path, "w", encoding="utf-8"), indent=1, sort_keys=True)
        return

    counts, fresh = {}, scraped_today(new)
    for c in chains:
        pc, nc = os.path.join(prev, c), os.path.join(new, c)
        if not os.path.isdir(pc) or (fresh is not None and c not in fresh):
            continue
        ps, ns = stores(pc), stores(nc)
        out = []
        for sid, s in ns.items():
            if "error" in s:
                continue
            new_rows = read_store(os.path.join(nc, f"{sid}.csv.gz"))
            if new_rows is None:
                continue
            old_ok = sid in ps and "error" not in ps[sid]
            old_rows = read_store(os.path.join(pc, f"{sid}.csv.gz")) if old_ok else None
            if old_rows is None:  # store new to us, or failed yesterday: no reliable comparison
                continue
            for k, r in new_rows.items():
                o = old_rows.get(k)
                if o is None:
                    out.append(row(sid, k, r, "new"))
                elif any((o.get(f) or "") != (r.get(f) or "") for f in TRACK):
                    out.append(row(sid, k, r, "changed"))
            for k, o in old_rows.items():
                if k not in new_rows:
                    out.append(row(sid, k, o, "gone"))
        y, m = day[:4], day[5:7]
        write(os.path.join(hist, "days", y, m, day, f"{c}.csv.gz"), out)
        counts[c] = len(out)
        print(f"{day} {c}: {len(out)} changed rows")
    idx["days"][day] = counts
    json.dump(idx, open(idx_path, "w", encoding="utf-8"), indent=1, sort_keys=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[2], a[3] if len(a) > 3 else datetime.date.today().isoformat())
