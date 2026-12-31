"""Deliberately poor extractors for scorer checks."""
import argparse
from html.parser import HTMLParser
import os
import sys


class AllText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ignored = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignored.append(tag)

    def handle_endtag(self, tag):
        if self.ignored and tag == self.ignored[-1]:
            self.ignored.pop()

    def handle_data(self, data):
        if not self.ignored and data.strip():
            self.text.append(data.strip())


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("mode", choices=["empty", "all-text"])
mode = parser.parse_args().mode
data = sys.stdin.buffer.read()
if mode == "all-text":
    html = AllText()
    html.feed(data.decode(os.environ["PAGE_ENCODING"], errors="replace"))
    print("verdict: ok")
    print("\n".join(html.text))
