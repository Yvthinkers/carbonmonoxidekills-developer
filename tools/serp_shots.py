#!/usr/bin/env python3
"""Screenshot real Google results (US) for a list of keywords, marking carbonmonoxidekills.com.

Drives the visible, logged-in Chrome used by tools/request_indexing.py (port 9222), one search at a time
with pauses. Stops at once if Google shows a captcha / "unusual traffic" page (never bypass it).
    python3 tools/serp_shots.py OUT_DIR "keyword one" "keyword two" ...
Prints one JSON line per keyword: keyword, found (page 1/2 or none), screenshot path.
"""
import json, random, sys, time, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

DOMAIN = 'carbonmonoxidekills.com'
MARK = """() => {
  const links = [...document.querySelectorAll('#rso a[href*="carbonmonoxidekills.com"], #search a[href*="carbonmonoxidekills.com"]')]
    .filter(a => a.offsetParent !== null && a.getBoundingClientRect().height > 0);
  if (!links.length) return null;
  // the result block: nearest ancestor that looks like one search result
  const a = links[0];
  let el = a.closest('div.MjjYud, div.g, div[data-hveid]') || a;
  el.style.outline = '4px solid #d93025'; el.style.outlineOffset = '6px'; el.style.borderRadius = '8px';
  const r = el.getBoundingClientRect();
  return {top: r.top + window.scrollY, bottom: r.bottom + window.scrollY, href: a.href, text: (el.innerText || '').slice(0, 160)};
}"""


def blocked(page):
    t = page.inner_text('body')[:3000].lower()
    return '/sorry/' in page.url or 'unusual traffic' in t or 'not a robot' in t


def main(out, kws):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
        ctx = b.contexts[0]
        page = next((x for x in ctx.pages if 'google.com' in x.url), None) or ctx.new_page()
        page.bring_to_front()
        page.set_viewport_size({'width': 1366, 'height': 900})
        for n, kw in enumerate(kws, 1):
            res = {'keyword': kw, 'found': None, 'shot': None}
            for start in (0, 10):
                q = urllib.parse.urlencode({'q': kw, 'gl': 'us', 'hl': 'en', 'pws': '0', **({'start': start} if start else {})})
                page.goto('https://www.google.com/search?' + q, wait_until='domcontentloaded')
                page.wait_for_timeout(2500)
                if blocked(page):
                    page.screenshot(path=str(out / 'blocked.png'))
                    print(json.dumps({'keyword': kw, 'stopped': 'Google showed a captcha / unusual-traffic page'}), flush=True)
                    return
                hit = page.evaluate(MARK)
                if hit:
                    pg = start // 10 + 1
                    page.wait_for_timeout(300)
                    h = page.evaluate('document.documentElement.scrollHeight')
                    bottom = min(h, int(hit['bottom']) + 60)
                    shot = out / f'{n:02d}-page{pg}-{"".join(c if c.isalnum() else "-" for c in kw)[:60]}.png'
                    page.screenshot(path=str(shot), full_page=True, clip={'x': 0, 'y': 0, 'width': 1366, 'height': max(900, bottom)})
                    res.update(found=f'page {pg}', shot=str(shot), href=hit['href'], snippet=hit['text'])
                    break
                time.sleep(random.uniform(4, 7))
            print(json.dumps(res), flush=True)
            time.sleep(random.uniform(7, 12))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:])
