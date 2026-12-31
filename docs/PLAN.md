# Build plan

blood-scraper is an **agentic scraping engine**. The engine gets pages, checks them, extracts them, and follows links toward a goal. The user's coding agent makes the decisions that need judgement. The engine contains no model.

## Who does what

| Job | Owner | Why |
|---|---|---|
| Fetch, judge, extract, rank, crawl, save | Engine, in Blood | The same input gives the same result. It costs no tokens |
| Set the goal, choose sources, write a recipe, answer the user | The agent | It already has a strong model and the user's context |

One loop connects them:

```mermaid
flowchart LR
    Goal["Agent: goal"] --> Observe["Engine: read or crawl"]
    Observe --> Check["Engine: verdict and evidence"]
    Check --> Next["Engine: suggested next commands"]
    Next --> Decide["Agent: decide"]
    Decide -->|more to do| Observe
    Decide -->|enough evidence| Answer["Agent: answer with block IDs"]
```

Three features make the engine agentic:

1. **Goal-directed crawl.** `crawl URL --goal "rate limits"` opens the most promising links first. It stops at its page budget, or when new pages stop adding matching text.
2. **Next commands.** Every result ends with the commands that make sense now, such as `show ID b7`. The agent does not have to guess.
3. **Recipes.** The agent writes a small extraction recipe for a site once. The engine then runs it on every page without a model, checks each field, and reports `recipe-broken` when the site changes. The agent repairs the recipe.

## Rules for every unit

- Each unit works in its own checkout and edits only the files that it owns.
- `src/document.blood` and `src/core.blood` are the shared contract. `src/main.blood`, `src/package.blood`, `src/package.lock`, the README, and the skill belong to the integrator.
- A unit is done when `blood check` and `blood test` pass, its own check below passes, and a model from another company has tried to break it.

## Units

```mermaid
flowchart LR
    C["U0 contract"] --> U1["U1 scoreboard"] & U2["U2 extraction"] & U3["U3 browser"] & U4["U4 crawl core"] & U5["U5 search"]
    U1 & U2 & U3 & U4 & U5 --> R1["Cross-review"]
    R1 --> U6["U6 integration"]
    U6 --> U7["U7 recipes"] & U8["U8 release"] & U9["U9 agent test"]
    U7 & U8 & U9 --> R2["Cross-review and release check"]
```

| Unit | Owns | Result | Its check | Builder | Reviewer |
|---|---|---|---|---|---|
| U0 Contract | `src/document.blood` | Shared page model | Compiles, tested | Claude Opus 5.6 | None |
| U1 Scoreboard | `eval/` | One command scores any tool on extraction and verdicts | Two runs give the same scores. A deliberately bad extractor scores badly | GPT-6.2 Sol | Claude |
| U2 Extraction | `src/extract*.blood`, `src/markdown.blood`, `src/judge.blood`, `src/dom/` | Blocks with origins, code, tables, page data, links | Every text node is emitted or dropped, on every test page | GPT-6.3 Astra | Claude |
| U3 Browser | `src/browser*.blood`, `src/cdp*.blood`, `src/address*.blood` | Installed browser over CDP | A page cannot reach a private address. No process or profile survives a normal exit, a timeout, or a crash | Claude Opus 5.6 | GPT |
| U4 Crawl core | `src/crawl*.blood`, `src/robots*.blood`, `src/sitemap*.blood` | Goal-ranked queue, robots.txt, sitemaps, journal | A journal cut at any byte resumes with no lost or repeated page | Claude Sonnet 5.6 | GPT |
| U5 Search | `src/search*.blood` | Ranks blocks and links against a goal | Known questions find the right block first | GPT-6 Luna | Claude |
| U6 Integration | `src/main.blood`, `src/capture.blood`, README, skill | `read --query`, `show`, `map`, `crawl`, next commands | Live runs, and a 1,000-page local crawl that is killed and resumed | Claude Opus 5.6 | GPT |
| U7 Recipes | `src/recipe*.blood` | `extract --recipe` with drift reports | A changed page gives `recipe-broken`, never wrong data | GPT-6.3 Astra | Claude |
| U8 Release | `.github/`, `install.sh` | macOS and Linux binaries with checksums, plugin package | A clean machine installs without a compiler | GPT-6.2 Sol | Claude |
| U9 Agent test | `eval/agents/` | Success, tokens, and skill use in Claude Code and Codex | Compared with each agent's built-in web tools | Claude Sonnet 5.6 | GPT |

Page actions, such as click and type, and logged-in sessions come after U9. They can change things on a website, so they need their own consent design.

## Stop conditions

- If U2 does not beat Trafilatura on U1's scores, we fix extraction before U7.
- If U4's crawl opens more pages than a plain breadth-first crawl to find the same answers, we drop goal ranking.
- If U9 shows no gain over the built-in tools, we stop adding features and find out why.
