"""Score one WebMainBench half. Only DEV can export individual results."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import shlex
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datasets import DATASETS, check_hash, load_webmainbench
from metrics import fine_grained, word_scores
from score import capture_server, percentiles, run_tool, summarize_quality


def split(track_id):
    return "held" if hashlib.sha256(track_id.encode()).digest()[0] % 2 else "dev"


def pages(cache, half):
    spec = DATASETS["webmainbench"]
    path = cache / spec["filename"]
    check_hash(path, spec["sha256"])
    for page in load_webmainbench(path):
        if split(page.id) == half:
            yield page


def measure(pair):
    output, reference = pair
    return fine_grained(output, reference), word_scores(output, reference)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("half", choices=("dev", "held"))
    parser.add_argument("command", help="quoted extractor command")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dev-dir", type=Path)
    args = parser.parse_args()
    if args.dev_dir:
        if args.half != "dev":
            parser.error("No per-page outputs on held-out data")
        args.dev_dir.mkdir(parents=True, exist_ok=True)
    samples, pairs, ids = [], [], []
    with capture_server() as server:
        for page in pages(args.cache, args.half):
            output, _, sample = run_tool(shlex.split(args.command), server, page, 30)
            samples.append(sample)
            pairs.append((output, page.reference))
            ids.append(page.id)
            if args.dev_dir:
                (args.dev_dir / (page.id + ".md")).write_text(output, encoding="utf-8")
    with ProcessPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(measure, pairs))
    if args.dev_dir:
        (args.dev_dir / "scores.json").write_text(json.dumps(dict(zip(ids, results))))
    quality = summarize_quality([row for row, _ in results])
    quality["metrics"]["overall"] = sum(quality["metrics"].values()) / 5
    quality["words"] = summarize_quality([words for _, words in results])["metrics"]
    quality["failures"] = sum(bool(s["error"]) for s in samples)
    times = [s["ms"] for s in samples]
    quality["ms"] = dict(percentiles(times), mean=mean(times))
    tokens = [s["output_tokens_est"] for s in samples]
    quality["tokens"] = dict(percentiles(tokens), total=sum(tokens))
    quality["peak_rss_bytes"] = max(s["rss_bytes"] for s in samples)
    print(json.dumps(quality))


if __name__ == "__main__":
    main()
