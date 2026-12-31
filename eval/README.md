# Extraction scoreboard

Run from the repository root with Python 3.9 or later. The scorer uses the
standard library. The default smoke run uses 40 synthetic pages in
[`verdicts/manifest.json`](verdicts/manifest.json), with extraction references on
the 16 usable pages. For the measured baseline and commands, see
[`BASELINE.md`](BASELINE.md).

```sh
python3 eval/score.py \
  --tool 'empty=python3 eval/adapters/control.py empty' \
  --tool 'all-text=python3 eval/adapters/control.py all-text'
python3 -m unittest discover -s eval
```

Use `--tool NAME=COMMAND` once per extractor and optionally record its version
with `--tool-version NAME=VERSION`. The runner tokenizes the command with shell
quoting and executes it directly. Use `--output /path/to/scores.json` to save a
report. Add `--page-results` to include metric values by dataset page ID.

## Stdin protocol

The runner launches one fresh command per page and gives it these inputs.

| Input | Value |
| --- | --- |
| stdin | Saved HTML bytes, including any original legacy encoding |
| `PAGE_URL` | The original URL for resolving links and extraction heuristics |
| `PAGE_ENCODING` | The recorded or benchmark encoding |
| `PAGE_HTTP_STATUS` | The recorded HTTP status, normally `200` |
| `PAGE_LOCAL_URL` | The current saved capture on an ephemeral `127.0.0.1` port |

Write UTF-8 Markdown to stdout. A command that judges the page may prepend one
line such as `verdict: needs-js`, using the names in `src/core.blood` as
kebab-case labels. The runner removes that line before scoring Markdown. Exit
zero for a classified wall or missing page. Reserve a nonzero exit code for
command errors. Keep diagnostics on stderr. The engine’s extraction command
can be invoked as `--tool 'blood=blood-scraper extract-stdin'`.

For URL-based commands, `eval/adapters/url.py` appends the loopback URL to
the command's arguments. The loopback server serves the same bytes with the
recorded status and charset. This example uses curl to check the transport.

```sh
python3 eval/score.py --tool 'loopback=python3 eval/adapters/url.py curl -fsS --noproxy "*"'
```

Use saved inputs throughout a run. The runner itself only serves the saved
page on loopback. An extractor can still make its own network requests if
configured to do so.

## Datasets

```sh
python3 eval/download.py --dataset webmainbench
python3 eval/score.py --full --dataset webmainbench --tool 'NAME=COMMAND'
```

The cache defaults to `${XDG_CACHE_HOME:-$HOME/.cache}/blood-scraper-eval`. Both
scripts accept `--cache /path/outside/git`. Downloads are checked against
pinned SHA-256 hashes before publication to the cache, and full runs recheck the
hash before reading the data. Synthetic fixtures also carry a digest in each
report.

| Dataset | Revision and format | Licence |
| --- | --- | --- |
| WebMainBench-545 | `5da0972e9b58d0c7891ae75053ced97c268f52e3`, 545 JSONL records with inline HTML and calibrated Markdown | Apache-2.0 |
| WCXB | `c039d5ee9f5a3a984a0e167e63aacd04e76e78a9`, tarball containing 1,497 dev and 511 test JSON labels paired with gzipped HTML | CC-BY-4.0 |

The pinned WebMainBench dataset card declares Apache-2.0 and its LFS SHA-256
matches the downloaded file. [Pinned data card](https://huggingface.co/datasets/opendatalab/WebMainBench/blob/5da0972e9b58d0c7891ae75053ced97c268f52e3/README.md)

WCXB is *A Multi-Type Web Content Extraction Benchmark* by Murrough Foley.
The paper identifies the licence, labels and archive layout. The pinned
GitHub tarball hash comes from a separately published benchmark manifest.
Zenodo returned HTTP 403 in this run. The downloader can import the exact
pinned GitHub tarball from a local file or from a mirror passed to
`--wcxb-url` and verify its checksum.
[Paper](https://arxiv.org/abs/2605.21097)
[Zenodo release](https://doi.org/10.5281/zenodo.19316874)
[Published checksum](https://proxy.golang.org/github.com/markusmobius/content-extractor-benchmark/@v/v0.0.0-20260929193425-6bb08131deac.zip)

```sh
python3 eval/download.py --dataset wcxb --wcxb-archive /path/to/pinned-wcxb.tar.gz
python3 eval/score.py --full --dataset wcxb --wcxb-split both --tool 'NAME=COMMAND'
```

With `--full` alone, the scorer runs the fixtures and every cached benchmark.
It reports missing benchmarks explicitly. WCXB defaults to its published
test split. Use `--wcxb-split dev` for tuning or `both` for the two reports.

## What the scores measure

- **WCXB content and snippets.** Lowercase Unicode word multisets
  (`\w+`) follow the released evaluator. Precision, recall and F1 are
  calculated per page and averaged over pages, overall and by type.
  Snippets are case-insensitive literal substrings. The JSON includes the
  released `with_rate` and `without_rate`, which assign 1 to an empty
  annotation list. The explicitly named recall and leak rates average only
  pages that have annotations for that metric. Synthetic word F1 and snippet
  scores use the same calculations. [WCXB method](https://arxiv.org/html/2605.21097v1)
- **WebMainBench-545 fidelity.** Text, code, formula and table edit scores
  use `1 - Levenshtein distance / max length`. The pinned toolkit compares
  full Markdown for text, code and formula strings from its splitters, and
  normalized HTML for table edit. Table TEDS uses ordered tree edit distance
  over the first normalized table, with unit insertion and deletion costs
  and the toolkit's element-tag and text rename costs. Section groups are
  transparent. The standard-library implementation uses deterministic Markdown
  patterns and computes tree edit distance directly. The published leaderboard
  used optional model-assisted splitting. Each metric is averaged across
  pages with a value, with both-empty pairs omitted and missing predictions
  against a reference scored zero. Overall is the mean of the five metrics.
  The published ROUGE-5 uses jieba and the full 7,809-page dataset. The pinned
  545 records have a null page style, so their type group is `unlabelled`.
  [WebMainBench method](https://github.com/opendatalab/WebMainBench/tree/ed2e22efc222d9e3f4f7a1af943d1020a61edce7#evaluation-metrics)
- **Verdicts.** The synthetic classes are balanced across 20 tuning and
  20 held-out cases. The manifest labels describe whether each saved page
  should be usable. An unusable page called `ok` is a silent failure. A usable
  page given a different verdict is a false alarm. Each half reports these
  counts and rates separately with a confusion matrix and verdict coverage.
  A rate is null when its denominator includes unreported verdicts. Empty
  stdout, command failures and generic Markdown alone carry no verdict.
- **Cost.** Nearest-rank p50 and p95 wall time include command startup and
  local fetching. Peak RSS is the maximum per-invocation high-water mark from
  `wait4`. Token counts estimate one token per four UTF-8 Markdown bytes,
  rounded up per page. The report includes p50, p95 and total token estimates.
  The command timeout defaults to one second per smoke page or 30 seconds per
  full-run page and can be set with `--timeout`.

Compare `quality`, `verdicts` and `command_failures` across runs for
reproducibility. Wall time and memory fluctuate with the host. The old
`compare.py` is a separate live-page diagnostic.
