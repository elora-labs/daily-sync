"""Open each market's price page in a real browser and record how prices load.

Writes out/discover/<site>/: requests.json (XHR/fetch calls with samples),
page.html (rendered HTML), info.json (selects, forms, links, iframes).
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

SITES = {
    "stokomak": "https://stokomak.com.mk/proverka-na-ceni/",
    "kam": "https://www.kam.com.mk/ceni-vo-marketi.nspx",
    "spar": "https://spar.mk/pricelist/50",
    "dim": "https://dim.mk/%D1%86%D0%B5%D0%BD%D0%BE%D0%B2%D0%BD%D0%B8%D0%BA/",
    "zito": "https://zito.proverkanaceni.mk/",
    "vero": "https://pricelist.vero.com.mk/89_1.html",
    "ramstore": "https://ramstore.com.mk/marketi/",
    "reptil": "https://www.reptilmarketi.mk/mk/pricelists",
    "kipper": "https://kipper.mk/mk/marketet/",
    "zur": "https://ceni.zur.mk/",
    "pricecrab": "https://pricecrab.mk/",
    "dim2": "https://dim.mk/cenovnik/",
    "reptil_markets": "https://www.reptilmarketi.mk/mk/markets",
}

OUT = "out/discover"


async def run_site(browser, name, url):
    d = os.path.join(OUT, name)
    os.makedirs(d, exist_ok=True)
    ctx = await browser.new_context(locale="mk-MK", viewport={"width": 1366, "height": 900})
    page = await ctx.new_page()
    reqs = []

    async def on_response(resp):
        try:
            rt = resp.request.resource_type
            if rt not in ("xhr", "fetch", "document"):
                return
            ct = resp.headers.get("content-type", "")
            body = ""
            try:
                body = (await resp.text())[:3000]
            except Exception:
                pass
            reqs.append({
                "url": resp.url, "method": resp.request.method, "type": rt,
                "status": resp.status, "content_type": ct,
                "post_data": (resp.request.post_data or "")[:2000],
                "sample": body,
            })
        except Exception as e:
            reqs.append({"error": str(e)})

    page.on("response", on_response)
    info = {"url": url}
    try:
        await page.goto(url, wait_until="networkidle", timeout=60000)
    except Exception as e:
        info["goto_error"] = str(e)
    await page.wait_for_timeout(3000)

    async def snapshot(tag):
        try:
            info[tag] = await page.evaluate("""() => ({
              title: document.title,
              selects: [...document.querySelectorAll('select')].map(s => ({
                 name: s.name, id: s.id,
                 options: [...s.options].slice(0, 400).map(o => [o.value, o.textContent.trim()])})),
              inputs: [...document.querySelectorAll('input')].slice(0, 30).map(i => ({name: i.name, id: i.id, type: i.type, ph: i.placeholder})),
              iframes: [...document.querySelectorAll('iframe')].map(f => f.src),
              tables: [...document.querySelectorAll('table')].map(t => ({rows: t.rows.length,
                 head: t.rows[0] ? t.rows[0].innerText.slice(0, 400) : '',
                 r1: t.rows[1] ? t.rows[1].innerText.slice(0, 400) : ''})),
              links: [...document.querySelectorAll('a')].map(a => [a.href, a.innerText.trim().slice(0, 60)])
                 .filter(l => /cen|ceni|price|цен|xls|csv|pdf|json|xml|market|prodav|store|marketi/i.test(l[0] + l[1])).slice(0, 300),
              pdfs: [...document.querySelectorAll('a')].map(a => a.href).filter(h => /[.]pdf|xls|csv/i.test(h)).slice(0, 200),
              buttons: [...document.querySelectorAll('a,button')].filter(e => /цени|ценовник/i.test(e.innerText)).slice(0, 8).map(e => e.outerHTML.slice(0, 400)),
              text: document.body ? document.body.innerText.slice(0, 4000) : ''
            })""")
        except Exception as e:
            info[tag + "_error"] = str(e)

    await snapshot("initial")
    # If there's a store <select>, pick the second option to trigger loading.
    try:
        sel = await page.query_selector("select")
        if sel:
            opts = await sel.evaluate("s => [...s.options].map(o => o.value)")
            pick = next((o for o in opts[1:] if o), None)
            if pick:
                await sel.select_option(pick)
                info["selected"] = pick
                await page.wait_for_load_state("networkidle", timeout=30000)
                await page.wait_for_timeout(4000)
                await snapshot("after_select")
    except Exception as e:
        info["select_error"] = str(e)

    with open(os.path.join(d, "page.html"), "w", encoding="utf-8") as f:
        f.write((await page.content())[:400000])
    try:
        await page.screenshot(path=os.path.join(d, "shot.png"), full_page=False)
    except Exception:
        pass
    with open(os.path.join(d, "requests.json"), "w", encoding="utf-8") as f:
        json.dump(reqs, f, ensure_ascii=False, indent=1)
    with open(os.path.join(d, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    await ctx.close()
    print(name, "requests:", len(reqs), "err:", info.get("goto_error", ""))


async def main():
    names = sys.argv[1:] or list(SITES)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for n in names:
            try:
                await asyncio.wait_for(run_site(browser, n, SITES[n]), timeout=180)
            except Exception as e:
                print(n, "FAILED", e)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
