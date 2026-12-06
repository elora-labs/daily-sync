"""Merge per-chain artifacts into one data folder plus an index.json summary.

usage: build_index.py <parts_dir> <out_dir>
parts_dir/data-<chain>/<chain>/{stores.json,<id>.csv.gz}
"""
import datetime
import json
import os
import shutil
import sys

parts, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
old = {}
try:
    old = json.load(open(os.path.join(out, "index.json"), encoding="utf-8")).get("chains", {})
except Exception:
    pass
index = {"generated_utc": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z", "chains": {}}
for p in sorted(os.listdir(parts)) if os.path.isdir(parts) else []:
    for chain in os.listdir(os.path.join(parts, p)):
        src = os.path.join(parts, p, chain)
        dst = os.path.join(out, chain)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst)
        stores = json.load(open(os.path.join(dst, "stores.json"), encoding="utf-8"))
        index["chains"][chain] = {
            "stores": len(stores),
            "ok": sum(1 for s in stores if "error" not in s),
            "products": sum(s.get("products") or 0 for s in stores),
            "updated_utc": index["generated_utc"],
            "errors": [{"id": s["id"], "error": s["error"]} for s in stores if "error" in s][:20],
        }
for chain, v in old.items():
    index["chains"].setdefault(chain, v)  # chain not scraped this run: keep previous summary
json.dump(index, open(os.path.join(out, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(index, ensure_ascii=False, indent=1))
