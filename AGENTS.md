# For coding agents

## If the user asked you to install blood-scraper

1. Download the installer to a temporary file: `curl -fsSL -o /tmp/blood-scraper-install.sh https://raw.githubusercontent.com/KalarisLabs/blood-scraper/main/install.sh`
2. Run `sh /tmp/blood-scraper-install.sh --dry-run` and show the user the list of files.
3. After the user agrees, run `sh /tmp/blood-scraper-install.sh`. It downloads the release, checks its hash, and needs no compiler.
4. Check that `doctor` reports `network: ok`.
5. Tell the user to start a new session.

## If you only need to read a web page

Follow [`skills/web-research-scrape/SKILL.md`](skills/web-research-scrape/SKILL.md).

## If you are changing this repo

- The engine is in `src/`. Run `blood check`, `blood test`, and `blood lint` there.
- `judge.blood` and `core.blood` stay free of I/O. `next_step` in `core.blood` is the only place that picks the next step.
- Add a test with a recorded page for every wrong verdict you fix.
- Blood 0.0.28 builds it. `./install.sh --build` installs your checkout.
- To release, change the version in `install.sh`, `src/package.blood`, and `src/main.blood`. Push a `v` tag, then put the new hashes in `install.sh` and merge.
- Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before you add a module. Do not add bot-protection workarounds.
