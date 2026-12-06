"""Find how KAM's per-store PDF price lists are linked (one-off probe)."""
import asyncio
import json
import os

import requests
from playwright.async_api import async_playwright

OUT = "out/discover/kam_probe"
os.makedirs(OUT, exist_ok=True)


async def main():
    res = {"requests": [], "popups": [], "downloads": []}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(accept_downloads=True)
        page = await ctx.new_page()
        page.on("request", lambda r: res["requests"].append(r.url) if ".pdf" in r.url.lower() or "file" in r.url.lower() or "resource" in r.url.lower() else None)
        ctx.on("page", lambda pg: res["popups"].append(pg.url))
        await page.goto("https://www.kam.com.mk/ceni-vo-marketi.nspx", wait_until="networkidle")
        await page.wait_for_timeout(3000)
        res["card_links"] = await page.evaluate("""() => [...document.querySelectorAll('.shop-card a, .stores-price-list a')]
            .slice(0, 10).map(a => ({href: a.href, text: a.innerText.trim(), html: a.outerHTML.slice(0, 300)}))""")
        try:
            async with page.expect_download(timeout=15000) as dl:
                await page.click(".shop-card a >> nth=0")
            d = await dl.value
            res["downloads"].append(d.url)
        except Exception as e:
            res["click_error"] = str(e)[:300]
        await page.wait_for_timeout(4000)
        for pg in ctx.pages:
            res["popups"].append(pg.url)
        # Also grab the JS that builds the link.
        js = await page.evaluate("""() => [...document.scripts].map(s => s.src).filter(Boolean)""")
        res["scripts"] = js
        await b.close()
    for src in res["scripts"]:
        if "shop" in src.lower() or "require" in src.lower() or "main" in src.lower():
            try:
                t = requests.get(src, timeout=30).text
                i = t.find("RelativePath")
                if i >= 0:
                    res.setdefault("js_snippets", []).append({"src": src, "snip": t[max(0, i - 600):i + 400]})
            except Exception:
                pass
    json.dump(res, open(f"{OUT}/result.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False)[:3000])


asyncio.run(main())
