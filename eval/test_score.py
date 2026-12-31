import codecs
from collections import Counter
import gzip
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from datasets import WCXB_COUNTS, cache_directory, check_hash, fixtures, load_wcxb
from metrics import edit_score, fine_grained, parts, table_teds, word_scores
from score import capture_server, run_tool, summarize_verdicts


class ScoreTests(unittest.TestCase):
    def test_fixture_splits_and_encodings(self):
        pages = list(fixtures())
        counts = Counter((page.split, page.page_type) for page in pages)
        self.assertEqual(len(pages), 40)
        self.assertEqual(len(counts), 20)
        self.assertEqual(set(counts.values()), {2})
        for page in pages:
            self.assertIn(f'charset="{page.encoding}"', page.html.decode(page.encoding))
            if codecs.lookup(page.encoding).name != "utf-8":
                with self.assertRaises(UnicodeDecodeError):
                    page.html.decode("utf-8")

    def test_word_overlap_counts_repeats_and_unicode(self):
        result = word_scores("CAFÉ café café x", "café y café")
        self.assertEqual(result["precision"], 0.5)
        self.assertAlmostEqual(result["recall"], 2 / 3)
        self.assertAlmostEqual(result["f1"], 4 / 7)
        self.assertEqual(word_scores("", "")["f1"], 1)

    def test_fine_grained_ignores_table_examples_in_code(self):
        reference = "~~~sh\n| A | B |\n| --- | --- |\n~~~\n\n| A | B |\n| --- | --- |\n| 1 | 2 |"
        predicted = "~~~sh\n| A | B |\n| --- | --- |\n~~~"
        scores = fine_grained(predicted, reference)
        self.assertEqual(scores["code_edit"], 1)
        self.assertEqual(scores["table_edit"], 0)
        self.assertEqual(scores["table_TEDS"], 0)
        self.assertIsNone(scores["formula_edit"])
        self.assertAlmostEqual(edit_score("café", "cafè"), 0.75)

    def test_unterminated_indented_run_does_not_backtrack(self):
        indented = ("        command\n" * 50)
        self.assertEqual(parts("\n\n" + indented + "paragraph\n")["code_edit"], "")
        self.assertEqual(parts("\n\n" + indented)["code_edit"], ("    command\n" * 50).rstrip())

    def test_teds_preserves_row_association(self):
        first = "<table><tr><td>A</td><td>B</td></tr><tr><td>C</td></tr></table>"
        second = "<table><tr><td>A</td></tr><tr><td>B</td><td>C</td></tr></table>"
        self.assertEqual(table_teds(first, first), 1)
        self.assertLess(table_teds(first, second), 1)
        self.assertAlmostEqual(table_teds(first, second), table_teds(second, first))

    def test_stdin_and_url_adapter_receive_same_encoded_bytes(self):
        page = next(page for page in fixtures() if page.encoding == "shift_jis")
        check = """
import os
import sys
from urllib.request import urlopen
with urlopen(sys.argv[1]) as response:
    assert response.headers.get_content_charset() == os.environ["PAGE_ENCODING"]
    assert response.status == int(os.environ["PAGE_HTTP_STATUS"])
    print(response.read().hex())
"""
        direct = [sys.executable, "-c", "import sys; print(sys.stdin.buffer.read().hex())"]
        adapter = Path(__file__).parent / "adapters" / "url.py"
        url = [sys.executable, str(adapter), sys.executable, "-c", check]
        with capture_server() as server:
            for command in (direct, url):
                output, verdict, sample = run_tool(command, server, page, 3)
                self.assertIsNone(sample["error"])
                self.assertGreater(sample["rss_bytes"], 0)
                self.assertIsNone(verdict)
                self.assertEqual(bytes.fromhex(output), page.html)

    def test_missing_verdict_is_not_mistaken_for_a_correct_one(self):
        good = next(page for page in fixtures() if page.expected == "ok")
        bad = next(page for page in fixtures() if page.expected != "ok")
        result = summarize_verdicts([(good, None), (bad, "ok")])
        self.assertIsNone(result["false_alarms"]["rate"])
        self.assertEqual(result["silent_failures"]["rate"], 1.0)
        self.assertEqual(result["confusion"]["ok"]["unreported"], 1)

    def test_timeout_reaps_the_tool(self):
        page = next(fixtures())
        with capture_server() as server:
            output, verdict, sample = run_tool(
                [sys.executable, "-c", "import time; time.sleep(10)"], server, page, 0.02)
        self.assertEqual(sample["error"], "timeout")
        self.assertEqual(output, "")
        self.assertIsNone(verdict)

    def test_wcxb_archive_pairs_labels_and_gzipped_html(self):
        raw = b"<p>Example article</p>"
        annotation = {"url": "https://fixture.example/article",
                      "_internal": {"page_type": {"primary": "category"}},
                      "ground_truth": {"main_content": "Example article", "with": ["Example"]}}
        content = {"ground-truth/0001.json": json.dumps(annotation).encode(),
                   "html/0001.html.gz": gzip.compress(raw)}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.tar.gz"
            with tarfile.open(path, "w:gz") as archive:
                for name, data in content.items():
                    member = tarfile.TarInfo(f"wcxb/test/{name}")
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))
            with patch.dict(WCXB_COUNTS, {"test": 1}):
                page, = load_wcxb(path, "test")
        self.assertEqual((page.id, page.page_type, page.html), ("0001", "collection", raw))
        self.assertEqual(page.required, ("Example",))

    def test_cache_rejects_checkout_and_invalid_checksum(self):
        with self.assertRaisesRegex(ValueError, "outside Git"):
            cache_directory(Path(__file__).parent)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "invalid"
            file.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                check_hash(file, "0" * 64)


if __name__ == "__main__":
    unittest.main()
