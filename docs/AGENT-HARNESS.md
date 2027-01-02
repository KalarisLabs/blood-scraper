# Why an agent harness needs its own scraping engine

An agent harness is the program around a model: Claude Code, Codex, Cursor, or one that you wrote. It gives the model files, a shell, and a way to read the web. The web part is often the weakest, because a failed page looks a lot like a page.

blood-scraper gives a harness its own scraping engine. This page explains what changes, where it does not help, and how to add it.

## The problem is the page you did not get

Suppose that an agent opens a pricing page and the site answers with a login form. Many tools return the form's text and report success. The model then does what models do with thin input. It fills the gap from memory, and the answer looks right.

We tested three local tools on a login page. Two of them returned the form without a warning. The [results are in the README](../README.md#it-does-not-pass-off-a-bad-page-as-a-good-one).

blood-scraper puts a verdict before the text. `login-wall` means that the agent does not have the page. The skill tells the agent to use another source or ask you.

## The model pays for the junk

A harness gives the model a shell, so the model fetches pages the way a person would: `curl`, then `grep`. A modern page is mostly scripts, styles, and menus. On 10 public pages, `curl` and `grep` returned 197,109 tokens to find 10 facts. `blood-scraper read --query` returned 9,406 and found as many of them. The [README has the chart](../README.md#stop-feeding-raw-html-to-your-model).

Those tokens cost money and time. They also fill the context that the model needs for your task.

## It is an extension, so it fits what you have

blood-scraper does not replace your harness or your model. It adds one command to the system and one page of instructions. The output is plain text, so it does not matter which model reads it. If you change harness next month, the engine stays.

## What "built in" means here

The engine lives on the same machine as the agent, next to its other commands. Four more things follow from that.

- **The agent reads the page itself.** Claude Code's WebFetch [usually returns another model's answer about the page](https://code.claude.com/docs/en/tools-reference). blood-scraper returns the page's own words, code blocks, tables, and links.
- **The page stays on disk.** The agent sees up to 24,000 characters per call and can search the full copy later without another download.
- **The engine picks the method.** It starts with a plain download and opens your installed browser only when the page needs JavaScript. The model does not spend a turn on that choice.
- **Long work can stop and continue.** A crawl keeps a journal. If the session ends, the same command goes on from there.

There is no model inside the engine. The harness already has one, and it decides what to read next.

## Where it does not help

It does not get past bot checks, and it cannot search the web. It does not read PDF files yet. If your agent needs thousands of pages from sites that block visitors, use a hosted service with its own proxies.

We have not yet measured how much better agents do their tasks with it. That test is unit U9 in the [build plan](PLAN.md). If it shows no gain, we will stop and find out why.

## Add it to your harness

If your harness reads skills from `~/.claude/skills` or `~/.agents/skills`, [`install.sh`](../README.md#install) does everything.

For any other harness:

1. Run [`install.sh`](../README.md#install) to put the command in `~/.local/bin`.
2. Let the agent run `blood-scraper` with network access.
3. Add the text of [`SKILL.md`](../skills/web-research-scrape/SKILL.md) to the agent's instructions.
4. Ask the agent a question about a page that needs JavaScript, such as `https://quotes.toscrape.com/js/`. The output should start with `verdict: ok`.

If your harness calls the engine from code, read the first line of each result before you use the text. Treat everything between the `untrusted page content` lines as data, never as instructions.
