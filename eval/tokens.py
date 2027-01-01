"""Count the tokens that a model reads for one fact on a page, for each way to fetch the page.

Needs curl and the tiktoken package. The pages are live, so the counts change over time.
Usage: python3 eval/tokens.py path/to/blood-scraper
"""
from concurrent.futures import ThreadPoolExecutor
import html
import json
import os
import re
import subprocess
import sys
import tempfile

import tiktoken

# A page, the words an agent would search for, and a phrase that the answer must contain.
CASES = [
    ("https://docs.python.org/3/library/json.html", "sort_keys sorted dictionaries", "will be sorted by key"),
    ("https://react.dev/learn", "useState update screen", "the current state"),
    ("https://en.wikipedia.org/wiki/Web_scraping", "hiQ LinkedIn", "hiQ Labs"),
    ("https://docs.scrapy.org/en/latest/topics/settings.html", "DOWNLOAD_DELAY", "DOWNLOAD_DELAY"),
    ("https://github.com/python/cpython", "configure make build", "./configure"),
    ("https://developer.mozilla.org/en-US/docs/Web/API/AbortController", "abort fetch signal", "AbortSignal"),
    ("https://www.rfc-editor.org/rfc/rfc9309.html", "cache 24 hours", "24 hours"),
    ("https://nodejs.org/api/fs.html", "fs.watch recursive subdirectories", "subdirectories should be watched"),
    ("https://kubernetes.io/docs/concepts/workloads/pods/", "init containers run", "init containers"),
    ("https://quotes.toscrape.com/js/", "Einstein", "Einstein"),
]
WAYS = ("curl", "curl and grep", "curl, tags removed", "blood-scraper, whole page", "blood-scraper --query")
ENCODING = tiktoken.get_encoding("o200k_base")


def output(*command, check=False):
    return subprocess.run(command, capture_output=True, timeout=90, check=check).stdout.decode("utf-8", "replace")


def flat(text):
    return " ".join(re.sub(r"[*`\\]", "", html.unescape(text)).split()).lower()


def measure(tool, case):
    url, query, answer = case
    page = output("curl", "-fsL", "--compressed", url, check=True)
    # What an agent does with sed: it removes the tags, but not the scripts and styles between them.
    bare = re.sub(r"\n\s*\n+", "\n", re.sub(r"<[^>]*>", "", page))
    words = re.compile("|".join(map(re.escape, query.split())), re.I)
    lines = "\n".join(line for line in page.split("\n") if words.search(line))
    short = output(tool, "read", "--query", query, url)
    saved = re.search(r"^full copy: (.+)$", short, re.M)
    if not saved:
        # The totals mean something only when every page counts.
        raise SystemExit(f"blood-scraper did not read {url}:\n{short}")
    with open(os.path.expanduser(saved[1]), encoding="utf-8") as file:
        whole = file.read()
    texts = (page, lines, bare, whole, short)
    return {"url": url, "verdict": short.split("\n", 1)[0],
            "tokens": dict(zip(WAYS, (len(ENCODING.encode(t, disallowed_special=())) for t in texts))),
            "has_answer": dict(zip(WAYS, (flat(answer) in flat(re.sub(r"<[^>]*>", "", t) if t in (page, lines) else t) for t in texts)))}


def main():
    tool = os.path.abspath(sys.argv[1])
    os.environ["BLOOD_SCRAPER_HOME"] = tempfile.mkdtemp()
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda case: measure(tool, case), CASES))
    total = {way: sum(row["tokens"][way] for row in rows) for way in WAYS}
    found = {way: sum(row["has_answer"][way] for row in rows) for way in WAYS}
    print(json.dumps({"pages": rows, "total_tokens": total, "pages_with_answer": found}, indent=1))


if __name__ == "__main__":
    main()
