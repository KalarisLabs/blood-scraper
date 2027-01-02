# Extraction and verdict baseline

## Current engine

Measured on 1 January 2027 at `710fceb`. We split WebMainBench-545 in two by a hash of the page ID. We tuned on 269 pages and used the other 276 only to check the result. We checked several versions on those 276 pages. An earlier one scored 0.473 overall, but it could drop a last link or cells of a last table, so we did not keep it.

| Held-out half, 276 pages | Overall | Text edit | Code edit | Formula edit | Table edit | Table TEDS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood `710fceb` | 0.467 | 0.698 | 0.703 | 0.346 | 0.320 | 0.270 |
| Blood `b06993b` | 0.350 | 0.549 | 0.306 | 0.344 | 0.296 | 0.254 |
| Trafilatura 2.0.0 | 0.316 | 0.715 | 0.203 | 0.312 | 0.199 | 0.148 |

| Held-out half, 276 pages | Word precision | Word recall | Word F1 | Tokens in total | p50 time (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Blood `710fceb` | 0.728 | 0.971 | 0.792 | 1,332,873 | 8 |
| Blood `b06993b` | 0.576 | 0.976 | 0.665 | 1,760,561 | 8 |
| Trafilatura 2.0.0 | 0.893 | 0.778 | 0.801 | 938,598 | 121 |

On the tuning half, Blood scores 0.458 overall and 0.717 on text. Trafilatura scores 0.256 and 0.720.

Consent walls now have their own rule. On the 40 synthetic pages, silent failures fell to 0 of 12 in the tuning half and 1 of 12 in the held-out half. False alarms are still 2 of 8 in each half.

To repeat the extraction scores, build the engine, install Trafilatura as shown under [Reproduce](#reproduce), and run this for `dev` and for `held`:

```sh
python3 eval/analysis/split.py held "$PWD/src/blood_scraper extract-stdin" --cache /tmp/u1-scoreboard-cache
```

## Tokens for one fact

Measured on 1 January 2027 with the `o200k_base` tokenizer on live pages. Each page has one fact to find. Other tokenizers give other counts, but the order should not change.

| Page | curl | curl and grep | curl, tags removed | blood-scraper, whole page | blood-scraper --query |
| --- | ---: | ---: | ---: | ---: | ---: |
| [docs.python.org/3/library/json.html](https://docs.python.org/3/library/json.html) | 33,223 | 2,777 | 7,180 | 8,286 | 1,000 |
| [react.dev/learn](https://react.dev/learn) | 82,249 | 45,518 | 14,222 | 3,622 | 1,185 |
| [en.wikipedia.org/wiki/Web_scraping](https://en.wikipedia.org/wiki/Web_scraping) | 75,366 | 2,056 | 11,403 | 10,639 | 1,109 |
| [docs.scrapy.org/en/latest/topics/settings.html](https://docs.scrapy.org/en/latest/topics/settings.html) | 72,504 | 783 | 17,476 | 19,479 | 1,064 |
| [github.com/python/cpython](https://github.com/python/cpython) | 132,475 | 98,405 | 21,760 | 3,246 | 1,008 |
| [developer.mozilla.org/en-US/docs/Web/API/AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController) | 41,303 | 4,667 | 16,145 | 433 | 589 |
| [www.rfc-editor.org/rfc/rfc9309.html](https://www.rfc-editor.org/rfc/rfc9309.html) | 24,923 | 255 | 13,173 | 5,571 | 1,045 |
| [nodejs.org/api/fs.html](https://nodejs.org/api/fs.html) | 373,726 | 9,790 (missed) | 71,014 | 109,645 | 1,150 (missed) |
| [kubernetes.io/docs/concepts/workloads/pods](https://kubernetes.io/docs/concepts/workloads/pods/) | 147,319 | 32,750 | 11,137 | 6,709 | 998 |
| [quotes.toscrape.com/js](https://quotes.toscrape.com/js/) | 1,484 | 108 | 1,138 | 352 | 258 |
| **Total** | 984,572 | 197,109 | 184,648 | 167,982 | 9,406 |
| **Pages with the answer** | 10 | 9 | 10 | 10 | 9 |

- "curl and grep" keeps the lines that contain any of the search words. Minified pages have very long lines, so one match can return most of the page.
- "Tags removed" is what an agent gets with `sed`. Scripts and styles stay in the text.
- `--query` missed the answer in the Node.js docs. It was in the saved page.
- The counts are for the whole output. A harness that cuts long output shows the model less, and the answer may be in the part that it cut.

To repeat the test, install `tiktoken` and run `python3 eval/tokens.py src/blood_scraper`.

## First baseline

The rest of this document describes the first scored engine, `a5e2960`.

Measured on arm64 macOS with system Python 3.9.6 and Blood 0.0.28. The
[JSON report](baseline.json) includes dataset checksums, command versions,
per-type results, cost, and verdict confusion matrices.

## Synthetic smoke

| Tool | Word F1 | Required recall | Boilerplate leak | Code edit | Table edit | Table TEDS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood `a5e2960` | 0.741 | 0.750 | 0.000 | 1.000 | 1.000 | 1.000 |
| Trafilatura 2.0.0 | 0.939 | 1.000 | 0.125 | 0.000 | 1.000 | 1.000 |
| All text | 0.874 | 1.000 | 1.000 | 0.000 | 0.000 | 0.000 |
| Empty | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

Three smoke runs matched exactly on per-page quality, verdicts and command
failures. The timed run on the final scorer took 10.06 seconds. Each tool
completed 40 cases, with extraction references for the 16 usable pages. All
text beat Blood on word F1, leaked every marked menu snippet and flattened
every reference table. Both controls scored below Trafilatura on word F1. A separate trial
under concurrent load timed out on one Trafilatura shell with no extraction
reference. The unloaded repeat completed all commands.

| Synthetic page type | Pages | Blood word F1 | Trafilatura word F1 |
| --- | ---: | ---: | ---: |
| Good long | 4 | 0.963 | 0.963 |
| Good short | 4 | 1.000 | 0.794 |
| Other legacy encodings | 4 | 0.000 | 1.000 |
| Western legacy encodings | 4 | 1.000 | 1.000 |

| Tool and split | Silent failures | False alarms | Verdict coverage |
| --- | ---: | ---: | ---: |
| Blood judge, tuning | 2/12 | 2/8 | 20/20 |
| Blood judge, held-out | 2/12 | 2/8 | 20/20 |
| All text, tuning | 12/12 | 0/8 | 20/20 |
| All text, held-out | 12/12 | 0/8 | 20/20 |

The current judge caught all four long-menu JavaScript shells. It still called
the consent walls usable and returned `partial` for the usable pages encoded
in Shift-JIS, KOI8-R, Big5 and EUC-KR. The preview at `19b9c4e` had four
silent failures and two false alarms in each split. The extraction CLI,
Trafilatura and the empty control emitted no verdict labels.

## WebMainBench-545

The released subset has 545 records with the page style unset. Its sole
page-type group is unlabelled. The synthetic table reports the labelled types.

| Tool | Pages | Command failures | Overall | Text edit | Code edit | Formula edit | Table edit | Table TEDS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blood a5e2960 | 545 | 0 | 0.3470 | 0.5618 | 0.3365 | 0.3083 | 0.2775 | 0.2511 |
| Trafilatura 2.0.0 | 545 | 0 | 0.2857 | 0.7178 | 0.1273 | 0.2818 | 0.1606 | 0.1410 |
| All text | 545 | 0 | 0.1804 | 0.6125 | 0.0065 | 0.2829 | 0.0000 | 0.0000 |
| Empty | 545 | 0 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

Blood led on the overall fidelity score and fell behind on text edit.
The full comparison ran in two batches with the same captures, metrics and
timeout settings. Trafilatura’s aggregate quality matched two earlier full runs.
A scorer regex stalled on an indented block in the all-text output. The controls
were rerun with an equivalent pattern, verified against all 545 references
and both primary tools’ outputs.

| Tool | p50 time (ms) | p95 time (ms) | Peak RSS (MiB) | p50 tokens | p95 tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Blood a5e2960 | 10.0 | 10.7 | 45.3 | 2189 | 21988 |
| Trafilatura 2.0.0 | 116.4 | 196.4 | 242.4 | 887 | 18488 |
| All text | 33.1 | 46.7 | 26.0 | 1899 | 21895 |
| Empty | 27.3 | 40.1 | 15.4 | 0 | 0 |

### Ten largest Blood losses

Ranked by Trafilatura minus Blood on text edit, which has a reference for every
page. The causes come from inspecting outputs on the same saved captures.

| Track ID | Blood | Trafilatura | Gap | Observed cause |
| --- | ---: | ---: | ---: | --- |
| 34eb4e00-eadd-4af9-b8ff-a5a14263f9cf | 0.002 | 0.961 | 0.959 | Retained a short site header and omitted the selected forum story. |
| daca21bf-31c4-49c3-92b6-dd1357a26aa8 | 0.000 | 0.933 | 0.932 | Returned empty output despite annotated paragraphs in the main article. |
| 04b9c93b-3825-4e25-ad4c-a40ec4b98ed1 | 0.035 | 0.936 | 0.901 | Retained the exam question amid sign-in UI and 316 Markdown links. |
| b04babc4-dc06-4a51-824c-2070e3bf51c2 | 0.006 | 0.896 | 0.890 | Omitted the selected poem and commentary while retaining the poetry catalog and site links. |
| 96831dbb-7d47-4732-8b69-6b6f99846987 | 0.004 | 0.885 | 0.881 | Retained a spam block of over 134,000 characters alongside the short forecast. |
| 1bc6f63c-a52c-4de8-b053-a94fd0f669b7 | 0.095 | 0.973 | 0.878 | Retained the weather report along with global forecast navigation and linked headlines. |
| 650d4f85-2dbb-44a8-822c-bf50bcea9e19 | 0.045 | 0.922 | 0.878 | Duplicated the agricultural news headline and retained 205 links around the short article. |
| 686205e4-4549-42ce-bf42-f285f941c868 | 0.109 | 0.984 | 0.876 | Retained the tutorial directory and sidebar links along with the Python documentation. |
| 99037df0-9fed-445c-83bc-3ca39a15b038 | 0.079 | 0.938 | 0.859 | Duplicated the sports headline and retained article-external portal links and interface text. |
| 0b7ac530-19ea-4a14-a8bd-adb9cd646351 | 0.055 | 0.911 | 0.856 | Duplicated the wildlife headline and retained accessibility UI and 130 links. |

### Published baseline comparison

Trafilatura text edit was 0.7178 against the published 0.7826. The closest
metric was table edit at 0.1606 against 0.1202, outside the 0.030 absolute
tolerance. The published run uses model-assisted formula splitting. This
scoreboard uses deterministic patterns and actual ordered tree distance.
The pinned toolkit passes strings to APTED, which rejects them in version
1.0.3 and triggers a node-count fallback. Applying that fallback to the
same local table splits moved Trafilatura TEDS from 0.1410 to 0.1962.
Historical extraction settings or inputs responsible for the remaining gaps
are unverified. [Published leaderboard](https://github.com/opendatalab/WebMainBench/tree/ed2e22efc222d9e3f4f7a1af943d1020a61edce7#fine-grained-metrics-on-545-sample-subset)

WCXB is unavailable because Zenodo returned HTTP 403. The loader was
tested against a synthetic archive matching the published format. See the
[dataset instructions](README.md#datasets) for importing the pinned release.

## Reproduce

Run these commands from the repository root with Blood 0.0.28 on `PATH`.
The engine and judge binaries are built separately from temporary copies of
`a5e2960`. The extraction run uses the release binary's `extract-stdin` entry
point. The judge run uses the same revision's `assess` on an HTTP 200 capture.

```sh
python3 -m venv /tmp/u1-trafilatura
/tmp/u1-trafilatura/bin/python -m pip install -r eval/adapters/trafilatura-requirements.txt
python3 eval/download.py --dataset webmainbench --cache /tmp/u1-scoreboard-cache
engine_src="$(mktemp -d)"
judge_src="$(mktemp -d)"
git archive a5e2960 src | tar -xf - -C "$engine_src"
git archive a5e2960 src | tar -xf - -C "$judge_src"
(cd "$engine_src/src" && blood build --release)
python3 - "$judge_src/src/main.blood" <<'PY'
from pathlib import Path
import sys

main = Path(sys.argv[1])
main.write_text(main.read_text().replace("pub fn main()", "pub fn original_main()") + r'''

priv fn eval_read(body: [u8], url: str) -> Reading {
    assess(Capture { step: .Http, url: url.clone(), status: 200, content_type: "text/html", body: body.to_vec() })
}

pub fn main() -> u8 needs { std.sys.Env, std.sys.Stdio } {
    let url = std.sys.Env.var("PAGE_URL") ?? "https://fixture.example/"
    let body = std.bytes.Bytes.new()
    try {
        while std.sys.Stdio.read_in(mut body)? > 0 {}
        let result = eval_read(body, url)
        std.sys.Stdio.write_out("verdict: ${verdict_name(result.verdict)}\n${result.markdown}")?
        0
    } catch {
        std.sys.IoError { .. } => 1,
    }
}
''')
PY
(cd "$judge_src/src" && blood build --release)

set -- \
  --tool "blood=$engine_src/src/blood_scraper extract-stdin" --tool-version blood=a5e2960 \
  --tool 'trafilatura=/tmp/u1-trafilatura/bin/python eval/adapters/trafilatura_stdin.py' \
  --tool-version trafilatura=2.0.0 \
  --tool 'empty=python3 eval/adapters/control.py empty' --tool-version empty=synthetic-v1 \
  --tool 'all-text=python3 eval/adapters/control.py all-text' --tool-version all-text=synthetic-v1

for run in a b; do
  python3 eval/score.py "$@" --page-results \
    --tool "blood-judge=$judge_src/src/blood_scraper" --tool-version blood-judge=a5e2960 \
    --output "/tmp/u1-engine-smoke-$run.json"
done
python3 eval/score.py --full --dataset webmainbench --cache /tmp/u1-scoreboard-cache --page-results \
  --tool "blood=$engine_src/src/blood_scraper extract-stdin" --tool-version blood=a5e2960 \
  --tool 'trafilatura=/tmp/u1-trafilatura/bin/python eval/adapters/trafilatura_stdin.py' \
  --tool-version trafilatura=2.0.0 --output /tmp/u1-engine-webmainbench-primary.json
python3 eval/score.py --full --dataset webmainbench --cache /tmp/u1-scoreboard-cache --page-results \
  --tool 'empty=python3 eval/adapters/control.py empty' --tool-version empty=synthetic-v1 \
  --tool 'all-text=python3 eval/adapters/control.py all-text' --tool-version all-text=synthetic-v1 \
  --output /tmp/u1-engine-webmainbench-controls.json
python3 -m unittest discover -s eval
```

```sh
python3 - <<'PY'
import json
from pathlib import Path

def stable_report(path, dataset, tools=None):
    data = json.loads(Path(path).read_text())
    result = data["datasets"][dataset]["results"]
    return {tool: {k: result[tool][k] for k in ("quality", "verdicts", "command_failures", "page_results")}
            for tool in (tools or result)}

assert stable_report("/tmp/u1-engine-smoke-a.json", "synthetic") == stable_report(
    "/tmp/u1-engine-smoke-b.json", "synthetic")
PY
```
