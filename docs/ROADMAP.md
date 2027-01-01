# Roadmap

Each release ships when it passes its test, not on a date. [PLAN.md](PLAN.md) lists the build units.

## What works now

The preview reads up to 10 URLs, judges them, and uses an installed browser when it must. It also crawls sites. It installs from source, and CI tests it on macOS and Linux.

It meets part of the 0.1 test below. It beats Trafilatura overall and on code and tables, and marks 1 of 24 unusable pages `ok`. It raises too many false alarms: 4 of 16 good pages, all in old text encodings. `show`, release builds, and the plugin are missing.

## What we can ship

| Release | What a user gets | It ships when |
|---|---|---|
| **0.0 Scoreboard** | Public scores for existing tools: quality, tokens, time, and memory | One command reproduces every number |
| **0.1 Reader** | `read`, `show`, and `doctor`, with release builds and a Claude Code plugin | It beats Trafilatura overall and on code and tables. At most 21% of unusable pages are marked `ok`, with at most 5% false alarms |
| **0.2 Browser** | Faster and safer browser control over the Chrome DevTools Protocol. Tested Codex support | It refuses private addresses in the browser and leaves no browser processes behind |
| **0.3 Agentic crawler** | `map`, goal-directed `crawl`, and reusable recipes, with sitemaps, robots.txt, and resume | A 1,000-page crawl continues correctly after it is killed |
| **0.4 Session** | Pages behind the user's own login, with consent each time | It cannot reach a domain outside the allowed list |
| **1.0** | A stable output format and command line | Scores hold for a month on live pages |

Later candidates are Cursor, OpenCode, Gemini CLI, Copilot, Pi, Windows, and PDF files.

## Start with 0.0 and 0.1

The scoreboard comes first for two reasons. It decides which HTML parser and extraction rules we use. It is also useful by itself: we found no project that publishes quality, tokens, and time together on one public set of pages.

### Work for 0.0

1. Download the WCXB and WebMainBench test sets. Do not commit them.
2. Record a small set of shell, blocked, and login pages with known answers.
3. Write one runner that scores any command-line tool.
4. Score Trafilatura, `firecrawl-local`, Vein, WebReaper, Moli, Blood Browser, and our spike.

### Work for 0.1

1. Choose the HTML parser from the scoreboard results.
2. Rebuild `extract` with the text accounting test.
3. Tune `judge` on one half of the pages and score it on the other half.
4. Build `show`.
5. Set up release builds on macOS and Linux runners. Linux builds from a Mac do not work today.
6. Measure how often Claude Code picks it over WebFetch.

## Out of scope

- Our own browser or JavaScript engine. blood-scraper is a scraping engine that drives the browser you have
- Ways around bot protection or CAPTCHAs
- A hosted API, an MCP server, or a bundled model
- Scraping search engines
