"""Load pinned benchmark records and small synthetic fixtures."""
from dataclasses import dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path
import tarfile
from typing import Optional


ROOT = Path(__file__).resolve().parent
DEFAULT_CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "blood-scraper-eval"
DATASETS = {
    "wcxb": {
        "revision": "c039d5ee9f5a3a984a0e167e63aacd04e76e78a9",
        "sha256": "0d2e61cf5075a7eef99c23c5fd16e92870d5fcfaea09cb4a24d294b2355fa36f",
        "license": "CC-BY-4.0",
        "filename": "wcxb-c039d5ee.tar.gz",
        "source": "https://doi.org/10.5281/zenodo.19316874",
    },
    "webmainbench": {
        "revision": "5da0972e9b58d0c7891ae75053ced97c268f52e3",
        "method_revision": "ed2e22efc222d9e3f4f7a1af943d1020a61edce7",
        "sha256": "0efaa4b49a45e320a27fe6e5a0b6aad5b57259fc3321ac3448519cacc74c537e",
        "license": "Apache-2.0",
        "filename": "WebMainBench_545.jsonl",
        "source": "https://huggingface.co/datasets/opendatalab/WebMainBench",
    },
}
WCXB_COUNTS = {"dev": 1497, "test": 511}


@dataclass
class Page:
    id: str
    url: str
    page_type: str
    html: bytes
    reference: Optional[str] = None
    required: tuple = ()
    boilerplate: tuple = ()
    expected: Optional[str] = None
    encoding: str = "utf-8"
    status: int = 200
    split: str = ""


def cache_directory(path):
    resolved = path.expanduser().resolve()
    if resolved == ROOT.parent or ROOT.parent in resolved.parents or any(
            (parent / ".git").exists() for parent in (resolved, *resolved.parents)):
        raise ValueError(f"dataset cache must be outside Git worktrees: {resolved}")
    return resolved


def check_hash(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f"{path}: SHA-256 mismatch (expected {expected}, got {digest.hexdigest()})")


def fixtures():
    directory = ROOT / "verdicts"
    for item in json.loads((directory / "manifest.json").read_text(encoding="utf-8")):
        reference = item.get("reference", {})
        yield Page(item["id"], f"https://fixture.example/{item['id']}", item["type"],
                   (directory / item["file"]).read_bytes(), reference.get("markdown"),
                   tuple(reference.get("required", [])), tuple(reference.get("boilerplate", [])),
                   item["expected"], item["encoding"], item["status"], item["split"])


def load_wcxb(path, split):
    # Gzip streaming avoids extracting archive paths onto disk or decompressing
    # the whole archive once for every page. Only the selected split is retained.
    data, html = {}, {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            parts = Path(member.name).parts
            if not member.isfile() or len(parts) != 4 or parts[1] != split:
                continue
            name = parts[-1]
            if parts[2] == "ground-truth" and name.endswith(".json"):
                data[name.removesuffix(".json")] = json.loads(archive.extractfile(member).read())
            elif parts[2] == "html" and name.endswith(".html.gz"):
                html[name.removesuffix(".html.gz")] = archive.extractfile(member).read()
    if len(data) != WCXB_COUNTS[split] or data.keys() != html.keys():
        raise ValueError(f"{path}: unexpected WCXB {split} labels or HTML file count")
    for name, entry in sorted(data.items()):
        info = (entry.get("_internal") or {}).get("page_type", "article")
        page_type = info.get("primary", "article") if isinstance(info, dict) else info or "article"
        truth = entry["ground_truth"]
        yield Page(name, entry["url"], "collection" if page_type == "category" else page_type,
                   gzip.decompress(html[name]), truth.get("main_content") or "",
                   tuple(truth.get("with") or []), tuple(truth.get("without") or []), split=split)


def load_webmainbench(path):
    identifiers = set()
    with path.open(encoding="utf-8") as handle:
        for row in handle:
            sample = json.loads(row)
            name = sample["track_id"]
            if name in identifiers:
                raise ValueError(f"{path}: duplicate WebMainBench sample ID {name}")
            identifiers.add(name)
            yield Page(name, sample["url"], sample["meta"].get("style") or "unlabelled",
                       sample["html"].encode("utf-8"), sample["groundtruth_content"])
    if len(identifiers) != 545:
        raise ValueError(f"{path}: expected 545 records, got {len(identifiers)}")
