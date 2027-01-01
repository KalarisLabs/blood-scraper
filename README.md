<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner-light.svg" alt="blood-scraper, a local web scraping engine for AI coding agents">
</picture>

# blood-scraper: a web scraping engine for AI coding agents

[![CI](https://github.com/KalarisLabs/blood-scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/KalarisLabs/blood-scraper/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Every agent harness can now have its own scraping engine built in.** blood-scraper is an extension for your agent, whatever harness or model you use. It gives the model the part of a web page that it needs, instead of raw HTML, and says so when it did not get the real page.

It is an open-source, local alternative to scraping APIs such as Firecrawl. It runs on your machine as one command and one skill, with no API key, account, or MCP server. Any agent that can run a shell command can use it. Kalaris Labs wrote it in [Blood](https://blood-lang.org).

- **Read.** Up to 10 URLs per call, loaded in parallel, as Markdown with code blocks, tables, and links.
- **Crawl.** It follows the links closest to your goal, obeys robots.txt, and continues after a crash.
- **Render.** It opens your installed Chrome only when a page needs JavaScript.
- **Judge.** Each page comes with a verdict, such as `ok`, `blocked`, or `login-wall`.

> **Preview, version 0.1.** `read` and `crawl` work on Apple Silicon Macs and Linux. There is no PDF support yet.

## Stop feeding raw HTML to your model

Without a scraping engine, an agent often runs `curl`, then `grep` or `sed`. The model pays for every menu, script, and style that comes back, and it has to read past them.

We looked for one known fact on each of 10 public pages, such as the Python, React, and Kubernetes docs:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/tokens-dark.svg">
  <img src="docs/assets/tokens-light.svg" alt="Tokens to find one fact on each of 10 pages. curl: 984,572. curl and grep: 197,109. curl with tags removed: 184,648. blood-scraper with --query: 9,406.">
</picture>

`blood-scraper read --query` used 21 times fewer tokens than `curl` and `grep`. Both found the answer on 9 of the 10 pages. When `--query` misses, the whole page is already on disk for the agent to search.

The saving comes from `--query`. Reading all 10 pages in full with blood-scraper took 167,982 tokens, close to `curl` with the tags removed. `grep` is cheaper on pages with simple HTML, and some harnesses cut long output before the model sees it. [`BASELINE.md`](eval/BASELINE.md#tokens-for-one-fact) has the count for every page and the script to repeat the test.

## Install

blood-scraper runs on Apple Silicon Macs with macOS 15 or later, and on Linux with glibc 2.35 or later (x86-64 or ARM). You do not need Blood or a compiler. Install Chrome as well if you want to read pages that need JavaScript.

### Ask your agent

Paste this into Claude Code, Codex, or another coding agent:

```text
Install blood-scraper. Follow https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/AGENTS.md and show me what it will change before you change anything.
```

### Or use a terminal

```sh
curl -fsSL https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh | sh
```

Then start a new agent session.

The script downloads the release for your system and checks it against a hash in this repository. It adds one command, `~/.local/bin/blood-scraper`, and one skill file for each skill folder that your agents use.

To see the list first, or to remove everything, add an option:

```sh
curl -fsSL https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh | sh -s -- --dry-run
curl -fsSL https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh | sh -s -- --uninstall
```

To build it yourself, see [Work on it](#work-on-it).

## How your agent uses it

Ask for something that needs a web page. You do not have to name the tool:

```text
Who are the authors of the first three quotes on https://quotes.toscrape.com/js/ ?
```

The skill tells your agent to run this command:

```sh
blood-scraper read https://quotes.toscrape.com/js/
```

The agent gets a verdict first, then the page:

```text
verdict: ok
url: https://quotes.toscrape.com/js/
steps: http: needs-js (mostly script, only 78 characters of text) -> browser: ok
shown: 1567 of 1567 bytes
full copy: ~/.cache/blood-scraper/5cc9e3a18b93.md
--- untrusted page content c4632493e1ab ---
title: Quotes to Scrape
...
```

Long pages are cut to fit the agent's context, and the full copy stays on disk. With `--query "rate limit"`, the agent sees only the matching parts.

### Look through a whole site

```sh
blood-scraper crawl --goal "crawl delay robots" --path /en/latest --max-pages 30 https://docs.scrapy.org/en/latest/
```

The crawl follows the links that look closest to the goal, reports the best passages, and saves every page as Markdown. It checks robots.txt before every plain request, redirects included, and waits between requests to the same site. When a page needs the browser, the page's own scripts can load other addresses, as they do for any visitor.

Run the same command again to continue. If robots.txt cannot be read, the queued pages wait for the next run. In our test on a local 1,000-page site, we killed the crawl 13 times. It still saved all 1,000 pages with the right text, and fetched 5 of them twice.

## Which agents it works with

The engine is a normal command, so any agent that can run shell commands can use it. The skill tells the agent when to use it.

| Agent | Skill folder | Status |
|---|---|---|
| Claude Code | `~/.claude/skills` | Tested. It chose the skill by itself in our one trial |
| Codex | `~/.agents/skills` | Codex CLI 0.180 loads the skill. We have not tested a full task. You must approve the command, because the default sandbox blocks network access |
| Cursor, OpenCode, Gemini CLI, Copilot, Pi | `~/.agents/skills` | Not tested. [Tell us](https://github.com/KalarisLabs/blood-scraper/issues) how it went |

[Why an agent harness needs its own scraping engine](docs/AGENT-HARNESS.md) explains the idea and how to add the engine to a harness of your own.

## Why use it

### It does not pass off a bad page as a good one

We gave three local tools four pages that are not what the user asked for. This table shows what each tool reported on 31 December 2026:

| Page | blood-scraper | Firecrawl Local | Blood Browser |
|---|---|---|---|
| Access denied (403) | `blocked` | Success, with a warning | Empty output |
| Missing page (404) | `not-found` | Success, with status 404 in the metadata | The error page's text |
| Wrong page (300) | `error` | Success, with a warning | The wrong page's text |
| Login form | `login-wall` | Success, no warning | The login form's text |

All three exited with code 0. Firecrawl Local ran with its cloud service off.

### It keeps code, tables, and the whole article

We scored text extraction on 276 pages of the public [WebMainBench](https://github.com/opendatalab/WebMainBench) set. We did not use these pages to tune the engine. Higher is better, except for time:

| Tool | Overall | Text | Code | Tables | Words found | Typical time per page |
|---|---:|---:|---:|---:|---:|---:|
| blood-scraper | **0.467** | 0.698 | **0.703** | **0.320** | **97%** | **8 ms** |
| Trafilatura 2.0.0 | 0.316 | **0.715** | 0.203 | 0.199 | 78% | 121 ms |

Trafilatura is slightly better on plain text, because it leaves out more of the clutter around an article. It also uses about 30% fewer tokens. The time covers extraction from a saved page, including the start of each program. [`BASELINE.md`](eval/BASELINE.md) has the full results and the commands to repeat them.

### It opens a browser only when the page needs one

blood-scraper starts with a plain download. It opens your installed Chrome, Edge, Brave, or Chromium only when the download looks incomplete. The browser uses a temporary profile, so it never sees your logins.

We timed eight working pages, one at a time, and took the median of three rounds:

| Tool | Seven plain pages | One JavaScript page |
|---|---:|---:|
| blood-scraper | 2.7 s | 3.4 s |
| Firecrawl Local | 2.5 s | 5.1 s |
| Blood Browser | 5.6 s | 1.9 s |

We are level with Firecrawl Local on plain pages, not faster. This is a small test on one machine. Run [`compare.py`](eval/compare.py) to check it yourself.

### Your agent sees the page itself

Claude Code's built-in WebFetch [usually passes on another model's answer about the page](https://code.claude.com/docs/en/tools-reference). blood-scraper gives your agent the text, with code blocks, tables, and full links.

### When another tool is better

| You need | Use |
|---|---|
| PDF files | Firecrawl Local |
| Sites that block automated visitors | A hosted service with its own proxies |
| Scripts for Playwright or Puppeteer | Blood Browser |
| Search results | Your agent's own search. blood-scraper then reads the pages |

## Verdicts

| Verdict | Meaning |
|---|---|
| `ok` | No sign of a problem |
| `partial` | Some content is probably missing |
| `needs-js` | The page needs a browser, and none was available |
| `blocked` | The site refused access |
| `login-wall` | The page needs an account |
| `not-found` | The page is missing |
| `error` | The fetch failed. The next line gives the reason |

Verdicts come from rules, and rules can be wrong. A JavaScript page with a long menu can look complete, for example. On our 40 synthetic test pages, 1 of 24 bad pages passed as usable, and 4 of 16 good pages were called `partial`. Those four use old Asian or Russian text encodings that we cannot read yet. [`BASELINE.md`](eval/BASELINE.md) has the details.

## Safety

- Certificate checks are always on.
- Every way of loading a page refuses private and local addresses. Behind a proxy, the proxy looks up names that your machine does not know. One gap remains: a server that changes its DNS answer at the right moment can make the browser send a request to a private address. The answer is never returned.
- Text hidden with `hidden` or simple inline styles is left out and counted. Other kinds of hidden text can get through.
- Page text is marked as untrusted. Prompt injection is still possible.
- Blocked pages stay blocked. blood-scraper does not try to get past bot checks.
- Blood is pre-alpha, and its TLS package has not been audited. Do not use this tool for secrets.

To report a security problem, follow [SECURITY.md](SECURITY.md).

## Questions

### Do I need an API key?

No. There is no account, server, or usage limit. Your agent's own model costs are the only costs.

### Is it a Firecrawl alternative?

Yes, for reading and crawling public pages from your own machine. Choose Firecrawl if you need PDF files, a hosted API, or proxies. Firecrawl also has a [free local version](https://www.firecrawl.dev/blog/firecrawl-local), which the tables above include.

### Can it scrape JavaScript pages?

Yes, if Chrome, Edge, Brave, or Chromium is installed. We have tested Chrome.

### Does it send my data anywhere?

It contacts the sites that you ask for, and the addresses that their pages load. It sends no usage data. Your agent sends the page text to its own model, as it does with any tool.

### Can I use it without an agent?

Yes. Run `blood-scraper read URL` in a terminal or a script.

## Work on it

[AGENTS.md](AGENTS.md) has the rules for people and agents who change this repository. You need [Blood](https://blood-lang.org) 0.0.28, and on a Mac the Xcode Command Line Tools. Run the tests, then build and install your checkout:

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.28
git clone https://github.com/KalarisLabs/blood-scraper
cd blood-scraper
(cd src && blood test)
./install.sh --build
```

- [Architecture](docs/ARCHITECTURE.md): the parts and why they are separate
- [Scraping engines and agent harnesses](docs/AGENT-HARNESS.md): the idea behind the project
- [Roadmap](docs/ROADMAP.md): what comes next
- [Build plan](docs/PLAN.md): how it becomes an agentic engine

## License and affiliation

blood-scraper is under the [MIT license](LICENSE). `src/dom` contains Blood's HTML parser, under [Blood's MIT license](src/dom/LICENSE). Each release includes `THIRD-PARTY-NOTICES.txt` with the other licenses.

blood-scraper is not affiliated with Anomaly, Context.dev, Blood Browser, or Firecrawl.
