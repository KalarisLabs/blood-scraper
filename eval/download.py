#!/usr/bin/env python3
"""Download the pinned datasets into an external cache."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile
from urllib.request import Request, urlopen

from datasets import DATASETS, DEFAULT_CACHE, cache_directory, check_hash


def install(cache, key, archive=None, wcxb_url=None):
    spec = DATASETS[key]
    destination = cache / spec["filename"]
    if destination.exists():
        check_hash(destination, spec["sha256"])
        return destination

    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as output:
        temporary = Path(output.name)
        try:
            if archive is not None:
                source = archive.open("rb")
            else:
                if key == "webmainbench":
                    url = f"{spec['source']}/resolve/{spec['revision']}/{spec['filename']}"
                elif wcxb_url:
                    url = wcxb_url
                else:
                    raise ValueError("WCXB Zenodo returned HTTP 403 during verification. Supply the "
                                     f"pinned GitHub tar.gz ({spec['revision']}) with --wcxb-archive "
                                     "or a mirror with --wcxb-url.")
                source = urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60)
            with source:
                shutil.copyfileobj(source, output)
            output.flush()
            check_hash(temporary, spec["sha256"])
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--dataset", choices=["all", *DATASETS], default="all")
    wcxb = parser.add_mutually_exclusive_group()
    wcxb.add_argument("--wcxb-archive", type=Path, help="import the pinned WCXB tar.gz")
    wcxb.add_argument("--wcxb-url", help="download the exact WCXB tar.gz from a mirror")
    args = parser.parse_args()
    try:
        cache = cache_directory(args.cache)
        cache.mkdir(parents=True, exist_ok=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    keys = DATASETS if args.dataset == "all" else [args.dataset]
    succeeded = 0
    for key in keys:
        try:
            archive = args.wcxb_archive if key == "wcxb" else None
            print(f"{key}: {install(cache, key, archive, args.wcxb_url)}")
            succeeded += 1
        except (OSError, ValueError) as error:
            print(f"{key}: {error}", file=sys.stderr)
    return 0 if succeeded else 1


if __name__ == "__main__":
    sys.exit(main())
