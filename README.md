<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
  <img src="docs/assets/banner-light.svg" alt="blood-scraper">
</picture>

# blood-scraper

**The scraping engine that tells your agent when it did not get the page.**

blood-scraper is a local scraping engine for coding agents, written in [Blood](https://blood-lang.org) by Kalaris Labs. It comes as one command and one skill. It needs no API key, account, or MCP server.

> **Preview, version 0.1.** `read` and `crawl` work. We have tested them on one Apple Silicon Mac. There is no PDF support yet.

## Install

### Ask your agent

Paste this into Claude Code, Codex, or another coding agent:

```text
Clone https://github.com/KalarisLabs/blood-scraper and follow AGENTS.md to install it. Show me what it will change before you change anything.
```

### Or use a terminal

1. Install Blood 0.0.28. It supports Apple Silicon Macs and Linux, but not Intel Macs or Windows. On a Mac, you also need the Xcode Command Line Tools.

   ```sh
   curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.28
   ```

2. Build and install blood-scraper.

   ```sh
   git clone https://github.com/KalarisLabs/blood-scraper
   cd blood-scraper
   ./install.sh
   ```

3. Start a new agent session.

The script adds one command, `~/.local/bin/blood-scraper`, and one skill file for each skill folder that your agents use. To see the list first, run `./install.sh --dry-run`. To remove everything, run `./install.sh --uninstall`.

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

One call takes up to 10 URLs and loads them in parallel. Long pages are cut to fit the agent's context, and the full copy stays on disk. With `--query "rate limit"`, the agent sees only the matching parts.

### Look through a whole site

```sh
blood-scraper crawl --goal "crawl delay robots" --path /en/latest --max-pages 30 https://docs.scrapy.org/en/latest/
```

The crawl follows the links that look closest to the goal, reports the best passages, and saves every page as Markdown. It checks robots.txt before every plain request, redirects included, and waits between requests to the same site. When a page needs the browser, the page's own scripts can load other addresses, as they do for any visitor.

Run the same command again to continue. If robots.txt cannot be read, the queued pages wait for the next run. In our test on a local 1,000-page site, we killed the crawl 13 times. It still saved all 1,000 pages with the right text, and fetched 5 of them twice.

| Agent | Skill folder | Status |
|---|---|---|
| Claude Code | `~/.claude/skills` | Tested. It chose the skill by itself in our one trial |
| Codex | `~/.agents/skills` | Not tested. You must approve the command, because the default sandbox blocks network access |
| Cursor, OpenCode, Gemini CLI, Copilot, Pi | `~/.agents/skills` | Not tested |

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

Verdicts come from rules, and rules can be wrong. A JavaScript page with a long menu can look complete, for example. On our 40 synthetic test pages, 4 of 24 bad pages passed as usable, and 4 of 16 good pages were called `partial`. [`BASELINE.md`](eval/BASELINE.md) has the details.

## Safety

- Certificate checks are always on.
- Every way of loading a page refuses private and local addresses. Behind a proxy, the proxy looks up names that your machine does not know. One gap remains: a server that changes its DNS answer at the right moment can make the browser send a request to a private address. The answer is never returned.
- Text hidden with `hidden` or simple inline styles is left out and counted. Other kinds of hidden text can get through.
- Page text is marked as untrusted. Prompt injection is still possible.
- Blocked pages stay blocked. blood-scraper does not try to get past bot checks.
- Blood is pre-alpha, and its TLS package has not been audited. Do not use this tool for secrets.

## Work on it

[AGENTS.md](AGENTS.md) has the rules for people and agents who change this repository. Run the tests like this:

```sh
cd src
blood test
```

- [Architecture](docs/ARCHITECTURE.md): the parts and why they are separate
- [Roadmap](docs/ROADMAP.md): what comes next
- [Build plan](docs/PLAN.md): how it becomes an agentic engine

## License and affiliation

blood-scraper is under the [MIT license](LICENSE). `src/dom` contains Blood's HTML parser, under [Blood's MIT license](src/dom/LICENSE).

blood-scraper is not affiliated with Anomaly, Context.dev, Blood Browser, or Firecrawl.
