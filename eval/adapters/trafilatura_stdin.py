"""Run with the Python interpreter from a Trafilatura virtual environment."""
import os
import sys

from trafilatura import extract

html = sys.stdin.buffer.read()
print(extract(html, url=os.environ["PAGE_URL"], output_format="markdown") or "")
