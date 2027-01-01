# Architecture

This document explains how blood-scraper is put together and why. The preview in [`src/`](../src/) has `plan`, `judge`, `capture` for HTTP and curl, `browser` over the Chrome DevTools Protocol, extraction, `crawl`, `--query`, and output. These parts are design only: `map`, `show`, `Session`, page types, `Origin`, `Dropped`, and the text accounting test.

## One idea

Getting a page, judging it, and deciding what to do next are three separate jobs.

```mermaid
flowchart LR
    CLI["cli: read, map, crawl"] --> Plan["plan: next_step"]
    Plan -->|Step| Capture["capture: http, curl, render, session"]
    Capture -->|"Capture: bytes + final URL"| Judge["judge: verdict"]
    Judge -->|Attempt| Plan
    Plan -->|stop| Extract["extract: blocks + dropped"]
    Extract --> Store["store: full copy on disk"]
    Store --> Emit["emit: capped Markdown"]
```

We compared two shapes:

| Shape | How it works | Problem or benefit |
|---|---|---|
| Ladder | Each fetcher decides whether its own page is good, then calls the next one | Block detection is copied into every fetcher. The copies drift apart, and "blocked" becomes "success" in one of them |
| **Capture, judge, plan** (chosen) | Every fetcher returns the same `Capture`. One function judges it, and one function picks the next step | A new fetcher adds no new rules. We can test judging and planning from recorded pages, without a network |

## Modules

| Module | Owns | Touches the outside world |
|---|---|---|
| `cli` | Arguments, permissions, exit codes | Terminal |
| `plan` | The next step | No |
| `capture` | Getting bytes: `http`, `curl`, `render`, `session` | Network, processes |
| `judge` | The verdict and the signals behind it | No |
| `extract` | Blocks, dropped text, page type | No |
| `store` | Saved pages, crawl state | Disk |
| `emit` | Output format and size cap | No |

Blood checks this split at compile time. A function must declare the services it uses, so `judge` cannot open a socket without a visible change to its signature.

## The steps

| Step | Runs when | Notes |
|---|---|---|
| `Http` | Always first | Does not ask for `text/markdown`. react.dev answers 404 to requests that do |
| `Curl` | The Blood client cannot talk to the server or proxy | Blood's client has TLS 1.3 only and no proxy support. The system `curl` covers both |
| `Render` | The verdict is `needs-js` or `partial` | Installed Chrome or Edge, temporary profile, driven over the Chrome DevTools Protocol |
| `Session` | The verdict is `login-wall` and the user allowed it for this run | The user's own browser. Never the default |

`next_step(attempts, permissions)` is the only place that picks a step. Its tests fix these rules:

- Each step runs at most once, so every run ends.
- `blocked` stops the run. We do not try to get around it.
- A bad certificate stops the run. We do not retry it with `curl`.

When a later step does worse than an earlier one, `cli` keeps the better capture and lists both attempts.

## The judge

The judge reads a capture and returns a verdict with its signals. It starts from the best rule we found in published work: a redirect to the home page, text that closely matches a made-up URL on the same site, or fewer than 930 characters. That rule caught 86% of unusable pages, with 5.6% false alarms ([source](https://arxiv.org/abs/2611.00884)).

The made-up URL costs an extra request. We therefore plan to send it only when the cheaper signals disagree, and once per site.

We add signals for empty app containers, `<noscript>` warnings, password fields, and challenge headers. Those signals have no published error rate, so we measure them before we trust them.

## Extraction

The extractor looks for content in this order:

1. Data embedded in the page, such as JSON-LD or `__NEXT_DATA__`.
2. The HTML, with rules chosen by page type: article, docs, forum, product, or listing.

Code and tables get their own path, because general extractors handle them badly and coding agents need them most.

Every block has an `Origin`: a byte range or a JSON path in the saved capture. Text that we leave out becomes a `Dropped` record with a reason. A test then checks the sum: **emitted text plus dropped text equals all the text we received.** This sum is what we promise instead of "100% accuracy". It covers what the server sent, not what the server held back.

## Output

- The verdict is on the first line.
- Output stops at 24,000 characters. Claude Code cuts successful output at about 30,000, then shows only a short preview.
- The full page is on disk. `show` returns one block, and `--query` returns matching blocks, ranked by words. No model is involved.
- A blocked page exits with 0. Claude Code shortens failed commands, which would hide the explanation. A non-zero exit means that blood-scraper itself failed.

## State

| State | Owner | Lifetime |
|---|---|---|
| Attempts in one run | `cli` | The process |
| Saved pages | `store` | Cache directory, set with `BLOOD_SCRAPER_HOME` |
| Crawl queue and results | `store` | One append-only journal per crawl |
| Browser process and profile | `capture.render` | One run. Removed on exit |

The tool is a one-shot process. Some agent sandboxes block background services, so nothing depends on one.

A crash in any Blood worker ends the whole process. A crawl therefore writes each result to its journal before it starts the next page, and `crawl` continues from the journal.

## Living inside an agent

```text
AGENTS.md                             what an agent does in this repository
install.sh                            downloads or builds the command, and copies the skill
skills/web-research-scrape/SKILL.md   the only skill file, shared by every agent
src/                                  the engine
```

- **The skill is named for the task.** Codex shows its model only skill names by default, so `web-research-scrape` says more than `blood-scraper`.
- **The installer downloads a release.** It checks the file against a hash in this repository, so a changed release does not install. `--build` builds from a checkout.
- **There is no plugin package yet.** A plugin cannot build the command, so it will download the same releases.
- **Codex needs one approval.** Its default sandbox blocks network access and Chrome. The skill tells the agent to ask for it.
- **Blocking the built-in WebFetch is a separate choice.** We never turn it on silently.

## Safety

- Certificate checks are always on.
- Private and local addresses are refused. There is no flag to allow them.
- Our own code follows redirects, one at a time. A crawl checks scope, robots.txt and the delay before each one.
- The browser checks addresses for every request a page makes. It does not apply robots.txt to the page's own scripts.
- `Session` needs a flag and a list of allowed domains for each run. It never exports cookies.
- Page text is wrapped in a marker that never occurs in the text, and labelled untrusted.

## Open questions

1. **HTML parser.** Blood 0.0.28 has none. The candidates are the parser in our spike, Blood Browser's `html` package, and bsoup. The spike's parser rejects pages that are not UTF-8.
2. **TLS 1.2.** `curl` covers it for now. We need to test how often it runs.
3. **Connection cost.** The spike seems to spend about 40 ms of CPU on each new TLS connection. This matters for crawls.
4. **Long runs.** The longest test is a local crawl of 1,000 pages. Long crawls of real sites have not been tested.
