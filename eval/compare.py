"""Compare blood-scraper, Firecrawl Local and Blood Browser on live pages.

Usage: python3 compare.py BLOOD_SCRAPER FIRECRAWL_LOCAL BLOOD_BROWSER
Firecrawl Local runs with its cloud hand-off off. Results change with the network and the sites.
"""
import json, os, re, statistics as st, subprocess, sys, tempfile, time

ours, fire, bb = sys.argv[1:4]
env = {**os.environ, "FIRECRAWL_CLOUD": "off", "FIRECRAWL_LOCAL_HOME": tempfile.mkdtemp(), "BLOOD_SCRAPER_HOME": tempfile.mkdtemp()}
TOOLS = {"blood-scraper": lambda u: [ours, "read", u], "firecrawl-local": lambda u: [fire, "scrape", u], "blood-browser": lambda u: [bb, "markdown", u]}
GOOD = ["https://en.wikipedia.org/wiki/Web_scraping", "https://news.ycombinator.com", "https://docs.python.org/3/library/asyncio-task.html",
        "https://developer.mozilla.org/en-US/docs/Web/HTTP", "https://react.dev", "https://vite.dev/guide/", "https://quotes.toscrape.com/js/", "https://github.com/anomalyco/blood"]
BAD = {"HTTP 403": "https://httpbin.org/status/403", "HTTP 404": "https://docs.python.org/3/no-such-page.html",
       "HTTP 300, wrong page": "https://www.w3.org/WAI/WCAG21/Techniques/pdf/img/table-word.pdf", "login form": "https://github.com/login"}

def run(cmd):
    t = time.time()
    try:
        p = subprocess.run(["/usr/bin/time", "-l", *cmd], capture_output=True, timeout=25, env=env, text=True, errors="replace")
    except subprocess.TimeoutExpired:
        return 25.0, 0, "", "timeout", -1
    rss = re.search(r"(\d+)\s+maximum resident", p.stderr)
    return time.time() - t, int(rss[1]) / 1e6 if rss else 0, p.stdout, p.stderr, p.returncode

if "bad" in sys.argv[4:] or len(sys.argv) == 4:
    for label, url in BAD.items():
        for name, cmd in TOOLS.items():
            _, _, out, err, rc = run(cmd(url))
            if name == "firecrawl-local":
                try:
                    d = json.loads(out); b = d.get("data", d); m = b.get("metadata", {})
                    out = f"success={d.get('success')} status={m.get('statusCode')} warning={b.get('warning')} blocked={b.get('blocked')} chars={len(b.get('markdown') or '')}"
                except ValueError: pass
            print(f"{label:22}{name:17}rc={rc} {' / '.join(out.strip().splitlines()[:2])[:170]!r} {err.strip().splitlines()[0][:110] if err.strip() else ''}")
if "good" in sys.argv[4:] or len(sys.argv) == 4:
    names, rows = list(TOOLS), {}
    start = time.time()
    for r in range(3):
        if r == 2 and time.time() - start > 60: break
        for i, u in enumerate(GOOD):
            for k in range(3):
                n = names[(i + r + k) % 3]
                rows.setdefault((n, u), []).append(run(TOOLS[n](u)))
    for n in names:
        ts = [st.median(x[0] for x in rows[n, u]) for u in GOOD]
        print(f"{n:17}sum of medians {sum(ts):6.2f}s  peak RSS of the command {max(x[1] for u in GOOD for x in rows[n, u]):5.0f} MB  rounds {len(rows[n, GOOD[0]])}  failures {sum(x[4] != 0 for u in GOOD for x in rows[n, u])}  per page {[round(t, 2) for t in ts]}")
