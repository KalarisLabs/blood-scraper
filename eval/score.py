#!/usr/bin/env python3
"""Score command-line extractors on saved HTML."""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shlex
import signal
from statistics import mean
import subprocess
import sys
import tempfile
from threading import Thread
import time
from urllib.parse import quote

from datasets import (DATASETS, DEFAULT_CACHE, ROOT, cache_directory, check_hash,
                      fixtures, load_wcxb, load_webmainbench)
from metrics import fine_grained, snippet_rate, word_scores


VERDICTS = {"ok", "partial", "needs-js", "blocked", "login-wall", "consent-wall", "not-found", "error"}
VERDICT_LINE = re.compile(r"verdict: ([a-z-]+)")


class CaptureHandler(BaseHTTPRequestHandler):
    def send_capture(self, include_body):
        path, page = self.server.capture or (None, None)
        if self.path != path:
            self.send_error(404)
            return
        self.send_response(page.status)
        self.send_header("Content-Type", f"text/html; charset={page.encoding}")
        self.send_header("Content-Length", str(len(page.html)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if include_body:
            self.wfile.write(page.html)

    def do_GET(self):
        self.send_capture(True)

    def do_HEAD(self):
        self.send_capture(False)

    def log_message(self, *_args):
        pass


@contextmanager
def capture_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), CaptureHandler) as server:
        server.capture = None
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def run_tool(argv, server, page, timeout):
    path = "/capture/" + quote(page.id, safe="")
    server.capture = path, page
    env = {**os.environ, "PAGE_URL": page.url, "PAGE_LOCAL_URL": f"http://127.0.0.1:{server.server_port}{path}",
           "PAGE_ENCODING": page.encoding, "PAGE_HTTP_STATUS": str(page.status), "PYTHONHASHSEED": "0"}

    # Files avoid pipe deadlocks while wait4 supplies each command's own RSS.
    with tempfile.TemporaryFile() as input_file, tempfile.TemporaryFile() as output_file:
        input_file.write(page.html)
        input_file.seek(0)
        started = time.perf_counter()
        proc = subprocess.Popen(argv, stdin=input_file, stdout=output_file, stderr=subprocess.DEVNULL,
                                env=env, start_new_session=True)
        timed_out, waited = False, 0
        try:
            while True:
                waited, status, usage = os.wait4(proc.pid, os.WNOHANG)
                if waited:
                    break
                remaining = timeout - (time.perf_counter() - started)
                if remaining <= 0:
                    timed_out = True
                    break
                time.sleep(min(0.005, remaining))
        finally:
            if not waited:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)

        elapsed = (time.perf_counter() - started) * 1000
        output_size = output_file.tell()
        output_file.seek(0)
        output = ""
        error = None
        if timed_out:
            error = "timeout"
        elif proc.returncode:
            error = f"exit {proc.returncode}"
        else:
            try:
                output = output_file.read().decode("utf-8")
            except UnicodeDecodeError:
                error = "invalid UTF-8 output"

    verdict = None
    header, newline, rest = output.partition("\n")
    match = VERDICT_LINE.fullmatch(header.rstrip("\r"))
    if match and match[1] in VERDICTS:
        verdict, output = match[1], rest
        output_size -= len((header + newline).encode("utf-8"))
    sample = dict(ms=elapsed, rss_bytes=usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                  output_tokens_est=(output_size + 3) // 4, error=error)
    return output, verdict, sample


def summarize_quality(rows):
    columns = defaultdict(list)
    for row in rows:
        for key, value in row.items():
            if value is not None:
                columns[key].append(value)
    return {"pages": len(rows), "metrics": {key: mean(values) for key, values in columns.items()},
            "metric_pages": {key: len(values) for key, values in columns.items()}}


def summarize_verdicts(rows):
    good = [(page, actual) for page, actual in rows if page.expected == "ok"]
    bad = [(page, actual) for page, actual in rows if page.expected != "ok"]
    silent = [page.id for page, actual in bad if actual == "ok"]
    alarms = [page.id for page, actual in good if actual is not None and actual != "ok"]
    good_coverage = sum(actual is not None for _, actual in good)
    bad_coverage = sum(actual is not None for _, actual in bad)
    confusion = defaultdict(Counter)
    for page, actual in rows:
        confusion[page.expected][actual or "unreported"] += 1
    return {
        "pages": len(rows), "reported": good_coverage + bad_coverage,
        "silent_failures": {"count": len(silent), "of": len(bad), "reported": bad_coverage,
                            "rate": len(silent) / len(bad) if len(bad) and bad_coverage == len(bad) else None,
                            "ids": silent},
        "false_alarms": {"count": len(alarms), "of": len(good), "reported": good_coverage,
                         "rate": len(alarms) / len(good) if len(good) and good_coverage == len(good) else None,
                         "ids": alarms},
        "confusion": confusion,
        "wrong_verdicts": {page.id: {"expected": page.expected, "actual": actual}
                           for page, actual in rows if actual is not None and actual != page.expected},
    }


def percentiles(numbers):
    ordered = sorted(numbers)
    return {f"p{p}": ordered[math.ceil(len(ordered) * p / 100) - 1] for p in (50, 95)}


def score_dataset(server, commands, key, pages, timeout, include_page_results=False):
    results = {name: {"cost": [], "quality": defaultdict(list), "verdicts": defaultdict(list),
                      "failures": {}, "pages": {}} for name in commands}
    for count, page in enumerate(pages, 1):
        if count % 100 == 0:
            print(f"  {count} pages", file=sys.stderr)
        for name, argv in commands.items():
            output, verdict, sample = run_tool(argv, server, page, timeout)
            result = results[name]
            result["cost"].append(sample)
            if sample["error"]:
                result["failures"][page.id] = sample["error"]
            if page.expected:
                result["verdicts"][page.split].append((page, verdict))
            if page.reference is None:
                continue

            quality = {}
            if key in ("synthetic", "wcxb"):
                quality.update(word_scores(output, page.reference))
                required = snippet_rate(output, page.required)
                leaked = snippet_rate(output, page.boilerplate)
                quality.update(required_snippet_recall=required, boilerplate_leak=leaked)
                if key == "wcxb":
                    # Upstream's evaluator scores a missing snippet list as 1.
                    quality.update(with_rate=required if required is not None else 1.0,
                                   without_rate=leaked if leaked is not None else 1.0)
            if key in ("synthetic", "webmainbench"):
                structure = fine_grained(output, page.reference)
                quality.update(structure if key == "webmainbench" else {
                    metric: structure[metric] for metric in ("code_edit", "table_edit", "table_TEDS")
                })
            result["quality"][page.page_type].append(quality)
            if include_page_results:
                result["pages"][page.id] = {"type": page.page_type, "metrics": quality}

    summaries = {}
    for name, result in results.items():
        groups, cost = result["quality"], result["cost"]
        overall = summarize_quality([row for group in groups.values() for row in group])
        if key == "webmainbench":
            overall["metrics"]["overall"] = sum(overall["metrics"].values()) / 5
        tokens = [row["output_tokens_est"] for row in cost]
        summaries[name] = {
            "quality": {"overall": overall, "by_page_type": {
                page_type: summarize_quality(rows) for page_type, rows in groups.items()
            }},
            "verdicts": {split: summarize_verdicts(rows) for split, rows in result["verdicts"].items()},
            "cost": {"pages": len(cost), "time_ms": percentiles([row["ms"] for row in cost]),
                     "peak_rss_bytes": max(row["rss_bytes"] for row in cost),
                     "output_tokens_est": {**percentiles(tokens), "total": sum(tokens)}},
            "command_failures": result["failures"],
        }
        if include_page_results:
            summaries[name]["page_results"] = result["pages"]
    return summaries


def tool_definition(value):
    name, _, command = value.partition("=")
    try:
        argv = shlex.split(command)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error
    if not name or not argv:
        raise argparse.ArgumentTypeError("expected NAME=COMMAND")
    return name, argv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=tool_definition, action="append", required=True, metavar="NAME=COMMAND")
    parser.add_argument("--tool-version", action="append", default=[], metavar="NAME=VERSION")
    parser.add_argument("--full", action="store_true", help="run cached benchmark datasets")
    parser.add_argument("--dataset", choices=["all", *DATASETS], default="all", help="benchmark to run with --full")
    parser.add_argument("--wcxb-split", choices=["dev", "test", "both"], default="test")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--timeout", type=float, help="seconds per page (default 1 smoke, 30 full)")
    parser.add_argument("--output", type=Path, help="write JSON to a file instead of stdout")
    parser.add_argument("--page-results", action="store_true", help="include scores by dataset page ID")
    args = parser.parse_args()
    commands = dict(args.tool)
    if len(commands) != len(args.tool):
        parser.error("tool names must be unique")
    versions = {}
    for definition in args.tool_version:
        name, _, version = definition.partition("=")
        if name not in commands or not version or name in versions:
            parser.error("each --tool-version must be NAME=VERSION for a distinct tool")
        versions[name] = version
    if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0):
        parser.error("--timeout must be positive and finite")
    if not args.full and args.dataset != "all":
        parser.error("--dataset requires --full")
    timeout = args.timeout if args.timeout is not None else 30 if args.full else 1
    synthetic = ROOT / "verdicts" / "manifest.json"
    synthetic_digest = hashlib.sha256(synthetic.read_bytes())
    for path in sorted(synthetic.parent.glob("*.html")):
        synthetic_digest.update(path.name.encode())
        synthetic_digest.update(path.read_bytes())
    report = {"schema_version": 1, "mode": "full" if args.full else "smoke",
              "runner": {"python": platform.python_version(), "system": platform.system(),
                         "architecture": platform.machine(), "timeout_seconds": timeout},
              "tools": {name: {"command": argv, "version": versions.get(name)} for name, argv in commands.items()},
              "datasets": {}, "unavailable_datasets": {}}

    try:
        if args.full:
            cache = cache_directory(args.cache)
            keys = DATASETS if args.dataset == "all" else [args.dataset]
            for key in keys:
                spec = DATASETS[key]
                path = cache / spec["filename"]
                if not path.is_file():
                    message = f"{path} is missing. Run python3 eval/download.py first."
                    print(f"{key}: {message}", file=sys.stderr)
                    report["unavailable_datasets"][key] = message
                    continue
                check_hash(path, spec["sha256"])
                if key == "wcxb":
                    splits = ("dev", "test") if args.wcxb_split == "both" else (args.wcxb_split,)
                    for split in splits:
                        report["datasets"][f"wcxb-{split}"] = spec, key, load_wcxb(path, split)
                else:
                    report["datasets"][key] = spec, key, load_webmainbench(path)
            if not report["datasets"]:
                parser.error("none of the requested full datasets are available")
        report["datasets"] = {
            "synthetic": ({"sha256": synthetic_digest.hexdigest()}, "synthetic", fixtures()),
            **report["datasets"],
        }
        with capture_server() as server:
            for label, (spec, key, pages) in report["datasets"].items():
                print(f"Scoring {label}", file=sys.stderr)
                results = score_dataset(server, commands, key, pages, timeout, args.page_results)
                report["datasets"][label] = {"source": spec, "results": results}
        data = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.output:
            args.output.write_text(data, encoding="utf-8")
        else:
            sys.stdout.write(data)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
